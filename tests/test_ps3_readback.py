from hashlib import sha256

import pytest
from ps3.verify_readback import verify
from psx.base import make_cue


def test_console_evidence(tmp_path):
    track = tmp_path / "Planets-Echoes-AABBCCDD.bin"
    track.write_bytes(bytes(2352))
    sheet = make_cue(track)
    proof = "AABBCCDD SHA-256 " + sha256(track.read_bytes()).hexdigest()
    built = "Built " + proof
    read = "Readback " + proof
    log = tmp_path / "compile.log"
    for lines in ([built], [read], [read, built], [built, read, built],
                  [built, read[:-1]], [built, read.replace("AA", "BB")],
                  [built, read, read + "0"]):
        log.write_text("\n".join(lines))
        with pytest.raises(ValueError):
            verify(track, log)
    log.write_text(f"Progress publish 99\n{built}\n{read}\n")
    assert verify(track, log) == 1
    sheet.write_text("wrong")
    with pytest.raises(ValueError, match="CUE"):
        verify(track, log)
    make_cue(track)
    track.write_bytes(bytes(2351))
    with pytest.raises(ValueError, match="BIN"):
        verify(track, log)
