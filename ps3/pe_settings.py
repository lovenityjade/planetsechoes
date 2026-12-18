"""Controller editor state. All persisted values keep their original PE2 IDs."""
from math import ceil
from pathlib import Path
import os
from time import time_ns

from engine.catalog import FIELDS
from engine.data import AREAS, BOSSES, HEROES, KEYS, MATERIA, PAGODA, SUMMONS, VEHICLES
from engine.goals import GOALS
from engine.logic import checks_for, reward
from engine.plan import eligible
from engine.patch import MAX_CONFIG, decode
from engine.settings import (DIFFICULTIES, LENGTHS, INVENTORY, RACE_PRIVATE,
    Invalid, active_areas, canonical, envelope, parse_envelope, preset, require, typed)


def goal_limits(o):
    """Pre-placement ceilings used by web/seed.js. The solver still checks routes."""
    limits = {key: goal.maximum for key, goal in GOALS.items()}
    if o["mystery"]:
        return limits
    areas = active_areas(o)
    excluded = set(o["exclude_checks"])
    def active(settings):
        return [c for c in checks_for(settings, unfiltered=True) if c.id not in excluded
                and not (o["pacifist"] and c.kind in ("boss", "arena"))]
    live = active(o)
    arena = live
    if "battle" not in o["goals"] and not o["battle_square"] and not o["pacifist"]:
        arena = active(dict(o, battle_square=True))
    shard = reward("Planet Shard")
    slots = sum(eligible(o, c, shard) for c in live)
    while limits["shards"] and ceil(limits["shards"] * 1.35) > slots:
        limits["shards"] -= 1
    caps = dict(
        checks=len(live), visits=len(areas), rumors=len(areas) if o["rumors"] else 0,
        roster=len(set(HEROES) - set(o["excluded_characters"])),
        battle=sum(c.kind == "arena" for c in arena),
        northern=sum(AREAS[k].group == "North" for k in areas),
        pagoda=sum(c.guardian in PAGODA for c in live),
        reactors=sum(c.guardian in (324, 364) for c in live),
        midgar=sum(c.area == "raid" and c.kind == "boss" for c in live),
        summons=0 if o["no_summons"] or o["no_materia"] else len(set(SUMMONS) - set(o["banned_materia"])),
        materia=0 if o["no_materia"] else len(live))
    for key, kind in (("bosses", "boss"), ("chests", "chest"), ("ground", "ground"),
                      ("reports", "npc"), ("games", "game")):
        caps[key] = sum(c.kind == kind for c in live)
    return {k: min(n, caps.get(k, n)) for k, n in limits.items()}


