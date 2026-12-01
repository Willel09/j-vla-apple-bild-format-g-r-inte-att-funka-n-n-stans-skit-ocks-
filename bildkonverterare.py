"""Bildkonverterare – fönster (webbvy med Liquid Glass), eller släpp filer på .exe-ikonen för direktkonvertering."""
import base64
import io
import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageOps

import uppdatera
from konvertera import IN_EXT, hitta_bilder, konvertera
from version import __version__

STORLEKAR = {"Original": None, "3840": 3840, "2048": 2048, "1280": 1280}
UI = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "ui" / "index.html"
IKON = UI.with_name("ikon.ico")


def kor_alla(filer, on_klar=None, **opts):
    """Konverterar parallellt. on_klar(fil, fel_eller_None) per bild. Returnerar (antal ok, felrader)."""
    ok, fel = 0, []
    with ThreadPoolExecutor(os.cpu_count() or 4) as ex:
        jobb = {ex.submit(konvertera, f, **opts): f for f in filer}
        for fut, f in jobb.items():
            try:
                fut.result()
                ok, felet = ok + 1, None
            except Exception as e:  # en trasig fil ska inte stoppa resten
                felet = str(e) or type(e).__name__
                fel.append(f"{f.name}: {felet}")
            if on_klar:
                on_klar(f, felet)
    return ok, fel


def meddelande(titel, text, varning=False):
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, titel, 0x30 if varning else 0x40)
    else:
        print(titel, text, sep="\n")


def slapp_pa_ikonen(args):
    """Filer/mappar släppta på .exe-ikonen: konvertera till JPG bredvid originalen."""
    tyst = "--tyst" in args
    filer = list(hitta_bilder(a for a in args if a != "--tyst"))
    ok, fel = kor_alla(filer)
    if not tyst:
        text = f"{ok} av {len(filer)} bilder konverterade"
        meddelande("Bildkonverterare", text + ("\n\nDe här gick inte:\n" + "\n".join(fel[:15]) if fel else ""), bool(fel))
    return 1 if fel or not filer else 0


def tumnagel(f, sida=264):
    """Kvadratisk miniatyr som data-URI, i 2x så den är skarp på skalade skärmar."""
    with Image.open(f) as im:
        im.draft("RGB", (sida, sida))  # snabbt för JPG, ignoreras av andra format
        im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (sida, sida), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


