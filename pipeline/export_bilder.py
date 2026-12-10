"""
Extrahiert eingebettete Bilder aus PPTX und DOCX Dateien.
Speichert sie in Kontexte/bilder/ mit index.json Zuordnung.

Nutzung:
    python3 -u export_bilder.py
"""
import json, os, sys, hashlib, zipfile, shutil
from pathlib import Path
from datetime import datetime

HOME = Path.home()
BILDER_DIR = HOME / "Documents" / "TRACE" / "data" / "bilder"
INDEX_PATH = BILDER_DIR / "index.json"

EXTENSIONS_WITH_IMAGES = {'.pptx', '.docx'}
MEDIA_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff', '.emf', '.wmf', '.svg'}
IGNORE_DIRS = {'node_modules', '.git', 'venv', '__pycache__', '.kiro', 'dist', '.wrangler', 'target', '.Trash'}

SCAN_ROOTS = [
    HOME / 'Documents',
    HOME / 'Desktop',
    HOME / 'Downloads',
    HOME / 'Library/CloudStorage/OneDrive-DeutscheBahn',
    HOME / 'Library/CloudStorage/OneDrive-FreigegebeneBibliotheken–DeutscheBahn',
]


def short_hash(path):
    """Kurzer Hash für Ordnername."""
    return hashlib.md5(str(path).encode()).hexdigest()[:8]


def extract_images_from_zip(filepath):
    """Extrahiert Bilder aus PPTX/DOCX (sind ZIP-Dateien)."""
    images = []
    try:
        with zipfile.ZipFile(str(filepath), 'r') as zf:
            for name in zf.namelist():
                # Bilder liegen unter ppt/media/ oder word/media/
                if '/media/' in name or name.startswith('media/'):
                    ext = Path(name).suffix.lower()
                    if ext in MEDIA_EXTENSIONS:
                        data = zf.read(name)
                        images.append({
                            'internal_path': name,
                            'filename': Path(name).name,
                            'data': data,
                            'size': len(data),
                        })
    except (zipfile.BadZipFile, Exception):
        pass
    return images


def get_all_files():
    """Sammelt alle PPTX/DOCX Dateien."""
    all_files = []
    seen = set()
    for base in SCAN_ROOTS:
        if not base.exists():
            continue
        for root, dirs, files in os.walk(str(base)):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith('.')]
            for f in files:
                if f.startswith('~$'):
                    continue
                fp = Path(root) / f
                if fp.suffix.lower() not in EXTENSIONS_WITH_IMAGES:
                    continue
                dup_key = f"{f}|{fp.stat().st_size}"
                if dup_key in seen:
                    continue
                seen.add(dup_key)
                all_files.append(fp)
    return all_files


def main():
    BILDER_DIR.mkdir(parents=True, exist_ok=True)
    
    # Load existing index
    if INDEX_PATH.exists():
        index = json.loads(INDEX_PATH.read_text())
    else:
        index = {}

    all_files = get_all_files()
    print(f"📸 Bilder-Export: {len(all_files)} PPTX/DOCX Dateien zu scannen")
    
    # Skip already processed
    new_files = [f for f in all_files if str(f) not in index]
    print(f"   Davon neu: {new_files.__len__()}")
    print()

    total_images = 0
    files_with_images = 0
    files_without = 0
    start = datetime.now()

    for i, filepath in enumerate(new_files):
        images = extract_images_from_zip(filepath)
        
        if images:
            # Ordner anlegen
            folder_name = short_hash(filepath)
            folder_path = BILDER_DIR / folder_name
            folder_path.mkdir(exist_ok=True)
            
            # Bilder speichern
            bild_liste = []
            for img in images:
                out_path = folder_path / img['filename']
                out_path.write_bytes(img['data'])
                bild_liste.append({
                    'datei': img['filename'],
                    'internal_path': img['internal_path'],
                    'size_kb': img['size'] // 1024,
                })
            
            # Index aktualisieren
            index[str(filepath)] = {
                'ordner': folder_name,
                'dateiname': filepath.name,
                'anzahl_bilder': len(images),
                'bilder': bild_liste,
            }
            
            total_images += len(images)
            files_with_images += 1
        else:
            files_without += 1

        if (i + 1) % 100 == 0:
            elapsed = (datetime.now() - start).total_seconds()
            speed = (i + 1) / elapsed if elapsed > 0 else 0
            print(f"  [{i+1}/{len(new_files)}] {files_with_images} mit Bildern ({total_images} Bilder), "
                  f"{files_without} ohne | {speed:.0f} Dateien/Sek")

    # Index speichern
    INDEX_PATH.write_text(json.dumps(index, indent=2, ensure_ascii=False))
    
    elapsed = (datetime.now() - start).total_seconds()
    
    # Speicherplatz berechnen
    total_size = sum(
        sum(f.stat().st_size for f in (BILDER_DIR / entry['ordner']).iterdir())
        for entry in index.values()
        if (BILDER_DIR / entry['ordner']).exists()
    )

    print(f"\n✅ Fertig in {elapsed:.0f} Sekunden")
    print(f"   Dateien gescannt: {len(new_files)}")
    print(f"   Mit Bildern: {files_with_images}")
    print(f"   Ohne Bilder: {files_without}")
    print(f"   Bilder extrahiert: {total_images}")
    print(f"   Speicher: {total_size/1024/1024:.1f} MB")
    print(f"   Index: {INDEX_PATH}")


if __name__ == "__main__":
    main()
