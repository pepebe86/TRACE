"""Import ProcLib Markdown-Dateien in die TRACE-DB."""
import sqlite3, re, json
from pathlib import Path
from datetime import datetime

TRACE = Path.home() / "Documents" / "TRACE"
DB_PATH = TRACE / "data" / "kontext.db"
ARCHIV_PATH = TRACE / "data" / "kontext_archiv.db"
PROCLIB_DIR = TRACE / "inbox" / "proclib"

def parse_frontmatter(text):
    """Parse YAML-ähnliches Frontmatter."""
    meta = {}
    if not text.startswith("---"):
        return meta, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return meta, text
    for line in parts[1].strip().split("\n"):
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip()] = val.strip().strip("\"")
    return meta, parts[2].strip()

def main():
    if not PROCLIB_DIR.exists():
        print("Kein proclib-Ordner in inbox/")
        return

    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=30)

    # Zähle bereits importierte
    existing = set(r[0] for r in conn.execute(
        "SELECT pfad FROM dokumente WHERE pfad LIKE 'proclib://%'").fetchall())

    imported = 0
    skipped = 0

    for md_file in sorted(PROCLIB_DIR.rglob("*.md")):
        text = md_file.read_text(encoding="utf-8", errors="ignore")
        meta, body = parse_frontmatter(text)

        facet = meta.get("facet", "unknown")
        elem_id = meta.get("id", "")
        name = meta.get("name", md_file.stem)
        state = meta.get("state", "")
        parent = meta.get("parent", "")
        source = meta.get("source", "proclib")
        elem_type = meta.get("type", "")

        pfad = f"proclib://{facet}/{elem_id}"
        if pfad in existing:
            skipped += 1
            continue

        # Ordner-Name für Anzeige
        folder_map = {
            "processes": "ProcLib: Prozesse",
            "it": "ProcLib: Systeme",
            "knowledge": "ProcLib: Mitgeltende Dokumente",
            "risks": "ProcLib: Risiken",
            "standards": "ProcLib: Normen",
            "learning": "ProcLib: Lernen",
            "products": "ProcLib: Input/Output/Product",
            "strategy": "ProcLib: Strategie",
            "organization": "ProcLib: Orga/Rollen",
        }
        ordner = folder_map.get(facet, f"ProcLib: {facet}")

        # Tags generieren
        tags = f"proclib,{facet},{elem_type}"
        if state:
            tags += f",{state}"

        # Body kürzen für rohtext (max 5000 Zeichen)
        rohtext = body[:5000]

        try:
            conn.execute("""
                INSERT OR IGNORE INTO dokumente
                (pfad, dateiname, ordner, typ, geaendert, rohtext, tags, indexiert_am)
                VALUES (?,?,?,?,?,?,?,?)
            """, (pfad, name, ordner, ".md", datetime.now().isoformat(),
                  rohtext, tags, datetime.now().isoformat()))

            # Volltext in Archiv
            row = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (pfad,)).fetchone()
            if row and body:
                conn_arch.execute(
                    "INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                    (row[0], body[:50000]))

            imported += 1
            if imported % 500 == 0:
                conn.commit()
                conn_arch.commit()
                print(f"  {imported} importiert...", flush=True)
        except Exception as e:
            pass

    conn.commit()
    conn_arch.commit()

    # FTS5 Rebuild
    print("  FTS5-Rebuild...", flush=True)
    try:
        conn_arch.execute("INSERT INTO fts_dokumente(fts_dokumente) VALUES('rebuild');")
        conn_arch.commit()
    except Exception:
        pass

    conn.close()
    conn_arch.close()

    print(f"  Importiert: {imported}")
    print(f"  Übersprungen (Duplikate): {skipped}")
    print(f"  Gesamt in DB: {imported + skipped + len(existing)}")

if __name__ == "__main__":
    main()
