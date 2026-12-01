"""Självuppdatering från GitHub Releases. Inget GUI här."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen

REPO = "Willel09/j-vla-apple-bild-format-g-r-inte-att-funka-n-n-stans-skit-ocks-"
EXE_NAMN = "Bildkonverterare.exe"
HEADERS = {"User-Agent": "Bildkonverterare", "Accept": "application/vnd.github+json"}


def som_tal(v):
    return tuple(int(x) for x in v.lstrip("v").split("."))


def nyare(ny, nu):
    try:
        return som_tal(ny) > som_tal(nu)
    except ValueError:  # "dev" eller konstig tagg: uppdatera aldrig av misstag
        return False


def senaste_release():
    with urlopen(Request(f"https://api.github.com/repos/{REPO}/releases/latest", headers=HEADERS), timeout=10) as r:
        d = json.load(r)
    asset = next(a for a in d["assets"] if a["name"] == EXE_NAMN)
    return {"version": d["tag_name"].lstrip("v"), "url": asset["browser_download_url"], "storlek": asset["size"],
            "sha256": (asset.get("digest") or "").removeprefix("sha256:"), "sida": d["html_url"]}


def ladda_ner(rel, mal, framsteg=lambda andel: None):
    """Laddar ner till mal och kontrollerar storlek, att det är en .exe och SHA-256 om GitHub anger den."""
    h, klart = hashlib.sha256(), 0
    with urlopen(Request(rel["url"], headers={"User-Agent": HEADERS["User-Agent"]}), timeout=30) as r, open(mal, "wb") as f:
        while bit := r.read(1 << 16):
            f.write(bit)
            h.update(bit)
            klart += len(bit)
            framsteg(klart / rel["storlek"])
    with open(mal, "rb") as f:
        ar_exe = f.read(2) == b"MZ"
    if klart != rel["storlek"] or not ar_exe or (rel["sha256"] and h.hexdigest() != rel["sha256"]):
        Path(mal).unlink(missing_ok=True)
        raise ValueError("Nedladdningen blev inte hel. Försök igen.")


def byt_exe(exe, ny):
    """Windows låter en körande .exe byta namn men inte skrivas över: flytta undan, lägg in den nya."""
    gammal = exe.with_name(exe.name + ".gammal")
    gammal.unlink(missing_ok=True)
    exe.rename(gammal)
    try:
        Path(ny).rename(exe)
    except Exception:
        gammal.rename(exe)
        raise


def starta(exe):
    # Utan detta återanvänder PyInstaller-onefile förälderns uppackade filer, som raderas när vi stänger.
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.Popen([str(exe)], env=env, close_fds=True)


def stada_gammal():
    if getattr(sys, "frozen", False):
        try:
            Path(sys.executable).with_name(EXE_NAMN + ".gammal").unlink(missing_ok=True)
        except OSError:
            pass  # gamla processen lever kanske fortfarande, tas bort nästa gång
