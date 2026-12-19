"""Compare the PS3 memory-saving reader against the on-disc PS1 records."""
import os
import struct
from types import SimpleNamespace

import pytest

from psx.terrain import Mesh, _WalkmeshRows


def test_packed_triangles_read_only_their_own_section():
    raw = bytearray(struct.pack("<I", 2))
    for n in range(6):
        raw.extend(struct.pack("<hhhH", -32768+n, n, 32767-n, 0xBEEF))
    raw.extend(struct.pack("<6h", 1, 1, -1, 0, 2, 32767))
    raw.extend(b"trailer")
    polygons = _WalkmeshRows(raw, 2)
    edges = _WalkmeshRows(raw, 2, adjacency=True)
    assert len(polygons) == len(edges) == 2
    assert polygons[-1] == [(-32765, 3, 32764), (-32764, 4, 32763), (-32763, 5, 32762)]
    assert list(edges) == [{1}, {0}]
    edges[0].clear()
    assert edges[0] == {1}
    for rows in polygons, edges:
        for bad in -3, 2:
            with pytest.raises(IndexError):
                rows[bad]


@pytest.mark.parametrize("count", [0, 1, 200])
def test_truncated_mesh_fails_before_projection(count):
    data = struct.pack("<I", count) + bytes(29)
    field = SimpleNamespace(name="Test", map=SimpleNamespace(sections=[None, data]))
    with pytest.raises(ValueError, match="Missing walkmesh"):
        Mesh(field, packed=True)


@pytest.mark.skipif(os.getenv("PE_RETAIL") != "1", reason="private US disc required")
def test_walkmesh_rows_match_original_records():
    from engine.dungeons import COPIES
    from engine.plan import generate
    from engine.rooms import locations, ship_rooms
    from psx.disc import Disc
    from psx.layout import Layout
    from psx.safety import reversible

    plan = generate("Console walkmesh", {"dungeon_layout": "Original"})
    rooms = (*locations(plan.routes, plan.o), *ship_rooms(plan.o))
    assert len(rooms) >= 588
    with Disc(".tmp/pristine/ff7-3.bin") as disc:
        layout = Layout(disc)
        layout.copies = COPIES
        for room in rooms:
            field = layout[room]
            raw = field.map.sections[1]
            n, = struct.unpack_from("<I", raw)
            mesh = Mesh(field, packed=True)
            assert mesh.polys.source is raw and mesh.adj.source is raw
            assert len(mesh.polys) == len(mesh.adj) == n
            for i in range(n):
                assert mesh.polys[i] == [struct.unpack_from("<hhh", raw, 4+24*i+8*j)
                                          for j in range(3)]
                assert mesh.adj[i] == {j for j in struct.unpack_from("<hhh", raw, 4+24*n+6*i)
                                       if 0 <= j < n}
            eager = Mesh(field, packed=False)
            for key in ("centers", "view", "components", "area", "biggest"):
                assert getattr(mesh, key) == getattr(eager, key)
            assert reversible(0, mesh.adj) == reversible(0, eager.adj)
