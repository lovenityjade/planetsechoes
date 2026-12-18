"""Validate the animation table actually consumed by the PS1 field loader."""
import os
import struct

import pytest
from psx.ladder import CLIP,CLIMBERS,FITTED,VILLAGE,field_clip,fit,pose
from psx.models import Cast,party_models,u32
from psx.compress import unpack
from psx.disc import Disc
from psx.layout import Layout

pytestmark=pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="private US disc required")

def test_climbing_bank_and_static_accessories():
    with Disc(".tmp/pristine/ff7-3.bin") as disc:
        cast=Cast(Layout(disc))
        actors=party_models()
        for i,model in VILLAGE.items():actors[i]=model
        info,bank=cast.compose(actors,512,ladders=True)
        data=unpack(bank)
        start=u32(data,4)
        assert len(data)==u32(data,0) and u32(data,start+4)==9
        for i in range(9):
            offset=start+16+48*i
            first,last=data[offset+42:offset+44]
            count=data[offset+47]
            meta=info[4+i*8:12+i*8]
            assert meta[0]==i and meta[-1]==i+1
            assert count==int(i in CLIMBERS) and meta[3]==3+count
            if not count:continue
            assert first==last==3
            a=offset+u32(data,offset+4)
            frames,n,dynamic,static,axes,move,fixed,angles=CLIP.unpack_from(data,a)
            assert n==meta[1] and move==4+8*n
            assert fixed==move+dynamic*2*frames and angles==fixed+2*static
            pos=u32(data,a+12)-0x80000000
            assert 8<=pos<=start-angles-frames*axes and not pos%4
            if i in FITTED:
                parents,height,rest=pose(disc,FITTED[i])
                assert n==len(parents) and dynamic==1
                assert struct.unpack_from("<h",data,pos+fixed-2)[0]==height
                assert data[pos+36:pos+36+8*(n-22)]==rest[32:32+8*(n-22)]
            elif i==1:
                header,original=field_clip(cast.source(601),2,3)
                assert data[a:a+12]==header and data[pos:pos+len(original)]==original
        # A ladder bank must never leak into normal rooms using the same team.
        normal,_=cast.compose(party_models(),512)
        assert normal[7::8]==bytes([3]*9)

def test_refuse_incompatible_ladder_rig():
    with Disc(".tmp/pristine/ff7-3.bin") as disc:
        cast=Cast(Layout(disc))
        clip=field_clip(cast.source(617),2,0)
        source=pose(disc,"CID")[0]
        with pytest.raises(ValueError,match="skeleton"):
            fit(clip,*pose(disc,"RED"),source)
        parents,height,rest=pose(disc,"VINCENT")
        with pytest.raises(ValueError,match="accessory"):
            fit(clip,parents,height,rest[:32]+b"\x01"+rest[33:],source)
