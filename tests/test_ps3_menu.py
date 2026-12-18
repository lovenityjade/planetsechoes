import json
from pathlib import Path

import pytest
from engine.catalog import SECTIONS, FIELDS
from engine.patch import compile_patch
from engine.settings import DIFFICULTIES, LENGTHS, preset, envelope


@pytest.fixture
def menu(tmp_path, monkeypatch):
    path = Path(".tmp/ps3/en.json")
    if not path.exists():
        pytest.skip("Generate labels with node ps3/locale.mjs")
    monkeypatch.syspath_prepend(str(Path("ps3").resolve()))
    from pe_menu import Menu
    return Menu(tmp_path, json.loads(path.read_bytes()))


def test_bilingual_navigation(menu):
    assert menu.view()[0] == "Seed desk"
    assert set(menu.en["fields"]) == set(FIELDS)
    for lang in (False, True):
        menu.fr = lang
        menu.open("rules")
        for section in SECTIONS:
            menu.open(section)
            for pos, key in enumerate(SECTIONS[section]):
                menu.stack[-1][3] = pos
                assert menu.view()[5]
                if FIELDS[key]["kind"] in ("number","choice","bool"):
                    continue
                menu.press(1)
                assert menu.stack[-1][0] == key
                assert menu.view()[4]
                menu.press(2)
            menu.press(2)
        menu.press(2)


def test_controller_path(menu):
    for button in (64,1,4,64,8,64,1,256,1):
        menu.press(button)
    assert (menu.editor.level,menu.editor.length) == (1,2)
    assert menu.slot(1).exists()
    seed = menu.editor.seed
    menu.editor.seed = "Other"
    for button in (64,64,64,1,1):
        menu.press(button)
    assert menu.editor.seed == seed
    for button in (64,1,64,1):
        menu.press(button)
    assert menu.fr
    assert menu.press(1) == "generate"
    assert menu.press(2) is None
    assert menu.press(2) == "exit"


@pytest.mark.parametrize("level", range(5))
@pytest.mark.parametrize("duration", range(4))
def test_preset_by_buttons(menu, level, duration):
    menu.fr = (level + duration) % 2 == 0
    keys = [64, 1] + [8]*((level-2)%5) + [64] + [8]*((duration-1)%4)
    for key in [*keys, 64, 1, 256, 1]:
        menu.press(key)
        menu.view()
    expected = envelope(menu.editor.seed, preset(DIFFICULTIES[level], LENGTHS[duration]))
    assert menu.editor.config() == expected
    menu.editor.seed = "Changed after saving"
    for key in (64,64,64,1,1):
        menu.press(key)
        menu.view()
    assert compile_patch(menu.editor.config()) == compile_patch(expected)


def test_private_slot(menu):
    menu.editor.seed = "Private tournament"
    menu.editor.assign("race", True)
    menu.press(256)
    menu.press(1)
    menu.open("load")
    assert menu.editor.seed not in str(menu.view())
    assert "Race Mode" in str(menu.view())


def test_limits_and_incompatibilities(menu):
    from engine.settings import Invalid, resolve
    editor = menu.editor
    editor.assign("permadeath", True)
    editor.assign("character_gating", True)
    with pytest.raises(Invalid, match="Character Gating"):
        resolve(editor.seed,editor.o)
    editor.assign("character_gating", False)
    editor.assign("progressive_materia", True)
    editor.assign("materia_level", "Never Level")
    with pytest.raises(Invalid, match="Never Level"):
        resolve(editor.seed,editor.o)
    with pytest.raises(Invalid):
        editor.set_entry("targets","shards",400)


def test_verify_list(menu, tmp_path):
    menu.tracks = tmp_path
    menu.press(32)
    menu.press(1)
    menu.press(64)
    menu.press(1)
    assert menu.stack[-1][0] == "build"
    for name in ("untouched.bin", "Planets-Echoes-00000000.bin", "Planets-Echoes-123.bin"):
        (tmp_path/name).touch()
    menu.press(1)
    assert menu.view()[2] == 1
    assert menu.view()[4][0][0] == "00000000"
    assert menu.press(1) == "inspect"


@pytest.mark.parametrize("fr", [False, True])
def test_race_seed_hidden_after_loading(menu, fr):
    menu.fr = fr
    secret = "Private tournament"
    menu.editor.seed = secret
    menu.editor.assign("race", True)
    menu.editor.save(menu.slot(1))
    menu.editor.seed = "Other"
    menu.open("load")
    for key in (1, 1, 1, 1, 64):
        menu.press(key)
        assert secret not in str(menu.view())
    assert menu.stack[-1][0] == "privacy"
    assert menu.editor.seed == secret
    menu.press(1)
    assert secret in str(menu.view())
    menu.press(2)
    assert secret not in str(menu.view())


def test_bilingual_location_rows_fit(menu):
    """Use the same pixel advances as the controller renderer at 720p."""
    from PIL import ImageFont
    font = ImageFont.truetype("web/assets/fonts/BarlowSemiCondensed-Medium.ttf", 25)
    widths = {chr(i):round(font.getlength(chr(i))) for i in range(32,256) if chr(i).isprintable()}
    for fr in (False, True):
        menu.fr = fr
        for key, field in FIELDS.items():
            if not field.get("dynamic"):
                continue
            menu.open(key)
            entries = menu.stack[-1][2]
            assert "kalm.ground.335" in entries
            names = set()
            for item in entries:
                label, value, tip = menu.row(item)
                assert label not in names
                names.add(label)
                assert sum(widths.get(c, widths["?"]) for c in label) <= 354, label
                if item == "kalm.ground.335":
                    assert label == ("Kalm / Sol 335" if fr else "Kalm / Ground 335")
                if label.startswith("Temple /"):
                    assert "Temple of the Ancients" in tip
            menu.press(2)


def test_controller_can_start_and_clear_weight_group(menu):
    menu.open("weights", "enemizer")
    menu.press(1)
    assert not menu.message
    assert menu.editor.o["weights"] == {"enemizer": {"false": 1}}
    menu.press(64)
    menu.press(8)
    assert menu.editor.o["weights"] == {"enemizer": {"false": 1, "true": 0}}
    menu.press(32)
    menu.press(4)
    assert not menu.message
    assert menu.editor.o["weights"] == {}


def test_controller_shortcut_moves_in_exactly_100_choices(menu):
    menu.open("inventory")
    menu.stack[-1][3] = menu.stack[-1][2].index("Potion")
    before = menu.editor.o["inventory"].get("Potion", 0)
    menu.press(16)
    assert menu.editor.o["inventory"]["Potion"] == before + 1


@pytest.mark.parametrize("fr", [False, True])
def test_context_prompts(menu, tmp_path, fr):
    menu.fr = fr
    assert menu.controls() == "home"
    menu.open("seed")
    assert menu.controls() == "text"
    menu.press(2)
    menu.open("preset")
    assert menu.controls() == "edit"
    menu.press(32)
    assert menu.controls() == "browse"
    menu.press(2)
    menu.open("weights")
    assert menu.controls() == "browse"
    menu.press(1)
    assert menu.controls() == "jump"
    menu.press(16)
    assert menu.view()[4][0][1] == "99"
    menu.press(2)
    menu.press(2)
    menu.tracks = tmp_path
    (tmp_path / "Planets-Echoes-AABBCCDD.bin").touch()
    menu.open("build")
    assert menu.controls() == "browse"
    menu.press(64)
    menu.press(1)
    assert menu.controls() == "check"
