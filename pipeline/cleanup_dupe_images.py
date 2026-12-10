#!/usr/bin/env python3
"""Löscht doppelte kleine PNG-Bilder (Signaturen/Logos) – behält jeweils 1 Exemplar."""
import os
from pathlib import Path
from collections import defaultdict
import hashlib

BILDER_DIR = Path.home() / "Documents" / "TRACE" / "data" / "bilder"
MAX_SIZE = 15_000  # nur Dateien < 15KB prüfen
MIN_DUPES = 5      # erst ab 5 identischen Kopien löschen

def md5_file(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        h.update(f.read())
    return h.hexdigest()

# Sammle alle kleinen PNGs
print("Scanne kleine PNGs...", flush=True)
hashes = defaultdict(list)
for f in BILDER_DIR.rglob("*.png"):
    if f.stat().st_size < MAX_SIZE:
        h = md5_file(f)
        hashes[h].append(f)

# Lösche Duplikate (behalte jeweils das erste)
deleted = 0
kept = 0
for h, files in hashes.items():
    if len(files) >= MIN_DUPES:
        kept += 1
        for f in files[1:]:  # erstes behalten, Rest löschen
            f.unlink()
            deleted += 1

print(f"✅ {deleted} Duplikate gelöscht ({kept} Gruppen, je 1 behalten)")
print(f"   Verbleibende Bilder: {sum(1 for _ in BILDER_DIR.rglob('*') if _.is_file())}")
