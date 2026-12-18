"""Run the browser's actual limit functions against the controller editor."""
import json
import subprocess

from engine.catalog import FIELDS
from engine.data import HEROES
from engine.goals import GOALS
from engine.settings import DIFFICULTIES, LENGTHS, preset, typed
from ps3.pe_settings import Editor


def test_limits_against_web():
    options = [preset(d, t) for d in DIFFICULTIES for t in LENGTHS]
    options += [typed(case) for case in (
        dict(include=["kalm", "cosmo"], exclude_checks=["kalm.ground.335"]),
        dict(include=["fort", "saucer", "pagoda"], battle_square=True),
        dict(include=["slums", "raid", "tower"], key_shops=True),
        dict(include=["farm", "kalm", "cosmo"], character_shops=True),
        dict(no_materia=True, rumors=False, no_shops=True, pacifist=True),
        dict(excluded_characters=list(HEROES[2:]), restricted_characters=["Cloud"]),
        dict(solo=True, legends=False, excluded_characters=list(HEROES[:3])),
        dict(minigames="None", boss_box=78, monster_box=20, level_cap=39),
        dict(goals=["shards", "visits", "roster"], random_goals=True, goal_count=2),
        dict(banned_materia=["Shiva", "Ifrit"], exclude=["saucer", "glacier"]),
        dict(mystery=True, no_summons=True, pacifist=True, include=["kalm"]),
    )]
    fields = [k for k, f in FIELDS.items() if f["kind"] == "number"]
    js = """
        import { readFileSync } from "node:fs";
        import { goalLimits, numericLimits } from "./web/seed.js";
        const [fields, options] = JSON.parse(readFileSync(0, "utf8"));
        console.log(JSON.stringify(options.map(o => [
            goalLimits(o), Object.fromEntries(fields.map(k=>[k, numericLimits(o,k)]))
        ])));
    """
    browser = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", js], input=json.dumps([fields, options]), text=True))
    for o, (goals, numbers) in zip(options, browser, strict=True):
        editor = Editor("Ceilings")
        editor.o = o
        assert editor.caps() == goals
        assert set(goals) == set(GOALS)
        for key in fields:
            choices = editor.limits(key)
            assert choices.start == numbers[key]["min"], key
            assert choices.stop - 1 == numbers[key]["max"], key


def test_dependent_rules():
    editor = Editor("Paired settings")
    for parent, dependent in (("random_limits", "maximum_knowledge"), ("showdown", "zack_prayer")):
        editor.assign(parent, True)
        editor.assign(dependent, True)
        editor.assign(parent, False)
        assert not editor.o[dependent]
    editor.assign("reward", "Black Materia")
    editor.assign("showdown", True)
    editor.assign("zack_prayer", True)
    editor.assign("reward", "Victory")
    assert not editor.o["showdown"] and not editor.o["zack_prayer"]
    editor.assign("goals", ["roster", "shards"])
    assert editor.o["goals"] == ["shards", "roster"]
    assert editor.o["goal_count"] == 2
    assert editor.caps()["checks"] > 50
    editor.assign("include", ["kalm"])
    assert editor.caps()["checks"] < 10
    editor.assign("mystery", True)
    assert editor.caps()["checks"] == GOALS["checks"].maximum
