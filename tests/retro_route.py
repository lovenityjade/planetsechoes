"""Finish a witness route through another PS1 CPU and CD stack.

Both the original BIOS boot and the native tracker are exercised. Only pad
inputs are sent to the core. There is no save-state loading or RAM writing.
"""
import argparse,json
from pathlib import Path

from engine.plan import generate
from engine.settings import parse_envelope
from psx import state as st
from psx.menus import contact
from expedition import Expedition
from retro import Probe


class Route(Expedition):
    def __init__(self,plan,core):
        super().__init__(plan,core.out,self.pad_step)
        self.core=core
    def sync(self):
        read=self.core.memory
        self.event=read(0x9d388,256)
        assert self.event[208:214]==b"PE"+bytes.fromhex(self.plan.seal)
        self.party=read(0x9cbdc,3)
        self.room=self.word(st.LAST_ROOM)
        self.visited=self.word(st.COUNTS["visits"])
        self.found=self.word(st.COUNTS["checks"])
        self.done=int.from_bytes(read(0x9d548,64),"little")&((1<<len(self.plan.checks))-1)
        self.reports=self.event[st.REPORTS]
        assert self.found==self.done.bit_count()
        return True
    def pad_step(self,step):
        if step.startswith("@"):self.core.shot(step[1:].replace(".","_"))
        else:raise RuntimeError("Unrecognized input "+step)
    def key(self,k="Circle"):self.core.press(k,90)
    def pick(self,index=0):
        for _ in range(index):self.core.press("Down",10)
        self.key()
    def window(self):return int.from_bytes(self.core.memory(0x832a0,2),"little")
    def wait(self,check,timeout=4,confirm=False):
        # In the US field overlay, 0 indicates a closed window and 6
        # indicates a complete page. Never mash through an unknown prompt.
        start=self.core.frame
        while self.core.frame-start<timeout*250:
            self.core.run(24)
            win=self.window()
            if self.sync() and check() and win==0:
                self.core.run(40)
                self.sync()
                return True
            if confirm and win==6:self.key()
            elif confirm and timeout>=90:self.core.press("Circle",16)
        return False
    def action(self,label,keys,condition,*,confirm=False,timeout=4):
        self.key("Square")
        keys()
        if not self.wait(condition,timeout=timeout,confirm=confirm):
            self.pad("@failed-"+label)
            raise RuntimeError("Stopped at "+label)
        self.log(label,frame=self.core.frame)
    def start(self):
        self.core.steps("1200 Start 500 Start 720 Start 620 @title Up Circle 1080".split())
        if self.plan.o["opening"]:self.core.steps("@intro d1 800".split())
        self.core.steps("@welcome Circle 120".split())
        self.sync()
        assert self.room==72 and self.found==0
        assert self.core.api.audible()>0
        self.core.steps("R1 360 @tracker Start 280 @return".split())
        self.sync()
        assert self.room==72 and self.found==0
        self.log("boot",seal=self.plan.seal)

    def finish(self,heart=False):
        self.travel(contact("crater"))
        team=self.party
        self.key("Square")
        self.pick(2)
        self.pick()
        if heart:
            self.core.shot("report")
            self.pick()
            self.key()
            self.key()
        self.core.run(700)
        self.core.shot("final")
        self.key()
        self.core.run(1000)
        self.core.shot("safer")
        for i in range(2200):
            self.sync()
            if self.flag(st.OPTION["credits"]):break
            self.core.press("Circle",18)
            if i in (100,300,800):self.core.shot("combat-"+str(i))
        else:raise RuntimeError("No credits after the final battle")
        self.core.run(80)
        for page in range(50):
            self.sync()
            if self.room==72:break
            self.core.shot("credits-"+str(page))
            self.pick(1)
        self.core.run(300)
        self.sync()
        assert self.room==72
        self.complete(team)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('profile')
    args=parser.parse_args()
    folder=args.folder.resolve()
    p=generate(*parse_envelope(json.loads((folder/"seed.json").read_text())))
    if p.start!="Highwind" or p.o["remember_cursor"] or p.o["race"]:
        parser.error("Use a non-race Highwind start with default cursor.")
    core=Probe(folder,args.profile)
    try:
        route=Route(p,core)
        route.start()
        route.witness()
        core.shot("after")
    finally:core.close()


if __name__=="__main__":main()
