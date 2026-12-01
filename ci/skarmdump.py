"""Körs i CI på Windows: öppnar fönstret, konverterar exempelbilder och sparar skärmdumpar."""
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image, ImageDraw, ImageGrab  # noqa: E402

import bildkonverterare as b  # noqa: E402

tmp = Path(tempfile.mkdtemp())
himlar = [("#f4a261", "#264653"), ("#e9c46a", "#2a9d8f"), ("#ffb4a2", "#6d6875"), ("#a8dadc", "#1d3557"),
          ("#ffd166", "#ef476f"), ("#cdb4db", "#3d405b"), ("#f6bd60", "#84a59d"), ("#90e0ef", "#03045e")]
for i, (topp, botten) in enumerate(himlar):
    im = Image.new("RGB", (1200, 900))
    d = ImageDraw.Draw(im)
    t, u = Image.new("RGB", (1, 1), topp).getpixel((0, 0)), Image.new("RGB", (1, 1), botten).getpixel((0, 0))
    for y in range(900):
        k = y / 899
        d.line([(0, y), (1200, y)], fill=tuple(round(t[j] * (1 - k) + u[j] * k) for j in range(3)))
    d.ellipse((700, 250, 900, 450), fill="#fff3d6")
    d.polygon([(0, 900), (300, 520 + i * 10), (650, 900)], fill=tuple(c // 2 for c in u))
    im.save(tmp / f"IMG_{4810 + i}.HEIC", "HEIF")


def vanta(app, villkor, s=30):
    slut = time.time() + s
    while not villkor() and time.time() < slut:
        app.update()
        time.sleep(0.05)
    assert villkor(), "tidsgräns"


def dump(app, namn):
    for _ in range(10):
        app.update()
        time.sleep(0.05)
    x, y = app.winfo_rootx(), app.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height())).save(namn)


b.skarp_text()
for tema in ("light", "dark"):
    app = b.App(tema)
    app.geometry("+20+20")
    if tema == "light":
        dump(app, "skarmdump-tom.png")
    app.lagg_till([tmp])
    vanta(app, lambda: app.filer and len(app.tummar) == len(app.filer))
    app.starta()
    vanta(app, lambda: not app.kor_pagar)
    assert all(app.status.values()), app.status
    dump(app, f"skarmdump-{tema}.png")
    app.destroy()
print("dra och släpp i fönstret:", app.dnd)
assert app.dnd, "tkdnd laddades inte"
