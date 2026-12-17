"""Edit FFVII field bytecode; maintain the original models, walkmesh and backgrounds."""
from io import BytesIO
from .ff7.field import MapData, instructionSize
from .vm import Script

class Field:
    def __init__(self,disc,name):
        self.disc=disc
        self.name=name
        self.path=f'FIELD/{name}.DAT'
        self.map=MapData(BytesIO(disc.read(self.path)))
        self.ev=self.map.getEventSection()
        self.old=self.ev.scriptCode
        self.original=[row[:] for row in self.ev.actorScripts]
        self.scripts={}
        self.text=[]
        self.ev.stringData=self.text

    def initial(self,i):
        offset=self.original[i][0]-self.ev.scriptBaseAddress
        pos=offset
        while self.old[pos]:
            pos+=instructionSize(self.old,pos)
        return bytes(self.old[offset:pos])

    def set(self,i,slot,content):
        self.scripts[(i,slot)]=bytes(content)+b'\0'

    def actor(self,i,init=b'',tick=b'',talk=b''):
        self.set(i,0,init+b'\0'+tick)
        if talk:self.set(i,1,talk)

    def write(self):
        e=self.ev
        base=32+len(e.actorNames)*72+len(e.extras)*4
        e.actorScripts=[[base]*32 for _ in e.actorNames]
        e.scriptCode=bytearray(b'\0\0')
        cache={}
        for key,script in sorted(self.scripts.items()):
            if script not in cache:
                cache[script]=base+len(e.scriptCode)
                e.scriptCode.extend(script)
            i,k=key
            e.actorScripts[i][k]=cache[script]
        self.map.setEventSection(e)
        out=BytesIO()
        self.map.writeToFile(out)
        binary=out.getvalue()
        self.disc.replace(self.path,binary)
        return len(binary)

