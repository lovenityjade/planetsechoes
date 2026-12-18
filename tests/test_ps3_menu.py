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
