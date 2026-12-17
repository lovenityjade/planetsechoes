from psx.vm import Script, jump, u16, battle, party
from psx.title import icon_numbers
from psx.ff7.ff7text import decodeField

def test_labels_and_branch():
    text=[]
    code=Script(text).label('loop')
    with code.key(128):
        code.goto('open')
    code.goto('loop').label('open')
    code.ask(['One','Two'])
    with code.when(5,240,0,0):
        code.emit(battle(300))
    raw=code.build()
    assert raw[:10]==bytes.fromhex('31 8000 04 11 0500 13 0700')
    assert raw[-6:]==u16(6)+b'\x70\0'+u16(300)
    assert decodeField(text[0])=='{CHOICE}One\n{CHOICE}Two'
    assert jump(66,6,-782,8,0)==bytes.fromhex('60 4200 0600 f2fc 0800 00')
    assert party([0,1])==bytes.fromhex('ca0001fe')
    assert party([0])==bytes.fromhex('ca00fefe')

def test_icons():
    assert icon_numbers('0'*64)==[0]*5
    assert icon_numbers('f'*64)!=icon_numbers('1'*64)

