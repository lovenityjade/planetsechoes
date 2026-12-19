"""Exercise real battle entry points on the private PS3 incident reference.

One independent boot per target. Never patch or restore emulator state.
Starting a high-level fight does not imply the level-nine party can win it.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from engine.plan import generate
from engine.settings import parse_envelope
from psx.disc import Disc
from psx.menus import DRILLS
from ps3_grunt import NO_SWIRL, SHORT_SEEK, TAIL_PAD, REFERENCE, verify_image
from retro import Probe, ROOT
from traverse import Journey


def exercise(j, case):
    j.start()
    if case.startswith("drill-"):
        index = int(case.split("-")[1])
        formation = DRILLS[index][0]
        j.door(74)
        j.actor(9)
        j.pick(int(j.plan.o["skill_locations"]))
        j.pick()
        for _ in range(index):
            j.press("Down", 9)
        assert j.read(0x75e24 + 240) == index + 1
    else:
        ids = {c.id: i for i, c in enumerate(j.plan.checks)}
        def unlock(location, trail=()):
            c = j.plan.checks[ids[location]]
            for item in (*j.plan.routes[c.area].needs, *c.needs):
                if j.can([item]):
                    continue
                if item in trail:
                    raise RuntimeError("Circular dependency")
                target, = [key for key, reward in j.plan.rewards.items() if reward.name == item]
                unlock(target, (*trail, item))
                j.collect(ids[target])
                assert j.can([item])
        unlock(case)
        i = ids[case]
        c = j.plan.checks[i]
        formation = j.plan.traps.get(case) or j.plan.bosses[case]
        j.travel(c.room)
        actor, choice = j.host(i)
        j.actor(actor)
        if choice is not None:
            j.pick(choice)
    assert j.window() == 6
    start = j.g.frame
    j.press(delay=25)
    # Read the actual loaded formation, combat initializer and live enemy HP.
    # Require the frame hook to keep ticking before considering entry complete.
    for _ in range(240):
        if (j.read(0xd24f0+50) == 1 and j.read(0xf83cc,"H") == formation
                and 0 < j.read(0xf83e0+104*4+44,"I") < 10000000):
            ticks = j.read(0xd24f0+40,"I")
            j.g.run(90)
            if j.read(0xd24f0+40,"I") > ticks:
                j.g.shot("active")
                j.event("entered-battle", case=case, formation=formation, elapsed=j.g.frame-start)
                return
        j.g.run(8)
    j.g.shot("entry-failed")
    raise RuntimeError(f"No live battle for {case}, expected {formation}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("prefix")
    parser.add_argument("--variant", type=Path)
    parser.add_argument("--case")
    args = parser.parse_args()
    ref = args.reference.resolve()
    base = args.variant.resolve() if args.variant else ref
    plan = generate(*parse_envelope(json.loads((ref/"seed.json").read_text())))
    if plan.seal != "7BD2826B" or not __debug__:
        parser.error("Requires the incident seed and enabled assertions")
    cases = [f"drill-{i}" for i in range(len(DRILLS))] + sorted(plan.traps) + ["fort.boss.288"]
    verify_image(base, {NO_SWIRL, SHORT_SEEK, TAIL_PAD} if args.variant else {REFERENCE})
    if args.case:
        index = cases.index(args.case)
        with Disc(ROOT/".tmp/pristine/ff7-3.bin") as disc:
            g = Probe(base, f"{args.prefix}-{index}")
            try:
                exercise(Journey(g, plan, disc), args.case)
            finally:
                g.close()
        return
    failures = []
    for case in cases:
        result = subprocess.run([sys.executable, *sys.argv, "--case", case], text=True,
                                stdout=subprocess.PIPE)
        records = [line for line in result.stdout.splitlines() if line.startswith('{"action": "entered-battle"')]
        if result.returncode or len(records) != 1:
            failures.append(case)
        else:
            print(records[0], flush=True)
    if failures:
        raise SystemExit(f"Failed cases {failures}")
    print(len(cases), "battle entries passed")


if __name__ == "__main__":
    main()
