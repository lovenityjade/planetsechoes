"""Print a comparable, spoiler-free receipt fingerprint on the host and PPU."""
import json
from hashlib import sha256

from engine.patch import compile_patch
from engine.settings import DIFFICULTIES, LENGTHS, envelope, preset


def cases():
    yield "reference", dict(format="planets-echoes/2", version="0.2.0", seed="P0 reference",
                            settings=dict(auto_save=True, dungeon_layout="Original"))
    for i, difficulty in enumerate(DIFFICULTIES):
        for j, length in enumerate(LENGTHS):
            name = f"preset-{i}{j}"
            yield name, envelope(name, preset(difficulty, length))
    yield "race", envelope("Course Échos", dict(race=True))


def check():
    for name, config in cases():
        receipt = compile_patch(config)
        doc = json.loads(receipt)
        if name == "race" and (not doc["race"] or "configuration" in doc):
            raise ValueError("Private settings in public race recipe")
        print(name, doc["seal"], sha256(receipt).hexdigest(), flush=True)


if __name__ == "__main__":
    check()
