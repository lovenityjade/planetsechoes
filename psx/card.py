"""PS1 memory-card names, dedicated slot and one-use Ironman suspends."""
from .ff7.ff7text import encode
from .native import MODULES,payload,symbol
from .title import BASE,MENU,jump,words

def filename(digest,n):
    if not 1<=n<=15:raise ValueError("Invalid card file number")
    return ("BAPE"+digest[:12].upper()+f"-{n:02}").encode("ascii")

def configuration(p):
    o=p.o
    title="Suspend  -  File 15" if o["ironman"] else "Auto Save  -  File 15"
    return (bytes([o["ironman"],not (o["ironman"] or o["no_saving"]),o["no_saving"],0])+b"PE01"+
            bytes.fromhex(p.digest[:40])+bytes(4)+encode(title,True,False).ljust(48,b"\xff")+
            encode("Do not remove memory card 1.",True,False))

def apply(d,p):
    def patch(at,data,expected=None):
        d.patch(MENU,at,data,expect=bytes(len(data)) if expected is None else expected)
    for n in range(1,16):
        patch(0x50+(15-n)*20,filename(p.digest,n),f"BASCUS-94163FF7-S{n:02}".encode("ascii"))
        suffix=p.digest[:4].upper()+f"{n:02}"
        if n==15:
            if p.o["ironman"]:suffix="PAUSE1"
            elif not p.o["no_saving"]:suffix="AUTO15"
        def wide(s):return "".join(chr(ord(c)+0xfee0) for c in s).encode("shift_jis")
        patch(0x19c+(15-n)*36,wide("PE7/"+suffix),wide(f"FF7/SAVE{n:02}"))
    patch(MODULES["card"][0]-BASE,payload("card"))
    patch(0x16800,configuration(p))
    for pos,old,func in ((0x1830,0x801d06b0,"frame"),(0x1520,0x801d2a34,"manual"),
                         (0x47f4,0x801d1c2c,"list"),(0x36c4,0x801d1d40,"preview"),
                         (0x4954,0x801d1f40,"resume")):
        patch(pos,words(jump(symbol("card",func),True)),words(jump(old,True)))
    # The original deletes and recreates the file before writing it. Bypass
    # that sequence after the save data, CRC and icon are constructed.
    patch(0x2908,words(jump(symbol("card","entry"),True),0x02602021,jump(BASE+0x2a14),0),
          words(0x00008821,0x2412ffff,0x02602021,jump(0x80042b20,True)))

    if p.o["ironman"] and not p.o["no_saving"]:
        # The field transfers control with the normal end-of-run opcode.
        # Only a successful suspend has result 1. Branch to the main loop's
        # reset path in that case and leave the defeat screen intact otherwise.
        d.patch("SCUS_941.63",0x1274c-0xf800,
            words(0x10640003,0x3402000a,0x1462fdb9,0,0x90c8d46b,0x34090001,0x15090003,0),
            expect=words(0x10640009,0x3402000a,0x1462fdb9,0,0x10640005,0,0x1462fd99,0))
