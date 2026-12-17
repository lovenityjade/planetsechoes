"""Describe a single, private 2352-byte Mode 2 track."""
from pathlib import Path

def make_cue(target):
    target=Path(target)
    cue=target.with_suffix('.cue')
    cue.write_text(f'FILE "{target.name}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n',encoding='ascii')
    return cue

