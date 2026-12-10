#!/usr/bin/env python3
"""
Importiert OneNote-Seiten aus den lokalen App-DBs in TRACE.
Keine API, kein Token – liest direkt aus dem OneNote-Cache.

Usage:
    python3 import_onenote_local.py
"""
import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
ONENOTE_DIR = Path.home() / "Library/Containers/com.microsoft.onenote.mac/Data/Library/Application Support/Microsoft User Data/OneNote/15.0/FullTextSearchIndex"


def main():
    print("📓 OneNote-Import aus lokalen App-Daten")
    print("=" * 50)

    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=30)
    imported = 0
    skipped = 0

    for db_file in ONENOTE_DIR.glob("*.db"):
        try:
            on_conn = sqlite3.connect(str(db_file))
            on_conn.row_factory = sqlite3.Row

            # Alle Seiten mit Titel
            entities = on_conn.execute(
                "SELECT rowid, Title, LastModifiedTime FROM Entities WHERE Title != '' AND Title IS NOT NULL"
            ).fetchall()

            for entity in entities:
                title = entity["Title"].strip()
                if not title or title == "Neuer Abschnitt 1":
                    continue

                # Text der Seite zusammenbauen
                elements = on_conn.execute(
                    "SELECT Text FROM PageElements WHERE EntityRowId = ? AND Text IS NOT NULL AND Text != ''",
                    (entity["rowid"],)
                ).fetchall()
                
                volltext = "\n".join(e["Text"] for e in elements)
                if len(volltext) < 10:
                    skipped += 1
                    continue

                # Unique path
                pfad = f"onenote_local://{db_file.stem}/{title}"

                # In DB speichern
                try:
                    conn.execute("""
                        INSERT OR IGNORE INTO dokumente
                        (pfad, dateiname, ordner, typ, rohtext, summary, tags, indexiert_am)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (pfad, title[:100], "onenote", ".onenote",
                          volltext[:5000], None, "onenote",
                          datetime.now().isoformat()))

                    doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (pfad,)).fetchone()
                    if doc_id:
                        conn_arch.execute(
                            "INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?, ?)",
                            (doc_id[0], volltext[:50000]))
                        imported += 1
                except sqlite3.IntegrityError:
                    skipped += 1

            on_conn.close()
        except Exception as e:
            continue

    conn.commit()
    conn_arch.commit()

    # FTS5 Rebuild
    print("  🔄 FTS5-Rebuild...")
    conn_arch.execute("INSERT INTO fts_dokumente(fts_dokumente) VALUES('rebuild');")
    conn_arch.commit()

    conn.close()
    conn_arch.close()

    print(f"\n✅ {imported} OneNote-Seiten importiert, {skipped} übersprungen")


if __name__ == "__main__":
    main()
