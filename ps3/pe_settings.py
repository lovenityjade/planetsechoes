"""Controller editor state. All persisted values keep their original PE2 IDs."""
from pathlib import Path
import os
from time import time_ns

from engine.catalog import FIELDS
from engine.data import AREAS, BOSSES, HEROES, KEYS, MATERIA, VEHICLES
from engine.goals import GOALS
from engine.logic import checks_for
from engine.patch import MAX_CONFIG, decode
from engine.settings import (DIFFICULTIES, LENGTHS, INVENTORY, RACE_PRIVATE,
    Invalid, canonical, envelope, parse_envelope, preset, require, typed)


class Editor:
    def __init__(self, seed):
        self.seed = seed
        self.apply(2, 1)

    def apply(self, level, length):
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
            if "heart" in updated:
                updated = [g for g in updated if g != "heart"] if "heart" in o[key] else ["heart"]
                if updated == ["heart"]:
                    o.update(random_goals=False, reward="Victory")
        if key == "race" and updated:
            o.update(spoilers="Off", playthrough=False, spheres=False)
        if key == "random_goals" and updated and o["goals"] == ["heart"]:
            raise Invalid("Heart of the Crater")
        o[key] = updated
        if key in ("goals", "random_goals", "goal_count", "required"):
            if o["random_goals"]:
                o["goal_count"] = min(o["goal_count"], len(o["goals"]))
            o["required"] = min(o["required"], self.max_reports())
        self.custom = True

    def max_reports(self):
        return self.o["goal_count"] if self.o["random_goals"] else len(self.o["goals"])

    def limits(self, key):
        field = FIELDS[key]
        if field["kind"] == "bool":
            return (False, True)
        if field["kind"] == "choice":
            return field["options"]
        upper = field["max"]
        if key == "required":
            upper = self.max_reports()
        if key == "goal_count":
            upper = len(self.o["goals"])
        return range(field["min"], upper + 1, field["step"])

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
            return range(1, GOALS[entry].maximum+1)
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
