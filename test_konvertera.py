"""Självkontroll: python test_konvertera.py"""
import os
import tempfile
from pathlib import Path

from PIL import Image

from konvertera import GPS_IFD, FORMAT, hitta_bilder, konvertera

tmp = Path(tempfile.mkdtemp())

# En "iPhone-bild": HEIC, 400x200 lagrad liggande, orientation=6 (rotera 90°), med GPS och datum.
im = Image.new("RGB", (400, 200), "red")
exif = Image.Exif()
exif[0x0112] = 6
exif[0x0132] = "2024:06:01 12:00:00"
exif[GPS_IFD] = {1: "N", 2: (59.0, 20.0, 0.0)}
src = tmp / "IMG_0001.HEIC"
im.save(src, "HEIF", exif=exif.tobytes())
os.utime(src, (1_600_000_000, 1_600_000_000))

out = konvertera(src)
with Image.open(out) as o:
    assert o.format == "JPEG"
    assert o.size == (200, 400), o.size  # roterad rätt
    e = o.getexif()
    assert GPS_IFD not in e, "GPS ska vara borttagen"
    assert e.get(0x0132) == "2024:06:01 12:00:00", "datum ska vara kvar"
    assert e.get(0x0112, 1) == 1, "orientation ska inte dubbelrotera"
assert int(out.stat().st_mtime) == 1_600_000_000, "fildatum ska behållas"

# Skriver aldrig över: andra körningen ger nytt namn.
out2 = konvertera(src)
assert out2.name == "IMG_0001 (1).jpg", out2.name

# GPS kvar om man vill, max-storlek, alla format, transparens -> vit bakgrund.
with Image.open(konvertera(src, "PNG", ta_bort_gps=False, max_sida=100)) as o:
    assert max(o.size) == 100 and GPS_IFD in o.getexif()
png = tmp / "sub" / "transp.png"
png.parent.mkdir()
Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(png)
for fmt in FORMAT:
    assert konvertera(png, fmt, ut_mapp=tmp / "ut").exists()
with Image.open(tmp / "ut" / "transp.jpg") as o:
    assert o.getpixel((0, 0)) == (255, 255, 255)

# Mappar letas igenom rekursivt, okända filer hoppas över.
(tmp / "anteckning.txt").write_text("x")
names = {p.name for p in hitta_bilder([tmp])}
assert "IMG_0001.HEIC" in names and "transp.png" in names and "anteckning.txt" not in names

print("OK – alla kontroller gick igenom")
