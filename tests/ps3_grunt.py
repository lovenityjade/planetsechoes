"""Replay the PS3 crew quarters incident on a private player build."""
import argparse
import json
from pathlib import Path

from drills import stats
from duck import launch
from duck_walk import DuckJourney, DuckPad
from engine.plan import generate
from engine.settings import parse_envelope
from psx import state as st
from psx.disc import Disc
from retro import Probe, ROOT
from traverse import Journey


def replay(journey):
    j = journey
    g = j.g
    j.start()
    j.steps("Triangle 180 Up Up Circle 230 Up Up Circle 60 @auto-off")
    assert not j.flag(st.AUTOSAVE) and not j.flag(st.SAVE_ERROR)
    j.press("Start", 360)
    j.door(74)
    j.actor(9)
    j.pick()
    j.pick()
    g.shot("before-grunt")
    before = stats(g.memory(0, 0x9d264))
    j.pick(1, delay=840)
    g.shot("grunt")
    for turn in range(80):
        j.press("Circle", 45)
        if turn % 10 == 0:
            g.shot(f"fight-{turn}")
        after = stats(g.memory(0, 0x9d264))
        if after[1] == before[1] + 38 and j.room() == 74:
            g.run(280)
            if not j.window() and not j.read(0x9ac26):
                break
    else:
        raise RuntimeError("Missing Grunt victory or return to crew quarters")
    assert after[0][0][3] == before[0][0][3] + 66
    g.shot("after-grunt")
    assert j.room() == 74 and j.checked() == 0 and not j.flag(st.AUTOSAVE)
    j.event("grunt-return", before=before, after=after)
    j.door(72)
    g.shot("back-on-bridge")
    j.event("bridge-return")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("base", type=Path)
    ap.add_argument("profile")
    ap.add_argument("--duck", action="store_true")
    args = ap.parse_args()
    base = args.base.resolve()
    if not args.profile.replace("-", "").isalnum():
        ap.error("Use a fresh profile name with letters, digits or hyphens")
    folder = ROOT / ".tmp" / ("duck" if args.duck else "retro") / args.profile
    if folder.exists():
        raise FileExistsError(folder)
    plan = generate(*parse_envelope(json.loads((base / "seed.json").read_text())))
    disc = json.loads((base / "disc.json").read_text())
    if plan.seal != "7BD2826B" or disc["hash"] != plan.seal or disc.get("debug_navigation"):
        ap.error("This replay targets the Normal / Standard 7BD2826B player disc")
    with Disc(ROOT / ".tmp/pristine/ff7-3.bin") as source:
        if args.duck:
            with launch(base / "Planets-Echoes-7BD2826B.cue", slug=args.profile, speed=4) as pad:
                replay(DuckJourney(DuckPad(pad, folder, 4), plan, source, True))
        else:
            g = Probe(base, args.profile)
            try:
                replay(Journey(g, plan, source, True))
            finally:
                g.close()


if __name__ == "__main__":
    main()
