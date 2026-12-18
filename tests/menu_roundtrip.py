"""Compare live DuckStation VRAM across Triangle, Echoes and Start.

Run with the Highwind 2 Easy Sprint player disc produced by trials.py (10).
Use only a private profile, controller commands and read-only snapshots.
Screenshots alone can miss damage to tiles just outside the camera.
"""
import argparse,json,re,struct
from pathlib import Path
from compression import zstd
import numpy as np
from duck import ROOT,launch
from duck_walk import DuckPad
from engine.plan import generate
from engine.settings import parse_envelope
from gauntlet import snapshot
from overland import Walk
from psx.disc import Disc

def read_vram(profile):
    data=(profile/"duckstation/savestates/savestate_1.sav").read_bytes()
    pos=struct.unpack_from("<I",data,0xd4)[0]
    raw=zstd.decompress(data[pos:])
    tag=struct.pack("<I",8)+b"GPU-VRAM"
    # This version records the height before the 1024x512 array of words.
    off=raw.rindex(tag)+len(tag)
    assert raw[off:off+2]==struct.pack("<H",512)
    assert raw[off+2+1048576:].startswith(struct.pack("<I",15)+b"GPUTextureCache")
    return np.frombuffer(raw,dtype="<u2",count=512*1024,offset=off+2).reshape(512,1024)

def menu_roundtrip(w,profile,label):
    def capture(name):
        w.g.shot(label+"-"+name)
        snapshot(w.g.pad,profile)
        return read_vram(profile)
    room=w.room()
    checks=w.checked()
    before=capture("before")
    def verify(name):
        after=capture(name)
        different=before!=after
        # Omit both live framebuffers including menu overscan. Do not mask
        # any of the game's resident textures, palettes or atlas upload area.
        different[:480,:364]=False
        w.event(name,changed=int(different.sum()),tiles=int(different[:112,768:848].sum()),
                palette=int(different[255,768:].sum()))
        assert w.room()==room and w.checked()==checks
        assert not different.any(),f"unrestored VRAM after {label}/{name}"
    def enter():
        w.steps("Triangle 330 Up Up Circle 260 Circle 250")
        atlas=capture("map")
        assert np.any(atlas[:112,768:848]!=before[:112,768:848]),"Map did not open"
        return atlas
    w.steps("Triangle 330 @"+label+"-main Cross 410")
    verify("plain")
    enter()
    w.steps("Cross 70 Cross 250 Cross 430")
    verify("back")
    atlas=enter()
    w.steps("Square 230")
    local=capture("local")
    assert np.any(local[:112,768:848]!=atlas[:112,768:848]),"Map did not change"
    w.steps("R2 60 @"+label+"-zoom Start 440")
    verify("start")
    w.g.run(180)
    verify("settled")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder",type=Path)
    ap.add_argument("profile")
    ap.add_argument("--speed",type=float,default=2)
    ap.add_argument("--renderer",choices=("Software","Vulkan"),default="Software")
    ap.add_argument("--visit",choices=("kalm","cosmo","gongaga","mine","fort","crater","tower"))
    opt=ap.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]+",opt.profile):ap.error("Invalid profile")
    base=opt.folder.resolve()
    profile=ROOT/".tmp"/"duck"/opt.profile
    if profile.exists():raise FileExistsError(profile)
    if json.loads((base/"disc.json").read_text()).get("debug_navigation"):
        ap.error("Use the player version")
    plan=generate(*parse_envelope(json.loads((base/"seed.json").read_text())))
    assert plan.start=="Highwind" and plan.o["map_tracker"] and plan.o["minimap"]
    assert not plan.o["remember_cursor"] and not plan.o["no_saving"]
    with Disc(ROOT/".tmp/pristine/ff7-3.bin") as disc:
        with launch(next(base.glob("*.cue")),slug=opt.profile,speed=opt.speed,renderer=opt.renderer) as pad:
            core=DuckPad(pad,profile,opt.speed)
            w=Walk(core,plan,disc,True)
            try:
                w.start()
                core.run(110)
                menu_roundtrip(w,profile,"deck")
                if opt.visit:
                    w.pilot()
                    w.fly(opt.visit)
                    core.run(180)
                    menu_roundtrip(w,profile,opt.visit)
                w.event("complete",seal=plan.seal,renderer=opt.renderer)
            except Exception:
                core.shot("stopped")
                raise
if __name__=="__main__":main()
