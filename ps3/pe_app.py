"""Installed controller workflow. No QA fixture or private layout is read."""
from pathlib import Path
import os

from _pedisplay import render, buttons
from pe_menu import Menu
from pe_writer import request_recipe, generate
from psx.merge import SIZES
from engine.settings import Invalid, resolve

HOME = Path("/dev_hdd0/PECHOES")
TRACKS = Path("/dev_hdd0/PSXISO")
STAGES = {
    "network": ("Requesting seed", "Demande de seed"),
    "identify": ("Checking discs", "Vérification des CD"),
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


def create(menu):
    t = menu.t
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
        seal, _, _ = generate(config, receipt, paths, HOME, TRACKS, progress)
        return t("Disc saved in PSXISO. ", "Disque enregistré dans PSXISO. ") + seal
    except InterruptedError:
        return t("Cancelled.", "Annulé.")
    except FileExistsError:
        return t("Output or work folder already exists.", "Le disque ou le dossier de travail existe déjà.")
    except ConnectionError:
        return t("Request failed. Check rules, network and clock.", "Échec de la demande. Vérifie les règles, le réseau et l’horloge.")
    except Invalid as exc:
        return str(exc) if menu.fr else menu.en["errors"].get(str(exc), "Invalid rules. Review objectives and incompatible settings.")
    except OSError as exc:
        diagnosis(exc, last)
        return t("Storage error. Check free space.", "Erreur de stockage. Vérifie l’espace libre.")
    except Exception as exc:
        code = diagnosis(exc, last)
        stage = last[0] if last else "network"
        if stage == "identify" and isinstance(exc, ValueError):
            return t("Original disc check failed.", "Échec du contrôle des originaux.")
        reason = t("Not enough memory", "Mémoire insuffisante") if isinstance(exc, MemoryError) else t("Build stopped", "Création interrompue")
        return f"{reason}. {t(*STAGES[stage])} ({code})"


def run():
    menu = Menu(HOME)
    render(*menu.view(), -1)
    while True:
        b = buttons()
        if b < 0:
            return
        if not b:
            continue
        action = menu.press(b)
        if action == "exit":
            return
        if action == "generate":
            menu.message = create(menu)
            menu.stack.pop()
        render(*menu.view(), -1)
