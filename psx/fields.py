"""Edit FFVII field bytecode; maintain the original models, walkmesh and backgrounds."""
from io import BytesIO
import struct
from .ff7.field import MapData, instructionSize
from .compress import compress

class Dialogues(list):
    remember=False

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
        self.text=Dialogues()
        self.ev.stringData=self.text

    def initial(self,i):
        offset=self.original[i][0]-self.ev.scriptBaseAddress
        pos=offset
        while self.old[pos]:
            pos+=instructionSize(self.old,pos)
        return bytes(self.old[offset:pos])

    def background(self):
        """Retain constant layer masks, without running cutscene conditionals."""
        out=bytearray()
        for addresses in self.original:
            pos=addresses[0]-self.ev.scriptBaseAddress
            while pos+2<len(self.old) and self.old[pos] in (0xe0,0xe1,0xe4,0xe5) and self.old[pos+1]==0:
                n=instructionSize(self.old,pos)
                out.extend(self.old[pos:pos+n])
                pos+=n
        # The scene director normally chooses between two folding-screen
        # poses. Without it the base tiles expose their green fill colour.
        # Use the open doorway to the inner room. Both renderers read this.
        if self.name=="COLNE_5":out.extend((0xe0,0,1,2))
        # Keep the sky behind the Highwind windows and the world on
        # the monitor in Operations even with the story director gone.
        if self.name=="FSHIP_25":out.extend((0xe0,0,1,1))
        if self.name=="FSHIP_3":out.extend((0xe4,0,3,0xe0,0,3,1))
        return bytes(out)

    def initial_layers(self):
        """Mirror the BGCLR/BGON/BGOFF group masks used by the field renderer."""
        script=self.background()
        states={}
        pos=0
        while pos<len(script):
            opcode,_,group=script[pos:pos+3]
            if opcode==0xe4:states[group]=0
            elif opcode==0xe0:states[group]=states.get(group,0)|(1<<script[pos+3])
            elif opcode==0xe1:states[group]=states.get(group,0)&~(1<<script[pos+3])
            pos+=instructionSize(script,pos)
        return states

    def set(self,i,slot,content):
        self.scripts[(i,slot)]=bytes(content)+b'\0'

    def actor(self,i,init=b'',tick=b'',talk=b''):
        self.set(i,0,init+b'\0'+tick)
        if talk:self.set(i,1,talk)

    def binary(self):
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
        pos=self.map.basePointer
        raw=bytearray()
        for section in self.map.sections:
            raw.extend(struct.pack('<I',pos))
            pos+=len(section)
        raw.extend(b''.join(self.map.sections))
        if len(raw)>0x13000:raise ValueError(f'{self.name} would exceed decompression space')
        return compress(raw)

    def write(self):
        binary=self.binary()
        self.disc.replace(self.path,binary)
        return len(binary)

