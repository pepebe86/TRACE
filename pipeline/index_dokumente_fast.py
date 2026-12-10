"""
Paralleles Dokument-Indexing (2 Workers) für TRACE.
Nutzt asyncio + httpx.AsyncClient mit Semaphore.

Vorteile gegenüber serieller Version:
- 2 parallele LLM-Requests → ~2x Speedup
- Per-Dokument Timeout (90 Sek) → kein Hängenbleiben
- Robustes Error-Handling pro Task

Nutzung:
    python3 index_dokumente_fast.py              # Alles indexieren
    python3 index_dokumente_fast.py --check 50   # Nur 50 Dateien (Test)
    python3 index_dokumente_fast.py --workers 1  # Fallback seriell
"""
import sqlite3, json, argparse, os, sys, asyncio
from pathlib import Path
from datetime import datetime
import httpx

sys.path.insert(0, str(Path(__file__).parent))

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
REMOTE_LLM = "http://127.0.0.1:4711/v1/chat/completions"
try:
    from llm_config import LLM_MODEL as MODEL
except Exception:
    MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback
HOME = Path.home()

EXTENSIONS = {'.docx', '.pptx', '.pdf', '.md', '.txt', '.html'}  # .xlsx ausgelassen (langsam, oft geschützt)
SKIP_EXTENSIONS = {'.xlsx'}  # Werden separat behandelt
IGNORE_DIRS = {'node_modules', '.git', 'venv', '__pycache__', '.kiro', 'dist', '.wrangler', 'target', '.Trash'}
MAX_TEXT_LEN = 30000
SKIP_PREFIXES = ['~$']
REQUEST_TIMEOUT = 90.0  # Sekunden pro LLM-Request


def extract_text(filepath):
    """Extrahiert Text aus einer Datei."""
    ext = filepath.suffix.lower()
    try:
        if ext == '.docx':
            from docx import Document
            doc = Document(str(filepath))
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    parts.append(' | '.join(c.text.strip() for c in row.cells))
            return '\n'.join(parts)

        elif ext == '.xlsx':
            # Versuch 1: openpyxl (Standard)
            try:
                from openpyxl import load_workbook
                wb = load_workbook(str(filepath), data_only=True, read_only=True)
                parts = []
                for sheet in wb.sheetnames[:5]:
                    ws = wb[sheet]
                    parts.append(f"=== Sheet: {sheet} ===")
                    row_count = 0
                    for row in ws.iter_rows(values_only=True):
                        cells = [str(c) if c is not None else "" for c in row]
                        if any(cells):
                            parts.append(' | '.join(cells))
                            row_count += 1
                            if row_count > 100:
                                parts.append(f"... ({row_count}+ Zeilen)")
                                break
                wb.close()
                text = '\n'.join(parts)
                if len(text.strip()) > 20:
                    return text
            except Exception:
                pass

            # Versuch 2: Entschlüsselung (geschützte Dateien)
            try:
                import msoffcrypto
                import io
                with open(str(filepath), 'rb') as f:
                    office_file = msoffcrypto.OfficeFile(f)
                    if office_file.is_encrypted():
                        decrypted = io.BytesIO()
                        office_file.load_key(password='')
                        office_file.decrypt(decrypted)
                        decrypted.seek(0)
                        from openpyxl import load_workbook as lw2
                        wb = lw2(decrypted, data_only=True, read_only=True)
                        parts = []
                        for sheet in wb.sheetnames[:5]:
                            ws = wb[sheet]
                            parts.append(f"=== Sheet: {sheet} ===")
                            row_count = 0
                            for row in ws.iter_rows(values_only=True):
                                cells = [str(c) if c is not None else "" for c in row]
                                if any(cells):
                                    parts.append(' | '.join(cells))
                                    row_count += 1
                                    if row_count > 100:
                                        break
                        wb.close()
                        text = '\n'.join(parts)
                        if len(text.strip()) > 20:
                            return text
            except Exception:
                pass

            # Versuch 3: pandas als Fallback (robuster)
            try:
                import pandas as pd
                dfs = pd.read_excel(str(filepath), sheet_name=None, nrows=100)
                parts = []
                for sheet_name, df in list(dfs.items())[:5]:
                    parts.append(f"=== Sheet: {sheet_name} ===")
                    parts.append(df.to_string(index=False, max_rows=100))
                return '\n'.join(parts)
            except Exception:
                pass

            return ""

        elif ext == '.pptx':
            from pptx import Presentation
            prs = Presentation(str(filepath))
            parts = []
            for i, slide in enumerate(prs.slides, 1):
                parts.append(f"=== Folie {i} ===")
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            if para.text.strip():
                                parts.append(para.text.strip())
                    if shape.has_table:
                        for row in shape.table.rows:
                            parts.append(' | '.join(c.text.strip() for c in row.cells))
            return '\n'.join(parts)

        elif ext == '.pdf':
            try:
                from PyPDF2 import PdfReader
                reader = PdfReader(str(filepath))
                parts = []
                for page in reader.pages[:30]:
                    text = page.extract_text()
                    if text and text.strip():
                        parts.append(text.strip())
                return '\n'.join(parts)
            except Exception:
                return ""

        elif ext in ('.md', '.txt', '.html'):
            encodings = ['utf-8', 'latin-1', 'cp1252']
            for enc in encodings:
                try:
                    return filepath.read_text(encoding=enc)
                except (UnicodeDecodeError, ValueError):
                    continue
            return ""

    except Exception as e:
        return f"[FEHLER: {str(e)[:100]}]"

    return ""


