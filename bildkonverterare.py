"""Bildkonverterare – fönster, eller släpp filer på .exe-ikonen för direktkonvertering till JPG."""
import ctypes
import os
import queue
import sys
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, ttk

from PIL import Image, ImageDraw, ImageOps, ImageTk

from konvertera import FORMAT, IN_EXT, hitta_bilder, konvertera

try:
    from tkinterdnd2 import COPY, DND_FILES, TkinterDnD
except ImportError:  # dra-och-släpp i fönstret är en bonus, inte ett krav
    TkinterDnD = None

STORLEKAR = {"Original": None, "3840 px (4K)": 3840, "2048 px (mejl och webb)": 2048, "1280 px (litet)": 1280}

# Varmgrå neutraler (fotolabb, kontaktkartor) och en accent som en mörkrumslampa.
FARGER = {
    "light": dict(bg="#F7F6F4", surface="#FFFFFF", sheet="#EFEDEA", line="#DEDAD4", hover="#F1EFEC",
                  text="#1F1D1B", secondary="#5C5853", muted="#6B665F", disabled="#ECE9E5",
                  accent="#9A4A0C", accent_hover="#7F3D0A", on_accent="#FFFFFF", ok="#2F7D4F", err="#B3261E"),
    "dark": dict(bg="#1C1B1A", surface="#2A2826", sheet="#232220", line="#3A3835", hover="#33312E",
                 text="#ECEAE7", secondary="#B2ADA6", muted="#9A948C", disabled="#2A2826",
                 accent="#E3954B", accent_hover="#EDA866", on_accent="#1C1B1A", ok="#5DBB84", err="#F2786E"),
}


def systemtema():
    try:
        import winreg
        nyckel = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, nyckel) as k:
            return "light" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "dark"
    except Exception:
        return "light"


