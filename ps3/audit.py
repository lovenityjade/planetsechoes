"""Independent readback of a private PS3 profile. No network requests."""
import json
from hashlib import sha256
from pathlib import Path
import struct
import sys

from engine.patch import compile_patch
from engine.quality import verify
from psx import ledger, shops
from psx.compress import unpack
from psx.disc import Disc, check_sectors
from .profile import ROOT, scenario, marker, CODE, TEXT, patterns


def audit(directory, number, quota, price, mix):
    settings = dict(hints=False, targets=dict(shards=quota), shopsanity=price, random_shops=mix)
    envelope = dict(format="planets-echoes/2", version="0.2.0", seed=f"PS3-{number:08d}", settings=settings)
    receipt = compile_patch(envelope)
    digest = json.loads(receipt)["plan_sha256"]
    ident = sha256(f"Planet's Echoes/PS3/v1/{digest}".encode()).digest()
    seal = ident.hex().upper()[:8]
    path = directory / f"Planets-Echoes-{seal}.bin"
    assert path.name in path.with_suffix(".cue").read_text()
    assert not check_sectors(path)
    plan, rows = scenario()
    order = list(range(len(rows)))
    state = int.from_bytes(ident[4:8], "big") | 1
    for i, row in enumerate(rows):
        pool = [j for j in range(i + 1) if rows[j][:2] == row[:2]]
        state ^= (state << 13) & 0xffffffff
        state ^= state >> 17
        state ^= (state << 5) & 0xffffffff
        j = pool[state % len(pool)]
        order[i], order[j] = order[j], order[i]
    seen = set()
    with Disc(ROOT / "scenario" / f"Planets-Echoes-{plan.seal}.bin") as base, Disc(path) as out:
        for name, entry in base.files.items():
            if not name.startswith("/FIELD/") or not name.endswith(".DAT") or entry.lba < 55266:
                continue
            raw = unpack(base.read(name))
            if not any(tag in raw for tag in patterns(plan)):
                continue
            actual = unpack(out.read(name))
            assert len(actual) == len(raw) and not any(tag in actual for tag in patterns(plan))
            if name.endswith("/BUGIN1A.DAT"):
                assert b"\x19\x40\x60\0" + bytes([quota, 0, 3]) in actual
            for i, index in enumerate(order):
                pos = raw.find(marker(i, 0))
                if pos < 0:
                    continue
                assert i not in seen
                seen.add(i)
                _, _, code, refs, texts = rows[index]
                code = bytearray(code)
                for part, offset in enumerate(refs):
                    code[offset] = raw[pos + 7 + part]
                    txt = raw.index(marker(i, part + 1))
                    assert actual[txt:txt+TEXT] == texts[part].ljust(TEXT, b"\0")
                assert actual[pos:pos+CODE] == code
        assert len(seen) == len(rows)
        lba, size = struct.unpack_from("<II",out.read("SCUS_941.63"),0x39760+9*8)
        with path.open("rb") as f:
            f.seek(2352*lba)
            tracker = b"".join(f.read(2352)[24:2072] for _ in range((size+2047)//2048))[ledger.DATA:]
        offset = struct.unpack_from("<H",tracker,26)[0]
        assert struct.unpack_from("<H",tracker,offset+14)[0] == quota
        stock = out.read(shops.PATH)
        if price != "Vanilla":
            low, high = shops.PRICES[price]
            for table, count in [(shops.PRICE,320),(shops.MAT,96)]:
                assert all(low <= v <= high for v in struct.unpack_from(f"<{count}I",stock,table))
    plan.rewards.update({c.id:plan.rewards[plan.checks[order[i]].id] for i,c in enumerate(plan.checks)})
    plan.o["targets"]["shards"] = quota
    print(seal, len(json.dumps(envelope,separators=(",",":")).encode()), len(receipt), len(seen), verify(plan))


if __name__ == "__main__":
    folder, seed, shards, tier, shuffle = sys.argv[1:]
    audit(Path(folder), int(seed), int(shards), tier, bool(int(shuffle)))