async def generate_summary(text, filename, client, semaphore):
    """Generiert Summary+Tags+Fakten+Personen per Remote-LLM (async, mit Timeout)."""
    return await generate_summary_direct(text, filename, client)


async def generate_summary_direct(text, filename, client):
    """Generiert Summary+Tags+Fakten+Personen per Remote-LLM (async, mit Timeout)."""
    truncated = text[:MAX_TEXT_LEN]

    prompt = f"""Analysiere dieses Dokument und antworte NUR im exakten JSON-Format (keine Erklärung):

Dateiname: {filename}
Inhalt:
{truncated}

Antwort als JSON:
{{"summary": "5-10 Sätze deutsch, was das Dokument enthält und welche Kernaussagen es macht", "tags": "tag1,tag2,tag3,tag4,tag5", "personen": "Name1 (Rolle/Kontext), Name2 (Rolle/Kontext)", "fakten": "Fakt1; Fakt2; Fakt3 (konkrete Zahlen, Daten, Entscheidungen)", "projekt": "projektname oder leer"}}"""

    try:
        resp = await asyncio.wait_for(
            client.post(REMOTE_LLM, json={
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 800,
                "temperature": 0.1,
            }),
            timeout=REQUEST_TIMEOUT
        )

        if resp.status_code != 200:
            return None

        content = resp.json()["choices"][0]["message"]["content"].strip()

        # JSON extrahieren
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            data = json.loads(content[start:end])
            return {
                "summary": data.get("summary", "")[:500],
                "tags": data.get("tags", "")[:200],
                "personen": data.get("personen", "")[:300],
                "fakten": data.get("fakten", "")[:500],
                "projekt": data.get("projekt", "")[:100],
            }
    except asyncio.TimeoutError:
        print(f"    ⏱️  TIMEOUT: {filename[:60]}")
        return None
    except Exception as e:
        print(f"    ❌ Fehler bei {filename[:40]}: {str(e)[:80]}")
        return None

    return None


