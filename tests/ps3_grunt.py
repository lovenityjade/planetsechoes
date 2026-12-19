"""Replay the PS3 crew quarters incident on a private player build."""
import argparse
import json
import shutil
import struct
from pathlib import Path

from drills import stats
from duck import launch
from duck_walk import DuckJourney, DuckPad
from engine.plan import generate
from engine.settings import parse_envelope
from psx import state as st
from psx.base import make_cue
from psx.disc import Disc, BLOCK, RAW, check_sectors, new_sector, sha
from psx.merge import both
from psx.title import jump, words
from retro import Probe, ROOT
from traverse import Journey


REFERENCE = "9ebd8b1e36bce0c42ed79d52ff1709ba84931396ba6802c570ea2794e7a66843"
REFERENCES = {
    "7BD2826B": REFERENCE,
    "F7CF78FA": "356b76560324ab0916cd898f0a48780a7c72143b4904dd95a264900ab6c30d9c",
}
NO_SWIRL = "b3e8b69eb6654d27fb8716ae1aea3b1ac87f50459d76459bc0566ff40b3ec33d"
TAIL_PAD = "42c07054d35cde1d58102ed707a0b22c8137f6d6c90c415360027dee9f3020ac"
SHORT_SEEK = "027e3b285894acaf2b4d1941ae71e27ce45a1e395fbb84111845b06cfdf7e19e"


def verify_image(folder, expected):
    """Pin the exact track, including direct --case runs and diagnostic copies."""
    from psx.layout import OVERLAYS, YAMADA, Overlay

    track, = folder.glob("*.bin")
    cue, = folder.glob("*.cue")
    if sha(track) not in expected or cue.read_text() != (
            f'FILE "{track.name}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n'):
        raise ValueError("Unexpected test image or CUE")
    with Disc(track) as game:
        table = game.read(YAMADA)
        for name, (index, offset) in OVERLAYS.items():
            if index != YAMADA:
                continue
            extent = game[name]
            if struct.unpack_from("<II", table, offset) != (extent.lba, extent.size):
                raise ValueError(f"Battle loader and directory disagree on {name}")
            module = Overlay(game, name)
            if name == "BATTLE/BATTLE.X" and sum(struct.unpack("<II", module.header)) != 0x538ac + 0x741d8:
                raise ValueError("Battle memory footprint changed")
    return cue


def transition_control(source, folder):
    """Private A/B probe only. Keep the plan fixed, bypass just the retail swirl."""
    if sha(source) != REFERENCE:
        raise ValueError("Not the physical incident reference")
    folder.mkdir(mode=0o700)
    target = folder / "DIAGNOSTIC-Grunt-NoSwirl.bin"
    with source.open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)
    # Mirror psx.battle.apply without regenerating the seed or writing other hooks.
    off = 0x800 + 0x41f4
    data = words(jump(0x80043938, True), 0x00002021, jump(0x800144a4), 0)
    with Disc(target, scratch=True) as track:
        lba = track["SCUS_941.63"].lba + off // BLOCK
        track.patch("SCUS_941.63", off, data,
                    expect=words(0x3c028007, 0x94425dec, 0x3c01801a, 0xac20daa0))
        if track.dirty != {lba} or track.finish() != 1:
            raise RuntimeError("Unexpected sector edit")
    with Disc(source) as original, Disc(target) as variant:
        for start in range(0, original.count, 512):
            lo, hi = start * RAW, (start + 512) * RAW
            expected = bytearray(original.mm[lo:hi])
            if start <= lba < start + 512:
                pos = (lba - start) * RAW
                edit = pos + 24 + off % BLOCK
                expected[edit:edit + len(data)] = data
                expected[pos+2072:pos+RAW] = variant.mm[lo+pos+2072:lo+pos+RAW]
            if expected != variant.mm[lo:hi]:
                raise RuntimeError("Unexpected difference outside the transition")
    if check_sectors(target) or sha(source) != REFERENCE:
        raise RuntimeError("Invalid diagnostic disc or changed original")
    # Only the short code is needed by Probe. Never package as a real seed.
    (folder / "disc.json").write_text(json.dumps(dict(hash="7BD2826B", diagnostic=True)))
    print("Diagnostic only", lba, sha(target), flush=True)
    return make_cue(target)


