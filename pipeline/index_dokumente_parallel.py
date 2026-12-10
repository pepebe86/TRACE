"""
Paralleles Dokument-Indexing mit 4 Workers.
Nutzt asyncio + httpx für 4 gleichzeitige LLM-Requests.

Duplikat-sicher: Überspringt bereits indexierte Dokumente (pfad UNIQUE).
Fallback: Bei Problemen das serielle index_dokumente.py nutzen.

Stand bei Umstellung: 2.869 indexiert, 2.786 offen.
"""
import asyncio, json, sys, sqlite3, hashlib, os, time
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

WORKERS = 4  # LM Studio kann 4 parallel
MAX_TEXT_LEN = 30000
EXTENSIONS = {'.docx', '.xlsx', '.pptx', '.pdf', '.md', '.txt', '.html'}
IGNORE_DIRS = {'node_modules', '.git', 'venv', '__pycache__', '.kiro', 'dist', '.wrangler', 'target', '.Trash'}
SKIP_PREFIXES = ['~$']

SCAN_ROOTS = [
    HOME / 'Documents',
    HOME / 'Desktop',
    HOME / 'Downloads',
    HOME / 'Library/CloudStorage/OneDrive-DeutscheBahn',
    HOME / 'Library/CloudStorage/OneDrive-FreigegebeneBibliotheken–DeutscheBahn',
]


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
                            break
            wb.close()
            return '\n'.join(parts)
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
                import fitz
                doc = fitz.open(str(filepath))
                parts = []
                for page in doc[:30]:
                    text = page.get_text()
                    if text.strip():
                        parts.append(text.strip())
                doc.close()
                return '\n'.join(parts)
            except:
                return ""
        elif ext in ('.md', '.txt', '.html'):
            for enc in ['utf-8', 'latin-1', 'cp1252']:
                try:
                    return filepath.read_text(encoding=enc)
                except:
                    continue
    except Exception:
        pass
    return ""


def get_all_new_files():
    """Sammelt alle noch nicht indexierten Dateien."""
    conn = sqlite3.connect(str(DB_PATH), timeout=60)
    existing = set(row[0] for row in conn.execute("SELECT pfad FROM dokumente").fetchall())
    conn.close()

    all_files = []
    seen = set()
    for base in SCAN_ROOTS:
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
                if str(fp) in existing:
                    continue
                dup_key = f"{f}|{fp.stat().st_size}"
                if dup_key in seen:
                    continue
                seen.add(dup_key)
                all_files.append(fp)

    return all_files


async def process_document(filepath, client, semaphore):
    """Verarbeitet ein einzelnes Dokument (unter Semaphore)."""
    async with semaphore:
        # Text extrahieren (sync, aber schnell)
        text = await asyncio.get_event_loop().run_in_executor(None, extract_text, filepath)
        
        if not text or len(text) < 20:
            # Leere Datei → trotzdem markieren
            return {'filepath': filepath, 'result': None, 'text': '', 'empty': True}

        # LLM-Call (async)
        truncated = text[:MAX_TEXT_LEN]
        prompt = f"""Analysiere dieses Dokument und antworte NUR im exakten JSON-Format (keine Erklärung):

Dateiname: {filepath.name}
Inhalt:
{truncated}

Antwort als JSON:
{{"summary": "5-10 Sätze deutsch, was das Dokument enthält und welche Kernaussagen es macht", "tags": "tag1,tag2,tag3,tag4,tag5", "personen": "Name1 (Rolle/Kontext), Name2 (Rolle/Kontext)", "fakten": "Fakt1; Fakt2; Fakt3 (konkrete Zahlen, Daten, Entscheidungen)", "projekt": "projektname oder leer"}}"""

        try:
            resp = await client.post(REMOTE_LLM, json={
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 800,
                "temperature": 0.1,
            }, timeout=90.0)

            if resp.status_code != 200:
                return {'filepath': filepath, 'result': None, 'text': text, 'empty': False}

            content = resp.json()["choices"][0]["message"]["content"].strip()
            start = content.find("{")
            end = content.rfind("}") + 1
            if start >= 0 and end > start:
                data = json.loads(content[start:end])
                result = {
                    "summary": data.get("summary", "")[:500],
                    "tags": data.get("tags", "")[:200],
                    "personen": data.get("personen", "")[:300],
                    "fakten": data.get("fakten", "")[:500],
                    "projekt": data.get("projekt", "")[:100],
                }
                return {'filepath': filepath, 'result': result, 'text': text, 'empty': False}
        except Exception:
            pass

        return {'filepath': filepath, 'result': None, 'text': text, 'empty': False}