def get_all_files():
    """Sammelt alle zu indexierenden Dateien."""
    all_files = []

    # Dynamisch alle OneDrive-Mounts finden
    cloud_storage = HOME / 'Library' / 'CloudStorage'
    onedrive_mounts = []
    if cloud_storage.exists():
        onedrive_mounts = [d for d in cloud_storage.iterdir() if d.is_dir() and d.name.startswith('OneDrive')]

    scan_roots = [
        HOME / 'Documents',
        HOME / 'Desktop',
        HOME / 'Downloads',
    ] + onedrive_mounts

    seen_hashes = set()

    for base in scan_roots:
        if not base.exists():
            continue
        for root, dirs, files in os.walk(str(base)):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith('.')]
            for f in files:
                if any(f.startswith(p) for p in SKIP_PREFIXES):
                    continue
                fp = Path(root) / f
                if fp.suffix.lower() not in EXTENSIONS:
                    continue

                try:
                    size = fp.stat().st_size
                except OSError:
                    continue
                dup_key = f"{f}|{size}"
                if dup_key in seen_hashes:
                    continue
                seen_hashes.add(dup_key)

                all_files.append(fp)

    return all_files


async def process_document(filepath, client, semaphore, conn, stats):
    """Verarbeitet ein einzelnes Dokument (Extract + LLM + DB)."""
    # Text extrahieren (synchron, ist CPU-gebunden)
    text = extract_text(filepath)

    if not text or len(text) < 20:
        conn.execute("""INSERT OR IGNORE INTO dokumente 
            (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, summary, indexiert_am)
            VALUES (?,?,?,?,?,?,?,?,?)""",
            (str(filepath), filepath.name, str(filepath.parent), filepath.suffix.lower(),
             filepath.stat().st_size // 1024,
             datetime.fromtimestamp(filepath.stat().st_mtime).isoformat(),
             "", "[leer/unlesbar]", datetime.now().isoformat()))
        conn.commit()
        stats['skipped'] += 1
        return

    # LLM-Summary generieren (async, mit Timeout)
    result = await generate_summary(text, filepath.name, client, semaphore)

    if result:
        conn.execute("""INSERT OR IGNORE INTO dokumente 
            (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, summary, tags, personen, fakten, projekt, indexiert_am)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (str(filepath), filepath.name, str(filepath.parent), filepath.suffix.lower(),
             filepath.stat().st_size // 1024,
             datetime.fromtimestamp(filepath.stat().st_mtime).isoformat(),
             text[:5000],
             result["summary"], result["tags"], result["personen"], result["fakten"], result["projekt"],
             datetime.now().isoformat()))

        # Volltext in Archiv-DB
        try:
            doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (str(filepath),)).fetchone()
            if doc_id:
                conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=60)
                conn_arch.execute("INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                                (doc_id[0], text))
                conn_arch.commit()
                conn_arch.close()
        except Exception:
            pass

        stats['indexed'] += 1
    else:
        conn.execute("""INSERT OR IGNORE INTO dokumente 
            (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, indexiert_am)
            VALUES (?,?,?,?,?,?,?,?)""",
            (str(filepath), filepath.name, str(filepath.parent), filepath.suffix.lower(),
             filepath.stat().st_size // 1024,
             datetime.fromtimestamp(filepath.stat().st_mtime).isoformat(),
             text[:5000], datetime.now().isoformat()))
        stats['errors'] += 1

    conn.commit()


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=int, default=0, help="Nur N Dateien verarbeiten (Test)")
    parser.add_argument("--workers", type=int, default=2, help="Anzahl paralleler LLM-Requests (default: 2)")
    args = parser.parse_args()

    conn = sqlite3.connect(str(DB_PATH), timeout=60)

    # Schema sicherstellen
    conn.execute("""CREATE TABLE IF NOT EXISTS dokumente (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pfad TEXT UNIQUE,
        dateiname TEXT,
        ordner TEXT,
        typ TEXT,
        groesse_kb INTEGER,
        geaendert TEXT,
        rohtext TEXT,
        summary TEXT,
        tags TEXT,
        personen TEXT,
        projekt TEXT,
        fakten TEXT,
        indexiert_am TEXT
    )""")
    conn.commit()

    # Bereits indexierte Pfade laden
    existing = set(row[0] for row in conn.execute("SELECT pfad FROM dokumente").fetchall())
    print(f"📚 Bereits indexiert: {len(existing)} Dokumente")

    # Alle Dateien sammeln
    all_files = get_all_files()
    new_files = [f for f in all_files if str(f) not in existing]
    print(f"📂 Gefunden: {len(all_files)} Dateien, davon {len(new_files)} neu")

    if not new_files:
        print("✅ Alles bereits indexiert.")
        return

    limit = args.check if args.check > 0 else len(new_files)
    work_files = new_files[:limit]
    print(f"🔄 Indexiere {len(work_files)} Dateien mit {args.workers} parallelen Workers + Prefetch...")
    print(f"   LLM: {MODEL} @ {REMOTE_LLM}")
    print(f"   Timeout: {REQUEST_TIMEOUT}s pro Dokument")
    print()

    semaphore = asyncio.Semaphore(args.workers)  # unused, kept for API compat
    stats = {'indexed': 0, 'errors': 0, 'skipped': 0, 'done': 0}
    start_time = datetime.now()

    # Prefetch-Cache: Text-Extraktion vorziehen (in ThreadPool)
    prefetch_cache = {}  # filepath → extracted_text
    prefetch_lock = asyncio.Lock()
    PREFETCH_AHEAD = 50  # 50 Dateien vorab extrahieren (großer Puffer für Cloud-Downloads)

    async def prefetch_worker(work_files_list):
        """Prefetcht Text-Extraktion – 4 parallele Downloads/Extraktionen."""
        loop = asyncio.get_event_loop()
        sem = asyncio.Semaphore(4)  # Max 4 parallele Extraktionen

        async def prefetch_one(fp):
            async with sem:
                while len(prefetch_cache) > PREFETCH_AHEAD * 2:
                    await asyncio.sleep(0.5)
                try:
                    text = await loop.run_in_executor(None, extract_text, fp)
                    async with prefetch_lock:
                        prefetch_cache[str(fp)] = text
                except Exception:
                    async with prefetch_lock:
                        prefetch_cache[str(fp)] = ""

        # Verarbeite in Batches von 20, max 4 gleichzeitig pro Batch
        batch_size = 20
        for i in range(0, len(work_files_list), batch_size):
            batch = work_files_list[i:i + batch_size]
            tasks = [asyncio.create_task(prefetch_one(fp)) for fp in batch]
            await asyncio.gather(*tasks, return_exceptions=True)

    async with httpx.AsyncClient(headers={"Authorization": "Bearer 5201"}, timeout=httpx.Timeout(REQUEST_TIMEOUT, connect=10.0)) as client:
        # Teste LLM-Verbindung
        try:
            test = await client.get(REMOTE_LLM.replace("/chat/completions", "/models"))
            if test.status_code != 200:
                print(f"❌ LLM nicht erreichbar: HTTP {test.status_code}")
                return
        except Exception as e:
            print(f"❌ LLM nicht erreichbar: {e}")
            return

        # Starte Prefetch als Hintergrund-Task
        prefetch_task = asyncio.create_task(prefetch_worker(work_files))

        # Producer-Consumer mit Queue
        queue = asyncio.Queue()
        for fp in work_files:
            await queue.put(fp)

        async def worker(worker_id):
            """Ein Worker zieht Dokumente aus der Queue bis sie leer ist."""
            while True:
                try:
                    filepath = queue.get_nowait()
                except asyncio.QueueEmpty:
                    break

                # Text aus Prefetch-Cache holen oder selbst extrahieren
                fp_key = str(filepath)
                text = None
                async with prefetch_lock:
                    if fp_key in prefetch_cache:
                        text = prefetch_cache.pop(fp_key)

                if text is None:
                    # Fallback: selbst extrahieren
                    text = await asyncio.get_event_loop().run_in_executor(None, extract_text, filepath)

                if not text or len(text) < 20:
                    try:
                        size_kb = filepath.stat().st_size // 1024
                        mtime = datetime.fromtimestamp(filepath.stat().st_mtime).isoformat()
                    except (OSError, FileNotFoundError):
                        stats['skipped'] += 1
                        queue.task_done()
                        continue
                    conn.execute("""INSERT OR IGNORE INTO dokumente 
                        (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, summary, indexiert_am)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                        (str(filepath), filepath.name, str(filepath.parent), filepath.suffix.lower(),
                         size_kb, mtime, "", "[leer/unlesbar]", datetime.now().isoformat()))
                    conn.commit()
                    stats['skipped'] += 1
                else:
                    # LLM-Summary (async HTTP mit Timeout)
                    result = await generate_summary_direct(text, filepath.name, client)

                    if result:
                        try:
                            size_kb = filepath.stat().st_size // 1024
                            mtime = datetime.fromtimestamp(filepath.stat().st_mtime).isoformat()
                        except (OSError, FileNotFoundError):
                            stats['skipped'] += 1
                            queue.task_done()
                            continue
                        conn.execute("""INSERT OR IGNORE INTO dokumente 
                            (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, summary, tags, personen, fakten, projekt, indexiert_am)
                            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (str(filepath), filepath.name, str(filepath.parent), filepath.suffix.lower(),
                             size_kb, mtime, text[:5000],
                             result["summary"], result["tags"], result["personen"], result["fakten"], result["projekt"],
                             datetime.now().isoformat()))

                        # Volltext in Archiv-DB
                        try:
                            doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (str(filepath),)).fetchone()
                            if doc_id:
                                conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=60)
                                conn_arch.execute("INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                                                (doc_id[0], text))
                                conn_arch.commit()
                                conn_arch.close()
                        except Exception:
                            pass

                        stats['indexed'] += 1
                    else:
                        try:
                            size_kb = filepath.stat().st_size // 1024
                            mtime = datetime.fromtimestamp(filepath.stat().st_mtime).isoformat()
                        except (OSError, FileNotFoundError):
                            stats['skipped'] += 1
                            queue.task_done()
                            continue
                        conn.execute("""INSERT OR IGNORE INTO dokumente 
                            (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, indexiert_am)
                            VALUES (?,?,?,?,?,?,?,?)""",
                            (str(filepath), filepath.name, str(filepath.parent), filepath.suffix.lower(),
                             size_kb, mtime, text[:5000], datetime.now().isoformat()))
                        stats['errors'] += 1

                    conn.commit()

                stats['done'] += 1
                if stats['done'] % 10 == 0 or stats['done'] == len(work_files):
                    elapsed = (datetime.now() - start_time).total_seconds()
                    rate = stats['done'] / elapsed * 60 if elapsed > 0 else 0
                    print(f"  [{stats['done']}/{len(work_files)}] {stats['indexed']} indexiert, {stats['errors']} Fehler, {stats['skipped']} übersprungen – {rate:.1f} Docs/Min")

                queue.task_done()

        # Starte N Worker parallel
        workers = [asyncio.create_task(worker(i)) for i in range(args.workers)]
        await asyncio.gather(*workers)

        # Prefetch beenden
        prefetch_task.cancel()
        try:
            await prefetch_task
        except asyncio.CancelledError:
            pass

    elapsed = (datetime.now() - start_time).total_seconds()
    total = conn.execute("SELECT COUNT(*) FROM dokumente").fetchone()[0]
    print(f"\n✅ Fertig in {elapsed:.0f}s ({elapsed/60:.1f} Min)")
    print(f"   Indexiert: {stats['indexed']}, Fehler: {stats['errors']}, Übersprungen: {stats['skipped']}")
    print(f"   DB total: {total} Dokumente")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
