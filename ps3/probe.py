"""Isolated PPU test entry. Only explicit local fixtures enable disc I/O."""
import os
from pathlib import Path

import parity

HOME = Path("/dev_hdd0/PECHOES")
TRACKS = Path("/dev_hdd0/PSXISO")


def merge_test():
    from psx.archive import pack, unpack
    from psx.compress import compress, unpack as unlz
    from psx.disc import check_sectors, sha
    from psx.merge import identify_inputs, merge, SIZES
    from psx.base import make_cue
    from pe_console import codec

    target = HOME / "merge-test.bin"
    if target.exists() or target.with_suffix(".cue").exists():
        raise FileExistsError("Previous test track still present")
    data = bytes(range(256)) * 16
    if unlz(compress(data)) != data or unpack(pack(data, tight=True)) != data:
        raise ValueError("PPU codec self-test failed")
    # Corruption at the second sector, little-endian index at nonzero LBA.
    from psx.disc import new_sector
    test = new_sector(123, b"ok") + new_sector(124, b"bad")
    test[-1] ^= 1
    if codec("pe_scan", test, 8, 123) != (124*4+3).to_bytes(4,"little"):
        raise ValueError("Sector scanner did not detect invalid parity")
    paths = [TRACKS / n for n in os.listdir(TRACKS) if n.lower().endswith(".bin")
             and os.path.getsize(TRACKS / n) in SIZES]
    print("Checksums", len(paths))
    ordered = identify_inputs(paths)
    print("Verified originals")
    def report(name):
        last = -1
        def update(fraction):
            nonlocal last
            percent = int(fraction*10)
            if percent != last:
                print(name, percent*10)
                last = percent
        return update
    sectors = merge(ordered, target, report("Merge"))
    if check_sectors(target, report("Verify")):
        raise ValueError("Disc parity error")
    make_cue(target)
    print("Merged", sectors, sha(target))


def writer_test(full):
    import json
    from engine.patch import compile_patch
    from pe_writer import confirm, customize, generate, request_recipe

    config = json.loads((HOME / ("full-test.json" if full else "edit-test.json")).read_bytes())
    last = None
    def progress(stage, n):
        nonlocal last
        tick = (stage, int(n*100))
        if tick != last:
            print(*tick)
            last = tick
    if full:
        from psx.merge import SIZES
        sources = [TRACKS / n for n in os.listdir(TRACKS) if n.lower().endswith(".bin")
                   and os.path.getsize(TRACKS / n) in SIZES]
        receipt = request_recipe(config)
        print("Received", len(receipt))
        expected = HOME / "full-test.pepatch"
        if expected.exists() and receipt != expected.read_bytes():
            raise ValueError("Server response differs from reference")
        print("Complete", *generate(config, receipt, sources, HOME, TRACKS, progress))
    else:
        plan = confirm(config, compile_patch(config))
        print("Recipe", plan.seal)
        target = HOME / f"Planets-Echoes-{plan.seal}.bin"
        if target.with_suffix(".cue").exists():
            raise FileExistsError("Previous CUE present")
        print("Complete", *customize(target, plan, progress))


def check():
    if (HOME / "full-test.json").exists():
        return writer_test(True)
    if (HOME / "edit-test.json").exists():
        return writer_test(False)
    if (HOME / "merge-test.enabled").exists():
        merge_test()
    else:
        parity.check()
