"""Keep optional super-boss mechanics compatible with early / restricted slots.

All offsets below are relative to AI records in the verified US release.
No AI program or model is shipped here.
"""
import struct

def protect_last_fighter(scene,actor,attack):
    """Don't take the last available party member out of the command queue.

    Extend the AI record at its tail. Only its first (three-byte) instruction
    is moved. Every existing relative branch still targets the same offset.
    """
    table=0xe80
    starts=list(struct.unpack_from("<3H",scene,table))
    base=starts[actor]
    turn=struct.unpack_from("<H",scene,table+base+2)[0]
    pc=table+base+turn
    first=scene[pc:pc+3]
    if first not in (bytes.fromhex("104001"),bytes.fromhex("026020")):
        raise ValueError("Unexpected prison AI prologue")
    end=min([table+i for i in starts if base<i<65535]+[len(scene.rstrip(b"\xff"))])
    if end<pc+3:raise ValueError("Unexpected actor AI boundary")
    dest=end-pc
    # Count opponents with Imprisoned clear. With 2+ targets the displaced
    # instruction resumes the stock attack script, including captures.
    count=bytes.fromhex("02a020 001f40 80 6000 40 83 6002 45")
    # Set target to one available opponent and use the actor's normal attack.
    normal=bytes.fromhex("127020 02a020 001f40 80 6000 40 82 90 6020 61")+struct.pack("<H",attack)+b"\x92\x73"
    extra=(count+b"\x70"+struct.pack("<H",dest+len(count)+3+len(normal))+normal+
           first+bytes.fromhex("720300"))
    if len(extra)&1:extra+=b"\xff"
    if scene[-len(extra):]!=b"\xff"*len(extra):raise ValueError("No space for last survivor AI")
    scene[pc:pc+3]=b"\x72"+struct.pack("<H",dest)
    scene[end+len(extra):]=scene[end:-len(extra)]
    scene[end:end+len(extra)]=extra
    for i,off in enumerate(starts):
        if base<off<65535:struct.pack_into("<H",scene,table+2*i,off+len(extra))

def adjust(scenes,o):
    for n,actor,attack in ((412,0,0x15c),(480,0,0x142),(780,1,0x2ee),(780,2,0x2ea)):
        protect_last_fighter(scenes.entries[n//4],actor,attack)
    # Ultimate Weapon's final appearance expects previous pursuit battles to
    # have populated three story bytes. In exploration each copy is independent.
    # Use the scene HP, jump to the ordinary turn and retain Shadow Flare.
    ultimate=scenes.entries[287//4]
    script=0xe80+struct.unpack_from("<H",ultimate,0xe84)[0]
    init,main,_,death=struct.unpack_from("<4H",ultimate,script)
    if (init,main,death)!=(32,97,355) or ultimate[script+main+0xc9:script+main+0xcc]!=b"\x11\x60\x00":
        raise ValueError("Unexpected Weapon pursuit script")
    ultimate[script+init]=0x73
    ultimate[script+main:script+main+3]=bytes.fromhex("72c900")
    ultimate[script+death+16]=0x73
    # This mode cannot assume that a particular ranged weapon or spell was
    # found. Keep each enemy on its original platform, remove the row lock.
    for n in (287,460,461):
        data=scenes.entries[n//4]
        row=0x118+96*(n%4)+8
        if struct.unpack_from("<H",data,row)[0]!=16:raise ValueError("Unexpected flight row")
        struct.pack_into("<H",data,row,1)
    # Gunner and Bottomswell set row 16 again in their opening scripts.
    # Safer's flight, by contrast, is temporary and remains unchanged.
    for n,relative in ((460,0x36),(461,0x213),(480,0x86)):
        data=scenes.entries[n//4]
        move=0xe80+relative
        if data[move:move+7]!=bytes.fromhex("11704280601090"):raise ValueError("Unexpected AI row")
        data[move+5]=1
    # The standalone vanilla option retains normal WEAPON strategies unless the
    # player has removed the tools they depend on or made deaths permanent.
    scaled=o.get("scaling","Location")!="Vanilla"
    restricted=any(o.get(k) for k in ("no_materia","no_magic","no_summons","no_limits","no_items","materia_addict","banned_materia"))
    ruby=scaled or restricted or o.get("permadeath") or o.get("solo")
    if not ruby:return
    scene=scenes.entries[980//4]
    table=0xe80
    diamond_pos,ruby_pos,unused=struct.unpack_from("<3H",scene,table)
    if (diamond_pos,ruby_pos,unused)!=(6,542,65535):raise ValueError("Unexpected WEAPON AI layout")
    pos=table+ruby_pos
    # Keep the two arms and the normal transition into the vulnerable phase.
    # Make the three initial solo tests accept two or three survivors as well.
    # This avoids forcing teammates out of play before the first opening.
    for offset,value in ((0x6b3,3),(0x709,4),(0x813,3)):
        index=pos+offset
        original=bytes.fromhex("02a02083600245" if value==4 else "02a02083600144")
        if scene[index:index+7]!=original:raise ValueError("Ruby phase condition mismatch")
        scene[index+5]=value
    if not (scaled or restricted):return
    # Diamond's pre-action hook normally only exposes its core on certain
    # commands. Multi-hit and all-target materia replace Attack in the
    # command bar. Count their distinct IDs as well. Leave the threshold,
    # countdown, counters and original ways to expose the core intact.
    base=table+diamond_pos
    hook=base+struct.unpack_from("<H",scene,base+14)[0]
    # Attack, Slash-All, 2x-Cut, Flash and 4x-Cut from the US kernel.
    extra=b"".join(bytes((1,0,32,96,cmd,64,81)) for cmd in (1,24,25,26,27))
    shift=(len(extra)+1)&~1
    if scene[hook+0x38:hook+0x3f]!=bytes.fromhex("01002060144051") or scene[hook+0x74]!=0x73:
        raise ValueError("Diamond command condition mismatch")
    # Ruby's branches are relative to its own program. Keep that program
    # word-aligned and move only the two affected Diamond branch targets.
    if scene[-shift:]!=b"\xff"*shift:raise ValueError("Enemy AI block full")
    for offset in (0x46,0x6b):
        index=hook+offset
        if scene[index:index+3]!=bytes.fromhex("707400"):raise ValueError("Unexpected Diamond branch")
        struct.pack_into("<H",scene,index+1,0x74+len(extra))
    scene[pos+shift:]=scene[pos:-shift]
    scene[hook+0x3f:pos+shift]=extra+scene[hook+0x3f:pos]+b"\xff"*(shift-len(extra))
    struct.pack_into("<H",scene,table+2,ruby_pos+shift)
