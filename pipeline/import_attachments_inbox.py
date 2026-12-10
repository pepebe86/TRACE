"""
Importiert gesammelte Mail-Attachments aus inbox/attachments/ in die DB.
Liest manifest.json + Text-Dateien + Bilder.
"""
import json
import sqlite3
import shutil
from datetime import datetime
from pathlib import Path

TRACE = Path.home() / "Documents" / "TRACE"
DB_PATH = TRACE / "data" / "kontext.db"
ARCHIV_PATH = TRACE / "data" / "kontext_archiv.db"
BILDER_DIR = TRACE / "data" / "bilder"
INBOX_DIR = TRACE / "inbox" / "attachments"

def main():
    manifest_path = INBOX_DIR / "manifest.json"
    if not manifest_path.exists():
        print("  Kein manifest.json in inbox/attachments/ – nichts zu importieren.")
        return

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not manifest:
        print("  manifest.json leer – nichts zu tun.")
        return

    files_dir = INBOX_DIR / "files"
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=10)

    # Dedup
    existing = set(
        f"{r[0]}|{r[1]}"
        for r in conn.execute("SELECT dateiname, groesse_kb FROM dokumente WHERE dateiname IS NOT NULL").fetchall()
    )

    imported = 0
    for entry in manifest:
        att_name = entry["filename"]
        size_kb = entry["size_kb"]

        if f"{att_name}|{size_kb}" in existing:
            continue

        # Text lesen
        text_file = files_dir / entry["text_file"]
        text = text_file.read_text(encoding="utf-8") if text_file.exists() else ""

        # In DB
        pfad = f"mail_attachment://{entry['msg_id']}/{entry['att_id']}"
        conn.execute("""INSERT OR IGNORE INTO dokumente
            (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, indexiert_am)
            VALUES (?,?,?,?,?,?,?,?)""",
            (pfad, att_name, f"Mail: {entry['subject'][:80]}", entry["ext"], size_kb,
             entry["received"], text[:5000], datetime.now().isoformat()))
        conn.commit()

        # Volltext in Archiv
        doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (pfad,)).fetchone()
        if doc_id and text:
            conn_arch.execute(
                "INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                (doc_id[0], text))
            conn_arch.commit()

        # Bilder in BILDER_DIR kopieren
        for img_rel in entry.get("images", []):
            src = files_dir / img_rel
            if src.exists():
                dest_dir = BILDER_DIR / f"mail_{doc_id[0]}" if doc_id else BILDER_DIR / "unsorted"
                dest_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(src), str(dest_dir / src.name))

        existing.add(f"{att_name}|{size_kb}")
        imported += 1

    conn.close()
    conn_arch.close()

    # Aufräumen
    if imported > 0:
        shutil.rmtree(str(files_dir), ignore_errors=True)
        manifest_path.unlink(missing_ok=True)

    print(f"  ✅ {imported} Attachments in DB importiert")


if __name__ == "__main__":
    main()
