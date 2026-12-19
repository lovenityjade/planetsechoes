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
                for parent, required in FIELDS[key].get("when", {}).items():
                    if menu.editor.o[parent] != required:
                        assert menu.locked(key)
                        menu.press(1)
                        assert menu.stack[-1][0] == section
                        menu.editor.assign(parent, required)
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
def test_saved_seed_instructions_are_specific_to_the_action(menu, fr):
    menu.fr = fr
    menu.open("save")
    assert ("case libre" if fr else "empty slot") in menu.view()[5]
    menu.press(2)
    menu.open("load")
    tip = menu.view()[5]
    assert ("remplaceront" if fr else "replace") in tip
    assert ("case libre" if fr else "empty slot") not in tip


@pytest.mark.parametrize("fr", [False, True])
def test_last_successful_disc_is_selected_for_offline_check(menu, tmp_path, fr):
    menu.tracks = tmp_path
    menu.fr = fr
    menu.press(32)
    assert menu.view()[4][-1][0] == ("Disques" if fr else "Discs")
    menu.press(1)
    assert menu.view()[4][0][0] == ("Créer le disque" if fr else "Create disc")
    menu.last_disc = "EE102030"
    for n in range(12):
        (tmp_path / f"Planets-Echoes-{n:08X}.bin").touch()
    last = tmp_path / "Planets-Echoes-EE102030.bin"
    last.touch()
    menu.press(64)
    menu.press(1)
    view = menu.view()
    assert view[4][view[3]][0] == menu.last_disc
    assert menu.press(1) == "inspect"
    menu.press(2)
    last.unlink()
    menu.press(1)
    assert menu.view()[1] == 1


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


@pytest.mark.parametrize("fr", [False, True])
def test_race_preset_needs_explicit_unmask(menu, fr):
    secret = "Tournament42"
    menu.fr = fr
    menu.editor.seed = secret
    menu.editor.assign("race", True)
    # A double tap on Apply must never expose the name.
    for button in (64, 1, 4, 32, 1, 1):
        menu.press(button)
        assert secret not in str(menu.view())
    assert menu.stack[-1][0] == "home"
    settings = preset(DIFFICULTIES[1], LENGTHS[1])
    settings.update(race=True, spoilers="Off", playthrough=False, spheres=False)
    assert menu.editor.config() == envelope(secret, settings)
    for button in (1, 8, 32, 1, 64):
        menu.press(button)
        assert secret not in str(menu.view())
    assert menu.stack[-1][0] == "race_preset"
    menu.press(2)
    assert menu.editor.config() == envelope(secret, settings)
    for button in (1, 64, 1):
        menu.press(button)
    assert menu.editor.config() == envelope(secret, preset(DIFFICULTIES[2], LENGTHS[1]))
    assert secret in str(menu.view())


@pytest.mark.parametrize("trigger", [1, 4, 8, 16, 128])
def test_leaving_race_requires_confirmation(menu, trigger):
    menu.editor.assign("race", True)
    section = next(k for k, rows in SECTIONS.items() if "race" in rows)
    menu.open(section)
    menu.stack[-1][3] = SECTIONS[section].index("race")
    for answer in (2, 1):
        menu.press(trigger)
        assert menu.stack[-1][0] == "race_exit"
        menu.press(answer)
        assert menu.editor.o["race"]
    for button in (trigger, 64, 1):
        menu.press(button)
    assert not menu.editor.o["race"]


@pytest.mark.parametrize("fr", [False, True])
def test_direct_gil_entry_and_weight_lookup(menu, fr):
    menu.fr = fr
    section = next(k for k, rows in SECTIONS.items() if "starting_gil" in rows)
    menu.open(section)
    menu.stack[-1][3] = SECTIONS[section].index("starting_gil")
    assert menu.controls() == "gil"
    menu.editor.assign("starting_gil", 0)
    for button in (256, 4, 2):
        menu.press(button)
    assert menu.editor.o["starting_gil"] == 0
    menu.press(256)
    assert menu.controls() == "digits"
    for _ in range(7):
        menu.press(4)
        menu.press(64)
    assert "9999999" in menu.view()[5]
    menu.press(1)
    assert menu.editor.o["starting_gil"] == 9999999
    menu.open("weights", "starting_gil")
    assert menu.controls() == "seek"
    for button in (256, 8, 32, 4, 1):
        menu.press(button)
    assert menu.view()[1:3] == (1000010, 10000000)
    assert menu.editor.o["weights"] == {}
    menu.press(1)
    assert menu.editor.o["weights"]["starting_gil"] == {"1000009": 1}
    assert menu.editor.o["starting_gil"] == 9999999


def test_controller_unavailable_and_reduced_quotas(menu):
    menu.editor.assign("goals", ["checks", "games"])
    menu.editor.assign("include", ["kalm"])
    menu.open("targets")
    assert ">" in menu.view()[4][0][1]
    menu.press(4)
    assert menu.editor.o["targets"]["checks"] == menu.editor.caps()["checks"]
    menu.editor.assign("all_checks", True)
    assert menu.view()[4][0][1] == "100%"
    before = menu.editor.config()
    menu.press(8)
    menu.press(64)
    assert menu.view()[4][1][1] == "-"
    assert "Unavailable" in menu.view()[5]
    for button in (1, 4, 8, 16, 128):
        menu.press(button)
    assert menu.editor.config() == before


