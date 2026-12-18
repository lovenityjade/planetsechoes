"""Local PS3 construction. Network transport is separate from track access."""
from pathlib import Path
import os
import hashlib
import re
import sys
import errno

from engine.patch import _compile
from engine.settings import canonical, envelope, parse_envelope, require
from psx.base import make_cue
from psx.build import edit
from psx.disc import RAW, LIMIT, Disc, sha, check_sectors
from psx.merge import identify_inputs, merge

BASE_HASH = "c5c695b1b115facabb72a53937e35fe2b45ccfcd8cc9405b2c37d1b4ac617819"


def inspect_disc(folder, seal, progress):
    """Read an existing output without sending data or modifying any files."""
    if not re.fullmatch(r"[0-9A-F]{8}", seal):
        raise ValueError("Bad seal")
    path = Path(folder) / f"Planets-Echoes-{seal}.bin"
    expected = f'FILE "{path.name}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n'.encode("ascii")
    with path.with_suffix(".cue").open("rb") as sheet:
        if sheet.read(len(expected)+1) != expected:
            raise ValueError("CUE mismatch")
    return track_digest(path, progress)


def track_digest(path, progress):
    length = os.path.getsize(path)
    if length <= 0 or length > RAW*LIMIT or length % RAW:
        raise ValueError("Incorrect track size")
    hashed = hashlib.sha256()
    done = 0
    with path.open("rb") as source:
        while block := source.read(1024*1024):
            hashed.update(block)
            done += len(block)
            progress(done / length)
    if done != length:
        raise OSError("Unexpected track length")
    return hashed.hexdigest()


def request_recipe(config):
    from _petransport import fetch
    body = canonical(envelope(*parse_envelope(config))).encode("utf-8")
    return fetch(body)


def confirm(config, receipt):
    """Bind even non-race replies to the exact requested seed and options."""
    expected, plan, _ = _compile(config)
    require(type(receipt) is bytes and receipt == expected, "Seed receipt mismatch")
    return plan


def customize(track, plan, progress):
    if sha(track) != BASE_HASH:
        raise ValueError("Unexpected merge result")
    with Disc(track, scratch=True) as d:
        report = edit(d, plan, progress)
    count = report["sectors"]
    if count > LIMIT or os.path.getsize(track) != count * RAW:
        raise ValueError("Incorrect disc size")
    if check_sectors(track, lambda x: progress("verify", .80+.13*x)):
        raise ValueError("Corrupt XA sectors")
    with Disc(track) as d:
        if not d.read("SYSTEM.CNF").startswith(b"BOOT = cdrom:\\SCUS_941.63;1"):
            raise ValueError("Incorrect boot executable")
        if any(e.lba+e.n > d.count for e in d.files.values()):
            raise ValueError("Invalid extent")
    progress("digest", .94)
    digest = sha(track)
    make_cue(track)
    return count, digest


def publish(track, destination):
    """The CUE is the last file published. Never reuse a previous output."""
    cue = track.with_suffix(".cue")
    final = destination / track.name
    sheet = destination / cue.name
    if final.exists() or sheet.exists():
        raise FileExistsError("Seed already exists")
    os.rename(track, final)
    try:
        if sheet.exists():
            raise FileExistsError("CUE already exists")
        os.rename(cue, sheet)
    except BaseException:
        os.rename(final, track)
        raise


def check_space():
    if sys.platform == "ps3":
        from _petransport import free_bytes
        # Allow for the maximum track, temporary field snapshot and metadata.
        available = free_bytes()
        if available is not None and available < RAW * LIMIT + 128 * 1024**2:
            raise OSError(errno.ENOSPC, "Insufficient PS3 storage")


def interrupted(stage, marker, track, final, progress):
    """Single-instance console app. Never remove files outside its own stage."""
    entries = set(stage.iterdir())
    # The PPU libc exports a stub lstat that raises NotImplementedError.
    # The PS3 HDD has no symlink API. Check links on hosts that support them.
    if sys.platform != "ps3" and (stage.is_symlink() or any(p.is_symlink() for p in entries)):
        raise FileExistsError("Unexpected link")
    if not entries:
        stage.rmdir()
        return
    ready = stage / "verified.sha256"
    allowed = {marker, ready, track, track.with_suffix(".cue"), track.with_suffix(".fields.part")}
    if marker not in entries or entries - allowed or not all(p.is_file() for p in entries):
        raise FileExistsError("Unrecognized stage")
    sheet = final.with_suffix(".cue")
    result = None
    if final.exists():
        # The only legitimate final BIN here has already passed sector checks.
        # A reset can happen between either rename or immediately after both.
        if track in entries or ready not in entries:
            raise FileExistsError("Unexpected disc")
        with ready.open("rb") as f:
            expected = f.read(65)
        if not re.fullmatch(b"[a-f0-9]{64}", expected):
            raise FileExistsError("Missing checksum")
        def report(x):
            progress("recover", .09 + .89*x)
        digest = track_digest(final, report)
        if digest.encode("ascii") != expected:
            raise FileExistsError("Disc mismatch")
        if not sheet.exists():
            cue = make_cue(track)
            if sheet.exists():
                raise FileExistsError("CUE already exists")
            os.rename(cue, sheet)
        else:
            with sheet.open("rb") as f:
                if f.read(128) != make_cue(track).read_bytes():
                    raise FileExistsError("CUE mismatch")
        result = os.path.getsize(final)//RAW, digest
    elif sheet.exists():
        raise FileExistsError("Unexpected CUE")
    for path in allowed - {marker}:
        if path.exists():
            path.unlink()
    marker.unlink()
    stage.rmdir()
    return result


def generate(config, receipt, sources, work, destination, progress):
    plan = confirm(config, receipt)
    filename = f"Planets-Echoes-{plan.seal}.bin"
    work, destination = Path(work), Path(destination)
    final = destination / filename
    stage = work / ("stage-" + plan.seal)
    marker = stage / ("job-" + hashlib.sha256(receipt).hexdigest())
    track = stage / filename
    if not stage.exists() and (final.exists() or final.with_suffix(".cue").exists()):
        raise FileExistsError("Seed already exists")
    progress("identify", .01)
    ordered = identify_inputs(sources, lambda x: progress("identify", .01+.08*x))
    if stage.exists():
        progress("recover", .09)
        recovered = interrupted(stage, marker, track, final, progress)
        if recovered:
            return plan.seal, *recovered
    if final.exists() or final.with_suffix(".cue").exists():
        raise FileExistsError("Seed already exists")
    check_space()
    stage.mkdir()
    ready = stage / "verified.sha256"
    try:
        with marker.open("xb"):
            pass
        merge(ordered, track, lambda x: progress("merge", .09+.14*x))
        count, digest = customize(track, plan, progress)
        with ready.open("xb") as f:
            if f.write(digest.encode("ascii")) != len(digest):
                raise OSError("Short checksum write")
        progress("publish", .99)
        publish(track, destination)
        return plan.seal, count, digest
    finally:
        # Preserve the recovery proof if the second rename and rollback failed.
        if not (ready.exists() and final.exists() and not track.exists()
                and not final.with_suffix(".cue").exists()):
            for path in (track, track.with_suffix(".cue"), track.with_suffix(".fields.part"), ready, marker):
                if path.exists():
                    path.unlink()
            stage.rmdir()