def skarp_text():
    """Utan detta blir allt suddigt på skärmar med 125–200 % skalning."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def kor_alla(filer, on_klar=None, **opts):
    """Konverterar parallellt. on_klar(fil, lyckades) per bild. Returnerar (antal ok, felrader, utfiler)."""
    ok, fel, ut = 0, [], []
    with ThreadPoolExecutor(os.cpu_count() or 4) as ex:
        jobb = {ex.submit(konvertera, f, **opts): f for f in filer}
        for fut, f in jobb.items():
            try:
                ut.append(fut.result())
                ok, lyckades = ok + 1, True
            except Exception as e:  # en trasig fil ska inte stoppa resten
                fel.append(f"{f.name}: {e}")
                lyckades = False
            if on_klar:
                on_klar(f, lyckades)
    return ok, fel, ut


def sammanfatta(ok, fel):
    text = f"{ok} av {ok + len(fel)} bilder konverterade"
    if fel:
        text += "\n\nDe här gick inte:\n" + "\n".join(fel[:15])
    return text


def slapp_pa_ikonen(args):
    """Filer/mappar släppta på .exe-ikonen: konvertera till JPG bredvid originalen."""
    tyst = "--tyst" in args
    filer = list(hitta_bilder(a for a in args if a != "--tyst"))
    ok, fel, _ = kor_alla(filer)
    if not tyst:
        tk.Tk().withdraw()
        (messagebox.showwarning if fel else messagebox.showinfo)("Bildkonverterare", sammanfatta(ok, fel))
    return 1 if fel or not filer else 0


def kryssruta(c, sida, ikryssad):
    """Ritar en rundad kryssruta i 4x och skalar ner, så kanterna blir mjuka."""
    k = 4
    im = Image.new("RGBA", (sida * k, sida * k + k * 6), (0, 0, 0, 0))  # lite luft till texten
    d = ImageDraw.Draw(im)
    ruta = (k, k * 4, sida * k - k, sida * k + k * 2)
    if ikryssad:
        d.rounded_rectangle(ruta, radius=4 * k, fill=c["accent"])
        x0, y0, s = ruta[0], ruta[1], sida * k - 2 * k
        d.line([(x0 + s * .25, y0 + s * .52), (x0 + s * .43, y0 + s * .70), (x0 + s * .76, y0 + s * .32)],
               fill=c["on_accent"], width=round(2 * k * sida / 18), joint="curve")
    else:
        d.rounded_rectangle(ruta, radius=4 * k, fill=c["surface"], outline=c["muted"], width=k)
    w = im.width // k + 6
    ut = Image.new("RGBA", (w, im.height // k), (0, 0, 0, 0))
    ut.paste(im.resize((im.width // k, im.height // k), Image.LANCZOS), (0, 0))
    return ut


def tumnagel(f, sida):
    try:
        with Image.open(f) as im:
            im.draft("RGB", (sida, sida))  # snabbt för JPG, ignoreras av andra format
            im = ImageOps.exif_transpose(im)
            im.thumbnail((sida, sida))
            return f, im.convert("RGBA")
    except Exception:
        return f, None


# Rotfönstret behöver DnDWrapper för drop_target_register; övriga widgets får det av tkinterdnd2.
class App(tk.Tk, *([TkinterDnD.DnDWrapper] if TkinterDnD else [])):
    def __init__(self, tema=None):
        super().__init__()
        self.c = c = FARGER[tema or systemtema()]
        self.s = self.winfo_fpixels("1i") / 96
        self.title("Bildkonverterare")
        self.geometry(f"{self.px(820)}x{min(self.px(700), self.winfo_screenheight() - self.px(96))}")
        self.minsize(self.px(640), self.px(560))
        self.configure(bg=c["bg"])
        self.filer, self.tummar, self.status = [], {}, {}
        self.tq, self.tpool = queue.Queue(), ThreadPoolExecutor(2)
        self.ritning_vantar = self.kor_pagar = False
        self.senaste_mapp = None
        self.dnd = False
        if TkinterDnD:
            try:
                TkinterDnD._require(self)
                self.dnd = True
            except Exception:
                pass
        self.stil()
        self.bygg()
        self.morkt_namnlist(tema or systemtema())
        self.after(50, self.huvudtrad)

    def px(self, n):
        return round(n * self.s)

    # ---------- utseende ----------
    def stil(self):
        c = self.c
        fam = next((f for f in ("Segoe UI Variable Text", "Segoe UI") if f in tkfont.families(self)), "TkDefaultFont")
        semi = "Segoe UI Semibold" if "Segoe UI Semibold" in tkfont.families(self) else fam
        self.f_body, self.f_small = (fam, 10), (fam, 9)
        self.f_medium, self.f_title, self.f_empty = (semi, 10), (fam, 17), (fam, 13)

        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=c["bg"], foreground=c["text"], font=self.f_body, bordercolor=c["line"],
                     lightcolor=c["bg"], darkcolor=c["bg"], troughcolor=c["line"], focuscolor=c["accent"],
                     selectbackground=c["accent"], selectforeground=c["on_accent"],
                     fieldbackground=c["surface"], insertcolor=c["text"], arrowcolor=c["secondary"])
        btn = dict(background=c["surface"], lightcolor=c["surface"], darkcolor=c["surface"])
        st.configure("TButton", padding=(self.px(14), self.px(7)), relief="flat", **btn)
        st.map("TButton", background=[("pressed", c["sheet"]), ("active", c["hover"])],
               lightcolor=[("active", c["hover"])], darkcolor=[("active", c["hover"])],
               bordercolor=[("focus", c["accent"])])
        acc = dict(background=c["accent"], lightcolor=c["accent"], darkcolor=c["accent"], bordercolor=c["accent"])
        st.configure("Accent.TButton", foreground=c["on_accent"], font=self.f_medium,
                     padding=(self.px(22), self.px(10)), **acc)
        dis, hov = ("disabled", c["disabled"]), ("active", c["accent_hover"])
        st.map("Accent.TButton", foreground=[("disabled", c["muted"])],
               **{k: [dis, ("pressed", c["accent_hover"]), hov] for k in ("background", "lightcolor", "darkcolor", "bordercolor")})
        lnk = dict(background=c["bg"], lightcolor=c["bg"], darkcolor=c["bg"], bordercolor=c["bg"])
        st.configure("Link.TButton", foreground=c["secondary"], padding=(self.px(8), self.px(4)), **lnk)
        st.map("Link.TButton", foreground=[("active", c["text"])], background=[("active", c["hover"])],
               lightcolor=[("active", c["hover"])], darkcolor=[("active", c["hover"])],
               bordercolor=[("focus", c["accent"])])
        st.configure("Seg.Toolbutton", padding=(self.px(16), self.px(6)), anchor="center", **btn)
        st.map("Seg.Toolbutton", background=[("selected", c["text"]), ("active", c["hover"])],
               foreground=[("selected", c["bg"])], lightcolor=[("selected", c["text"])],
               darkcolor=[("selected", c["text"])], bordercolor=[("focus", c["accent"])])
        st.configure("TLabel", background=c["bg"])
        st.configure("Title.TLabel", font=self.f_title)
        st.configure("Secondary.TLabel", foreground=c["secondary"])
        st.configure("Muted.TLabel", foreground=c["muted"], font=self.f_small)
        st.configure("Sheet.TFrame", background=c["sheet"])
        st.configure("Empty.TLabel", background=c["sheet"], font=self.f_empty)
        st.configure("EmptyMuted.TLabel", background=c["sheet"], foreground=c["muted"], font=self.f_small)
        self.kryss = [ImageTk.PhotoImage(kryssruta(c, self.px(18), v), master=self) for v in (False, True)]
        st.element_create("Kryss.indicator", "image", self.kryss[0], ("selected", self.kryss[1]))
        st.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
            ("Kryss.indicator", {"side": "left", "sticky": ""}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Checkbutton.label", {"sticky": "nswe"})]})]})])
        st.configure("TCheckbutton", padding=(0, self.px(2)), indicatormargin=0)
        st.map("TCheckbutton", background=[("active", c["bg"])])
        for w in ("TCombobox", "TSpinbox"):
            st.configure(w, padding=self.px(5), arrowsize=self.px(12), lightcolor=c["surface"], darkcolor=c["surface"])
            st.map(w, fieldbackground=[("readonly", c["surface"]), ("disabled", c["bg"])],
                   foreground=[("disabled", c["muted"])], bordercolor=[("focus", c["accent"])])
        self.option_add("*TCombobox*Listbox.background", c["surface"])
        self.option_add("*TCombobox*Listbox.foreground", c["text"])
        self.option_add("*TCombobox*Listbox.selectBackground", c["accent"])
        self.option_add("*TCombobox*Listbox.selectForeground", c["on_accent"])
        self.option_add("*TCombobox*Listbox.font", self.f_body)
        st.configure("Thin.Horizontal.TProgressbar", thickness=self.px(4), background=c["accent"],
                     troughcolor=c["line"], bordercolor=c["bg"], lightcolor=c["accent"], darkcolor=c["accent"])

    def morkt_namnlist(self, tema):
        if tema != "dark":
            return
        try:
            self.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
        except Exception:
            pass

    # ---------- layout ----------
    def bygg(self):
        c, p = self.c, self.px
        sida = ttk.Frame(self, padding=(p(24), p(20), p(24), p(20)))
        sida.pack(fill="both", expand=True)

        ttk.Label(sida, text="Bildkonverterare", style="Title.TLabel").pack(anchor="w")
        ttk.Label(sida, text="Gör om iPhone-bilder (HEIC) till JPG som går att öppna överallt",
                  style="Secondary.TLabel").pack(anchor="w", pady=(p(2), p(16)))

        # Kontaktarket: dina bilder är det enda färgstarka i fönstret.
        ark_ram = ttk.Frame(sida)
        self.ark = tk.Canvas(ark_ram, bg=c["sheet"], highlightthickness=1, highlightbackground=c["line"],
                             highlightcolor=c["line"], bd=0)
        self.rull = ttk.Scrollbar(ark_ram, orient="vertical", command=self.ark.yview)
        self.ark.configure(yscrollcommand=self.rull.set)
        self.ark.pack(side="left", fill="both", expand=True)
        self.ark.bind("<Configure>", lambda e: self.rita())
        self.bind_all("<MouseWheel>", lambda e: self.ark.yview_scroll(int(-e.delta / 120), "units"))

        self.tom = ttk.Frame(self.ark, style="Sheet.TFrame")
        ttk.Label(self.tom, text="Dra hit bilder eller en mapp" if self.dnd else "Välj bilder eller en mapp",
                  style="Empty.TLabel").pack()
        ttk.Label(self.tom, text="HEIC, AVIF, WebP, PNG, JPG, TIFF, BMP och GIF",
                  style="EmptyMuted.TLabel").pack(pady=(p(4), p(16)))
        knappar = ttk.Frame(self.tom, style="Sheet.TFrame")
        knappar.pack()
        ttk.Button(knappar, text="Välj bilder…", command=self.lagg_filer).pack(side="left")
        ttk.Button(knappar, text="Välj mapp…", command=self.lagg_mapp).pack(side="left", padx=(p(8), 0))
        self.tom.place(relx=0.5, rely=0.5, anchor="center")

        rad = ttk.Frame(sida)
        self.info = ttk.Label(rad, text="", style="Muted.TLabel")
        self.info.pack(side="left")
        self.rensa_knapp = ttk.Button(rad, text="Rensa", style="Link.TButton", command=self.rensa)
        self.mer_knappar = [ttk.Button(rad, text="Lägg till mapp…", style="Link.TButton", command=self.lagg_mapp),
                            ttk.Button(rad, text="Lägg till bilder…", style="Link.TButton", command=self.lagg_filer)]

        # Inställningar
        inst = ttk.Frame(sida)
        inst.columnconfigure(1, weight=1)
        self.fmt = tk.StringVar(value="JPG")
        self.storlek = tk.StringVar(value="Original")
        self.kvalitet = tk.IntVar(value=90)
        self.gps = tk.BooleanVar(value=True)
        self.ut_mapp = tk.StringVar(value="")
        lbl = dict(style="Secondary.TLabel")
        g = dict(sticky="w", pady=p(6))

        ttk.Label(inst, text="Format", **lbl).grid(row=0, column=0, padx=(0, p(16)), **g)
        seg = ttk.Frame(inst)
        seg.grid(row=0, column=1, **g)
        for namn in FORMAT:
            ttk.Radiobutton(seg, text=namn, value=namn, variable=self.fmt, style="Seg.Toolbutton",
                            command=self.uppdatera).pack(side="left", padx=(0, 1))

        ttk.Label(inst, text="Storlek", **lbl).grid(row=1, column=0, padx=(0, p(16)), **g)
        r1 = ttk.Frame(inst)
        r1.grid(row=1, column=1, **g)
        ttk.Combobox(r1, textvariable=self.storlek, values=list(STORLEKAR), state="readonly",
                     width=22, font=self.f_body).pack(side="left")
        ttk.Label(r1, text="Kvalitet", **lbl).pack(side="left", padx=(p(24), p(8)))
        self.kval_ruta = ttk.Spinbox(r1, from_=10, to=100, increment=5, textvariable=self.kvalitet,
                                     width=5, font=self.f_body)
        self.kval_ruta.pack(side="left")

        ttk.Label(inst, text="Integritet", **lbl).grid(row=2, column=0, padx=(0, p(16)), **g)
        ttk.Checkbutton(inst, text="Ta bort GPS-position, så ingen ser var bilden togs",
                        variable=self.gps).grid(row=2, column=1, **g)

        ttk.Label(inst, text="Spara i", **lbl).grid(row=3, column=0, padx=(0, p(16)), **g)
        r3 = ttk.Frame(inst)
        r3.grid(row=3, column=1, sticky="ew", pady=p(6))
        self.ut_text = ttk.Label(r3, text="Samma mapp som originalen")
        self.ut_text.pack(side="left")
        ttk.Button(r3, text="Ändra…", style="Link.TButton", command=self.valj_ut).pack(side="left", padx=(p(8), 0))

        # Botten: förlopp och en tydlig huvudknapp
        linje = tk.Frame(sida, height=1, bg=c["line"])
        botten = ttk.Frame(sida)
        self.kor_knapp = ttk.Button(botten, style="Accent.TButton", command=self.starta)
        self.kor_knapp.pack(side="right")
        self.klar_text = ttk.Label(botten, text="", style="Secondary.TLabel")
        self.klar_text.pack(side="left")
        self.visa_knapp = ttk.Button(botten, text="Visa i Utforskaren", style="Link.TButton", command=self.visa)
        self.prog = ttk.Progressbar(botten, mode="determinate", style="Thin.Horizontal.TProgressbar")

        self.bind("<Return>", lambda e: self.starta())
        self.bind("<Control-o>", lambda e: self.lagg_filer())
        self.bind("<Delete>", lambda e: self.rensa())
        if self.dnd:
            for w in (self, self.ark, self.tom, *self.tom.winfo_children(), knappar, *knappar.winfo_children()):
                w.drop_target_register(DND_FILES)
                w.dnd_bind("<<DropEnter>>", lambda e: self.slapp_lage(True))
                w.dnd_bind("<<DropLeave>>", lambda e: self.slapp_lage(False))
                w.dnd_bind("<<Drop>>", self.slappt)
        # Packas nerifrån och upp så att kontaktarket krymper först när fönstret är lågt.
        for w, y in ((botten, 0), (linje, p(16)), (inst, (p(16), 0)), (rad, (p(8), 0))):
            w.pack(side="bottom", fill="x", pady=y)
        ark_ram.pack(fill="both", expand=True)
        self.uppdatera()

    # ---------- dra och släpp ----------
    def slapp_lage(self, pa):
        self.ark.configure(highlightbackground=self.c["accent"] if pa else self.c["line"],
                           highlightthickness=2 if pa else 1)
        return COPY

    def slappt(self, e):
        self.slapp_lage(False)
        self.lagg_till(self.tk.splitlist(e.data))
        return COPY

    # ---------- filer ----------
    def lagg_till(self, paths):
        nya = [f for f in hitta_bilder(paths) if f not in self.status]
        for f in nya:
            self.filer.append(f)
            self.status[f] = None
            self.tpool.submit(lambda f=f: self.tq.put(lambda t=tumnagel(f, self.px(96)): self.ny_tumme(*t)))
        if nya:
            self.klar_text.configure(text="")
            self.visa_knapp.pack_forget()
        self.uppdatera()

    def lagg_filer(self):
        monster = " ".join("*" + e for e in sorted(IN_EXT))
        self.lagg_till(filedialog.askopenfilenames(title="Välj bilder", filetypes=[("Bilder", monster), ("Alla filer", "*.*")]))

    def lagg_mapp(self):
        if d := filedialog.askdirectory(title="Välj mapp"):
            self.lagg_till([d])

    def rensa(self):
        if self.kor_pagar:
            return  # rensa inte mitt i en körning
        self.filer.clear()
        self.tummar.clear()
        self.status.clear()
        self.klar_text.configure(text="")
        self.visa_knapp.pack_forget()
        self.uppdatera()

    def valj_ut(self):
        if d := filedialog.askdirectory(title="Spara i"):
            self.ut_mapp.set(d)
            self.ut_text.configure(text=d)

    def visa(self):
        if self.senaste_mapp:
            os.startfile(self.senaste_mapp)

    # ---------- tillstånd ----------
    def uppdatera(self):
        n, p = len(self.filer), self.px
        if n:
            self.tom.place_forget()
            mb = sum(f.stat().st_size for f in self.filer if f.exists()) / 1e6
            storlek = f"{mb:.1f} MB".replace(".", ",") if mb >= 1 else f"{mb * 1000:.0f} kB"
            self.info.configure(text=f"{n} {'bild' if n == 1 else 'bilder'} · {storlek}")
            for b in (self.rensa_knapp, *self.mer_knappar):
                b.pack(side="right")
        else:
            self.tom.place(relx=0.5, rely=0.5, anchor="center")
            self.info.configure(text="")
            for b in (self.rensa_knapp, *self.mer_knappar):
                b.pack_forget()
        self.kval_ruta.configure(state="disabled" if self.fmt.get() == "PNG" else "normal")
        if not self.kor_pagar:
            self.kor_knapp.configure(
                text=f"Konvertera {n} {'bild' if n == 1 else 'bilder'} till {self.fmt.get()}" if n else "Konvertera",
                state="normal" if n else "disabled")
        self.rita()

    def huvudtrad(self):
        """Tk är inte trådsäkert: bakgrundstrådar lägger funktioner i self.tq, de körs här."""
        while not self.tq.empty():
            self.tq.get_nowait()()
        self.after(50, self.huvudtrad)

    def ny_tumme(self, f, im):
        if f in self.status and im:
            self.tummar[f] = ImageTk.PhotoImage(im, master=self)
            self.rita()

    def rita(self):
        if self.ritning_vantar:
            return
        self.ritning_vantar = True
        self.after_idle(self._rita)

    def _rita(self):
        self.ritning_vantar = False
        c, p, a = self.c, self.px, self.ark
        a.delete("cell")
        if not self.filer:
            a.configure(scrollregion=(0, 0, 0, 0))
            self.rull.pack_forget()
            return
        cell, gap, kant, namn_h = p(112), p(12), p(16), p(22)
        bredd = a.winfo_width()
        kol = max(1, (bredd - 2 * kant + gap) // (cell + gap))
        x0 = (bredd - (kol * (cell + gap) - gap)) // 2
        for i, f in enumerate(self.filer):
            x = x0 + (i % kol) * (cell + gap)
            y = kant + (i // kol) * (cell + namn_h + gap)
            cx, cy = x + cell // 2, y + cell // 2
            if f in self.tummar:
                a.create_image(cx, cy, image=self.tummar[f], tags="cell")
            else:
                a.create_rectangle(x + p(8), y + p(8), x + cell - p(8), y + cell - p(8),
                                   fill=c["line"], outline="", tags="cell")
            namn = f.name if len(f.name) <= 18 else f.name[:8] + "…" + f.name[-8:]
            a.create_text(cx, y + cell + p(10), text=namn, fill=c["muted"], font=self.f_small, tags="cell")
            if self.status.get(f) is not None:
                farg = c["ok"] if self.status[f] else c["err"]
                r = p(7)
                a.create_oval(x + cell - p(6) - 2 * r, y + p(6), x + cell - p(6), y + p(6) + 2 * r,
                              fill=farg, outline=c["sheet"], width=p(2), tags="cell")
        hojd = kant * 2 + ((len(self.filer) - 1) // kol + 1) * (cell + namn_h + gap)
        a.configure(scrollregion=(0, 0, bredd, hojd))
        if hojd > a.winfo_height():
            self.rull.pack(side="right", fill="y")
        else:
            self.rull.pack_forget()

    # ---------- konvertering ----------
    def starta(self):
        if not self.filer or self.kor_pagar:
            return
        self.kor_pagar = True
        filer = list(self.filer)
        opts = dict(fmt=self.fmt.get(), ut_mapp=self.ut_mapp.get() or None, kvalitet=self.kvalitet.get(),
                    max_sida=STORLEKAR[self.storlek.get()], ta_bort_gps=self.gps.get())
        self.senaste_mapp = opts["ut_mapp"] or str(filer[0].parent)
        for f in filer:
            self.status[f] = None
        self.visa_knapp.pack_forget()
        self.klar_text.pack_forget()
        self.prog.configure(maximum=len(filer), value=0)
        self.prog.pack(side="left", fill="x", expand=True, padx=(0, self.px(24)))
        self.kor_knapp.configure(state="disabled", text=f"Konverterar 0 av {len(filer)}")
        self.rita()
        klara = [0]

        def en_klar(f, lyckades):
            def ui():
                klara[0] += 1
                self.status[f] = lyckades
                self.prog.configure(value=klara[0])
                self.kor_knapp.configure(text=f"Konverterar {klara[0]} av {len(filer)}")
                self.rita()
            self.tq.put(ui)

        def jobb():
            resultat = kor_alla(filer, on_klar=en_klar, **opts)
            self.tq.put(lambda: self.klar(*resultat))

        threading.Thread(target=jobb, daemon=True).start()

    def klar(self, ok, fel, ut):
        self.kor_pagar = False
        self.prog.pack_forget()
        self.klar_text.configure(text=f"{ok} {'bild' if ok == 1 else 'bilder'} klara")
        self.klar_text.pack(side="left")
        if ok and sys.platform == "win32":
            self.visa_knapp.pack(side="left", padx=(self.px(8), 0))
        self.uppdatera()
        if fel:
            messagebox.showwarning("Några bilder gick inte", sammanfatta(ok, fel), parent=self)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(slapp_pa_ikonen(sys.argv[1:]))
    skarp_text()
    App().mainloop()
