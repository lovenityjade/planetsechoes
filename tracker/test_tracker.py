import unittest, tempfile, ctypes, subprocess, json, os
from pathlib import Path
from unittest.mock import patch
import bridge as b

class TestTracker(unittest.TestCase):
    def test_reader(self):
        # Run the actual Lua script against a mock of the two emulator APIs.
        lib=ctypes.CDLL('liblua-5.4.so')
        lib.luaL_newstate.restype=ctypes.c_void_p
        ctx=ctypes.c_void_p(lib.luaL_newstate())
        lib.luaL_openlibs(ctx)
        with tempfile.TemporaryDirectory() as folder, patch.object(b,'ROOT',Path(folder)):
            path=b.ROOT/'echoes.lua'
            path.write_text(Path(__file__).with_name('echoes.lua').read_text())
            script=f"""
            emu={{getsystemid=function() return 'PSX' end,frameadvance=function() error('done') end}}
            local bytes={{[0x9CBDC]=2,[0x9CBDD]=3,[0x9CBDE]=255,[0x9D2CB]=32,[0x9D2B8]=8}}
            mainmemory={{read_u8=function(addr) return bytes[addr] or 0 end}}
            local ok,msg=pcall(dofile,[[{path}]])
            assert(string.match(msg,'done$'),msg)
            """
            self.assertEqual(lib.luaL_loadstring(ctx,script.encode()),0)
            self.assertEqual(lib.lua_pcallk(ctx,0,0,0,0,None),0)
            lib.lua_close(ctx)
            result=b.state()
            self.assertEqual(result['party'],['Tifa','Aerith'])
            self.assertEqual([i for i,x in enumerate(result['flags']) if x],[7,21])
            os.utime(b.ROOT/'live.json',(1,1))
            self.assertEqual(b.state()['status'],'paused')
    def test_parity(self):
        with tempfile.TemporaryDirectory() as folder:
            so=folder+'/native.so'
            subprocess.run(['/usr/bin/gcc','-shared','-fPIC',str(b.ROOT/'native.c'),'-o',so],check=True)
            lib=ctypes.CDLL(so)
            for index,(addr,bit) in enumerate(b.FLAGS):
                buf=bytearray(0x1100)
                buf[0x4f8:0x4fb]=bytes([0,1,255])
                buf[addr]=1<<bit
                flags=b.decode([buf[i] for i in b.OFFSETS])['flags']
                self.assertEqual(sum(1<<i for i,x in enumerate(flags) if x),1<<index)
                self.assertEqual(lib.pe_tracker_snapshot(bytes(buf)),1<<index)
                self.assertEqual(lib.pe_tracker_preview(1<<index,1<<index),0)
    def test_bad_input(self):
        for v in [[],None,[0]*len(b.OFFSETS),[256]*len(b.OFFSETS)]:
            with self.assertRaises(ValueError):
                b.decode(v)
if __name__=='__main__': unittest.main()
