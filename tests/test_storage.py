import ctypes as ct
import hashlib
import random
import pytest
from psx.compress import compress,unpack
from psx.disc import engine
from psx.ff7.lzss import decompress as legacy

@pytest.mark.parametrize("size",[0,1,2,7,8,9,17,18,4096,4097,65540])
def test_codec(size):
    raw=random.Random(size).randbytes(size)
    for data in (raw,bytes(size),(b"abcabc123"*size)[:size]):
        packed=compress(data)
        assert unpack(packed)==legacy(packed[4:])==data
        assert len(packed)<=size+(size+7)//8+4

def test_invalid():
    with pytest.raises(ValueError):unpack(b"\x01\0\0\0")
    with pytest.raises(ValueError):unpack(b"\x02\0\0\0\0\x12")


def test_lzss_token_choices_match_reference():
    """Byte parity, including the tie breaker, matters for the final BIN."""
    digest = hashlib.sha256()
    rng = random.Random(654321)
    sizes = [*range(98), 255, 256, 257, 1023, 2048, 4095, 4096, 4097,
             65535, 65536, 511073, 512000]
    for size in sizes:
        for data in (rng.randbytes(size), b"A"*size, (b"Echoes "*((size+6)//7))[:size],
                     bytes(rng.randrange(4) for _ in range(size))):
            digest.update(compress(data)[4:])
    # Generated with the full-cost table encoder before the rolling window.
    assert digest.hexdigest() == "f57de616ac07d7be621b776d8f02561fa497ee9e8384033182cac9e8e4a22cf9"


@pytest.mark.parametrize("size", [1, 17, 18, 31, 32, 33, 4096, 524288])
def test_lzss_insufficient_room_leaves_output_intact(size):
    data = (b"walkmesh" * ((size+7)//8))[:size]
    expected = compress(data)[4:]
    encode = engine().pe_compress
    output = ct.create_string_buffer(b"\xa5" * (len(expected)+8))
    before = output.raw
    assert encode(data, size, output, len(expected)-1) == -2
    assert output.raw == before
    assert encode(data, size, output, len(expected)) == len(expected)
    assert output.raw == expected + before[len(expected):]

