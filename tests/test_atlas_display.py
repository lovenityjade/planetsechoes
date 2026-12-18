"""Atlas comparisons must reject a partial restore or a duplicate CD buffer."""
import pytest
from atlas_display import STRIDE,LEFT,PALETTE,PAGE,HEIGHT,WIDTH,extract,locate

def test_read_visible_page_from_state():
    page=bytes((i*17+i//57)%256 for i in range(PAGE))
    data=bytearray(512*STRIDE)
    for y in range(HEIGHT):
        start=LEFT+y*STRIDE
        data[start:start+WIDTH]=page[y*WIDTH:(y+1)*WIDTH]
    data[PALETTE:PALETTE+512]=page[-512:]
    # Also put the entire page before and after the display as in the
    # PS1's CD read buffers. Only the two-dimensional copy should match.
    offset=512*STRIDE+PAGE
    state=bytes(512*STRIDE)+page+data+page
    assert locate(state,page)==offset
    assert extract(state,offset)==page
    for inner in (LEFT,LEFT+(HEIGHT-1)*STRIDE+WIDTH-1,PALETTE,PALETTE+511):
        altered=bytearray(state)
        altered[offset+inner]^=1
        assert extract(altered,offset)!=page
        with pytest.raises(ValueError):locate(altered,page)
    data[LEFT-1]=1
    data[LEFT+WIDTH]=1
    assert extract(data,0)==page

def test_no_snapshot_fallback():
    with pytest.raises(ValueError):extract(b"",0)
    with pytest.raises(ValueError):extract(bytes(512*STRIDE),-1)
    with pytest.raises(ValueError):locate(bytes(512*STRIDE),bytes(PAGE))
