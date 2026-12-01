"""Självkontroll: python test_uppdatera.py"""
import tempfile
from pathlib import Path

from uppdatera import byt_exe, nyare

assert nyare("1.10", "1.9") and nyare("v2.0", "1.99") and not nyare("1.6", "1.6")
assert not nyare("1.7", "dev") and not nyare("dev", "1.0")

d = Path(tempfile.mkdtemp())
exe, ny = d / "Bildkonverterare.exe", d / "Bildkonverterare.exe.ny"
exe.write_bytes(b"MZ gammal")
ny.write_bytes(b"MZ ny")
byt_exe(exe, ny)
assert exe.read_bytes() == b"MZ ny" and (d / "Bildkonverterare.exe.gammal").read_bytes() == b"MZ gammal"

# Misslyckas bytet ska den gamla ligga kvar orörd.
exe.write_bytes(b"MZ v2")
try:
    byt_exe(exe, d / "finns-inte.exe")
except FileNotFoundError:
    pass
assert exe.read_bytes() == b"MZ v2"
print("OK – uppdateringskontroller gick igenom")
