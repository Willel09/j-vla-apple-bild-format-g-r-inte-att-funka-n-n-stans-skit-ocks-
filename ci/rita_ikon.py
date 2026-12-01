"""Ritar appikonen: ett foto i solnedgång med en kapsel av Liquid Glass. Kör: python ci/rita_ikon.py"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

N = 1024
UT = Path(__file__).resolve().parent.parent / "ui"


def gradient(w, h, topp, botten):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = y / (h - 1)
        d.line([(0, y), (w, y)], fill=tuple(round(topp[i] * (1 - k) + botten[i] * k) for i in range(3)))
    return im


def rundad(w, h, r, inset=0):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((inset, inset, w - 1 - inset, h - 1 - inset), r, fill=255)
    return m


def landskap(sol=(600, 190, 820, 410)):
    """Fotot: himmel, sol och två berg."""
    im = gradient(N, N, (247, 190, 128), (110, 70, 96))
    d = ImageDraw.Draw(im)
    d.ellipse(sol, fill=(255, 243, 214))
    d.polygon([(-40, 1024), (330, 470), (760, 1024)], fill=(62, 40, 64))
    d.polygon([(380, 1024), (720, 560), (1100, 1024)], fill=(38, 26, 42))
    return im


def ruta(motiv, inset, radie):
    """Rundad ruta med mjuk skugga och svagt kantljus."""
    ut = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    sk = Image.new("L", (N, N), 0)
    ImageDraw.Draw(sk).rounded_rectangle((inset + 12, inset + 26, N - inset - 12, N - inset + 14), radie, fill=90)
    ut.paste((0, 0, 0, 255), (0, 0), sk.filter(ImageFilter.GaussianBlur(18)))
    ut.paste(motiv, (0, 0), rundad(N, N, radie, inset=inset))
    rim = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle((inset + 2, inset + 2, N - inset - 3, N - inset - 3), radie - 2,
                                          outline=(255, 255, 255, 120), width=4)
    ut.alpha_composite(rim)
    return ut


foto = landskap()

# Liquid Glass-kapseln: suddig, ljusare och mättad bit av fotot under, med kantljus
x0, y0, x1, y1 = 150, 650, 874, 850
glas = foto.crop((x0 - 60, y0 - 60, x1 + 60, y1 + 60)).filter(ImageFilter.GaussianBlur(34))
glas = ImageEnhance.Color(glas).enhance(1.5)
glas = Image.blend(glas, Image.new("RGB", glas.size, (255, 250, 244)), 0.5).crop((60, 60, 60 + x1 - x0, 60 + y1 - y0))
gw, gh = glas.size
skugga = Image.new("L", (N, N), 0)
ImageDraw.Draw(skugga).rounded_rectangle((x0, y0 + 22, x1, y1 + 22), gh // 2, fill=110)
foto.paste((20, 10, 20), (0, 0), skugga.filter(ImageFilter.GaussianBlur(26)))
foto.paste(glas, (x0, y0), rundad(gw, gh, gh // 2))
kant = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
ImageDraw.Draw(kant).rounded_rectangle((2, 2, gw - 3, gh - 3), gh // 2 - 2, outline=(255, 255, 255, 255), width=6)
ljus = gradient(gw, gh, (255, 255, 255), (90, 90, 90)).convert("L")  # starkt upptill, svagt nertill
kant.putalpha(ImageChops.multiply(kant.getchannel("A"), ljus))
foto.paste(kant, (x0, y0), kant)
# en liten bärnstenslins i kapseln, samma accent som huvudknappen
lx, ly, lr = x1 - 150, (y0 + y1) // 2, 62
ImageDraw.Draw(foto).ellipse((lx - lr, ly - lr, lx + lr, ly + lr), fill=(170, 86, 22))
ImageDraw.Draw(foto).line([(lx - 26, ly + 2), (lx - 6, ly + 22), (lx + 28, ly - 20)], fill=(255, 255, 255), width=16, joint="curve")

ikon = ruta(foto, 40, 230)
# Små storlekar: bara sol och berg, större sol och mindre marginal så motivet syns i 16 px
liten = ruta(landskap(sol=(540, 150, 860, 470)), 16, 200)

STORA, SMA = (40, 48, 64, 128, 256), (16, 20, 24, 32)
bilder = [liten.resize((s, s), Image.LANCZOS) for s in SMA] + [ikon.resize((s, s), Image.LANCZOS) for s in STORA]
bilder[-1].save(UT / "ikon.ico", sizes=[(s, s) for s in SMA + STORA], append_images=bilder[:-1])
ikon.resize((128, 128), Image.LANCZOS).save(UT / "ikon.png")
ikon.resize((512, 512), Image.LANCZOS).save(Path(__file__).parent / "ikon-512.png")
print("ritade", UT / "ikon.ico")
