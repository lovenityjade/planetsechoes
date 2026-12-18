"""The package gate consumes toolchain inputs only. It never opens PS1 tracks."""
import os
from pathlib import Path

import pytest
from ps3.package_check import check, inventory


def test_link_rejected(tmp_path):
    (tmp_path / "module.py").write_text("")
    (tmp_path / "alias.py").symlink_to("module.py")
    with pytest.raises(ValueError, match="link"):
        inventory(tmp_path)


@pytest.fixture
def candidate():
    if not os.getenv("PE_PS3_STAGE"):
        pytest.skip("Requires the PS3 package staging directory")
    return Path(os.environ["PE_PS3_STAGE"])


def test_installed_payload(candidate):
    installed = os.getenv("PE_PS3_INSTALLED")
    assert check(candidate, Path(installed) if installed else None) > 0


@pytest.mark.parametrize("entry", [
    "USRDIR/py314/engine/notes.py",
    "USRDIR/py314/slot-01.json",
    "USRDIR/py314/psx/ff7/LICENSE",
    "USRDIR/py314/pe_menu.py",
    "USRDIR/py314/native/card.code",
    "USRDIR/py314/logo.rgb",
    "USRDIR/offline.pek",
    "USRDIR/roots.pem",
])
def test_modified_candidate_rejected(candidate, tmp_path, entry):
    import shutil
    copied = tmp_path / "copy"
    shutil.copytree(candidate, copied)
    (copied / entry).write_bytes(b"test")
    with pytest.raises(ValueError):
        check(copied)
