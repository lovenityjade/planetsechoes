"""The package gate consumes toolchain inputs only. It never opens PS1 tracks."""
import os
from pathlib import Path

import pytest
from ps3.package_check import check, inventory


def test_private_installer_contains_native_notices(tmp_path):
    from hashlib import sha256
    from ps3.package_check import stage_notices
    (tmp_path / "USRDIR").mkdir()
    stage_notices(tmp_path)
    notices = inventory(tmp_path / "USRDIR/notices")
    assert set(notices) == {"README.md", "CURL.txt", "MBEDTLS.txt", "PSL1GHT.txt",
                            "ZLIB.txt", "NEWLIB.txt", "GCC-RUNTIME.txt", "GPL-3.0.txt"}
    for name, digest in {
        "NEWLIB.txt": "4c85ccccc1da6cd480ccd8dedf3580350f2e33d570aa338de90a77dde8b3caeb",
        "GCC-RUNTIME.txt": "9d6b43ce4d8de0c878bf16b54d8e7a10d9bd42b75178153e3af6a815bdc90f74",
        "GPL-3.0.txt": "8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903",
    }.items():
        assert sha256(notices[name].read_bytes()).hexdigest() == digest
    with pytest.raises(FileExistsError):
        stage_notices(tmp_path)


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
    "USRDIR/notices/README.md",
    "USRDIR/notices/NEWLIB.txt",
    "USRDIR/notices/GCC-RUNTIME.txt",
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


@pytest.mark.parametrize("size, padding", [(64, 48), (80, 32), (96, 16), (112, 0)])
def test_eboot_padding(size, padding):
    from ps3.package_check import packaged_eboot
    original = bytes(range(size))
    assert packaged_eboot(original) == original + bytes(padding)


def test_changed_eboot_trailer_rejected(candidate, monkeypatch):
    from ps3.package_check import packaged_eboot
    path = candidate / "USRDIR/EBOOT.BIN"
    original = Path.read_bytes
    expected = packaged_eboot(original(path))
    reads = iter([original(path), expected[:-1] + bytes([expected[-1] ^ 1])])
    monkeypatch.setattr(Path, "read_bytes", lambda p: next(reads) if p == path else original(p))
    with pytest.raises(ValueError, match="EBOOT"):
        check(candidate, candidate)


def test_controller_sprites_linked(candidate):
    """Check the native studio executable before SELF compression."""
    from hashlib import sha256
    from PIL import Image

    source = Path("ps3/prompts.png")
    assert sha256(source.read_bytes()).hexdigest() == (
        "4ce983efc4a4d9de9c3588ddf920451152111874bb6316d6deb3e399e5b25a1d"
    )
    with Image.open(source) as image:
        sheet = image.convert("RGBA")

    def tile(x, y):
        return sheet.crop((16*x, 16*y, 16*(x+1), 16*(y+1)))

    icons = {"pad": tile(0, 1), "start": tile(21, 20),
             "l1": tile(19, 18), "r1": tile(20, 18)}
    for key, column in (("triangle", 17), ("circle", 19), ("square", 21), ("cross", 23)):
        icons[key] = Image.alpha_composite(tile(column, 17), tile(column+1, 17))
    assert len({icon.tobytes() for icon in icons.values()}) == 8
    elf = (candidate.parent / "pyqa.elf").read_bytes()
    for key, icon in icons.items():
        assert icon.tobytes() in elf, key