def seek_control(source, folder):
    """Keep the retail animation and load the same battle data earlier on disc."""
    if sha(source) != REFERENCE:
        raise ValueError("Not the physical incident reference")
    folder.mkdir(mode=0o700)
    target = folder / "DIAGNOSTIC-Grunt-ShortSeek.bin"
    with source.open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)
    # Only the pinned private build has been checked for this unused gap.
    first = 54500
    name = "BATTLE/BATTLE.X"
    with Disc(target, scratch=True) as d:
        old = d[name]
        end = first + old.n
        if (old.lba, old.n) != (357498, 65) or any(
                f.lba < end and f.lba + f.n > first for f in d.files.values()):
            raise ValueError("Unexpected layout")
        payload = d.read(name)
        for i in range(first, end):
            pos = i * RAW
            if d.mm[pos+18] != 32 or any(d.mm[pos+24:pos+2348]):
                raise ValueError("Diagnostic gap contains data")
            start = (i-first)*BLOCK
            d.mm[pos:pos+RAW] = new_sector(i, payload[start:start+BLOCK])
        d.change(old.record+2, both(first))
        d.patch("INIT/YAMADA.BIN", 40, struct.pack("<I",first), expect=struct.pack("<I",old.lba))
        changed = d.dirty.copy()
        d.finish()
    with Disc(source) as a, Disc(target) as b:
        if b[name].lba != first or b.read(name) != a.read(name):
            raise ValueError("Battle module mismatch")
        for start in range(0, a.count, 512):
            stop = min(start+512, a.count)
            if a.mm[start*RAW:stop*RAW] == b.mm[start*RAW:stop*RAW]:
                continue
            for i in range(start, stop):
                if i in changed or first <= i < end:
                    continue
                if a.mm[i*RAW:(i+1)*RAW] != b.mm[i*RAW:(i+1)*RAW]:
                    raise ValueError("Unexpected edit outside the diagnostic sectors")
    if check_sectors(target) or sha(source) != REFERENCE:
        raise RuntimeError("Invalid diagnostic disc or changed original")
    (folder / "disc.json").write_text(json.dumps(dict(hash="7BD2826B", diagnostic=True)))
    print("Diagnostic only", first, sha(target), flush=True)
    return make_cue(target)


def tail_control(source, folder):
    """Keep all original LBAs. Separate end-of-track distance from seek time."""
    from psx.disc import LIMIT

    if sha(source) != REFERENCE:
        raise ValueError("Not the physical incident reference")
    folder.mkdir(mode=0o700)
    target = folder / "DIAGNOSTIC-Grunt-Tail.bin"
    with Disc(source) as original:
        first = original.count
        end = first + 300
        if first != 357566 or end > LIMIT or original.block(16)[80:88] != both(first):
            raise ValueError("Unexpected physical incident volume")
    with source.open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)
        for i in range(first, end):
            dst.write(new_sector(i, b""))
    with Disc(target, scratch=True) as d:
        d.change(16*RAW+24+80, both(end))
        if d.dirty != {16} or d.finish() != 1:
            raise RuntimeError("Expected only the volume length to change")
    with Disc(source) as a, Disc(target) as b:
        if a.files != b.files or b.count != end or b.block(16)[80:88] != both(end):
            raise RuntimeError("File layout changed")
        for i in range(0, first, 512):
            stop = min(i+512, first)
            expected = bytearray(a.mm[i*RAW:stop*RAW])
            if i == 0:
                p = 16*RAW
                expected[p+104:p+112] = both(end)
                expected[p+2072:p+RAW] = b.mm[p+2072:p+RAW]
            if expected != b.mm[i*RAW:stop*RAW]:
                raise RuntimeError("Unexpected change to the original sectors")
        if any(any(b.block(i)) for i in range(first, end)):
            raise RuntimeError("Nonzero payload in reserved sectors")
    if check_sectors(target) or sha(source) != REFERENCE:
        raise RuntimeError("Invalid diagnostic disc or changed original")
    (folder / "disc.json").write_text(json.dumps(dict(hash="7BD2826B", diagnostic=True)))
    print("Diagnostic only", first, end, sha(target), flush=True)
    return make_cue(target)


def trace_loader(j, module, swirl):
    """Read-only markers for the retail CD request, overlay and first battle tick."""
    from psx.archive import unpack
    from psx.menus import DRILLS

    g = j.g
    code = unpack(module[8:])
    entry = code[0x1158:0x1168]
    initializer = code[0x538ac:]
    assert len(initializer) == 0x4000
    j.press("Down", 9)
    assert j.read(0x75e24 + 240) == 2 and DRILLS[1][0] == 310
    start = g.frame
    seen = set()
    enabled = False
    previous = None
    g.run(5, "Circle")
    for _ in range(840):
        mode = j.read(0x95dd4, "I")
        if mode != previous:
            j.event("vblank", mode=mode, elapsed=g.frame-start)
            previous = mode
        if mode == 3:
            enabled = True
        points = {
            "cd-first": g.memory(0x1b0000, 24) == module[:24],
            "cd-last": g.memory(0x1b0000+len(module)-24, 24) == module[-24:],
            "cd-complete": "cd-complete" in seen or (
                g.memory(0x1b0000+len(module)-24, 24) == module[-24:]
                and g.memory(0x1b0000, len(module)) == module),
            "initializer-copy": "initializer-copy" in seen or (
                g.memory(0x1f4000, 16) == initializer[:16]
                and g.memory(0x1f4000, len(initializer)) == initializer),
            "unpacked-entry": g.memory(0xa1158, 16) == entry,
            "initialized": j.read(0xd24f0+50) == 1 and j.read(0xf83cc,"H") == 310
                           and 0 < j.read(0xd24f0+40, "I") < 1000,
        }
        for name, active in points.items():
            if active and name not in seen:
                seen.add(name)
                g.shot(name)
                j.event("loader", stage=name, elapsed=g.frame-start, swirl=enabled)
        g.run(1)
    if enabled != swirl:
        raise RuntimeError("Unexpected transition mode")
    if seen != set(points):
        raise RuntimeError(f"Missing load markers: {set(points) - seen}")


