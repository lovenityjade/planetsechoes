"""Compare the PPU page writer with a bytearray, including flush boundaries."""
import importlib.util
from pathlib import Path
import random
import sys
from types import SimpleNamespace
import pytest


@pytest.fixture
def mapped(monkeypatch):
    monkeypatch.setitem(sys.modules, "_pecore", SimpleNamespace(codec=None))
    spec = importlib.util.spec_from_file_location("console_pages", Path("ps3/pe_console.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.mapped


def test_writeback(mapped, tmp_path):
    path = tmp_path / "scratch"
    expected = bytearray(3 * mapped.page_size)
    path.write_bytes(expected)
    d = mapped(path, True)
    rng = random.Random(42)
    for i in range(250):
        at = rng.randrange(len(expected)-64)
        n = rng.choice([1, 24, 2352, mapped.page_size+50])
        end = min(len(expected), at+n)
        assert d[at:end] == expected[at:end]
        data = rng.randbytes(end-at)
        d[at:end] = data
        expected[at:end] = data
        if i % 13 == 0:
            d.flush()
            assert path.read_bytes() == expected
    assert d[0] == expected[0]
    d[8:24] = expected[8:24] = bytes(16)
    d.resize(len(expected)+2352)
    expected.extend(bytes(2352))
    assert d[:] == expected
    assert d[-1] == expected[-1]
    d[-2:] = expected[-2:] = b"AB"
    d.close()
    assert path.read_bytes() == expected


def test_one_write_per_page(mapped, tmp_path):
    path = tmp_path / "scratch"
    path.write_bytes(bytes(mapped.page_size))
    d = mapped(path, True)
    writes = []
    original = d.file
    def write(data):
        writes.append(len(data))
        return original.write(data)
    d.file = SimpleNamespace(read=original.read, write=write, seek=original.seek, close=original.close)
    for i in range(32):
        off = 2352*i
        assert d[off] == 0
        d[off:off+2352] = bytes([i+1])*2352
    d.close()
    assert writes == [mapped.page_size]
    assert path.read_bytes()[::2352] == bytes(range(1,33))


def test_short_write_fails_closed(mapped, tmp_path):
    path = tmp_path / "scratch"
    path.write_bytes(bytes(2352))
    d = mapped(path, True)
    assert d[0] == 0
    d[:1] = b"a"
    original = d.file
    d.file = SimpleNamespace(write=lambda data: 0, seek=original.seek, close=original.close)
    with pytest.raises(OSError, match="Short track write"):
        d.close()
    assert original.closed
