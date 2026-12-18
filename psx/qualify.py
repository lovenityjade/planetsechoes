"""Exercise all preset pairs on a disposable, authenticated CD. No emulator claims."""
from pathlib import Path
import argparse,json,shutil,sys,tempfile,time
from engine.plan import generate
from engine.settings import DIFFICULTIES,LENGTHS,DEFAULTS,preset,canonical,typed
from engine.catalog import FIELDS
from engine.data import AREAS,HEROES
from engine.goals import GOALS
from .merge import identify_inputs,merge
from .disc import Disc,sha,check_sectors,LIMIT
from .build import edit

def tests(seed,extended=False,landings=False):
    for level in DIFFICULTIES:
        for length in LENGTHS:
            yield level+" / "+length,preset(level,length)
    if extended:
        for k in GOALS:yield "objective "+k,dict(goals=[k])
        yield "iron",dict(dungeon_layout="Compact",permadeath=True,last_standing=True,ironman=True,no_saving=True)
        yield "limits",dict(random_limits=True,maximum_knowledge=True,character_stats=True,exp=0,ap=0,gil=0)
        yield "chaos",dict(stat_variance=60,enemy_hp=500,boss_hp=500,weaknesses=True,
             resistances=True,status_immunities=True,drops=True,steals=True,morphs=True,
             materia_slots=True,materia_growth=True,random_mp=True,shopsanity="Expensive",
             limited_stock=True,random_shops=True,character_stats=True,random_music=True)
        yield "secrets",dict(avalanche=True,turks=True,sephiroth=True,sapphire=True,red_army=True,
             silver=True,test_zero=True,chair=True,excalibur=True,entrances="Decoupled",logic="Glitch")
        yield "prayers",dict(showdown=True,zack_prayer=True,reward="Black Materia",goals=["hybrid"])
        yield "race",dict(mystery=True,race=True,spoilers="Full")
        yield "24 reports",dict(goals=[k for k in GOALS if k!="heart"],required=24,reward="Black Materia")
        yield "blind",dict(map_tracker=False,character_tracker=False,boss_tracker=False,minimap=False)
        yield "20 report race",dict(goals=[k for k in GOALS if k!="heart"],required=20,race=True,
             shopsanity="Extorsion",gil=0,key_shops=True,character_shops=True,
             random_shops=True,limited_stock=True,character_gating=True,progressive_vehicles=True,
             entrances="All",battle_square=True,safe=True,piano=True,dig=True,password=True,
             rocket_code=True,keycards="Separate",random_start=True)
        yield "custom tournament",dict(mystery=True,weights={"shopsanity":{"Cheap":3,"Free":2}},
             goals=["reports","visits","vehicles","roster","checks"],random_goals=True,goal_count=4,required=2,
             spoilers="Partial",reveal=40,spoiler_types=["key","entrance"],playthrough=True,spheres=True,
             entrances="By type",mix_groups=True,fixed_entrances=["kalm"],keep_final=False,safe_start=False,
             logic="Glitch",tricks=["Forest skip"],cosmetic_seed="Tournament 7",random_music=True,palettes=True)
        yield "native dates",dict(date=True,legends=True,breeding=True,outfits=True,fort_rewards=True,
             skip_naming=False,opening=False,bike=False,ending=False,auto_save=True,chest_counter=False,
             always_run=True,fast_field=True,fast_world=True,highwind_speed="4x",auto_sort=True,
             remember_cursor=True,encounters="On",frequency=250,skip_fanfare=True,no_intro=True)
        yield "first recruits",dict(start="Random",start_area="kalm",party_size=2,start_count=2,
             recruitment="Locations",recruitment_level="Original",random_characters=False,
             excluded_characters=["Cid"],starting_equipment="None",permanent_party=True,
             phs_anywhere=False,save_anywhere=False,level_cap=25,exp_split="Divide",
             plando={"items":{"kalm.ground.335":"Ultima Weapon"}},exclude_checks=["kalm.chest.330"])
        yield "recruit copies",dict(recruitment="Chests",duplicates="Recruit copies",starting_equipment="Random",
             recruitment_level="Highest",restricted_characters=["Yuffie","Cid"],empty_chests=True,gil_chests=True,
             healing_items=True,progressive_items=True,auto_save=False,exclude=["cliff"],no_escape=True,tonberries=True,
             monster_box=50,boss_box=50,scaling="Hybrid",scale_bias=5)
        yield "combat kit",dict(enemy_skills=True,skill_locations=True,summons=True,banned_materia=["Exit"],
             no_duplication=True,progressive_materia=True,materia_level="Very Slow",random_limits=True,
             maximum_knowledge=True,summon_length="Short",limit_length="Skip",break_damage=True,break_hp=True,
             show_cap=True,show_hp=True,rare_steal=100,steal_rate="Guaranteed",reroll_battle=True,
             boss_rewards="Guaranteed",fixes="Custom",custom_fixes=["Magic Defense","Damage","W-Item"])
        yield "hybrid shops",dict(goals=["hybrid"],hybrid_checks=61,hybrid_bosses=11,hybrid_roster=6,
             random_shops=True,preserve_shop=True,unique_shops=True,exclude_ultimates=True,
             sell_price="12.5",healing_shop=True,starting_gil=0,shopsanity="Free",steal_rate="Improved",
             boss_rewards="Random",scaling="Player",tax=25)
        yield "quiet towns",dict(goals=["visits"],targets={"visits":3},include=["kalm","farm","mine","fort","cosmo","junon"],
             recruitment="Chests",excluded_characters=["Tifa","Yuffie","Cid","Cait Sith","Vincent","Barret"],
             hints=False,rumors=False,pacifist=True,no_shops=True,no_selling=True,no_inns=True,minigames="None")
        yield "last chair",dict(chair_only=True,solo=True,no_equipment=True,no_summons=True,no_limits=True,
             no_magic=True,no_items=True,glass_cannon=True,no_healing=True,no_inns=True,
             fixes="Vanilla",scaling="Vanilla",goals=["shards"],equipment="Vanilla tier")
        yield "one hit",dict(one_hp=True,lava=True,price_of_life=True,frogs=True,all_weapons=True,
             turks_everywhere=True,no_materia=True,goals=["checks"],all_checks=True)
        yield "materia addict",dict(materia_addict=True,no_items=True,summon_length="Skip",limit_length="Short",
             recruitment_level="Random",materia_level="Never Level",random_mp=True,level_cap=15)
    if landings:
        for i,(key,area) in enumerate(AREAS.items()):
            yield "landing "+key,dict(start_area=key,inventory={k:1 for k in area.needs},keycards="Separate",
                 start=HEROES[i%len(HEROES)],start_count=1+i%3,legends=True,
                 entrances=("Towns","Dungeons")[i%2],fixed_entrances=[key],minigames="Required",
                 highwind_speed=("2x","3x")[i%2],sell_price=("0","25","100")[i%3],
                 goals=["games","roster","weapons"],required=2)

