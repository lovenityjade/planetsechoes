"""Build public UI metadata from source. This module never opens a game disc."""
import json
from pathlib import Path
from dataclasses import asdict

from .catalog import FIELDS, SECTIONS, DEFAULTS
from .data import (AREAS, BOSSES, HEROES, SUPPORTS, KEYS, MATERIA, VEHICLES, RELICS,
                   SUMMONS, VERSION, ALL_ITEMS, WEAPONS, JENOVA, PAGODA, HUGE, CARDS)
from .goals import GOALS
from .logic import checks_for
from .rooms import fields
from .settings import (FORMAT, DIFFICULTIES, LENGTHS, HOURS, INVENTORY, RACE_PRIVATE,
                       COSMETIC, DISPLAY, preset, as_sparse)

TARGET = Path(__file__).resolve().parents[1]/"web/catalog.js"

def catalogue():
    opts = DEFAULTS | dict(key_shops=True,battle_square=True,safe=True,piano=True,
                           dig=True,password=True,rocket_code=True,fort_rewards=True,date=True)
    checks = [asdict(c) for c in checks_for(opts)]
    return dict(version=VERSION,format=FORMAT,sections=SECTIONS,fields=FIELDS,
        areas={k:asdict(a) for k,a in AREAS.items()},goals={k:asdict(g) for k,g in GOALS.items()},
        originalRooms={k:fields(k,opts) for k in AREAS},
        checks=checks,bosses=BOSSES,heroes=HEROES,supports=SUPPORTS,keys=list(KEYS),
        materia=list(MATERIA),vehicles=VEHICLES,relics=RELICS,summons=SUMMONS,
        weapons=WEAPONS,jenova=JENOVA,pagoda=PAGODA,huge=HUGE,cards=CARDS,
        inventory=INVENTORY,items=list(ALL_ITEMS),racePrivate=RACE_PRIVATE,
        nonGameplay=(*COSMETIC,*DISPLAY,*RACE_PRIVATE,"race","mystery","weights"),
        levels=DIFFICULTIES,lengths=LENGTHS,hours=HOURS,
        presets=[[as_sparse(preset(d,t)) for t in LENGTHS] for d in DIFFICULTIES])

def source():
    return ("// Generated with python -m engine.export. Edit engine/ instead.\n"
            "export const C = " + json.dumps(catalogue(), ensure_ascii=False, separators=(",",":")) + ";\n")

if __name__ == "__main__":
    TARGET.write_text(source(),encoding="utf8")

