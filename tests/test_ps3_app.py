"""Exercise the controller flow without a network or original game data."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from engine.patch import compile_patch
from engine.settings import canonical


@pytest.fixture
def app(tmp_path, monkeypatch):
    labels = Path(".tmp/ps3/en.json")
    if not labels.exists():
        pytest.skip("Generate labels with node ps3/locale.mjs")
    monkeypatch.syspath_prepend(str(Path("ps3").resolve()))
    monkeypatch.setitem(sys.modules, "_pedisplay", SimpleNamespace(
        buttons=lambda: 0, render=lambda *args: None))
    import pe_app
    menu = pe_app.Menu(tmp_path, json.loads(labels.read_bytes()))
    menu.editor.seed = "Private tournament"
    menu.editor.assign("race", True)
    menu.open("build")
    monkeypatch.setattr(pe_app, "HOME", tmp_path)
    monkeypatch.setattr(pe_app, "TRACKS", tmp_path)
    monkeypatch.setattr(pe_app, "SIZES", (1, 2, 3))
    for index in pe_app.SIZES:
        (tmp_path / f"secret-{index}.bin").write_bytes(bytes(index))
    yield pe_app, menu
    sys.modules.pop("pe_app", None)
    sys.modules.pop("pe_writer", None)


@pytest.mark.parametrize("fr", [False, True])
def test_offline_and_retry(app, monkeypatch, capsys, fr):
    module, menu = app
    menu.fr = fr
    sent = []
    def fetch(data):
        sent.append(data)
        if len(sent) == 1:
            raise ConnectionError("Private tournament")
        return compile_patch(menu.editor.config())
    monkeypatch.setitem(sys.modules, "_petransport", SimpleNamespace(fetch=fetch))
    assert ("horloge" if fr else "clock") in module.create(menu)
    # The same request is accepted after reconnection, then local media fail.
    assert module.create(menu) == ("Échec du contrôle des originaux." if fr else "Original disc check failed.")
    assert sent == [canonical(menu.editor.config()).encode()] * 2
    assert all(b"secret-" not in data for data in sent)
    assert len(list(module.TRACKS.iterdir())) == 3
    logs = capsys.readouterr().out
    assert "Private tournament" not in logs and "secret-" not in logs


def test_missing_disc_and_invalid_rules_never_contact_service(app, monkeypatch):
    module, menu = app
    monkeypatch.setattr(module, "request_recipe", lambda cfg: pytest.fail("unexpected request"))
    menu.editor.assign("permadeath", True)
    menu.editor.assign("character_gating", True)
    assert module.create(menu)
    menu.editor.assign("character_gating", False)
    (module.TRACKS / "secret-3.bin").unlink()
    assert "PSXISO" in module.create(menu)


def test_private_offline_proof(app, monkeypatch, capsys):
    from hashlib import sha256
    from psx.base import make_cue
    from psx.disc import RAW
    module, menu = app
    menu.tracks = module.TRACKS
    monkeypatch.setattr(module, "request_recipe", lambda *_: pytest.fail("unexpected request"))
    data = bytes(RAW * 3)
    track = module.TRACKS / "Planets-Echoes-A012BC34.bin"
    track.write_bytes(data)
    make_cue(track)
    menu.open("verify")
    assert module.inspect(menu).startswith("CUE OK")
    assert capsys.readouterr().out == f"Readback A012BC34 SHA-256 {sha256(data).hexdigest()}\n"
    monkeypatch.setattr(module, "buttons", lambda: 2 | 8)
    assert module.inspect(menu) == "Cancelled."
    monkeypatch.setattr(module, "buttons", lambda: 0)
    track.with_suffix(".cue").write_bytes(b"incorrect")
    assert not module.inspect(menu).startswith("CUE OK")
    assert capsys.readouterr().out == ""
    assert track.read_bytes() == data


def test_local_log_failure_does_not_reject_completed_disc(app, monkeypatch):
    module, menu = app
    def fail(*args, **kwargs):
        raise OSError("no space")
    monkeypatch.setattr(module, "print", fail, raising=False)
    module.disc_result("Built", "A012BC34", "0" * 64)


def test_inspection_memory_error_does_not_exit_or_send_a_request(app, monkeypatch):
    module, menu = app
    menu.tracks = module.TRACKS
    track = menu.tracks / "Planets-Echoes-AB1234CD.bin"
    track.write_bytes(b"unchanged")
    menu.open("verify")
    def fail(*args):
        raise MemoryError
    monkeypatch.setattr(module, "inspect_disc", fail)
    monkeypatch.setattr(module, "request_recipe", lambda cfg: pytest.fail("unexpected request"))
    assert "reopen" in module.inspect(menu)
    assert "reopen" in module.create(menu)
    assert track.read_bytes() == b"unchanged"


@pytest.mark.parametrize("fr", [False, True])
def test_bilingual_configuration_errors_and_race_privacy(app, monkeypatch, fr):
    from engine.settings import Invalid
    module, menu = app
    menu.fr = fr
    monkeypatch.setattr(module, "request_recipe", lambda _: pytest.fail("unexpected request"))
    menu.editor.assign("permadeath", True)
    menu.editor.assign("character_gating", True)
    assert ("mort permanente" if fr else "Character Gating") in module.create(menu)
    for mode in ("random_goals", "mystery"):
        menu.editor.assign(mode, True)
        message = module.create(menu)
        assert ("en privé" if fr else "privately") in message
        assert "mort permanente" not in message and "Character Gating" not in message
        menu.editor.assign(mode, False)
    for error in (OSError("/dev_hdd0/Private tournament"), Invalid("Private tournament")):
        assert "Private tournament" not in menu.problem(error)
    menu.editor.assign("race", False)
    message = menu.problem(Invalid("La région de validation de Au cœur du Cratère est exclue."))
    assert ("Au cœur du Cratère" if fr else "Heart of the Crater") in message


def test_every_static_rule_error_has_an_english_label(app):
    import ast
    from pe_menu import FR_ERRORS
    _, menu = app
    tree = ast.parse(Path("engine/settings.py").read_text())
    errors = {node.args[1].value for node in ast.walk(tree)
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id == "require" and isinstance(node.args[1], ast.Constant)}
    assert errors <= menu.en["errors"].keys()
    assert FR_ERRORS.keys() <= menu.en["errors"].keys()


@pytest.mark.parametrize("fr", [False, True])
@pytest.mark.parametrize("cancel", [False, True])
def test_repeat_creation_after_success_or_cancel(app, monkeypatch, fr, cancel):
    module, menu = app
    menu.fr = fr
    requests = []
    monkeypatch.setattr(module, "request_recipe", lambda cfg: requests.append(cfg))
    def fake_generate(config, receipt, paths, home, tracks, progress, reuse):
        progress("party", .24)
        if cancel and len(requests) == 1:
            raise InterruptedError
        return ("AA1100BB" if len(requests) == 1 else "1234BEEF"), 1, "0"*64
    monkeypatch.setattr(module, "generate", fake_generate)
    first = module.create(menu)
    assert ("AA1100BB" in first) != cancel
    assert menu.last_disc == (None if cancel else "AA1100BB")
    menu.editor.seed = "Second seed"
    assert "1234BEEF" in module.create(menu)
    assert menu.last_disc == "1234BEEF"
    assert [r["seed"] for r in requests] == ["Private tournament", "Second seed"]


@pytest.mark.parametrize("fr", [False, True])
def test_only_memory_failure_requires_restart(app, monkeypatch, fr, capsys):
    module, menu = app
    menu.fr = fr
    calls = []
    monkeypatch.setattr(module, "request_recipe", lambda cfg: calls.append(cfg))
    def exhaust(config, receipt, paths, home, tracks, progress, reuse):
        progress("routes", .65)
        raise MemoryError("Private tournament")
    monkeypatch.setattr(module, "generate", exhaust)
    first = module.create(menu)
    assert ("relance" if fr else "reopen") in first
    assert module.create(menu) == first
    assert len(calls) == 1
    assert "Private tournament" not in first + capsys.readouterr().out
    menu.editor.save(menu.slot(1))
    assert menu.slot(1).is_file()
    assert "Private tournament" not in menu.slot_label(1)
