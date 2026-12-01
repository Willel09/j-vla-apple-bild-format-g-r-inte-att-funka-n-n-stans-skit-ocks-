"""Körs i CI på Windows: öppnar fönstret, konverterar exempelbilder och sparar skärmdumpar."""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import webview  # noqa: E402
from PIL import Image, ImageDraw, ImageGrab  # noqa: E402

import bildkonverterare as b  # noqa: E402

tmp = Path(tempfile.mkdtemp())
himlar = [("#f4a261", "#264653"), ("#e9c46a", "#2a9d8f"), ("#ffb4a2", "#6d6875"), ("#a8dadc", "#1d3557"),
          ("#ffd166", "#ef476f"), ("#cdb4db", "#3d405b"), ("#f6bd60", "#84a59d"), ("#90e0ef", "#03045e"),
          ("#fec89a", "#5e548e"), ("#b7e4c7", "#1b4332"), ("#ffafcc", "#3a0ca3"), ("#ffe5b4", "#7f5539")]
for i, (topp, botten) in enumerate(himlar):
    im = Image.new("RGB", (1200, 900))
    d = ImageDraw.Draw(im)
    t, u = Image.new("RGB", (1, 1), topp).getpixel((0, 0)), Image.new("RGB", (1, 1), botten).getpixel((0, 0))
    for y in range(900):
        k = y / 899
        d.line([(0, y), (1200, y)], fill=tuple(round(t[j] * (1 - k) + u[j] * k) for j in range(3)))
    d.ellipse((740, 220, 920, 400), fill="#fff3d6")
    d.polygon([(0, 900), (340 + i * 14, 480 + i * 10), (800, 900)], fill=tuple(c // 2 for c in u))
    im.save(tmp / f"IMG_{4810 + i}.HEIC", "HEIF")

api = b.Api()
fonster = b.skapa_fonster(api)
fel = []


def js(kod):
    return fonster.evaluate_js(kod)


def vanta(villkor, s=60):
    slut = time.time() + s
    while time.time() < slut:
        if villkor():
            return
        time.sleep(0.2)
    raise AssertionError("tidsgräns")


def dump(namn):
    time.sleep(0.8)
    x, y, w, h = fonster.x, fonster.y, fonster.width, fonster.height
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(namn)


def test():
    try:
        fonster.move(0, 0)
        vanta(lambda: js("typeof app") == "object")
        dump("skarmdump-tom.png")
        nya = api.lagg_till([tmp])
        js(f"app.lagdaTill({json.dumps(nya)})")
        vanta(lambda: js("document.querySelectorAll('img.laddad').length") == len(himlar))
        js("document.querySelector('label:has(input[value=WEBP])').click()")
        js("konvertera()")
        vanta(lambda: js("kor") is False and js("klara") == len(himlar))
        assert js("document.querySelectorAll('.bricka.ok').length") == len(himlar)
        assert len(list(tmp.glob("*.webp"))) == len(himlar)
        dump("skarmdump-light.png")
        js("document.documentElement.dataset.theme = 'dark'")
        dump("skarmdump-dark.png")
        js("document.querySelector('#alt').showPopover()")
        dump("skarmdump-alternativ.png")
        print("uppdateringskoll (repot måste vara publikt för 'ny'/'senaste'):", api.sok_uppdatering())
    except Exception as e:
        fel.append(repr(e))
    finally:
        fonster.destroy()


webview.start(test, icon=str(b.IKON))
assert not fel, fel
print("OK – fönstret laddade, konverterade och skärmdumpar sparades")
