"""Bildkonverterare – fönster, eller släpp filer på .exe-ikonen för direktkonvertering till JPG."""
import os
import sys
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import filedialog, messagebox, ttk

from konvertera import FORMAT, IN_EXT, hitta_bilder, konvertera

STORLEKAR = {"Original": None, "3840 px (4K)": 3840, "2048 px (mejl/webb)": 2048, "1280 px (litet)": 1280}


def kor_alla(filer, on_klar=None, **opts):
    """Konverterar parallellt. Returnerar (antal ok, lista med fel)."""
    ok, fel = 0, []
    with ThreadPoolExecutor(os.cpu_count() or 4) as ex:
        jobb = {ex.submit(konvertera, f, **opts): f for f in filer}
        for fut, f in jobb.items():
            try:
                fut.result()
                ok += 1
            except Exception as e:  # en trasig fil ska inte stoppa resten
                fel.append(f"{f.name}: {e}")
            if on_klar:
                on_klar()
    return ok, fel


def sammanfatta(ok, fel):
    text = f"{ok} bild(er) konverterade."
    if fel:
        text += f"\n\n{len(fel)} misslyckades:\n" + "\n".join(fel[:15])
    return text


def slapp_pa_ikonen(args):
    """Filer/mappar släppta på .exe-ikonen: konvertera till JPG bredvid originalen."""
    tyst = "--tyst" in args
    filer = list(hitta_bilder(a for a in args if a != "--tyst"))
    ok, fel = kor_alla(filer)
    if not tyst:
        tk.Tk().withdraw()
        (messagebox.showwarning if fel else messagebox.showinfo)("Bildkonverterare", sammanfatta(ok, fel))
    return 1 if fel or not filer else 0


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Bildkonverterare")
        self.minsize(560, 420)
        self.filer = []
        pad = {"padx": 8, "pady": 4}

        knappar = ttk.Frame(self)
        knappar.pack(fill="x", **pad)
        ttk.Button(knappar, text="Lägg till bilder…", command=self.lagg_filer).pack(side="left")
        ttk.Button(knappar, text="Lägg till mapp…", command=self.lagg_mapp).pack(side="left", padx=4)
        ttk.Button(knappar, text="Rensa", command=self.rensa).pack(side="left")

        self.lista = tk.Listbox(self, height=10, selectmode="extended")
        self.lista.pack(fill="both", expand=True, **pad)
        self.lista.insert("end", "Tips: släpp bilder direkt på Bildkonverterare.exe så blir de JPG direkt.")

        inst = ttk.Frame(self)
        inst.pack(fill="x", **pad)
        self.fmt = tk.StringVar(value="JPG")
        self.storlek = tk.StringVar(value="Original")
        self.kvalitet = tk.IntVar(value=90)
        self.gps = tk.BooleanVar(value=True)
        ttk.Label(inst, text="Format:").grid(row=0, column=0, sticky="w")
        ttk.Combobox(inst, textvariable=self.fmt, values=list(FORMAT), state="readonly", width=8).grid(row=0, column=1, sticky="w")
        ttk.Label(inst, text="Max storlek:").grid(row=0, column=2, sticky="w", padx=(12, 0))
        ttk.Combobox(inst, textvariable=self.storlek, values=list(STORLEKAR), state="readonly", width=20).grid(row=0, column=3, sticky="w")
        ttk.Label(inst, text="Kvalitet:").grid(row=1, column=0, sticky="w")
        ttk.Spinbox(inst, from_=10, to=100, increment=5, textvariable=self.kvalitet, width=6).grid(row=1, column=1, sticky="w")
        ttk.Checkbutton(inst, text="Ta bort GPS-position (var bilden togs)", variable=self.gps).grid(row=1, column=2, columnspan=2, sticky="w", padx=(12, 0))

        ut = ttk.Frame(self)
        ut.pack(fill="x", **pad)
        self.ut_mapp = tk.StringVar(value="")
        ttk.Label(ut, text="Spara i:").pack(side="left")
        self.ut_label = ttk.Label(ut, text="Samma mapp som originalet")
        self.ut_label.pack(side="left", padx=4)
        ttk.Button(ut, text="Välj mapp…", command=self.valj_ut).pack(side="right")

        self.prog = ttk.Progressbar(self, mode="determinate")
        self.prog.pack(fill="x", **pad)
        self.kor_knapp = ttk.Button(self, text="Konvertera", command=self.starta)
        self.kor_knapp.pack(**pad)
        self.bind("<Return>", lambda e: self.starta())

    def lagg_till(self, paths):
        if not self.filer:
            self.lista.delete(0, "end")
        for f in hitta_bilder(paths):
            if f not in self.filer:
                self.filer.append(f)
                self.lista.insert("end", str(f))

    def lagg_filer(self):
        mönster = " ".join("*" + e for e in sorted(IN_EXT))
        self.lagg_till(filedialog.askopenfilenames(filetypes=[("Bilder", mönster), ("Alla filer", "*.*")]))

    def lagg_mapp(self):
        if d := filedialog.askdirectory():
            self.lagg_till([d])

    def rensa(self):
        self.filer.clear()
        self.lista.delete(0, "end")

    def valj_ut(self):
        if d := filedialog.askdirectory():
            self.ut_mapp.set(d)
            self.ut_label.config(text=d)

    def starta(self):
        if not self.filer or str(self.kor_knapp["state"]) == "disabled":
            return
        self.kor_knapp.config(state="disabled")
        self.prog.config(maximum=len(self.filer), value=0)
        opts = dict(fmt=self.fmt.get(), ut_mapp=self.ut_mapp.get() or None, kvalitet=self.kvalitet.get(),
                    max_sida=STORLEKAR[self.storlek.get()], ta_bort_gps=self.gps.get())
        filer = list(self.filer)

        def jobb():
            ok, fel = kor_alla(filer, on_klar=lambda: self.after(0, self.prog.step), **opts)
            self.after(0, self.klar, ok, fel)

        threading.Thread(target=jobb, daemon=True).start()

    def klar(self, ok, fel):
        self.kor_knapp.config(state="normal")
        (messagebox.showwarning if fel else messagebox.showinfo)("Klart", sammanfatta(ok, fel))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(slapp_pa_ikonen(sys.argv[1:]))
    App().mainloop()
