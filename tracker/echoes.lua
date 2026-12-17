-- FFVII US PS1 only. No RAM writes or network calls.
local offsets = {0x4f8, 0x4f9, 0x4fa, 0xbd4, 0xbde, 0xbe6, 0xbe7, 0xbe8, 0xbe9, 0xbea, 0xc6b, 0xfc7, 0xff4, 0xff6, 0xff7}
local source = debug.getinfo(1, "S").source
local dir = source:match("^@(.+[/\\])") or ""
local target = dir .. "live.json"
print("Planet's Echoes -> " .. target)
local frames = 0
while true do
    if frames == 0 and emu.getsystemid() == "PSX" then
        local bytes = {}
        for i, offset in ipairs(offsets) do
            bytes[i] = mainmemory.read_u8(0x9C6E4 + offset)
        end
        local file = assert(io.open(target, "w"))
        file:write("[", table.concat(bytes, ","), "]")
        file:close()
    end
    frames = (frames+1)%30
    emu.frameadvance()
end