class Editor:
    def __init__(self, seed):
        self.seed = seed
        self.apply(2, 1)

    def apply(self, level, length):
        self._caps = None
        self.o = preset(DIFFICULTIES[level], LENGTHS[length])
        self.level = level
        self.length = length
        self.custom = False

    def config(self):
        return envelope(self.seed, self.o)

    def load(self, path):
        with open(path, "rb") as f:
            data = decode(f.read(MAX_CONFIG + 1))
        seed, opts = parse_envelope(data)
        self.seed, self.o, self.custom = seed, opts, True
        self._caps = None

    def save(self, path):
        path = Path(path)
        data = canonical(self.config()).encode("utf-8")
        require(len(data) <= MAX_CONFIG, "Configuration trop grande.")
        # A power cut must not reserve a slot forever. Never reuse a work
        # file from a different invocation, even if the slot still looks free.
        tmp = path.with_suffix(f".{time_ns()}.new")
        if path.exists():
            raise FileExistsError("Occupied slot")
        stream = tmp.open("xb")
        try:
            with stream as f:
                if f.write(data) != len(data):
                    raise OSError("Short write")
            if tmp.read_bytes() != data:
                raise OSError("Readback failed")
            if path.exists():
                raise FileExistsError("Occupied slot")
            os.rename(tmp, path)
        finally:
            if tmp.exists():
                tmp.unlink()

    def assign(self, key, value):
        if self.o["race"] and key in RACE_PRIVATE:
            raise Invalid("Race Mode")
        updated = typed({key: value})[key]
        o = self.o
        if key == "goals":
            require(updated, "Choisis au moins un objectif.")
            updated = [g for g in GOALS if g in updated]
            if "heart" in updated:
                updated = [g for g in updated if g != "heart"] if "heart" in o[key] else ["heart"]
                if updated == ["heart"]:
                    o.update(random_goals=False, reward="Victory")
        if key == "race" and updated:
            o.update(spoilers="Off", playthrough=False, spheres=False)
        if key == "random_goals" and updated and o["goals"] == ["heart"]:
            raise Invalid("Heart of the Crater")
        o[key] = updated
        self._caps = None
        if key == "random_limits" and not updated:
            o["maximum_knowledge"] = False
        if key == "showdown" and not updated:
            o["zack_prayer"] = False
        if key in ("goals", "reward") and "heart" not in o["goals"] and o["reward"] == "Victory" and o["showdown"]:
            o.update(showdown=False, zack_prayer=False)
        if key in ("goals", "random_goals", "goal_count", "required"):
            if key == "goals" or o["random_goals"]:
                o["goal_count"] = min(o["goal_count"], len(o["goals"]))
            o["required"] = min(o["required"], self.max_reports())
        self.custom = True

    def max_reports(self):
        return self.o["goal_count"] if self.o["random_goals"] else len(self.o["goals"])

    def caps(self):
        if self._caps is None:
            self._caps = goal_limits(self.o)
        return self._caps

    def limits(self, key):
        field = FIELDS[key]
        if field["kind"] == "bool":
            return (False, True)
        if field["kind"] == "choice":
            return field["options"]
        lower, upper = field["min"], field["max"]
        o = self.o
        if not o["mystery"]:
            if key == "required":
                upper = self.max_reports()
            elif key == "goal_count":
                upper = len(o["goals"])
            elif key in ("monster_box", "boss_box"):
                upper = 100 - o["boss_box" if key == "monster_box" else "monster_box"]
            elif key == "starting_level":
                upper = o["level_cap"]
            elif key == "level_cap":
                lower = o["starting_level"]
            elif key == "party_size":
                lower = o["start_count"]
            elif key == "start_count":
                pool = set(HEROES) - set(o["excluded_characters"]) - set(o["restricted_characters"])
                if o["solo"] and not o["legends"]:
                    pool.discard("Aerith")
                upper = min(o["party_size"], max(1, len(pool)))
            elif key.startswith("hybrid_"):
                upper = min(upper, self.caps()[key[7:]])
        return range(lower, upper + 1, field["step"])

    def entries(self, key, group=None):
        f = FIELDS[key]
        kind = f["kind"]
        if kind == "goals":
            return list(GOALS)
        if kind == "targets":
            return self.o["goals"]
        if kind == "inventory":
            return INVENTORY
        if kind == "weights":
            if group is None:
                return [k for k, v in FIELDS.items() if v["kind"] in ("bool","choice","number")
                        and k not in ("mystery", "race", *RACE_PRIVATE)]
            cfg = FIELDS[group]
            if cfg["kind"] == "bool":
                return ["false","true"]
            if cfg["kind"] == "number":
                return range(cfg["min"], cfg["max"]+1, cfg["step"])
            return cfg["options"]
        if kind == "plando":
            if group is None:
                return ["items", "characters", "bosses", "entrances"]
            if group == "entrances":
                return list(AREAS)
            checks = [c.id for c in checks_for(self.o) if group != "bosses" or c.guardian]
            return list(dict.fromkeys([*self.o[key].get(group, {}), *checks]))
        if f.get("dynamic"):
            return list(dict.fromkeys([*self.o[key], *(c.id for c in checks_for(self.o, unfiltered=True))]))
        return f["options"]

    def steps(self, key, entry, group=None):
        if key == "inventory":
            return range(2 if entry in KEYS or entry in VEHICLES else 6 if entry in MATERIA else 100)
        if key == "targets":
            return range(1, self.caps()[entry] + 1)
        if key == "weights":
            return range(-1, 10001)
        if key == "plando":
            choices = {"items": INVENTORY, "characters": HEROES, "bosses": BOSSES.values(),
                       "entrances": AREAS}[group]
            return ["", *choices]
        return (False, True)

    def read(self, key, entry, group=None):
        value = self.o[key]
        if isinstance(value, list):
            return entry in value
        if group is not None:
            return value.get(group, {}).get(str(entry), -1 if key == "weights" else "")
        return value.get(entry, GOALS[entry].target if key == "targets" else 0)

    def set_entry(self, key, entry, value, group=None):
        old = self.o[key]
        if isinstance(old, list):
            return self.assign(key, [k for k in old if k != entry] + ([entry] if value else []))
        new = old.copy()
        values = new if group is None else old.get(group, {}).copy()
        if value == (-1 if key == "weights" else "" if key == "plando" else 0):
            values.pop(str(entry), None)
        else:
            values[str(entry)] = value
        if group is not None:
            if key == "weights" and value == -1 and not any(values.values()):
                values.clear()
            if values:
                new[group] = values
            else:
                new.pop(group, None)
        self.assign(key, new)