def test_controller_all_objective_receipts(menu):
    from engine.goals import GOALS
    assert len(GOALS) == 25
    for index, name in enumerate(GOALS):
        menu.fr = bool(index % 2)
        menu.editor.apply(2, 1)
        menu.open("goals")
        # Heart clears the previous list. A different choice replaces Heart.
        menu.press(32)
        menu.press(1)
        if name != "heart":
            for _ in range(index + 1):
                menu.press(64)
            menu.press(1)
        menu.press(2)
        expected = preset(DIFFICULTIES[2], LENGTHS[1])
        expected.update(goals=[name], goal_count=1, required=1)
        ref = envelope(menu.editor.seed, expected)
        assert menu.editor.config() == ref
        assert compile_patch(menu.editor.config()) == compile_patch(ref)


@pytest.mark.parametrize("fr", [False, True])
def test_locked_controls_are_inert(menu, fr):
    menu.fr = fr
    for parent, setting, controls in [
        ("goals", ["heart"], ("random_goals", "goal_count", "required", "reward", "hybrid_checks", "all_checks")),
        ("no_saving", True, ("save_anywhere", "auto_save")),
        ("ironman", True, ("auto_save",)),
        ("race", True, ("spoilers", "spoiler_types", "reveal", "playthrough", "spheres")),
        ("random_limits", False, ("maximum_knowledge",)),
        ("showdown", False, ("zack_prayer",)),
    ]:
        menu.editor.apply(2, 1)
        menu.editor.assign(parent, setting)
        before = menu.editor.config()
        for item in controls:
            section = next(k for k, rows in SECTIONS.items() if item in rows)
            menu.open(section)
            menu.stack[-1][3] = SECTIONS[section].index(item)
            assert menu.locked(item) and menu.view()[5]
            for button in (1, 4, 8, 16, 128, 256):
                menu.press(button)
                assert menu.stack[-1][0] == section
                assert menu.editor.config() == before
            menu.press(2)


@pytest.mark.parametrize("fr", [False, True])
def test_objective_summary_counts_active_rows_only(menu, fr):
    menu.fr = fr
    saved = menu.editor.o["targets"].copy()
    menu.open("Victoire")
    for goal in ("heart", "hybrid", "checks"):
        menu.editor.assign("goals", [goal])
        assert menu.row("targets")[1] == "1"
        menu.open("targets")
        assert menu.view()[2] == 1
        if goal != "checks":
            menu.press(1)
            assert menu.editor.o["targets"] == saved
        else:
            assert menu.view()[4][0][1] == str(saved["checks"])
        menu.press(2)
    menu.editor.assign("goals", ["checks", "roster", "shards"])
    menu.editor.assign("random_goals", True)
    menu.editor.assign("goal_count", 2)
    assert menu.row("required")[1] == "1 / 2"
    assert menu.row("targets")[1] == "3"
    assert ("2 parmi 3" if fr else "2 from 3") in menu.row("required")[2]
    assert ("1 objectif sur 2" if fr else "Complete 1 of 2") in menu.row("required")[2]
    menu.editor.assign("required", 2)
    assert ("2 objectifs sur 2" if fr else "Complete 2 of 2") in menu.row("required")[2]


def test_translated_controls_keep_wire_values(menu):
    menu.open("Victoire")
    menu.editor.assign("goals", ["checks", "roster", "shards"])
    menu.editor.assign("random_goals", True)
    menu.editor.assign("goal_count", 2)
    menu.editor.assign("reward", "Black Materia")
    before = menu.editor.config()
    menu.fr = True
    assert menu.row("reward")[:2] == ("Récompense globale", "Matéria noire")
    assert menu.row("random_goals")[:2] == ("Tirage des objectifs", "Oui")
    assert menu.display("All", "entrances") == "Toutes"
    assert menu.display("All", "banned_materia") == "All"
    assert menu.display("Black Materia", "inventory") == "Black Materia"
    menu.open("weights", "random_goals")
    assert [r[0] for r in menu.view()[4]] == ["Non", "Oui"]
    menu.press(2)
    menu.open("weights", "reward")
    assert [r[0] for r in menu.view()[4]] == ["Victoire", "Matéria noire"]
    menu.press(2)
    menu.open("plando")
    assert menu.row("entrances")[0] == "Entrées"
    menu.press(2)
    menu.fr = False
    assert menu.row("reward")[1] == "Black Materia"
    assert menu.editor.config() == before


def test_bilingual_setting_widths(menu):
    from PIL import ImageFont
    from pe_menu import FR_LABELS, FR_HELP
    assert FR_LABELS.keys() <= FIELDS.keys() | SECTIONS.keys()
    assert FR_HELP.keys() <= FIELDS.keys()
    font = ImageFont.truetype("web/assets/fonts/BarlowSemiCondensed-Medium.ttf", 25)
    widths = {}
    def width(text):
        for c in text:
            if c not in widths:
                widths[c] = round(font.getlength(c))
        return sum(widths[c] for c in text)
    for fr in (False, True):
        menu.fr = fr
        for k, f in FIELDS.items():
            assert width(menu.title(k)) <= 354, k
            if f["kind"] == "choice":
                values = [menu.display(v, k) for v in f["options"]]
                assert len(set(values)) == len(values), k
                assert all(width(v) <= 256 for v in values), k
