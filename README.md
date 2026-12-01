# Bildkonverterare

För att iPhones HEIC-bilder inte funkar någonstans. Konverterar HEIC/HEIF/AVIF/WebP/PNG/JPG/BMP/TIFF/GIF till **JPG, PNG, WebP eller PDF**.

## Ladda ner
Gå till fliken **Actions → Bygg Windows .exe → senaste körningen → Artifacts → Bildkonverterare**, packa upp zip-filen och kör `Bildkonverterare.exe`. Ingen installation.

## Använd
- **Snabbast:** dra bilder eller en hel mapp och släpp dem på `Bildkonverterare.exe`-ikonen. De blir JPG bredvid originalen.
- **Fönstret:** dubbelklicka på exe-filen, lägg till bilder/mapp, välj format, storlek och kvalitet, klicka *Konvertera* (eller Enter).

## Bra att veta
- Bilder roteras rätt (iPhone-bilder hamnar inte på sidan) och behåller datum, både i bildinfon och filens datum.
- GPS-position tas bort som standard, så du inte råkar dela var du bor. Kryssa ur om du vill ha kvar den.
- Skriver aldrig över filer: finns `IMG_1.jpg` redan blir det `IMG_1 (1).jpg`.
- Originalen rörs aldrig.

## Utveckla
```
pip install -r requirements.txt
python test_konvertera.py
python bildkonverterare.py
```
