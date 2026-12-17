from .fields import Field
from .vm import Script, setb, setw, bit, add, jump, party, wait, item, materia, battle

def apply(disc,settings,seed):
    start=Field(disc,'MD1STIN')
    start.ev.extras=[]
    s=Script(start.text)
    n=s.string("Midgar")
    init=bytes([0x43,n,0x71,1,0x33,1,0x4a,1])
    s.emit(wait(5),party([0]),0xcd,1,0,0xcf,0,0x3f,bit(1,69,0),jump(72,-369,-3911,14,100))
    start.actor(0,init,s.build())
    start.actor(1,bytes.fromhex('a100a000a50000470e286b36011900b30080'))
    start.write()
    deck=Field(disc,'FSHIP_25')
    deck.ev.extras=[deck.ev.extras[0]]
    s=Script(deck.text)
    n=s.string('Highwind')
    init=bytes([0x43,n,0x71,1,0xd2,1,0x33,0,0x4a,0,0xf0,0])
    s.emit(wait(25)).message("Welcome to Planet's Echoes!\nPress Square to plan a flight.")
    s.label('wait').emit(wait(1))
    with s.key(128):s.goto('board')
    s.goto('wait').label('board').emit(0x33,1)
    s.ask(['Return to deck','Open a chest','Recruit Barret','Battle','Save'],title='Highwind')
    with s.when(5,240,0,2):s.emit(item(0,5)).message('Found 5 Potions!')
    with s.when(5,240,0,3):s.emit(0xcd,1,1,0xc8,1).message('Barret joined!')
    with s.when(5,240,0,4):s.emit(battle(301))
    with s.when(5,240,0,5):s.emit(0x49,0,14,0)
    s.emit(0x33,0).goto('wait')
    deck.actor(0,init,s.build())
    for i in range(6,14):deck.actor(i,deck.initial(i))
    for i in (14,15,16):
        msg=Script(deck.text).message('Our next stop is Kalm.')
        deck.actor(i,deck.initial(i),talk=msg.build())
    deck.write()

