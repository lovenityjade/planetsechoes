"""Compare the US station fight with the same two MPs in Highwind practice.

Uses two clean boots, regular pad input and read-only RAM observations.
Only the emulator sees the private tracks. No console network access.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import tempfile

from drills import stats
from engine.plan import generate
from engine.settings import parse_envelope
from ps3_grunt import verify_image, REFERENCES, SHORT_SEEK
from psx import state as st
from psx.archive import unpack
from psx.base import make_cue
from psx.disc import Disc
from psx.merge import checksums, CRC32, DIGESTS
from psx.menus import DRILLS
from retro import Probe, ROOT
from traverse import Journey


def observe(g, module, *, station, exp_rate=100, gil_rate=100):
    """Measure relative to the first VBlank with the swirl active on each disc."""
    def read(offset, size=4):
        return int.from_bytes(g.memory(offset, size), "little")

    def team():
        return stats(g.memory(0, 0x9d264))

    before, gil = team()
    assert len(before) == 1 and before[0][0] == 0
    first = None
    markers = {}
    entry = unpack(module[8:])[0x1158:0x1168]
    assert g.memory(0xa1158, len(entry)) != entry
    for i in range(1200):
        if station:
            g.run(1, "Up+Cross" if i < 250 else "")
        else:
            g.run(1, "Circle" if i < 5 else "")
        mode = read(0x95dd4)
        if first is None:
            if mode != 3:
                continue
            first = g.frame
            g.shot("transition")
        for key, condition in (
            ("cd-first", g.memory(0x1b0000, 24) == module[:24]),
            ("cd-complete", "cd-complete" not in markers
             and g.memory(0x1b0000+len(module)-24, 24) == module[-24:]
             and g.memory(0x1b0000, len(module)) == module),
            ("entry", g.memory(0xa1158, len(entry)) == entry),
            ("mp", read(0xf83cc, 2) == 300 and 0 < read(0xf83e0+104*4+44) < 10000),
            ("battle", mode == 2),
        ):
            if condition:
                markers.setdefault(key, g.frame-first)
        if len(markers) == 5:
            break
    else:
        raise RuntimeError(f"MP transition incomplete: {markers}")
    assert markers["cd-first"] <= markers["cd-complete"] <= markers["entry"]
    assert markers["entry"] <= markers["mp"] and markers["entry"] <= markers["battle"]
    g.run(380)
    g.shot("two-mps")
    assert read(0xf83cc, 2) == 300 and read(0x95dd4) == 2
    for _ in range(100):
        g.press("Circle", 45)
        after, total = team()
        if total > gil and read(0x95dd4) == 0 and not read(0x9ac26, 1):
            break
    else:
        raise RuntimeError("Did not return from the MP fight")
    g.run(180)
    g.shot("field-return")
    field = read(0x9a05c, 2)
    assert field == (116 if station else 74)
    xp = after[0][3]-before[0][3]
    # The data patch rounds each MP separately before summing the two rewards.
    expected = (2*((16*exp_rate+50)//100), 2*((10*gil_rate+50)//100))
    assert (xp, total-gil) == expected, (xp, total-gil, expected)
    print(json.dumps(dict(action="mp-return", room=field, formation=300, xp=xp,
                          gil=total-gil, bytes=len(module), frames=markers)), flush=True)


def retail(profile):
    original = ROOT/".tmp/pristine/ff7-1.bin"
    with original.open("rb") as src:
        if checksums(src) != (CRC32[0], DIGESTS[0]):
            raise ValueError("Expected unmodified US CD 1")
    with Disc(original) as disc:
        module = disc.read("BATTLE/BATTLE.X")
    with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as tmp:
        folder = Path(tmp)
        track = folder/"CD1.bin"
        track.symlink_to(original)
        make_cue(track)
        (folder/"disc.json").write_text(json.dumps(dict(hash="retail", diagnostic=True)))
        with closing(Probe(folder, profile)) as g:
            g.steps("1200 Start 500 Start 720 Start 620 @title Up Circle 9350 @barret Circle 300 @platform".split())
            observe(g, module, station=True)


def training(folder, profile, variant=None):
    plan = generate(*parse_envelope(json.loads((folder/"seed.json").read_text())))
    if plan.seal not in REFERENCES:
        raise ValueError("Use one of the two hardware incident discs")
    if variant is not None and plan.seal != "7BD2826B":
        raise ValueError("The short-seek copy belongs to 7BD2826B")
    cue = verify_image(variant, {SHORT_SEEK}) if variant else verify_image(folder, {REFERENCES[plan.seal]})
    with Disc(cue.with_suffix(".bin")) as disc:
        module = disc.read("BATTLE/BATTLE.X")
    with Disc(ROOT/".tmp/pristine/ff7-3.bin") as source, closing(Probe(cue.parent, profile)) as g:
        j = Journey(g, plan, source)
        j.start()
        j.steps("Triangle 180 Up Up Circle 230 Up Up Circle 60 @auto-off")
        assert not j.flag(st.AUTOSAVE) and not j.flag(st.SAVE_ERROR)
        j.press("Start", 360)
        j.door(74)
        j.actor(9)
        j.pick(int(plan.o["skill_locations"]))
        j.pick()
        assert DRILLS[0][0] == 300 and j.read(0x75e24 + 240) == 1
        g.shot("choose-mp")
        observe(g, module, station=False, exp_rate=plan.o["exp"], gil_rate=plan.o["gil"])
        assert j.checked() == 0 and not j.flag(st.AUTOSAVE)
        j.door(72)
        g.shot("bridge")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("profile")
    cli.add_argument("--training", type=Path, help="Instead of the original, use the specified seed")
    cli.add_argument("--short-seek", type=Path, help="Private relocated BATTLE.X copy for 7BD2826B")
    args = cli.parse_args()
    if not __debug__ or not re.fullmatch("[A-Za-z0-9_-]+", args.profile):
        cli.error("Use enabled assertions and a fresh profile name")
    if args.short_seek and not args.training:
        cli.error("--short-seek requires its --training reference")
    if args.training:
        training(args.training.resolve(), args.profile, args.short_seek.resolve() if args.short_seek else None)
    else:
        retail(args.profile)
