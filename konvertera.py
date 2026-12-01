"""Kärnan: konverterar en bild (t.ex. iPhone-HEIC) till JPG/PNG/WebP/PDF. Ingen GUI här."""
import os
from pathlib import Path

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()

IN_EXT = {".heic", ".heif", ".avif", ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
FORMAT = {"JPG": ("JPEG", ".jpg"), "PNG": ("PNG", ".png"), "WEBP": ("WEBP", ".webp"), "PDF": ("PDF", ".pdf")}
GPS_IFD = 0x8825


def hitta_bilder(paths):
    """Expanderar mappar (rekursivt) till bildfiler med kända ändelser."""
    for p in map(Path, paths):
        if p.is_dir():
            yield from sorted(f for f in p.rglob("*") if f.suffix.lower() in IN_EXT)
        elif p.suffix.lower() in IN_EXT:
            yield p


def ledigt_namn(path):
    """Skriver aldrig över en befintlig fil: IMG.jpg -> IMG (1).jpg."""
    n, cand = 1, path
    while cand.exists():
        cand = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return cand


def konvertera(src, fmt="JPG", ut_mapp=None, kvalitet=90, max_sida=None, ta_bort_gps=True):
    src = Path(src)
    pil_fmt, ext = FORMAT[fmt]
    dst = ledigt_namn(Path(ut_mapp or src.parent) / (src.stem + ext))

    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)  # iPhone sparar ofta bilden liggande + en "rotera"-flagga
        exif = im.getexif()
        if ta_bort_gps:
            exif.pop(GPS_IFD, None)
        if max_sida and max(im.size) > max_sida:
            im.thumbnail((max_sida, max_sida), Image.LANCZOS)
        if pil_fmt in ("JPEG", "PDF") and im.mode != "RGB":
            rgba = im.convert("RGBA")
            im = Image.new("RGB", rgba.size, "white")
            im.paste(rgba, mask=rgba.getchannel("A"))
        kw = {"quality": kvalitet} if pil_fmt in ("JPEG", "WEBP", "PDF") else {}
        if pil_fmt != "PDF":
            kw["exif"] = exif.tobytes()
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, pil_fmt, **kw)

    st = src.stat()
    os.utime(dst, (st.st_atime, st.st_mtime))  # behåll fildatum så sortering i Utforskaren stämmer
    return dst
