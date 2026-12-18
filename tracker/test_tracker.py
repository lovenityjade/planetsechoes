import unittest, tempfile, ctypes, time, re
from pathlib import Path
import bridge as b

class TestTracker(unittest.TestCase):
    def test_companion_module_dependencies_are_all_served(self):
        for asset in b.ASSETS:
            if not asset.endswith(".js"):continue
            script=(b.WEB/asset).read_text()
            for path in re.findall(r'(?:from\s+|import\()\s*["\']\./([\w.-]+\.js)["\']',script):
                self.assertIn(path,b.ASSETS,asset)

    def test_reader(self):
        lib=ctypes.CDLL('liblua-5.4.so')
        lib.luaL_newstate.restype=ctypes.c_void_p
        ctx=ctypes.c_void_p(lib.luaL_newstate())
        lib.luaL_openlibs(ctx)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'echoes.lua'
            path.write_text(Path(__file__).with_name('echoes.lua').read_text())
            script=f"""
            emu={{getsystemid=function() return 'PSX' end,frameadvance=function() error('done') end}}
            local bytes={{[0x4f8]=2,[0x4f9]=3,[0x4fa]=255,[0xd74]=80,[0xd75]=69,[0xd76]=0x42,[0xe64]=1}}
            mainmemory={{read_u8=function(addr) return bytes[addr-0x9c6e4] or 0 end}}
            local ok,msg=pcall(dofile,[[{path}]])
            assert(string.match(msg,'done$'),msg)
            """
            self.assertEqual(lib.luaL_loadstring(ctx,script.encode()),0)
            self.assertEqual(lib.lua_pcallk(ctx,0,0,0,0,None),0)
            lib.lua_close(ctx)
            result=b.state(path.with_name("live.log"))
            self.assertEqual(result["status"],"ok")
            data=b.decode(result["frame"].encode())
            self.assertEqual(data[:3],bytes([2,3,255]))
            self.assertEqual(data[123:126],b"PEB")
            self.assertEqual(data[129],1)

    def test_bad_input(self):
        self.assertRaises(ValueError,b.decode,b"PE2|"+b"00"*195+b"|0000")
        self.assertRaises(ValueError,b.decode,b"PE2|bad")
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"live.log"
            self.assertEqual(b.state(path),{"status":"waiting"})
            path.write_text("private unrelated text\nPE2|INCOMPLETE")
            self.assertEqual(b.state(path),{"status":"waiting"})

    def test_last_complete_frame_only(self):
        def frame(n):
            buf=bytearray(195)
            buf[123:126]=bytes([80,69,n])
            check=0
            for v in buf:check=(33*check+v)&65535
            return f"PE2|{buf.hex().upper()}|{check:04X}"
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"live.log"
            path.write_text(frame(1)+"\n"+frame(2)+"\nprivate prefix\n"+frame(3)+"\n"+frame(4)[:88])
            self.assertEqual(b.state(path)["frame"],frame(3))

if __name__=="__main__":unittest.main()

