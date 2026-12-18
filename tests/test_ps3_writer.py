"""Exercise receipt and filesystem boundaries without retail media."""
from pathlib import Path

import pytest

from engine.patch import compile_patch
from engine.settings import Invalid, envelope
from ps3 import pe_writer as writer


@pytest.mark.parametrize("race", [True, False])
def test_substituted_receipt(tmp_path, race):
    request = envelope("On console", {"race": race})
    another = compile_patch(envelope("Another", {"race": race}))
    valid = compile_patch(request)
    assert writer.confirm(request, valid).o["race"] is race
    for receipt in (another, valid[:-1], valid+b" ", b""):
        with pytest.raises(Invalid, match="receipt"):
            writer.generate(request, receipt, [], tmp_path, tmp_path, None)
    assert not list(tmp_path.iterdir())


@pytest.fixture
def job(monkeypatch, tmp_path):
    cfg = envelope("Disc transaction", {})
    receipt = compile_patch(cfg)
    seal = writer.confirm(cfg, receipt).seal
    source = tmp_path/"original.bin"
    source.write_bytes(b"original")
    monkeypatch.setattr(writer, "identify_inputs", lambda paths, progress: paths)
    def merge(paths, track, progress):
        track.write_bytes(paths[0].read_bytes())
        progress(1)
    def customize(track, plan, progress):
        track.write_bytes(b"disc")
        track.with_suffix(".cue").write_bytes(b"index")
        return 10, "digest"
    monkeypatch.setattr(writer, "merge", merge)
    monkeypatch.setattr(writer, "customize", customize)
    def run(progress=lambda *args: None):
        return writer.generate(cfg, receipt, [source], tmp_path, tmp_path, progress)
    yield run, tmp_path/f"Planets-Echoes-{seal}.bin"
    assert source.read_bytes() == b"original"


@pytest.mark.parametrize("extension", [".bin", ".cue"])
def test_existing_output(job, extension):
    run, track = job
    target = track.with_suffix(extension)
    target.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        run()
    assert target.read_bytes() == b"keep"
    assert len(list(track.parent.iterdir())) == 2


@pytest.mark.parametrize("phase", ["identify", "merge", "publish"])
def test_cancel(job, phase):
    run, track = job
    def cancel(step, fraction):
        if step == phase:
            raise InterruptedError()
    with pytest.raises(InterruptedError):
        run(cancel)
    assert list(track.parent.iterdir()) == [track.parent/"original.bin"]


def test_failed_publication_and_retry(job, monkeypatch):
    run, track = job
    rename = writer.os.rename
    def fail(src, dst):
        if Path(dst).suffix == ".cue":
            raise OSError("disk full")
        rename(src, dst)
    with monkeypatch.context() as ctx:
        ctx.setattr(writer.os, "rename", fail)
        with pytest.raises(OSError, match="disk full"):
            run()
    assert list(track.parent.iterdir()) == [track.parent/"original.bin"]
    run()
    assert track.read_bytes() == b"disc"
    assert track.with_suffix(".cue").read_bytes() == b"index"


def test_inspect_disc_offline(tmp_path):
    import hashlib

    path = tmp_path/"Planets-Echoes-0123ACDE.bin"
    data = bytes(writer.RAW * 512)
    path.write_bytes(data)
    writer.make_cue(path)
    fractions = []
    assert writer.inspect_disc(tmp_path, "0123ACDE", fractions.append) == hashlib.sha256(data).hexdigest()
    assert fractions == sorted(fractions) and fractions[-1] == 1
    with pytest.raises(ValueError):
        writer.inspect_disc(tmp_path, "../escape", fractions.append)
    path.with_suffix(".cue").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="CUE"):
        writer.inspect_disc(tmp_path, "0123ACDE", fractions.append)
    assert path.read_bytes() == data


@pytest.mark.parametrize("point", ["packing", "before", "between", "after", "changed", "cancel"])
def test_process_exit_and_retry(job, monkeypatch, point):
    """Terminate a child without running finally, then retry in a fresh process."""
    import hashlib
    import os
    if not hasattr(os, "fork"):
        pytest.skip("Process interruption test requires fork")
    run, track = job
    data = bytes(writer.RAW * 2)
    digest = hashlib.sha256(data).hexdigest()
    def build(path, plan, progress):
        path.write_bytes(data)
        writer.make_cue(path)
        return 2, digest
    monkeypatch.setattr(writer, "customize", build)
    child = os.fork()
    if not child:
        rename = os.rename
        def stop(src, dst):
            if point == "before":
                os._exit(42)
            rename(src, dst)
            if point != "after" or dst.suffix == ".cue":
                os._exit(42)
        def progress(stage, fraction):
            if point == "packing" and stage == "merge":
                next(track.parent.glob("stage-*")).joinpath(track.name).with_suffix(".fields.part").write_bytes(b"unfinished")
                os._exit(42)
        os.rename = stop
        try:
            run(progress)
        finally:
            os._exit(1)
    assert os.waitpid(child, 0)[1] == 42 << 8
    if point == "changed":
        track.write_bytes(b"x" * len(data))
        with pytest.raises(FileExistsError):
            run()
        assert track.read_bytes() == b"x" * len(data)
        assert not track.with_suffix(".cue").exists()
        return
    if point not in ("packing", "before"):
        monkeypatch.setattr(writer, "merge", lambda *args: pytest.fail("unnecessary merge"))
    if point == "cancel":
        def cancel(step, _):
            if step == "recover" and _ > .09:
                raise InterruptedError
        with pytest.raises(InterruptedError):
            run(cancel)
        assert not track.with_suffix(".cue").exists()
    seal, count, actual = run()
    assert count == 2 and actual == digest
    assert writer.inspect_disc(track.parent, seal, lambda x: None) == digest
    assert not list(track.parent.glob("stage-*"))
    with pytest.raises(FileExistsError):
        run()


def test_unknown_work_is_preserved(job):
    run, track = job
    stage = track.parent / ("stage-" + track.stem[-8:])
    stage.mkdir()
    foreign = stage / track.name
    foreign.write_bytes(b"another build")
    with pytest.raises(FileExistsError):
        run()
    assert foreign.read_bytes() == b"another build"


def test_low_space_before_merge(job, monkeypatch):
    import errno
    import sys
    from types import SimpleNamespace
    run, track = job
    with monkeypatch.context() as ctx:
        ctx.setattr(writer, "sys", SimpleNamespace(platform="ps3"))
        ctx.setitem(sys.modules, "_petransport", SimpleNamespace(free_bytes=lambda: 4096))
        with pytest.raises(OSError) as failure:
            run()
        assert failure.value.errno == errno.ENOSPC
        assert not list(track.parent.glob("stage-*"))
    run()
    assert track.read_bytes() == b"disc"


def test_rollback_failure_keeps_recovery_proof(job, monkeypatch):
    import hashlib
    run, track = job
    data = bytes(writer.RAW)
    digest = hashlib.sha256(data).hexdigest()
    def build(path, plan, progress):
        path.write_bytes(data)
        writer.make_cue(path)
        return 1, digest
    original = writer.os.rename
    def fail(src, dst):
        if dst != track:
            raise OSError("Unavailable")
        original(src, dst)
    with monkeypatch.context() as ctx:
        ctx.setattr(writer, "customize", build)
        ctx.setattr(writer.os, "rename", fail)
        with pytest.raises(OSError):
            run()
    assert track.read_bytes() == data
    assert not track.with_suffix(".cue").exists()
    seal, count, actual = run()
    assert count == 1 and actual == digest
    assert writer.inspect_disc(track.parent, seal, lambda x: None) == digest
