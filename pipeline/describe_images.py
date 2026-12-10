"""
Phase 5: Vision-Beschreibung der Bilder
========================================
Beschreibt relevante Bilder per Qwen3-VL-8B und speichert die Beschreibung
in der kontext.db (neue Tabelle: bilder_beschreibungen).

Filtert: Nur PNG/JPG > 20KB (EMF/SVG/winzige Icons werden übersprungen)

Nutzung:
    python3 describe_images.py              # Alle beschreiben
    python3 describe_images.py --check 5    # Nur 5 testen
    python3 describe_images.py --stats      # Fortschritt anzeigen
"""
import asyncio
import base64
import json
import sqlite3
import sys
import argparse
from datetime import datetime
from pathlib import Path

import httpx

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
BILDER_DIR = Path.home() / "Documents" / "TRACE" / "data" / "bilder"
REMOTE_LLM = "http://127.0.0.1:4711/v1/chat/completions"
MODEL = "Qwen3-VL-8B-Instruct-MLX-4bit"

# Filter
MIN_SIZE = 20000  # 20 KB
SKIP_EXTENSIONS = {'.emf', '.wmf', '.svg'}
ALLOWED_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.tiff', '.bmp'}

REQUEST_TIMEOUT = 60.0


def ensure_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS bilder_beschreibungen (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pfad TEXT UNIQUE,
        ordner TEXT,
        dateiname TEXT,
        beschreibung TEXT,
        tags TEXT,
        groesse_kb INTEGER,
        erstellt_am TEXT
    )""")
    conn.commit()


def get_relevant_images() -> list:
    """Findet alle relevanten Bilder (PNG/JPG > 20KB, nicht einfarbig/low-content)."""
    from PIL import Image
    import numpy as np

    images = []
    skipped_ext = 0
    skipped_size = 0
    skipped_variance = 0

    for f in BILDER_DIR.rglob('*'):
        if not f.is_file() or f.name == 'index.json':
            continue
        ext = f.suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            skipped_ext += 1
            continue
        if f.stat().st_size < MIN_SIZE:
            skipped_size += 1
            continue

        # Varianz-Check: einfarbige/leere Bilder überspringen
        try:
            img = Image.open(f).convert('L').resize((64, 64))
            arr = np.array(img)
            if arr.std() < 25:  # Zu wenig visuelle Komplexität
                skipped_variance += 1
                continue
            # Foto-Filter: RGB-Farbenvielfalt prüfen
            img_rgb = Image.open(f).convert('RGB').resize((64, 64))
            arr_rgb = np.array(img_rgb)
            unique_colors = len(np.unique(arr_rgb.reshape(-1, 3), axis=0))
            if unique_colors > 2500 and f.stat().st_size < 400000:
                # Viele Farben + klein = wahrscheinlich Foto ohne Informationswert
                skipped_variance += 1
                continue
        except Exception:
            continue

        images.append(f)

    print(f"  Filter: {skipped_ext} falsche Extension, {skipped_size} zu klein, {skipped_variance} zu einfach")
    return images


async def describe_image(filepath: Path, client: httpx.AsyncClient) -> dict:
    """Beschreibt ein Bild per Vision-LLM."""
    # Bild als base64 laden
    img_data = filepath.read_bytes()
    b64 = base64.b64encode(img_data).decode('utf-8')
    
    # MIME-Type
    ext = filepath.suffix.lower()
    mime = {'png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', 
            '.gif': 'image/gif', '.tiff': 'image/tiff', '.bmp': 'image/bmp'}
    content_type = mime.get(ext, 'image/png')

    try:
        resp = await asyncio.wait_for(
            client.post(REMOTE_LLM, json={
                "model": MODEL,
                "messages": [{
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{content_type};base64,{b64}"}
                        },
                        {
                            "type": "text",
                            "text": "Beschreibe dieses Bild auf Deutsch in 2-4 Sätzen. Was zeigt es? Wenn es ein Diagramm/Organigramm ist, nenne die Struktur und wichtige Begriffe. Antworte NUR mit der Beschreibung, kein JSON."
                        }
                    ]
                }],
                "max_tokens": 200,
                "temperature": 0.1,
            }),
            timeout=REQUEST_TIMEOUT
        )

        if resp.status_code != 200:
            return None

        content = resp.json()["choices"][0]["message"]["content"].strip()
        
        # Tags aus Beschreibung ableiten (erste 5 Substantive/Begriffe)
        words = [w for w in content.split() if len(w) > 4 and w[0].isupper()][:5]
        tags = ",".join(words) if words else ""

        return {"beschreibung": content[:500], "tags": tags[:200]}

    except asyncio.TimeoutError:
        return None
    except Exception:
        return None


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=int, default=0, help="Nur N Bilder testen")
    parser.add_argument("--stats", action="store_true", help="Nur Fortschritt anzeigen")
    parser.add_argument("--workers", type=int, default=1, help="Parallele Requests")
    args = parser.parse_args()

    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    ensure_schema(conn)

    # Bereits beschriebene Bilder
    existing = set(r[0] for r in conn.execute("SELECT pfad FROM bilder_beschreibungen").fetchall())

    # Alle relevanten Bilder
    all_images = get_relevant_images()
    new_images = [f for f in all_images if str(f) not in existing]

    if args.stats:
        print(f"Bilder gesamt (relevant): {len(all_images)}")
        print(f"Bereits beschrieben: {len(existing)}")
        print(f"Noch offen: {len(new_images)}")
        conn.close()
        return

    print(f"📸 Relevante Bilder: {len(all_images)}")
    print(f"📝 Bereits beschrieben: {len(existing)}")
    print(f"🔄 Neu zu beschreiben: {len(new_images)}")

    if not new_images:
        print("✅ Alle Bilder bereits beschrieben.")
        conn.close()
        return

    limit = args.check if args.check > 0 else len(new_images)
    work = new_images[:limit]
    print(f"🖼️  Beschreibe {len(work)} Bilder mit {MODEL}...")
    print()

    described = 0
    errors = 0
    start_time = datetime.now()

    async with httpx.AsyncClient(headers={"Authorization": "Bearer 5201"}, timeout=httpx.Timeout(REQUEST_TIMEOUT, connect=10.0)) as client:
        # LLM-Test
        try:
            test = await client.get(REMOTE_LLM.replace("/chat/completions", "/models"))
            if test.status_code != 200:
                print(f"❌ LLM nicht erreichbar: HTTP {test.status_code}")
                conn.close()
                return
        except Exception as e:
            print(f"❌ LLM nicht erreichbar: {e}")
            conn.close()
            return

        sem = asyncio.Semaphore(args.workers)
        lock = asyncio.Lock()

        async def process_one(i, filepath):
            nonlocal described, errors
            async with sem:
                result = await describe_image(filepath, client)

            async with lock:
                if result:
                    rel_path = str(filepath)
                    ordner = filepath.parent.name
                    conn.execute("""INSERT OR IGNORE INTO bilder_beschreibungen
                        (pfad, ordner, dateiname, beschreibung, tags, groesse_kb, erstellt_am)
                        VALUES (?,?,?,?,?,?,?)""",
                        (rel_path, ordner, filepath.name, result["beschreibung"],
                         result["tags"], filepath.stat().st_size // 1024,
                         datetime.now().isoformat()))
                    conn.commit()
                    described += 1
                else:
                    errors += 1

                done = described + errors
                if done % 10 == 0 or done == len(work):
                    elapsed = (datetime.now() - start_time).total_seconds()
                    rate = done / elapsed * 60 if elapsed > 0 else 0
                    print(f"  [{done}/{len(work)}] {described} beschrieben, {errors} Fehler – {rate:.1f} Bilder/Min")

        tasks = [asyncio.create_task(process_one(i, fp)) for i, fp in enumerate(work)]
        await asyncio.gather(*tasks, return_exceptions=True)

    elapsed = (datetime.now() - start_time).total_seconds()
    print(f"\n✅ Fertig in {elapsed:.0f}s")
    print(f"   Beschrieben: {described}, Fehler: {errors}")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
