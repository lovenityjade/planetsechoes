"""Exercise F1 retries without an emulator or private media."""
import pytest
import gauntlet

def test_wait_for_memory_card_and_retry_a_missed_press(tmp_path,monkeypatch):
    log=tmp_path/"run.log"
    save=tmp_path/"duckstation/savestates/savestate_1.sav"
    save.parent.mkdir(parents=True)
    save.write_bytes(b"old")
    monkeypatch.setattr(gauntlet,"read_state",lambda p:p.read_bytes())
    monkeypatch.setattr(gauntlet,"wait",lambda duration:None)
    presses=[]
    def pad(key):
        presses.append(key)
        assert key.startswith("F1:")
        if len(presses) in (1,2,4):
            with log.open("ab") as f:
                f.write(b"Cannot save state while memory card is being saved\n")
                f.write(b"Writing memory card sector\n"*128)
        if len(presses)==5:
            import os
            timestamp=save.stat().st_mtime_ns+10**9
            save.write_bytes(b"new")
            os.utime(save,ns=(timestamp,timestamp))
    assert gauntlet.snapshot(pad,tmp_path)==b"new"
    assert len(presses)==5

def test_no_stale_read_or_unbounded_retries(tmp_path,monkeypatch):
    log=tmp_path/"run.log"
    log.write_bytes(b"Cannot save state while memory card is being saved")
    monkeypatch.setattr(gauntlet,"wait",lambda duration:None)
    presses=[]
    with pytest.raises(RuntimeError,match="Could not read"):
        gauntlet.snapshot(presses.append,tmp_path)
    assert len(presses)==3
