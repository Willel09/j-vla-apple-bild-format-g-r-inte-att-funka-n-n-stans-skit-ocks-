# Bildkonverterare

iPhone sparar bilder som HEIC, och det formatet går inte att öppna på halva internet. Det här programmet gör om dem till JPG, PNG, WebP eller PDF på Windows. Det läser också AVIF, WebP, PNG, JPG, TIFF, BMP och GIF.

## Ladda ner

Under **Actions → Bygg Windows .exe**, öppna senaste körningen och ladda ner **Bildkonverterare** under Artifacts. Packa upp zip-filen och kör `Bildkonverterare.exe`. Det behövs ingen installation.

## Använd

- **Snabbast:** släpp bilder eller en mapp på `Bildkonverterare.exe`-ikonen. De blir JPG bredvid originalen.
- **I fönstret:** dra in bilder eller en mapp, eller klicka på *Välj bilder*. Välj format och storlek och klicka på *Konvertera*. Enter fungerar också.
- `Ctrl+O` öppnar filväljaren och `Delete` tömmer listan.

## Vad den gör med bilderna

- Roterar rätt, så iPhone-bilder inte hamnar på sidan
- Behåller tagningsdatum, både i bilden och på filen, så sorteringen i Utforskaren stämmer
- Tar bort GPS-positionen som standard. Kryssa ur rutan om du vill ha den kvar.
- Skriver aldrig över något. Finns `IMG_1.jpg` redan blir den nya `IMG_1 (1).jpg`.
- Rör aldrig originalen

Fönstret följer Windows ljusa eller mörka läge.

## Utveckla

```
pip install -r requirements.txt
python test_konvertera.py
python bildkonverterare.py
```
