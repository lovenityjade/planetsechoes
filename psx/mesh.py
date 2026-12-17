"""Reader and writer for the PS1 battle skeleton and Gouraud polygons.
The bone count excludes the root. Indices in all four lists point into
the vertex block in bytes. Texture pages and animation bytes are opaque.
"""
import struct
from .compress import unpack,compress
from .models import u32,put

class Mesh:
    def __init__(self):
        self.vertices=[]
        self.polygons=[[],[],[],[]]
        self.pages=[32,0,0,0]
    @classmethod
    def read(cls,data,pos):
        m=cls()
        end=pos+4+u32(data,pos)
        m.vertices=[v[:3] for v in struct.iter_unpack("<4h",data[pos+4:end])]
        for typ,size in enumerate((16,20,20,24)):
            count,m.pages[typ]=struct.unpack_from("<HH",data,end)
            end+=4
            for _ in range(count):
                m.polygons[typ].append(bytearray(data[end:end+size]))
                end+=size
        return m,end

    def polygon(self,indices,colors):
        if len(colors)!=len(indices) or len(colors) not in (3,4):
            raise ValueError("Malformed face")
        quad=len(indices)==4
        face=bytearray(struct.pack("<4H",*(i*8 for i in indices),*(() if quad else (0,))))
        for j,color in enumerate(colors):
            face.extend((*color,(0x38 if quad else 0x30) if not j else 0))
        self.polygons[2+quad].append(face)

    def recolor(self,shade):
        for kind in (2,3):
            for poly in self.polygons[kind]:
                for pos in range(8,len(poly),4):
                    color=shade(*poly[pos:pos+3])
                    poly[pos:pos+3]=bytes(color)

    def write(self):
        points=b"".join(struct.pack("<3hH",*xyz,0) for xyz in self.vertices)
        result=bytearray(struct.pack("<I",len(points))+points)
        for j,polys in enumerate(self.polygons):
            result.extend(struct.pack("<HH",len(polys),self.pages[j]))
            for face in polys:result.extend(face)
        return result

class Skeleton:
    def __init__(self,blob):
        self.data=unpack(blob)
        count=u32(self.data,0)
        offsets=struct.unpack_from(f"<{count}I",self.data,4)
        self.lo,self.hi=offsets[:2]
        data=self.data[self.lo:self.hi]
        self.bones=1+u32(data,0)
        stop=4+self.bones*8
        self.header=data[:stop]
        self.parts={}
        for i in range(self.bones):
            start=u32(data,8+i*8)
            if not start:continue
            if start!=stop:raise ValueError(f"Nonconsecutive battle part {i}")
            self.parts[i],stop=Mesh.read(data,start)
        if stop>len(data) or any(data[stop:]):raise ValueError("Unexpected battle rig trailer")
    def encode(self):
        joint=bytearray(self.header)
        for i,part in self.parts.items():
            put(joint,i*8+8,len(joint))
            joint.extend(part.write())
        if len(joint)>self.hi-self.lo:raise ValueError("Skeleton exceeds original model")
        self.data[self.lo:self.hi]=joint.ljust(self.hi-self.lo,b"\0")
        return compress(self.data)

