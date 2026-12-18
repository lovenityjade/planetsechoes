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