def coverage(configurations):
    """Measure actual control variation independently from generation success."""
    controls=set()
    selections=set()
    for raw in configurations:
        options=typed(raw)
        controls.update(key for key,value in options.items() if value!=DEFAULTS[key])
        selections.update((k,v) for k,v in options.items() if FIELDS[k]["kind"]=="choice")
    values={(key,item) for key,f in FIELDS.items() if f["kind"]=="choice" for item in f["options"]}
    return dict(controls=len(controls),total_controls=len(DEFAULTS),choices=len(selections),total_choices=len(values),
                missing=sorted(set(DEFAULTS)-controls),missing_choices=sorted(values-selections))

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed",default="Planet 7")
    cli.add_argument("--extended",action="store_true")
    cli.add_argument("--landings",action="store_true",help="Also build a seed starting in every area")
    cli.add_argument("--match",default="")
    cli.add_argument("disc",type=Path,nargs=3)
    args=cli.parse_args()
    paths=identify_inputs(args.disc)
    fails=0
    successful=[]
    with tempfile.TemporaryDirectory(dir=".tmp") as folder:
        source=Path(folder)/"base.bin"
        merge(paths,source)
        for label,options in tests(args.seed,args.extended,args.landings):
            if args.match.lower() not in label.lower():continue
            start=time.monotonic()
            record=dict(name=label)
            destination=Path(folder)/"seed.bin"
            try:
                p=generate(args.seed,options)
                shutil.copyfile(source,destination)
                with Disc(destination,scratch=True) as d:record.update(edit(d,p))
                assert record["sectors"]<=LIMIT
                assert not check_sectors(destination)
                record.update(sha256=sha(destination),ok=True)
                successful.append(options)
            except Exception as exc:
                record.update(ok=False,error=str(exc))
                fails+=1
            finally:
                destination.unlink(missing_ok=True)
            record["seconds"]=round(time.monotonic()-start,3)
            print(canonical(record),flush=True)
    print(canonical(dict(passed=len(successful),failed=fails,**coverage(successful))),file=sys.stderr)
    sys.exit(int(bool(fails or not successful)))

if __name__=="__main__":main()
