"""Installed controller workflow. No QA fixture or private layout is read."""
from pathlib import Path
import os
import errno

from _pedisplay import render, buttons
from pe_menu import Menu
from pe_writer import request_recipe, generate, inspect_disc
from psx.merge import SIZES
from engine.settings import Invalid, resolve

HOME = Path("/dev_hdd0/PECHOES")
TRACKS = Path("/dev_hdd0/PSXISO")
STAGES = {
    "recover": ("Verifying interrupted build", "Vérification du disque interrompu"),
    "network": ("Requesting seed", "Demande de seed"),
    "identify": ("Checking discs", "Vérification des CD"),
    "recheck": ("Local copy failed. Checking original discs", "Copie invalide. Vérification des CD d’origine"),
    "reuse": ("Checking saved base", "Contrôle de la base locale"),
    "prepare": ("Saving base for later", "Préparation de la base"),
    "merge": ("Combining discs", "Fusion des disques"),
    "party": ("Party", "Équipe"),
    "battles": ("Battles", "Combats"),
    "shops": ("Shops", "Boutiques"),
    "world": ("Building world", "Création du monde"),
    "rooms": ("Packing rooms", "Écriture des salles"),
    "atlas": ("Rendering maps", "Rendu des cartes"),
    "routes": ("Routes", "Chemins"),
    "parity": ("Sector parity", "Parité des secteurs"),
    "verify": ("Checking disc", "Vérification du disque"),
    "digest": ("Final checksum", "Empreinte finale"),
    "publish": ("Saving disc", "Enregistrement du disque"),
}


def diagnosis(exc, stage):
    # Only positions in our code. Exception messages and locals can contain
    # race data, user paths or names of undiscovered locations.
    trace = exc.__traceback__
    where = []
    while trace:
        code = trace.tb_frame.f_code
        where.append(f"{code.co_filename.rsplit('/',1)[-1]}:{trace.tb_lineno}")
        trace = trace.tb_next
    print("Stopped", stage, type(exc).__name__, *where, flush=True)
    return where[-1] if where else type(exc).__name__


def disc_result(operation, seal, digest):
    """Local proof of a completed build or offline readback. No PE2 content."""
    try:
        print(operation, seal, "SHA-256", digest, flush=True)
    except OSError:
        # The disc has already been published or verified successfully.
        pass


def low_memory(menu):
    menu.out_of_memory = True
    return menu.t("Low memory. Save your seed and reopen the app.",
                  "Mémoire faible. Sauvegarde ta seed et relance l’appli.")


def create(menu):
    t = menu.t
    if menu.out_of_memory:
        return low_memory(menu)
    last = None
    def progress(stage, fraction):
        nonlocal last
        key = buttons()
        if key < 0 or key & 2:
            raise InterruptedError()
        pct = int(100*fraction)
        if (stage,pct) != last:
            last = stage,pct
            print("Progress", stage, pct, flush=True)
            label = t(*STAGES.get(stage, ("Creating disc","Création du disque")))
            render(*menu.view()[:5], f"{label}   {pct}%", menu.fr, pct)
    try:
        config = menu.editor.config()
        resolve(menu.editor.seed, menu.editor.o)
        paths = [p for p in TRACKS.iterdir() if p.suffix.lower()==".bin" and os.path.getsize(p) in SIZES]
        if sorted(os.path.getsize(p) for p in paths) != sorted(SIZES):
            return t("Keep one US BIN per disc in PSXISO.", "Garde un BIN US par disque dans PSXISO.")
        progress("network", 0)
        receipt = request_recipe(config)
        seal, _, digest = generate(config, receipt, paths, HOME, TRACKS, progress, reuse=True)
        menu.last_disc = seal
        disc_result("Built", seal, digest)
        return t("Disc saved in PSXISO. ", "Disque enregistré dans PSXISO. ") + seal
    except InterruptedError:
        return t("Cancelled.", "Annulé.")
    except FileExistsError:
        return t("Output or work folder already exists.", "Le disque ou le dossier de travail existe déjà.")
    except ConnectionError:
        return t("Request failed. Check rules, network and clock.", "Échec de la demande. Vérifie les règles, le réseau et l’horloge.")
    except Invalid as exc:
        return menu.problem(exc, building=True)
    except MemoryError:
        # Keep editing, saving and local inspection available. A failed
        # allocation must not trigger repeated network or write attempts.
        return low_memory(menu)
    except OSError as exc:
        diagnosis(exc, last)
        if exc.errno == errno.ENOSPC:
            return t("Free at least 1 GB on the PS3 and retry.", "Libère au moins 1 Go sur la PS3 et réessaie.")
        return t("Storage error. Check free space.", "Erreur de stockage. Vérifie l’espace libre.")
    except Exception as exc:
        code = diagnosis(exc, last)
        stage = last[0] if last else "network"
        if stage in ("identify", "recheck") and isinstance(exc, ValueError):
            return t("Original disc check failed.", "Échec du contrôle des originaux.")
        return f"{t('Build stopped', 'Création interrompue')}. {t(*STAGES[stage])} ({code})"


def inspect(menu):
    page = menu.stack[-1]
    seal = page[2][page[3]]
    last = -1
    def progress(x):
        nonlocal last
        key = buttons()
        if key < 0 or key & 2:
            raise InterruptedError()
        pct = int(100*x)
        if pct != last:
            render(*menu.view()[:5], f"SHA-256   {pct}%", menu.fr, pct, "check")
            last = pct
    try:
        digest = inspect_disc(menu.tracks, seal, progress)
    except InterruptedError:
        return menu.t("Cancelled.", "Annulé.")
    except MemoryError:
        return low_memory(menu)
    except (OSError, ValueError):
        return menu.t("Check the BIN and CUE in PSXISO.", "Vérifie le BIN et le CUE dans PSXISO.")
    disc_result("Readback", seal, digest)
    return "CUE OK. BIN SHA-256 " + " ".join(digest[i:i+16] for i in range(0,64,16))


def run():
    menu = Menu(HOME, tracks=TRACKS)
    render(*menu.view(), -1, menu.controls())
    while True:
        b = buttons()
        if b < 0:
            return
        if not b:
            continue
        action = menu.press(b)
        if action == "exit":
            return
        if action == "inspect":
            menu.message = inspect(menu)
        if action == "generate":
            # Preserve headroom for verification and slot management.
            import gc
            gc.collect()
            try:
                menu.message = create(menu)
            finally:
                gc.collect()
            menu.stack.pop()
        render(*menu.view(), -1, menu.controls())
