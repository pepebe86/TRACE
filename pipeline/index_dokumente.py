"""
Indexiert alle Dokumente in die kontext.db.
Nutzt qwen3-coder-30b auf dem Remote-Mac für Summaries.

Ablauf:
1. Scannt alle Ordner aus alle_dokumentordner.json
2. Extrahiert Text per read_office.py Logik
3. Generiert Summary+Tags per Remote-LLM
4. Schreibt in kontext.db (Tabelle: dokumente)
5. Markiert indexierte Dateien (Duplikat-Vermeidung)

Nutzung:
    python3 index_dokumente.py              # Alles indexieren
    python3 index_dokumente.py --check 10   # Nur erste 10, Output prüfen
"""
import sqlite3, json, argparse, os, sys, hashlib
from pathlib import Path
from datetime import datetime
import httpx
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

sys.path.insert(0, str(Path(__file__).parent))

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
ORDNER_JSON = Path.home() / "Documents" / "TRACE" / "data" / "alle_dokumentordner.json"
REMOTE_LLM = "http://127.0.0.1:4711/v1/chat/completions"
MODEL = _CENTRAL_MODEL  # 30B MoE, 128K Kontext, kein Thinking
HOME = Path.home()

EXTENSIONS = {'.docx', '.xlsx', '.pptx', '.pdf', '.md', '.txt', '.html'}
IGNORE_DIRS = {'node_modules', '.git', 'venv', '__pycache__', '.kiro', 'dist', '.wrangler', 'target', '.Trash'}
MAX_TEXT_LEN = 30000  # 30K Zeichen ans LLM (128K Kontext = ~100K Zeichen möglich)
SKIP_PREFIXES = ['~$']  # Temp-Dateien


def ensure_schema(conn):
    """Erstellt dokumente-Tabelle falls nicht vorhanden."""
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
        indexiert_am TEXT
    )""")
    conn.commit()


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
            for sheet in wb.sheetnames[:5]:  # Max 5 Sheets
                ws = wb[sheet]
                parts.append(f"=== Sheet: {sheet} ===")
                row_count = 0
                for row in ws.iter_rows(values_only=True):
                    cells = [str(c) if c is not None else "" for c in row]
                    if any(cells):
                        parts.append(' | '.join(cells))
                        row_count += 1
                        if row_count > 100:  # Max 100 Zeilen pro Sheet
                            parts.append(f"... ({row_count}+ Zeilen)")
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
                from PyPDF2 import PdfReader
                reader = PdfReader(str(filepath))
                parts = []
                for page in reader.pages[:30]:  # Max 30 Seiten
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


def generate_summary(text, filename, client):
    """Generiert Summary+Tags+Fakten+Personen per Remote-LLM."""
    truncated = text[:MAX_TEXT_LEN]

    prompt = f"""Analysiere dieses Dokument und antworte NUR im exakten JSON-Format (keine Erklärung):

Dateiname: {filename}
Inhalt:
{truncated}

Antwort als JSON:
{{"summary": "5-10 Sätze deutsch, was das Dokument enthält und welche Kernaussagen es macht", "tags": "tag1,tag2,tag3,tag4,tag5", "personen": "Name1 (Rolle/Kontext), Name2 (Rolle/Kontext)", "fakten": "Fakt1; Fakt2; Fakt3 (konkrete Zahlen, Daten, Entscheidungen)", "projekt": "projektname oder leer"}}"""

    try:
        resp = client.post(REMOTE_LLM, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 800,
            "temperature": 0.1,
        }, timeout=60.0)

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
    except Exception as e:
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

    seen_hashes = set()  # Für Duplikat-Erkennung (Dateiname + Größe)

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
                
                # Duplikat-Check (gleicher Name + gleiche Größe = wahrscheinlich gleich)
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=int, default=0, help="Nur N Dateien verarbeiten (Test)")
    args = parser.parse_args()

    conn = sqlite3.connect(str(DB_PATH), timeout=60)
    ensure_schema(conn)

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
    print(f"🔄 Indexiere {min(limit, len(new_files))} Dateien...")
    print(f"   LLM: {MODEL} @ {REMOTE_LLM}")
    print()

    indexed = 0
    errors = 0

    with httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=60.0) as client:
        # Teste LLM-Verbindung
        try:
            test = client.get(REMOTE_LLM.replace("/chat/completions", "/models"))
            if test.status_code != 200:
                print(f"❌ LLM nicht erreichbar: HTTP {test.status_code}")
                return
        except Exception as e:
            print(f"❌ LLM nicht erreichbar: {e}")
            return

        for i, filepath in enumerate(new_files[:limit]):
            rel_path = str(filepath.relative_to(HOME)) if str(filepath).startswith(str(HOME)) else str(filepath)

            # Text extrahieren
            text = extract_text(filepath)
            if not text or len(text) < 20:
                # Leere/unlesbare Datei – trotzdem markieren
                conn.execute("""INSERT OR IGNORE INTO dokumente 
                    (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, summary, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?,?)""",
                    (str(filepath), filepath.name, str(filepath.parent), filepath.suffix.lower(),
                     filepath.stat().st_size // 1024, 
                     datetime.fromtimestamp(filepath.stat().st_mtime).isoformat(),
                     "", "[leer/unlesbar]", datetime.now().isoformat()))
                conn.commit()
                continue

            # LLM-Summary generieren
            result = generate_summary(text, filepath.name, client)

            if result:
                conn.execute("""INSERT OR IGNORE INTO dokumente 
                    (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, rohtext_kurz, summary, tags, personen, fakten, projekt, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (str(filepath), filepath.name, str(filepath.parent), filepath.suffix.lower(),
                     filepath.stat().st_size // 1024,
                     datetime.fromtimestamp(filepath.stat().st_mtime).isoformat(),
                     text[:5000],  # Rohtext kurz in Haupt-DB
                     text[:1000],  # rohtext_kurz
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
                
                indexed += 1
            else:
                # Ohne Summary speichern (Text haben wir trotzdem)
                conn.execute("""INSERT OR IGNORE INTO dokumente 
                    (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (str(filepath), filepath.name, str(filepath.parent), filepath.suffix.lower(),
                     filepath.stat().st_size // 1024,
                     datetime.fromtimestamp(filepath.stat().st_mtime).isoformat(),
                     text[:5000], datetime.now().isoformat()))
                errors += 1

            conn.commit()

            if (i + 1) % 10 == 0 or (args.check and i + 1 == limit):
                print(f"  [{i+1}/{min(limit, len(new_files))}] {indexed} indexiert, {errors} Fehler – {filepath.name[:50]}")

    total = conn.execute("SELECT COUNT(*) FROM dokumente").fetchone()[0]
    print(f"\n✅ Fertig: {indexed} neu indexiert, {errors} Fehler")
    print(f"   DB total: {total} Dokumente")
    conn.close()


if __name__ == "__main__":
    main()