async def main():
    files = get_all_new_files()
    print(f"📚 Paralleles Dokument-Indexing ({WORKERS} Workers)")
    print(f"   {len(files)} Dateien zu verarbeiten")
    print(f"   LLM: {MODEL} @ {REMOTE_LLM}")
    print()

    if not files:
        print("✅ Alles bereits indexiert.")
        return

    # Test LLM
    async with httpx.AsyncClient(headers={"Authorization": "Bearer 5201"}, timeout=10.0) as test_client:
        try:
            r = await test_client.get(REMOTE_LLM.replace("/chat/completions", "/models"))
            if r.status_code != 200:
                print(f"❌ LLM nicht erreichbar: HTTP {r.status_code}")
                return
        except Exception as e:
            print(f"❌ LLM nicht erreichbar: {e}")
            return
    print(f"   ✅ LLM erreichbar")

    semaphore = asyncio.Semaphore(WORKERS)
    indexed = 0
    errors = 0
    start_time = time.time()

    conn = sqlite3.connect(str(DB_PATH), timeout=60)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=60)

    # Verarbeite in Batches von 20
    batch_size = 20
    for batch_start in range(0, len(files), batch_size):
        batch = files[batch_start:batch_start + batch_size]

        async with httpx.AsyncClient(headers={"Authorization": "Bearer 5201"}, timeout=90.0) as client:
            tasks = [process_document(fp, client, semaphore) for fp in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        for res in results:
            if isinstance(res, Exception):
                errors += 1
                continue

            fp = res['filepath']
            
            if res['empty']:
                conn.execute("""INSERT OR IGNORE INTO dokumente 
                    (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, summary, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?,?)""",
                    (str(fp), fp.name, str(fp.parent), fp.suffix.lower(),
                     fp.stat().st_size // 1024,
                     datetime.fromtimestamp(fp.stat().st_mtime).isoformat(),
                     "", "[leer/unlesbar]", datetime.now().isoformat()))
                continue

            if res['result']:
                r = res['result']
                text = res['text']
                conn.execute("""INSERT OR IGNORE INTO dokumente 
                    (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, rohtext_kurz, summary, tags, personen, fakten, projekt, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (str(fp), fp.name, str(fp.parent), fp.suffix.lower(),
                     fp.stat().st_size // 1024,
                     datetime.fromtimestamp(fp.stat().st_mtime).isoformat(),
                     text[:5000], text[:1000],
                     r["summary"], r["tags"], r["personen"], r["fakten"], r["projekt"],
                     datetime.now().isoformat()))

                # Archiv-DB
                doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (str(fp),)).fetchone()
                if doc_id:
                    conn_arch.execute("INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                                    (doc_id[0], text))
                indexed += 1
            else:
                conn.execute("""INSERT OR IGNORE INTO dokumente 
                    (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (str(fp), fp.name, str(fp.parent), fp.suffix.lower(),
                     fp.stat().st_size // 1024,
                     datetime.fromtimestamp(fp.stat().st_mtime).isoformat(),
                     res['text'][:5000], datetime.now().isoformat()))
                errors += 1

        conn.commit()
        conn_arch.commit()

        elapsed = time.time() - start_time
        total_done = batch_start + len(batch)
        speed = total_done / elapsed if elapsed > 0 else 0
        remaining = (len(files) - total_done) / speed / 60 if speed > 0 else 0

        if total_done % 50 == 0 or total_done == len(files):
            print(f"  [{total_done}/{len(files)}] {indexed} indexiert, {errors} Fehler | "
                  f"{speed:.1f} Docs/Sek | ~{remaining:.0f} Min verbleibend")

    # FTS5 update
    conn_arch.execute("INSERT INTO fts_dokumente(fts_dokumente) VALUES('rebuild')")
    conn_arch.commit()
    conn.close()
    conn_arch.close()

    elapsed = time.time() - start_time
    print(f"\n✅ Fertig in {elapsed/60:.0f} Min | {indexed} indexiert, {errors} Fehler")


if __name__ == "__main__":
    asyncio.run(main())
