import struct
import pytest
from psx.disc import check_sectors, new_sector, Disc

def entry(lba,size,name,flags=0):
    name=name.encode()
    return (bytes([33+len(name),0])+struct.pack('<I',lba)+struct.pack('>I',lba)
            +struct.pack('<I',size)+struct.pack('>I',size)+bytes(7)+bytes([flags,0,0,1,0,0,1,len(name)])+name)

def fixture(path):
    pvd=bytearray(2048)
    pvd[:7]=b'\x01CD001\x01'
    pvd[128:130]=b'\0\x08'
    pvd[156:190]=entry(17,2048,'\0',2)
    records=entry(17,2048,'\0',2)+entry(18,2080,'HELLO.DAT;1')
    content=[b'']*16+[bytes(pvd),records,b'X'*2048,b'Q'*32]
    path.write_bytes(b''.join(new_sector(i,data) for i,data in enumerate(content)))
    return path

def test_readonly_crossing_and_verification(tmp_path):
    path=fixture(tmp_path/'test.bin')
    with Disc(path) as d:
        assert d.read('hello.dat')==b'X'*2048+b'Q'*32
        with pytest.raises(PermissionError):d.patch('hello.dat',0,b'Y')
    with Disc(path,scratch=True) as d:
        with pytest.raises(ValueError):d.patch('hello.dat',2079,b'YY')
        d.patch('hello.dat',2047,b'YY',b'XQ')
        assert d.finish()==2
    assert check_sectors(path)==[]
    with Disc(path) as d:assert d.read('hello.dat')[2046:2050]==b'XYYQ'
    with path.open('r+b') as f:
        f.seek(19*2352+100)
        f.write(b'Z')
    assert check_sectors(path)==[(19,3)]

