#!/usr/bin/env python3
"""
Importiert Teams-Chats aus teams_cache.json in die TRACE DB.
Speichert als Dokumente (typ='teams_chat') mit Summary aus dem Chat-Inhalt.

Usage:
    python3 import_teams_to_db.py
"""
import sqlite3
import json
import re
from pathlib import Path
from datetime import datetime

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
TEAMS_CACHE = Path.home() / "Documents" / "TRACE" / "inbox" / "teams_cache.json"


def clean_html(text: str) -> str:
    return re.sub(r'<[^>]+>', '', text).strip()


def main():
    if not TEAMS_CACHE.exists():
        print("❌ teams_cache.json nicht gefunden. Erst fetch_teams_chats.py ausführen.")
        return

    data = json.loads(TEAMS_CACHE.read_text())
    chats = data.get("chats", [])
    print(f"📥 {len(chats)} Teams-Chats zu importieren...")

    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=30)
    inserted = 0
    updated = 0

    for chat in chats:
        chat_name = chat.get("name", "")
        members = chat.get("members", [])
        messages = chat.get("messages", [])

        if not chat_name or chat_name.startswith("48:") or chat_name.startswith("19:"):
            # System-Chats oder IDs ohne Namen skippen
            if not messages:
                continue

        # Volltext aus Nachrichten zusammenbauen
        msg_lines = []
        active_authors = set()
        my_messages = []
        for msg in messages:
            von = msg.get("von", "")
            text = clean_html(msg.get("text", ""))
            zeit = msg.get("zeit", "")[:16]
            if text:
                msg_lines.append(f"[{zeit}] {von}: {text}")
                if von:
                    active_authors.add(von)
                # Eigene Nachrichten markieren
                if "binnewerg" in von.lower() or "peter-paul" in von.lower() or "peter paul" in von.lower():
                    my_messages.append(f"[{zeit}] {text}")

        volltext = "\n".join(msg_lines)
        if not volltext and not chat.get("last_message"):
            continue

        # Summary = Erste 3 Nachrichten oder last_message
        if msg_lines:
            summary = " | ".join(msg_lines[:3])[:300]
        else:
            summary = chat.get("last_message", "")[:300]

        # Personen: aktive Autoren (wer tatsächlich geschrieben hat)
        personen = ", ".join(sorted(active_authors)[:15]) if active_authors else ", ".join(members[:10])

        # Fakten: Eigene Nachrichten + Aktivitätsinfo
        fakten_parts = []
        if my_messages:
            fakten_parts.append(f"Eigene Nachrichten ({len(my_messages)}): " + " | ".join(my_messages[:5])[:300])
        fakten_parts.append(f"Aktive Teilnehmer: {len(active_authors)}, Nachrichten gesamt: {len(msg_lines)}")
        fakten = ". ".join(fakten_parts)[:500]

        # Pfad als unique key
        pfad = f"teams_chat://{chat.get('id', chat_name)}"

        # Tags aus Chat-Name
        tags = chat_name.lower().replace(" - ", ",").replace(":", ",")[:100]

        # In DB speichern
        try:
            conn.execute("""
                INSERT OR REPLACE INTO dokumente
                (pfad, dateiname, ordner, typ, rohtext, summary, tags, personen, fakten, indexiert_am)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (pfad, chat_name[:100], "teams", ".teams", volltext[:200],
                  summary, tags, personen, fakten, datetime.now().isoformat()))

            # Volltext in Archiv
            doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (pfad,)).fetchone()
            if doc_id:
                conn_arch.execute(
                    "INSERT OR REPLACE INTO dokumente_volltext (dokument_id, volltext) VALUES (?, ?)",
                    (doc_id[0], volltext[:50000]))
                inserted += 1

        except Exception as e:
            print(f"  ⚠️ Fehler bei '{chat_name[:30]}': {e}")
            continue

    conn.commit()
    conn_arch.commit()

    # FTS5 Rebuild
    print("  🔄 FTS5-Rebuild...")
    conn_arch.execute("INSERT INTO fts_dokumente(fts_dokumente) VALUES('rebuild');")
    conn_arch.commit()

    conn.close()
    conn_arch.close()

    print(f"  ✅ {inserted} Teams-Chats in DB importiert")


if __name__ == "__main__":
    main()
