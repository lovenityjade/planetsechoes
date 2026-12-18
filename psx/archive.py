"""FFVII PS1 archive formats. All transformations have fixed track budgets."""
import struct, zlib
import sys
if sys.platform=="ps3":
    from pe_console import codec
elif sys.platform=="emscripten":
    from pe_browser import codec
else:
    from zopfli.gzip import compress as squeeze

def pack(data,tight=False):
    raw=bytes(data)
    if tight:
        result=(codec("pe_gzip",raw,2*len(raw)+1024) if sys.platform in ("emscripten","ps3")
                else squeeze(raw,numiterations=1,blocksplitting=False))
    else:
        enc=zlib.compressobj(9,zlib.DEFLATED,31,6)
        result=enc.compress(raw)+enc.flush()
    return b'\x1f\x8b\x08'+bytes(7)+result[10:]

def unpack(data):
    return bytearray(zlib.decompress(data,31))

class Kernel:
    def __init__(self,data):
        self.size=len(data)
        self.parts=[]
        self.tags=[]
        pos=0
        while pos+6<=len(data):
            size,raw,tag=struct.unpack_from('<3H',data,pos)
            if not size:break
            section=unpack(data[pos+6:pos+6+size])
            if len(section)!=raw:raise ValueError('Truncated kernel entry')
            self.parts.append(section)
            self.tags.append(tag)
            pos+=6+size

    def build(self):
        for tight in (False,True):
            out=bytearray()
            for tag,part in zip(self.tags,self.parts):
                data=pack(part,tight)
                out.extend(struct.pack('<3H',len(data),len(part),tag)+data)
            if len(out)<=self.size:
                if Kernel(out).parts!=self.parts:raise ValueError('Kernel verification failed')
                return bytes(out)
        raise ValueError(f'KERNEL.BIN exceeds its extent by {len(out)-self.size} bytes')

class Scenes:
    def __init__(self,data):
        self.size=len(data)
        self.entries=[]
        self.starts=[]
        for pos in range(0,len(data),8192):
            block=data[pos:pos+8192]
            offsets=[4*v for v in struct.unpack_from('<16I',block) if v!=0xffffffff]
            if not offsets:break
            if offsets[0]!=64 or offsets!=sorted(offsets):raise ValueError('Bad battle index')
            self.starts.append(len(self.entries))
            for ptr in offsets:
                raw=unpack(block[ptr:])
                if len(raw)!=0x1e80:raise ValueError('Wrong battle record length')
                self.entries.append(raw)
            if len(self.entries)==256:break

    def enemies(self):
        for i,entry in enumerate(self.entries):
            for j,number in enumerate(struct.unpack_from('<3H',entry)):
                if number==65535:continue
                pos=0x298+184*j
                yield i,number,memoryview(entry)[pos:pos+184]

    def build(self,kernel):
        for tight in (False,True):
            result=bytearray()
            starts=[]
            count=16
            for i,entry in enumerate(self.entries):
                payload=pack(entry,tight)
                payload+=b'\xff'*(-len(payload)%4)
                if len(payload)>8128:raise ValueError('Battle record too large')
                if count==16 or cursor+len(payload)>8192:
                    starts.append(i)
                    result.extend(b'\xff'*8192)
                    cursor=64
                    count=0
                base=len(result)-8192
                struct.pack_into('<I',result,base+count*4,cursor//4)
                result[base+cursor:base+cursor+len(payload)]=payload
                cursor+=len(payload)
                count+=1
            if len(result)<=self.size and len(starts)<=64:
                if Scenes(result).entries!=self.entries:raise ValueError('Scene verification failed')
                kernel.parts[2][0xf1c:0xf5c]=bytes(starts).ljust(64,b'\xff')
                return bytes(result).ljust(self.size,b'\xff')
        raise ValueError('Battle archive exceeds its extent')

