"""Exercise the tracker compositor on small synthetic 15-bit field tiles."""
from types import SimpleNamespace
import struct

import numpy as np
import pytest

from psx import atlas


def rgb(r,g,b):
    return r|(g<<5)|(b<<10)


@pytest.mark.parametrize("mode,value",[
    (0,(23,9,16)),(1,(31,18,31)),(2,(15,0,16)),(3,(31,6,26))])
def test_blend_uses_all_channels_without_carry(mode,value):
    back=np.full((1,3),rgb(31,2,24),dtype="<u2")
    front=np.array([[0x8000|rgb(16,16,8),rgb(1,2,3),0]],dtype="<u2")
    actual=atlas.blend(back,front,mode)
    assert actual.tolist()==[[rgb(*value),rgb(1,2,3),0]]


@pytest.mark.parametrize("param,red",[(0x80,0),(0,255)])
def test_opaque_base_and_semitransparent_foreground(monkeypatch,param,red):
    raw=(struct.pack("<4I",16,24,26,40)
         +struct.pack("<hhBBH",0,0,0,0,0)
         +struct.pack("<H",0x100)
         +struct.pack("<hhBBHHHBB",0,0,16,0,0,0x140,0,param,1))
    grid=np.zeros((512,1024),dtype="<u2")
    grid[:16,:16]=rgb(16,0,0)
    grid[0,16:19]=[0x8000|rgb(31,0,0),rgb(0,31,0),0]
    field=SimpleNamespace(name="test",map=SimpleNamespace(sections={2:raw}),
                          disc=SimpleNamespace(read=lambda path:b""))
    monkeypatch.setattr(atlas,"unpack",lambda _:b"")
    monkeypatch.setattr(atlas,"vram",lambda _:grid)
    frame,box=atlas.background(field)
    assert box==(0,0,16,16)
    assert frame.getpixel((0,0))==(red,0,0)
    assert frame.getpixel((1,0))==(0,255,0)
    assert frame.getpixel((2,0))==(16*255//31,0,0)


def test_animated_sky_is_clipped_to_the_original_floor(monkeypatch):
    # One 16px main tile, a 32px sky behind it on the next page, no
    # near foreground and four end markers in the native draw table.
    end=struct.pack("<H",0x7fff)
    def command(tag,start,count):
        return struct.pack("<3H",tag,start,count)
    table=(command(0,0,1)+command(0x7ffe,0,0)+end+end+
           command(0,0,1)+command(0x7ffe,1,0)+end+end)
    a=len(table)+16
    raw=(struct.pack("<4I",a,a+8,a+12,a+12)+table
         +struct.pack("<hhBBH",0,0,0,0,0)
         +struct.pack("<HH",0x100,0x101)
         +struct.pack("<hhBBHBB",0,0,0,0,0,1,2))
    triggers=bytearray(740)
    struct.pack_into("<2h",triggers,24,32,32)
    struct.pack_into("<2h",triggers,40,256,256)
    grid=np.zeros((512,1024),dtype="<u2")
    grid[0,0]=rgb(31,0,0)
    grid[:32,64:80]=rgb(0,0,31)
    grid[:32,80:96]=rgb(0,31,0)
    field=SimpleNamespace(name="test",map=SimpleNamespace(sections={2:raw,4:triggers}),
                          layers={1:2},disc=SimpleNamespace(read=lambda path:b""))
    monkeypatch.setattr(atlas,"unpack",lambda _:b"")
    monkeypatch.setattr(atlas,"vram",lambda _:grid)
    assert len(list(atlas.scenery(raw,field.layers)))==4
    frame,box=atlas.background(field)
    assert box==(0,0,16,16) and frame.getpixel((0,0))==(255,0,0)
    assert frame.getpixel((1,0))==(0,0,255)
    struct.pack_into("<h",triggers,32,16*16)
    frame,box=atlas.background(field)
    assert box==(0,0,16,16) and frame.getpixel((1,0))==(0,255,0)
    field.layers[1]=4
    assert atlas.background(field)[0].getpixel((1,0))==(0,0,0)