def replay(journey, module=None, swirl=True):
    j = journey
    g = j.g
    j.start()
    j.steps("Triangle 180 Up Up Circle 230 Up Up Circle 60 @auto-off")
    assert not j.flag(st.AUTOSAVE) and not j.flag(st.SAVE_ERROR)
    j.press("Start", 360)
    j.door(74)
    j.actor(9)
    j.pick()
    j.pick()
    g.shot("before-grunt")
    before = stats(g.memory(0, 0x9d264))
    if module is None:
        j.pick(1, delay=840)
    else:
        trace_loader(j, module, swirl)
    g.shot("grunt")
    for turn in range(80):
        j.press("Circle", 45)
        if turn % 10 == 0:
            g.shot(f"fight-{turn}")
        after = stats(g.memory(0, 0x9d264))
        if after[1] == before[1] + 38 and j.room() == 74:
            g.run(280)
            if not j.window() and not j.read(0x9ac26):
                break
    else:
        raise RuntimeError("Missing Grunt victory or return to crew quarters")
    assert after[0][0][3] == before[0][0][3] + 66
    g.shot("after-grunt")
    assert j.room() == 74 and j.checked() == 0 and not j.flag(st.AUTOSAVE)
    j.event("grunt-return", before=before, after=after)
    j.door(72)
    g.shot("back-on-bridge")
    j.event("bridge-return")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("base", type=Path)
    ap.add_argument("profile")
    ap.add_argument("--duck", action="store_true")
    controls = ap.add_mutually_exclusive_group()
    controls.add_argument("--tail-pad", action="store_true",
                          help="Append 300 empty sectors without moving the module")
    controls.add_argument("--short-seek", action="store_true",
                          help="Move the unchanged battle module on a private copy")
    controls.add_argument("--no-swirl", action="store_true",
                    help="Create a separate private diagnostic track with only the transition bypassed")
    ap.add_argument("--trace", action="store_true", help="Record per-frame CD and battle markers in PCSX-ReARMed")
    args = ap.parse_args()
    if not __debug__:
        ap.error("Requires enabled assertions")
    if args.trace and args.duck:
        ap.error("Per-frame observations require the libretro core")
    base = args.base.resolve()
    if not args.profile.replace("-", "").isalnum():
        ap.error("Use a fresh profile name with letters, digits or hyphens")
    folder = ROOT / ".tmp" / ("duck" if args.duck else "retro") / args.profile
    if folder.exists():
        raise FileExistsError(folder)
    plan = generate(*parse_envelope(json.loads((base / "seed.json").read_text())))
    disc = json.loads((base / "disc.json").read_text())
    if plan.seal not in REFERENCES or disc["hash"] != plan.seal or disc.get("debug_navigation"):
        ap.error("Expected one of the verified physical PS3 incident discs")
    if (args.no_swirl or args.short_seek or args.tail_pad) and plan.seal != "7BD2826B":
        ap.error("Diagnostic copies are only defined for 7BD2826B")
    cue = verify_image(base, {REFERENCES[plan.seal]})
    for selected, control, expected in (
            (args.no_swirl, transition_control, NO_SWIRL),
            (args.short_seek, seek_control, SHORT_SEEK),
            (args.tail_pad, tail_control, TAIL_PAD)):
        if selected:
            cue = control(cue.with_suffix(".bin"), ROOT / ".tmp" / ("grunt-" + args.profile))
            base = cue.parent
            verify_image(base, {expected})
    with Disc(ROOT / ".tmp/pristine/ff7-3.bin") as source:
        if args.duck:
            with launch(cue, slug=args.profile, speed=4) as pad:
                replay(DuckJourney(DuckPad(pad, folder, 4), plan, source, True))
        else:
            module = None
            if args.trace:
                with Disc(cue.with_suffix(".bin")) as game:
                    module = game.read("BATTLE/BATTLE.X")
            g = Probe(base, args.profile)
            try:
                replay(Journey(g, plan, source, True), module, not args.no_swirl)
            finally:
                g.close()


if __name__ == "__main__":
    main()
