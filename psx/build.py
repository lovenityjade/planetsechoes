"""Private, reproducible three-disc build. Writes to a brand-new directory."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile
from engine.data import VERSION, BOSSES
from engine.plan import generate
from engine.settings import parse_flags,parse_envelope,envelope,canonical
from . import combat,party,shops,title,world,state,battle,equipment,legends
from .archive import Kernel,Scenes
from .base import make_cue
from .disc import Disc,LIMIT,RAW,check_sectors,sha,track_size
from .merge import identify_inputs,merge

def edit(d,p,progress=lambda stage,n:None,save_maps=None,*,debug_navigation=False):
    """All writes are to a private scratch copy created by merge()."""
    if not d.scratch:raise ValueError("Expected a new private track")
    icons=title.apply(d,p.digest)
    from . import card
    card.apply(d,p)
    if p.o["sephiroth"]:title.extended_roster(d)
    progress("party",.24)
    kernel=Kernel(d.read("INIT/KERNEL.BIN"))
    scenes=Scenes(d.read("BATTLE/SCENE.BIN"))
    if len(kernel.parts)!=27 or len(scenes.entries)!=256:raise ValueError("Unexpected game revision")
    equipment.edit(kernel,p.o)
    if p.o["chair"]:equipment.install_chair(d)
    legends.install(d,kernel,scenes,p.o)
    combat.edit_equipment(kernel,p.o,p.digest)
    equipment.bare_start(kernel,p.o)
    equipment.prevent_empty_returns(d,p.o)
    party.initial(kernel,p)
    p.references=battle.references(scenes)
    combat.edit_enemies(scenes,p.o|{"boss_hp":100,"enemy_hp":100},p.digest,[*BOSSES,924])
    from . import guards
    guards.adjust(scenes,p.o)
    progress("battles",.28)
    d.replace("BATTLE/SCENE.BIN",scenes.build(kernel),pad=255)
    d.replace("INIT/KERNEL.BIN",kernel.build())
    battle.apply(d,p)
    progress("shops",.33)
    vendors=shops.apply(d,p)
    info=world.apply(d,p,save_maps=save_maps,debug_navigation=debug_navigation,progress=lambda x:progress(
        "rooms" if sys.platform=="ps3" and p.o["dungeon_layout"]=="Original" and .30<=x<.42 else
        "world" if x<.42 else "atlas" if x<.70 else "routes",.35+.43*x))
    if debug_navigation:info["debug_navigation"]=True
    info.update(vendors=len(vendors),checks=len(p.checks),icons=icons,hash=p.seal,version=VERSION)
    progress("parity",.79)
    info["modified"]=d.finish()
    return info

def package(directory,output,progress=lambda stage,n:None):
    """A single private download including cue sheet and optional sidecars."""
    directory=Path(directory)
    report=directory/"disc.json"
    if report.exists():
        info=json.loads(report.read_text())
        if info.get("debug_navigation") or info.get("diagnostic"):
            raise ValueError("Diagnostic builds cannot be distributed")
    track=next(directory.glob("*.bin"))
    expected=track.stat().st_size
    with zipfile.ZipFile(output,"x",allowZip64=True) as z:
        for path in sorted(directory.iterdir()):
            allowed=path.suffix in (".bin",".cue",".json") or path.name in ("playthrough.txt","spheres.txt")
            if not allowed or path.is_symlink() or not path.is_file():raise ValueError("Unrecognized build output")
            meta=zipfile.ZipInfo(path.name,(1997,1,31,0,0,0))
            meta.external_attr=0o600<<16
            with path.open("rb") as src,z.open(meta,"w") as dst:
                while block:=src.read(4*1024**2):
                    dst.write(block)
                    if path==track:progress("package",.95+.04*src.tell()/expected)
    with zipfile.ZipFile(output) as z:
        if z.getinfo(track.name).file_size!=expected:raise ValueError("Corrupt download package")

def build(paths,out,seed,settings,progress=lambda stage,n:None,*,debug_navigation=False):
    """Public Python entry point. The original tracks are always opened read-only."""
    p=generate(seed,settings)
    return _build_plan(paths,out,p,settings,progress,debug_navigation=debug_navigation)

def _build_plan(paths,out,p,settings,progress,*,debug_navigation=False):
    """Shared writer for locally generated plans and verified offline recipes."""
    out=Path(out)
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    def save(filename,obj):
        (out/filename).write_text(canonical(obj)+"\n",encoding="utf-8")
    try:
        progress("identify",.01)
        ordered=identify_inputs(paths)
        progress("merge",.09)
        target=out/f"Planets-Echoes-{p.seal}.bin"
        merge(ordered,target,lambda x:progress("merge",.09+.14*x))
        with Disc(target,scratch=True) as d:report=edit(d,p,progress,lambda maps:save("maps.json",maps),debug_navigation=debug_navigation)
        if track_size(target)!=report["sectors"]*RAW or report["sectors"]>LIMIT:
            raise ValueError("Output would not fit one CD")
        progress("verify",.80)
        if check_sectors(target,lambda x:progress("verify",.80+.12*x)):
            raise ValueError("XA sector verification failed")
        with Disc(target) as d:
            if not d.read("SYSTEM.CNF").startswith(b"BOOT = cdrom:\\SCUS_941.63;1"):raise ValueError("Wrong boot file")
            if any(e.lba+e.n>d.count for e in d.files.values()):raise ValueError("Out-of-range file")
        report["sha256"]=sha(target)
        make_cue(target)
        save("disc.json",report)
        save("tracker.json",p.manifest()|{"abi":state.abi(p)})
        if not p.o["race"]:save("seed.json",envelope(p.seed,settings))
        if log:=p.spoiler():
            from engine.walkthrough import texts
            save("spoiler.json",log)
            for name,content in texts(log):(out/name).write_text(content,encoding="utf-8")
        progress("verified",.95)
        return report
    except BaseException:
        shutil.rmtree(out,ignore_errors=True)
        raise

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("disc",type=Path,nargs=3)
    cli.add_argument("--seed",default=None)
    group=cli.add_mutually_exclusive_group()
    group.add_argument("--configuration",type=Path,help="Tournament JSON or settings object")
    group.add_argument("--flags",help="PE2 flag string")
    group.add_argument("--options",type=json.loads,default={})
    cli.add_argument("-o","--output",type=Path,required=True,help="New directory, outside all public roots")
    cli.add_argument("--zip",action="store_true")
    cli.add_argument("--debug-navigation",action="store_true",help="Private field-test controls, cannot be packaged")
    args=cli.parse_args()
    if args.zip and args.debug_navigation:cli.error("Cannot package diagnostic navigation")
    seed,settings=args.seed,args.options
    if args.configuration:
        settings=json.loads(args.configuration.read_text(encoding="utf-8"))
        if "format" in settings:
            default,settings=parse_envelope(settings)
            seed=seed or default
    if args.flags:settings=parse_flags(args.flags)
    if not seed:cli.error("Specify a seed or use a tournament file")
    os.umask(0o077)
    previous=""
    def progress(stage,ratio):
        nonlocal previous
        if previous!=stage:print(f"{ratio:4.0%}  {stage}",file=sys.stderr,flush=True)
        previous=stage
    info=build(args.disc,args.output,seed,settings,progress,debug_navigation=args.debug_navigation)
    if args.zip:package(args.output,args.output.with_name(args.output.name+".zip"),progress)
    print(canonical(info))

if __name__=="__main__":main()
