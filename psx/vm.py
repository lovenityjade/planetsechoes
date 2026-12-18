"""Assembler for the subset of the FFVII field VM used by Planet's Echoes."""
from contextlib import contextmanager
import struct
from .ff7.ff7text import encode

def u16(n):return struct.pack('<H',n&65535)
def jump(field,x,y,t,d):
    return b'\x60'+u16(field)+u16(x)+u16(y)+u16(t)+bytes([d])
def wait(ticks):return b'\x24'+u16(ticks)
def item(number,count=1):return b'\x58\0'+u16(number)+bytes([count])
def materia(number,ap=0):return b'\x5b\0\0'+bytes([number])+ap.to_bytes(3,'little')
def battle(number):return b'\x70\0'+u16(number)
def setb(bank,index,value):return bytes([0x80,bank<<4,index,value])
def setw(bank,index,value):return bytes([0x81,bank<<4,index])+u16(value)
def bit(bank,index,number,on=True):return bytes([0x82 if on else 0x83,bank<<4,index,number])
def add(bank,index,value=1):return bytes([0x85,bank<<4,index,value])
def addw(bank,index,value=1):return bytes([0x86,bank<<4,index])+u16(value)
def number(bank,index,slot=0,window=0):return bytes([0x41,bank,window,slot,index])
def money(amount):return bytes([0x39 if amount>=0 else 0x3a,0])+abs(amount).to_bytes(4,'little')
def place(x,y,tri,d=0,*,z):
    return b'\xa5\0\0'+u16(x)+u16(y)+u16(z)+u16(tri)+bytes([0xb3,0,d])
def movie(n):return bytes([0xf8,n,0xf9])
def game(n,landing,style=0):return bytes([0x20])+jump(*landing)[1:-1]+bytes([style,n])
def party(ids):
    if not 1<=len(ids)<=3:raise ValueError('Party must have 1 to 3 members')
    # PRTYE interprets FF as "fill from the old party" and FE as empty.
    return bytes([0xca])+bytes(ids).ljust(3,b'\xfe')

class Script:
    def __init__(self,texts):
        self.buf=bytearray()
        self.texts=texts
        self.labels={}
        self.refs=[]
        self.cursors=0

    def emit(self,*seq):
        for part in seq:
            if type(part)==int:self.buf.append(part)
            else:self.buf.extend(part)
        return self

    def label(self,key):
        if key in self.labels:raise ValueError(f'Duplicate label {key}')
        self.labels[key]=len(self.buf)
        return self

    def goto(self,key):
        here=len(self.buf)
        if key in self.labels:self.emit(0x13,u16(here-self.labels[key]))
        else:
            self.refs.append((here+1,key))
            self.emit(0x11,0,0)
        return self

    @contextmanager
    def when(self,bank,index,op,value):
        self.emit(0x15,bank<<4,index,value,op)
        addr=len(self.buf)
        self.emit(0,0)
        yield
        struct.pack_into('<H',self.buf,addr,len(self.buf)-addr)

    @contextmanager
    def word(self,bank,index,op,value):
        self.emit(0x19,bank<<4,u16(index),u16(value),op)
        addr=len(self.buf)
        self.emit(0,0)
        yield
        struct.pack_into('<H',self.buf,addr,len(self.buf)-addr)

    def test(self,flag,on=True):
        bank,index,n=flag
        return self.when(bank,index,9 if on else 10,n)

    def select(self,options,*,title=None,remember=True,**kwargs):
        """Jump directly on match, before a nested menu can change the answer."""
        store=remember and getattr(self.texts,'remember',False)
        idx=kwargs.get('index',240)
        if store:
            # A separate byte for each menu in the volatile field bank.
            # Exclude Back so a cancelled window reopens on the last choice.
            cell=64+self.cursors
            if cell>=200:raise ValueError('Too many field cursors')
            self.cursors+=1
            self.emit(0x80,0x55,idx,cell)
        self.ask([name for name,_ in options],title=title,keep=store,**kwargs)
        if store:
            last=len(options)-1+int(bool(title))
            with self.when(5,idx,1,last):self.emit(0x80,0x55,cell,idx)
        for i,(_,label) in enumerate(options,1 if title else 0):
            with self.when(5,idx,0,i):self.goto(label)
        return self.goto(options[-1][1])

    @contextmanager
    def key(self,mask,held=False):
        self.emit(0x30 if held else 0x31,u16(mask))
        addr=len(self.buf)
        self.emit(0)
        yield
        self.buf[addr]=len(self.buf)-addr

    def string(self,text):
        raw=encode(text,True,False)
        if raw not in self.texts:self.texts.append(raw)
        if len(self.texts)>256:raise ValueError('Field string table exceeds a byte')
        return self.texts.index(raw)

    def dialog(self,lines,width=274,top=12,window=0):
        h=len(lines)*16+9
        if h+top>240:raise ValueError('Text will not fit')
        self.emit(0x50,window,u16((320-width)//2),u16(top),u16(width),u16(h))
        return self.string('\n'.join(lines))

    def message(self,text,**kwargs):
        n=self.dialog(text.split('\n'),**kwargs)
        return self.emit(0x40,kwargs.get('window',0),n)

    def ask(self,options,*,index=240,title=None,keep=False,default=0,**kwargs):
        first=1 if title else 0
        if not 0<=default<len(options):raise ValueError("Invalid prompt default")
        n=self.dialog(([title] if title else [])+['{CHOICE}'+i for i in options],**kwargs)
        if not keep:self.emit(setb(5,index,first+default))
        return self.emit(0x48,5,kwargs.get('window',0),n,first,first+len(options)-1,index)

    def build(self):
        for pos,target in self.refs:
            struct.pack_into('<H',self.buf,pos,self.labels[target]-pos)
        return bytes(self.buf)

