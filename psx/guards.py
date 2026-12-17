"""Keep optional super-boss mechanics compatible with early / restricted slots.

All offsets below are relative to AI records in the verified US release.
No AI program or model is shipped here.
"""
import struct

def adjust(scenes,o):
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
    # commands. Include a basic attack in the same test, leaving the threshold,
    # countdown, counter and all the original sources of vulnerability intact.
    base=table+diamond_pos
    hook=base+struct.unpack_from("<H",scene,base+14)[0]
    extra=bytes.fromhex("01002060014051")  # last command == Attack, OR
    if scene[hook+0x38:hook+0x3f]!=bytes.fromhex("01002060144051") or scene[hook+0x74]!=0x73:
        raise ValueError("Diamond command condition mismatch")
    # One alignment byte before Ruby. Only branches to the final return move.
    if scene[-8:]!=b"\xff"*8:raise ValueError("Enemy AI block full")
    for offset in (0x46,0x6b):
        index=hook+offset
        if scene[index:index+3]!=bytes.fromhex("707400"):raise ValueError("Unexpected Diamond branch")
        scene[index+1]+=len(extra)
    scene[pos+8:]=scene[pos:-8]
    scene[hook+0x3f:pos+8]=extra+scene[hook+0x3f:pos]+b"\xff"
    struct.pack_into("<H",scene,table+2,ruby_pos+8)