class Api:
    """Anropas från JavaScript som pywebview.api.*. Fält som börjar med _ exponeras inte."""

    def __init__(self):
        self._fonster = None
        self._filer = {}  # id -> Path
        self._nasta = 0
        self._kor = False
        self._tpool = ThreadPoolExecutor(2)
        self._ut_mapp = None
        self._senaste_mapp = None
        self._release = None

    def _js(self, funk, *args):
        self._fonster.evaluate_js(f"app.{funk}({','.join(json.dumps(a) for a in args)})")

    # ---------- filer ----------
    def lagg_till(self, paths):
        kanda = set(self._filer.values())
        nya = []
        for f in hitta_bilder(paths):
            if f not in kanda:
                kanda.add(f)
                self._filer[self._nasta] = f
                nya.append({"id": self._nasta, "namn": f.name, "storlek": f.stat().st_size})
                self._tpool.submit(self._tumme, self._nasta, f)
                self._nasta += 1
        return nya

    def _tumme(self, i, f):
        try:
            src = tumnagel(f)
        except Exception:
            src = None
        self._js("tumme", i, src)

    @staticmethod
    def _dialog(namn):
        import webview
        return getattr(webview.FileDialog, namn)

    def valj_bilder(self):
        typer = ("Bilder (" + ";".join("*" + e for e in sorted(IN_EXT)) + ")", "Alla filer (*.*)")
        val = self._fonster.create_file_dialog(self._dialog("OPEN"), allow_multiple=True, file_types=typer)
        return self.lagg_till(val or [])

    def valj_mapp(self):
        return self.lagg_till(self._fonster.create_file_dialog(self._dialog("FOLDER")) or [])

    def valj_utmapp(self):
        if val := self._fonster.create_file_dialog(self._dialog("FOLDER")):
            self._ut_mapp = val[0]
        return self._ut_mapp

    def aterstall_utmapp(self):
        self._ut_mapp = None

    def ta_bort(self, i):
        if not self._kor:
            self._filer.pop(int(i), None)

    def rensa(self):
        if not self._kor:
            self._filer.clear()

    # ---------- konvertering ----------
    def konvertera(self, opts):
        if self._kor or not self._filer:
            return False
        self._kor = True
        jobb = dict(self._filer)
        id_for = {f: i for i, f in jobb.items()}
        kw = dict(fmt=opts["format"], ut_mapp=self._ut_mapp, kvalitet=int(opts["kvalitet"]),
                  max_sida=STORLEKAR[opts["storlek"]], ta_bort_gps=bool(opts["gps"]))
        self._senaste_mapp = self._ut_mapp or str(next(iter(jobb.values())).parent)

        def kor():
            try:
                ok, fel = kor_alla(list(jobb.values()), on_klar=lambda f, e: self._js("bildKlar", id_for[f], e), **kw)
            finally:
                self._kor = False
            self._js("allaKlara", ok, len(fel))

        threading.Thread(target=kor, daemon=True).start()
        return True

    def visa_mapp(self):
        if self._senaste_mapp and sys.platform == "win32":
            os.startfile(self._senaste_mapp)

    def genomskinlighet(self):
        """Windows-inställningen Genomskinlighetseffekter (HIG: Reduce Transparency)."""
        try:
            import winreg
            nyckel = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, nyckel) as k:
                return bool(winreg.QueryValueEx(k, "EnableTransparency")[0])
        except OSError:
            return True

    # ---------- uppdatering ----------
    def version(self):
        return __version__

    def sok_uppdatering(self):
        if __version__ == "dev":
            return {"status": "dev"}
        try:
            self._release = uppdatera.senaste_release()
        except Exception:
            return {"status": "fel"}
        ny = uppdatera.nyare(self._release["version"], __version__)
        return {"status": "ny" if ny else "senaste", "version": self._release["version"]}

    def uppdatera(self):
        if not (self._release and getattr(sys, "frozen", False)):
            return False

        def kor():
            exe = Path(sys.executable)
            ny = exe.with_name(exe.name + ".ny")
            try:
                uppdatera.ladda_ner(self._release, ny, lambda a: self._js("uppdateringFramsteg", round(a, 3)))
                uppdatera.byt_exe(exe, ny)
            except PermissionError:  # t.ex. i Program Files: låt webbläsaren ta det
                import webbrowser
                webbrowser.open(self._release["sida"])
                self._js("uppdateringFel", "Mappen går inte att skriva i, så releasesidan öppnades i webbläsaren")
                return
            except Exception as e:
                self._js("uppdateringFel", str(e))
                return
            uppdatera.starta(exe)
            self._fonster.destroy()

        threading.Thread(target=kor, daemon=True).start()
        return True


def bind_dra_slapp(fonster, api):
    from webview.dom import DOMEventHandler

    def slappt(e):
        paths = [f.get("pywebviewFullPath") for f in e["dataTransfer"].get("files", [])]
        api._js("lagdaTill", api.lagg_till([p for p in paths if p]))

    ev = fonster.dom.document.events
    # dragenter/dragover måste avbrytas, annars öppnar webbvyn filen själv
    ev.dragenter += DOMEventHandler(lambda e: None, True, True, debounce=500)
    ev.dragover += DOMEventHandler(lambda e: None, True, True, debounce=500)
    ev.drop += DOMEventHandler(slappt, True, True)


def skapa_fonster(api):
    import webview
    fonster = webview.create_window("Bildkonverterare", str(UI), js_api=api, width=1000, height=740,
                                    min_size=(720, 560), background_color="#F2F1EE")
    api._fonster = fonster
    fonster.events.loaded += lambda: bind_dra_slapp(fonster, api)
    return fonster


def main():
    uppdatera.stada_gammal()
    import webview
    skapa_fonster(Api())
    webview.start(icon=str(IKON))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(slapp_pa_ikonen(sys.argv[1:]))
    main()
