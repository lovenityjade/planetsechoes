"""Check a private disc through an independent PS1 emulator's libretro API.

Set PE_CORE to a local software core and compile retro_probe.c first.
The probe uses an isolated profile, the user's own BIOS and a digital pad.
"""
from pathlib import Path
import argparse,ctypes as ct,json,os,re,shutil
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
KEYS=("Cross","Square","Select","Start","Up","Down","Left","Right","Circle","Triangle","L1","R1","L2","R2")
class Probe:
    def __init__(self,folder,profile,card=None):
        if not re.fullmatch("[a-zA-Z0-9_-]+",profile):raise ValueError("Invalid profile name")
        previous=card.read_bytes() if card else None
        if previous is not None and (len(previous)!=131072 or previous[:2]!=b"MC"):
            raise ValueError("Expected a single raw PS1 memory card")
        self.out=ROOT/".tmp"/"retro"/profile
        self.out.mkdir(mode=0o700,parents=True)
        self.captures=self.out/"captures"
        self.captures.mkdir()
        for item in ("bios","save","home","config","cache"):
            (self.out/item).mkdir(mode=0o700)
        bios=Path(os.environ.get("PS1_BIOS",ROOT/".tmp"/"duck"/"scph5501.bin"))
        shutil.copyfile(bios,self.out/"bios/scph5501.bin")
        core=Path(os.environ["PE_CORE"]).expanduser().resolve()
        cue=next(folder.resolve().glob("*.cue"))
        self.seal=json.loads((folder/"disc.json").read_text())["hash"]
        os.environ.update(HOME=str(self.out/"home"),XDG_CONFIG_HOME=str(self.out/"config"),
                          XDG_CACHE_HOME=str(self.out/"cache"))
        os.chdir(self.out)
        self.core=ct.CDLL(str(core),mode=ct.RTLD_GLOBAL)
        self.api=ct.CDLL(str(ROOT/".tmp"/"libretro"/"probe.so"))
        self.api.image_data.restype=ct.c_void_p
        self.api.audible.restype=ct.c_size_t
        self.api.visible.restype=ct.c_uint
        self.api.start_game.argtypes=[ct.c_char_p]*3
        self.api.peek.argtypes=[ct.c_void_p,ct.c_uint,ct.c_uint]
        self.api.stop_game.restype=None
        self.api.play.restype=None
        self.content=[os.fsencode(p) for p in (self.out/"bios",self.out/"save",cue)]
        if not self.api.start_game(*self.content):raise RuntimeError("Core could not load CUE")
        # Libretro delegates the first PS1 memory card to the frontend.
        # Keep the complete, unedited block in this fresh profile. Only the
        # save peripheral may be restored, and only before the very first frame.
        self.core.retro_get_memory_size.argtypes=[ct.c_uint]
        self.core.retro_get_memory_size.restype=ct.c_size_t
        self.core.retro_get_memory_data.argtypes=[ct.c_uint]
        self.core.retro_get_memory_data.restype=ct.c_void_p
        if previous is not None:
            address=self._card()
            if not address:raise RuntimeError("Core does not expose a card")
            ct.memmove(address,previous,len(previous))
        self.frame=0
    def _card(self):
        save_ram=0
        if self.core.retro_get_memory_size(save_ram)==131072:
            return self.core.retro_get_memory_data(save_ram)
    def save_card(self):
        address=self._card()
        if address:
            data=ct.string_at(address,131072)
            if data[:2]==b"MC":
                path=self.out/"save"/"card.mcd"
                path.with_suffix(".writing").write_bytes(data)
                path.with_suffix(".writing").replace(path)
    def memory(self,address,n):
        b=ct.create_string_buffer(n)
        if not self.api.peek(b,address,n):raise RuntimeError("Core does not expose PS1 RAM")
        return b.raw
    def run(self,frames,key=""):
        mask=sum(1<<KEYS.index(k) for k in key.split("+") if k)
        if not 0<=frames<=120000:raise ValueError("Invalid delay")
        self.api.play(mask,frames)
        self.frame+=frames
    def press(self,key="Circle",delay=27):
        self.run(5,key)
        self.run(delay)
    def shot(self,name):
        if not re.fullmatch("[a-zA-Z0-9_-]+",name):raise ValueError("Invalid capture name")
        size=self.api.visible()
        w,h=size&65535,size>>16
        if not w or not h:raise RuntimeError("Core has no output")
        mode=("BGR;15","BGRX","BGR;16")[self.api.colors()]
        data=ct.string_at(self.api.image_data(),w*h*(4 if mode=="BGRX" else 2))
        im=Image.frombytes("RGB",(w,h),data,"raw",mode)
        im.save(self.captures/(name+".png"))
        b=self.memory(0x9d388,224)
        print(json.dumps(dict(name=name,frame=self.frame,nonzero_audio_frames=self.api.audible(),seal=b[208:214].hex(),
              window=int.from_bytes(self.memory(0x832a0,2),"little"),
              room=int.from_bytes(b[184:186],"little"),reports=b[178],checks=int.from_bytes(b[102:104],"little"),
              party=self.memory(0x9cbdc,3).hex())),flush=True)
    def steps(self,seq):
        for step in seq:
            if step.startswith("@"):self.shot(step[1:])
            elif step.isdigit():self.run(int(step))
            elif step.startswith("d") and step[1:].isdigit():
                for _ in range(int(step[1:])):self.press("Down",8)
                self.press()
            elif ":" in step:
                key,ticks=step.split(":")
                self.run(int(ticks),key)
            else:self.press(step)
    def close(self):
        try:self.save_card()
        finally:self.api.stop_game()
if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("folder",type=Path)
    args.add_argument("profile")
    args.add_argument("steps",nargs="*")
    args.add_argument("--card",type=Path)
    a=args.parse_args()
    p=Probe(a.folder,a.profile,a.card)
    try:p.steps(a.steps)
    finally:p.close()
