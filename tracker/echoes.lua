-- Planet's Echoes only. Read the same five ranges as native/companion.c.
local source=debug.getinfo(1, "S").source
local target=(source:match("^@(.+[/\\])") or "").."live.log"
local ranges={{0x4f8,3},{0xbe4,8},{0xd04,118},{0xe64,64},{0xd8c,2}}
local base=0x9c6e4
local function get(i) return mainmemory.read_u8(base+i) end
local frames=0
print("Planet's Echoes > "..target)
while true do
    if frames==0 and emu.getsystemid()=="PSX" and get(0xd74)==80 and get(0xd75)==69 then
        local parts,check={},0
        for _,range in ipairs(ranges) do
            for j=0,range[2]-1 do
                local x=get(range[1]+j)
                parts[#parts+1]=string.format("%02X",x)
                check=(check*33+x)%65536
            end
        end
        local f=assert(io.open(target,"w"))
        f:write("PE2|",table.concat(parts),string.format("|%04X\n",check))
        f:close()
    end
    frames=(frames+1)%30
    emu.frameadvance()
end

