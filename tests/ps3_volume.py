"""Linux-only private PS3 writer QA. Use the unshare command in ps3/VALIDATION.md."""
from contextlib import contextmanager
import errno
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from engine.patch import compile_patch
from ps3 import pe_writer as writer
from psx.merge import identify_inputs


def run(reference, volume, sources):
    request = json.loads((reference / "seed.json").read_bytes())
    receipt = compile_patch(request)
    seal = writer.confirm(request, receipt).seal
    expected = reference / f"Planets-Echoes-{seal}.bin"
    work = volume / "PECHOES"
    output = volume / "PSXISO"
    work.mkdir()
    output.mkdir()
    stage = work / ("stage-" + seal)

    def build(progress):
        return writer.generate(request, receipt, sources, work, output, progress)

    def resize(mib):
        subprocess.run(["mount", "-t", "tmpfs", "-o", f"remount,size={mib}M,nodev,nosuid", "tmpfs", volume], check=True)
        assert os.statvfs(volume).f_blocks * os.statvfs(volume).f_frsize == mib * 1024**2

    def free_bytes():
        stats = os.statvfs(volume)
        return stats.f_bavail * stats.f_frsize

    def test_full(during_merge):
        resize(1152 if during_merge else 64)
        seen = set()
        def progress(name, fraction):
            if name == "merge" and name not in seen:
                assert during_merge
                resize(64)
            seen.add(name)
        try:
            build(progress)
        except OSError as exc:
            if exc.errno != errno.ENOSPC:
                raise
        else:
            raise AssertionError("Expected ENOSPC")
        assert "identify" in seen and ("merge" in seen) == during_merge
        assert not list(work.iterdir()) and not list(output.iterdir())
        print("ENOSPC during merge" if during_merge else "Preflight refused", "clean", flush=True)

    # Substitute only the PS3 free-space binding. Disc processing stays on Linux.
    transport = SimpleNamespace(free_bytes=free_bytes)
    with patch.object(writer, "sys", SimpleNamespace(platform="ps3")), \
            patch.dict(sys.modules, {"_petransport": transport}):
        test_full(False)
        test_full(True)

    resize(1152)
    def interrupt(name, fraction):
        if name == "world":
            os._exit(42)
    pid = os.fork()
    if pid == 0:
        try:
            build(interrupt)
        finally:
            os._exit(1)
    assert os.waitpid(pid, 0)[1] == 42 << 8
    assert not list(output.iterdir()) and (stage / expected.name).stat().st_size > 0
    print("Interrupted after merge, private staging only", flush=True)
    stages = set()
    actual, count, digest = build(lambda name, fraction: stages.add(name))
    assert actual == seal and "recover" in stages
    assert not list(work.iterdir())
    assert writer.inspect_disc(output, seal, lambda _: None) == digest
    for source in (expected, expected.with_suffix(".cue")):
        subprocess.run(["cmp", source, output / source.name], check=True)
    identify_inputs(sources)
    print("Retry matched BIN and CUE, originals verified,", count, "sectors", flush=True)


@contextmanager
def mountpoint(root):
    path = Path(tempfile.mkdtemp(dir=root))
    try:
        yield path
    finally:
        # Never recurse into a mount, even after a failed unmount.
        path.rmdir()


def main():
    if not __debug__ or sys.platform != "linux":
        raise RuntimeError("Requires Linux with assertions")
    root = Path(".tmp").resolve(strict=True)
    originals = root / "pristine"
    reference = Path(sys.argv[1]).resolve(strict=True)
    with mountpoint(root) as volume:
        subprocess.run(["mount", "-t", "tmpfs", "-o", "size=64M,nodev,nosuid", "tmpfs", volume], check=True)
        try:
            with mountpoint(root) as alias:
                subprocess.run(["mount", "--bind", originals, alias], check=True)
                try:
                    subprocess.run(["mount", "-o", "remount,bind,ro", alias], check=True)
                    assert os.statvfs(alias).f_flag & os.ST_RDONLY
                    run(reference, volume, sorted(Path(alias).glob("ff7-?.bin")))
                finally:
                    subprocess.run(["umount", alias], check=True)
        finally:
            subprocess.run(["umount", volume], check=True)


if __name__ == "__main__":
    main()
