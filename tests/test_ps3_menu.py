import json
from pathlib import Path
import sys

import pytest
from engine.catalog import SECTIONS, FIELDS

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
