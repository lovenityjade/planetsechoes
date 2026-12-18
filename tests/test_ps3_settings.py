import pytest

from engine.catalog import FIELDS
from engine.goals import GOALS
from engine.patch import compile_patch
from engine.settings import DIFFICULTIES, LENGTHS, Invalid, envelope, preset
from ps3.pe_settings import Editor


def test_all_presets(tmp_path):
    editor = Editor("Échos")
    for i, level in enumerate(DIFFICULTIES):
        for j, length in enumerate(LENGTHS):
            editor.apply(i, j)
            slot = tmp_path / f"slot-{i}-{j}.json"
            editor.save(slot)
            restored = Editor("Different")
            restored.load(slot)
            expected = envelope("Échos", preset(level, length))
            assert restored.config() == expected
            assert compile_patch(restored.config()) == compile_patch(expected)
            with pytest.raises(FileExistsError):
                editor.save(slot)


def test_every_control():
    e = Editor("Menu")
    for key, field in FIELDS.items():
        kind = field["kind"]
        if kind in ("bool", "choice", "number"):
            assert e.o[key] in e.limits(key)
        elif kind == "text":
            e.assign(key, "Music")
        elif kind in ("plando", "weights"):
            for group in e.entries(key):
                entry = e.entries(key, group)[0]
                assert e.read(key, entry, group) in e.steps(key, entry, group)
        else:
            for entry in e.entries(key):
                assert e.read(key, entry) in e.steps(key, entry)


def test_contracts():
    e = Editor("Quota")
    assert len(e.entries("goals")) == 25
    for k, g in GOALS.items():
        e.set_entry("targets", k, g.maximum)
        with pytest.raises(Invalid):
            e.set_entry("targets", k, g.maximum + 1)
    e.set_entry("goals", "heart", True)
    assert e.o["goals"] == ["heart"] and e.o["required"] == 1
    with pytest.raises(Invalid):
        e.assign("random_goals", True)
    e.set_entry("goals", "shards", True)
    assert e.o["goals"] == ["shards"]
    e.assign("race", True)
    with pytest.raises(Invalid):
        e.assign("spoilers", "Full")
    e.set_entry("weights", "true", 7, "enemizer")
    assert e.o["weights"]["enemizer"] == {"true": 7}
    e.set_entry("weights", "true", -1, "enemizer")
    assert e.o["weights"] == {}


def test_failed_save_can_retry(tmp_path, monkeypatch):
    from ps3 import pe_settings
    editor = Editor("Replay me")
    slot = tmp_path / "slot-01.json"
    previous = slot.with_suffix(".new")
    previous.write_bytes(b"old interrupted save")
    def full(*args):
        raise OSError("full")
    with monkeypatch.context() as ctx:
        ctx.setattr(pe_settings.os, "rename", full)
        with pytest.raises(OSError, match="full"):
            editor.save(slot)
    assert list(tmp_path.iterdir()) == [previous]
    editor.save(slot)
    restored = Editor("Other")
    restored.load(slot)
    assert restored.config() == editor.config()
    assert previous.read_bytes() == b"old interrupted save"
