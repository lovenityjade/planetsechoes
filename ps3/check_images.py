"""Compare the PPU rendering paths to the reference on local verified media."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

from engine.plan import generate
from engine.rooms import ship_rooms
from psx import atlas, prayers, title
from psx.disc import Disc
from psx.layout import Layout
from psx.terrain import Terrain

from PIL import __version__
import pe_image
import pe_portraits


def compare(path):
    if __version__ != "12.2.0":
        raise ValueError("Use the WebAssembly reference Pillow 12.2.0")
    with Disc(path) as d:
        menu = d.read(title.MENU)
        logo = Path(".tmp/ps3/logo.rgb").read_bytes()
        if title.title_texture(menu) != pe_image.title(menu[title.TIM:], logo):
            raise ValueError("Title texture mismatch")
        windows = prayers.BattleWindow(d)
        cards = [windows.card(i).tobytes() for i in range(1, len(prayers.BLESSINGS))]
        with patch.object(prayers, "sys", SimpleNamespace(platform="ps3")), \
                patch.object(prayers, "pe_portraits", pe_portraits, create=True):
            console = prayers.BattleWindow(d)
            for i, expected in enumerate(cards, 1):
                if console.card(i).tobytes() != expected:
                    raise ValueError(f"Portrait mismatch {i}")

        def check(key, ref, page, count):
            expected, _, bounds = atlas.thumb(ref, count)
            with patch.object(atlas, "sys", SimpleNamespace(platform="ps3")):
                data, _, actual = atlas.thumb(page, count)
            if actual != bounds or data != expected:
                raise ValueError(f"Map mismatch {key}, {count} colors")
        check("world", atlas.overworld(d), pe_image.overworld(d), 256)
        plan = generate("P0 reference", dict(auto_save=True, dungeon_layout="Original"))
        layout = Layout(d)
        terrain = Terrain(layout, plan.routes, plan.o)
        rooms = [*terrain.locations, *ship_rooms(plan.o)]
        for key in rooms:
            field = layout[key]
            if layout.expanded:
                field.layers = field.initial_layers()
            normal, bounds = atlas.background(field)
            if not normal.getbbox():
                raise ValueError(f"Reference background empty for {key}")
            page, actual = pe_image.background(field)
            if bounds != actual:
                raise ValueError(f"Camera mismatch {key}")
            check(key, normal, page, 232)
            page.channels = (2,0,1)
            channels = normal.split()
            check(key, atlas.Image.merge("RGB", tuple(channels[i] for i in page.channels)), page, 256)
        print(f"Title, {len(cards)} portraits, world map and {len(rooms)} fields matched")


if __name__ == "__main__":
    compare(sys.argv[1])
