"""Synthetic media for the shared console cache and PS3 generation path."""
import hashlib
import os
import pytest

from engine.settings import envelope
from engine.patch import compile_patch
from ps3 import pe_writer as writer
from psx import base_cache as bc


@pytest.fixture
def fixture(tmp_path, monkeypatch):
    blobs = [b"A"*3, b"B"*5, b"C"*7]
    paths = [tmp_path / f"original-{i}.bin" for i in range(3)]
    for p, b in zip(paths, blobs):
        p.write_bytes(b)
    base = b"".join(blobs)
    monkeypatch.setattr(bc, "SIZES", tuple(map(len, blobs)))
    monkeypatch.setattr(bc, "BASE_BYTES", len(base))
    monkeypatch.setattr(bc, "BASE_HASH", hashlib.sha256(base).hexdigest())
    monkeypatch.setattr(bc, "CHUNK", 4)
    calls = []
    def identify(files, progress):
        calls.append("identify")
        progress(0)
        if [f.read_bytes() for f in files] != blobs:
            raise ValueError("Original corrupted")
        progress(1)
        return files
    def merge(files, track, progress):
        calls.append("merge")
        progress(0)
        track.write_bytes(base)
        progress(1)
    def edit(track, plan, progress, *, verified=False):
        assert track.read_bytes() == base
        progress("party", .24)
        calls.append("cached" if verified else "full")
        track.write_bytes(plan.seal.encode())
        writer.make_cue(track)
        progress("verify", .98)
        return 1, hashlib.sha256(track.read_bytes()).hexdigest()
    monkeypatch.setattr(writer, "identify_inputs", identify)
    monkeypatch.setattr(writer, "merge", merge)
    monkeypatch.setattr(writer, "customize", edit)
    def build(seed, progress=lambda *a: None):
        cfg = envelope(seed, {})
        return writer.generate(cfg, compile_patch(cfg), paths, tmp_path, tmp_path,
                               progress, reuse=True)
    return build, calls, bc.BaseCache(tmp_path, paths), paths


def test_reuse_different_seed(fixture):
    build, calls, cache, paths = fixture
    first = build("first")
    second = build("second")
    assert first != second and cache.hit()
    assert calls == ["identify", "merge", "cached", "cached"]
    assert bc.BaseCache(cache.folder.parent, reversed(paths)).hit()
    assert cache.base.read_bytes() == b"".join(p.read_bytes() for p in paths)
    assert b"first" not in cache.ready.read_bytes()


@pytest.mark.parametrize("route", ["cold", "warm", "interrupted", "corrupt"])
def test_progress_keeps_advancing_on_recovery(fixture, route):
    build, calls, cache, paths = fixture
    if route != "cold":
        build("first")
    if route == "interrupted":
        cfg = envelope("second", {})
        receipt = compile_patch(cfg)
        seal = writer.confirm(cfg, receipt).seal
        stage = cache.folder.parent / ("stage-" + seal)
        stage.mkdir()
        (stage / ("job-" + hashlib.sha256(receipt).hexdigest())).touch()
        (stage / f"Planets-Echoes-{seal}.bin").write_bytes(b"partial")
    if route == "corrupt":
        cache.base.write_bytes(b"Z" * bc.BASE_BYTES)
    events = []
    build("second", lambda step, percent: events.append((step, percent)))
    labels, values = zip(*events)
    assert list(values) == sorted(values)
    assert 0 <= values[0] < values[-1] < 1 and labels[-1] == "publish"
    assert ("recheck" in labels) == (route == "corrupt")
    assert ("recover" in labels) == (route == "interrupted")
    assert ("reuse" in labels) == (route != "cold")
    assert calls[-1] == "cached"


@pytest.mark.parametrize("change", ["truncate", "bitflip", "stamp", "mtime"])
def test_refresh(fixture, change):
    build, calls, cache, paths = fixture
    build("first")
    if change == "truncate":
        cache.base.write_bytes(b"bad")
    elif change == "bitflip":
        cache.base.write_bytes(b"Z" * bc.BASE_BYTES)
    elif change == "stamp":
        cache.ready.write_bytes(b"junk")
    else:
        os.utime(paths[1], (100, 100))
    build("second")
    assert calls.count("identify") == calls.count("merge") == 2
    assert bc.BaseCache(cache.folder.parent, paths).hit()


def test_missing_or_replaced_original(fixture):
    build, calls, cache, paths = fixture
    build("first")
    paths[0].write_bytes(b"BAD")
    os.utime(paths[0], (100, 100))
    with pytest.raises(ValueError, match="corrupted"):
        build("second")
    paths[2].unlink()
    with pytest.raises(FileNotFoundError):
        build("second")
    assert calls.count("merge") == 1


@pytest.mark.parametrize("phase", ["prepare", "reuse"])
def test_cancel_and_retry(fixture, phase):
    build, calls, cache, paths = fixture
    if phase == "reuse":
        build("first")
    def cancel(step, fraction):
        if step == phase:
            raise InterruptedError()
    with pytest.raises(InterruptedError):
        build("second", cancel)
    assert cache.hit() == (phase == "reuse")
    assert not cache.partial.exists()
    assert not list(cache.folder.parent.glob("stage-*"))
    build("second")
    assert cache.hit()


def test_low_space_fallback(fixture, monkeypatch):
    build, calls, cache, paths = fixture
    monkeypatch.setattr(writer, "check_space", lambda: False)
    build("first")
    assert calls == ["identify", "merge", "full"]
    assert not cache.folder.exists()


def test_unknown_files_preserved(fixture):
    build, calls, cache, paths = fixture
    cache.folder.mkdir()
    foreign = cache.folder/"unknown"
    foreign.write_bytes(b"keep")
    build("first")
    assert calls[-1] == "full" and foreign.read_bytes() == b"keep"


def test_removable_storage_restart(fixture, tmp_path, monkeypatch):
    """Vita layout simulation only. Sources, private data and output are separate."""
    _, _, _, originals = fixture
    root = tmp_path / "ux0:"
    media, work, games = root/"originals", root/"data"/"PECHOES", root/"games"
    for folder in media, work, games:
        folder.mkdir(parents=True)
    paths = [p.rename(media/p.name) for p in originals]
    for p in paths:
        os.utime(p, (100, 100))
    base = b"".join(p.read_bytes() for p in paths)
    first = bc.BaseCache(work, paths)
    track = work/"merge.part"
    track.write_bytes(base)
    first.prepare(track, lambda _: None)
    track.unlink()

    # A second launch may enumerate the same card in another order.
    second = bc.BaseCache(work, reversed(paths))
    assert second.hit()
    real_open = type(track).open
    def guard(path, *args, **kwargs):
        assert path.parent != media, "fast path opened an original"
        return real_open(path, *args, **kwargs)
    monkeypatch.setattr(type(track), "open", guard)
    target = games/"new.bin"
    assert second.restore(target, lambda _: None)
    assert target.read_bytes() == base
    target.write_bytes(b"new seed")
    assert first.base.read_bytes() == base
    assert set(media.iterdir()) == set(paths)
    assert list(games.iterdir()) == [target]
    media.rename(root/"removed")
    with pytest.raises(FileNotFoundError):
        bc.BaseCache(work, paths)
