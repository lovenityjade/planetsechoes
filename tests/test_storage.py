import random
import pytest
from psx.compress import compress,unpack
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

