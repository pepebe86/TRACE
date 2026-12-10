#!/usr/bin/env python3
"""
Holt Mails eines bestimmten Jahres (Inbox + Sent) und importiert in TRACE DB.
Ohne Tagging – das passiert separat.

Usage:
    python fetch_year.py 2023
    python fetch_year.py 2022
"""
import asyncio
import json
import sys
import sqlite3
from pathlib import Path
from datetime import datetime

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"


async def fetch_folder(headers, folder: str, start: str, end: str, date_field: str) -> list[dict]:
    """Holt alle Mails aus einem Ordner im Zeitraum."""
    url = (
        f"https://outlook.office.com/api/v2.0/me/mailfolders/{folder}/messages"
        f"?$top=50&$orderby={date_field} desc"
        f"&$filter={date_field} ge {start} and {date_field} lt {end}"
        f"&$select=Id,Subject,From,ToRecipients,CcRecipients,"
        f"{date_field},HasAttachments,Body,BodyPreview"
    )

    items = []
    async with httpx.AsyncClient(timeout=30.0) as client:
        next_url = url
        page = 0
        while next_url:
            resp = await client.get(next_url, headers=headers)
            if resp.status_code != 200:
                print(f"  ❌ HTTP {resp.status_code}: {resp.text[:200]}")
                break
            data = resp.json()
            batch = data.get("value", [])
            items.extend(batch)
            page += 1
            print(f"  [{folder:10}] Seite {page}: +{len(batch)} (gesamt: {len(items)})", end="\r")
            next_url = data.get("@odata.nextLink", "")
            if not next_url:
                break

    print(f"  [{folder:10}] ✅ {len(items)} Mails geholt" + " " * 30)
    return items


def import_mails(items: list[dict], is_sent: bool) -> int:
    """Importiert Mails in DB."""
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=30)
    inserted = 0

    for item in items:
        if is_sent:
            date = item.get("SentDateTime", "")
            sender_name = "Peter-Paul Binnewerg"
            sender_email = "peter-paul.binnewerg@deutschebahn.com"
        else:
            date = item.get("ReceivedDateTime", "")
            from_data = item.get("From", {}).get("EmailAddress", {})
            sender_name = from_data.get("Name", "")
            sender_email = from_data.get("Address", "")

        subject = item.get("Subject", "") or "(kein Betreff)"
        body = item.get("Body", {}).get("Content", "")
        preview = item.get("BodyPreview", "")

        try:
            conn.execute("""
                INSERT OR IGNORE INTO mails (date, sender_name, sender_email, subject, body, month, is_read, has_attachments)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """, (date, sender_name, sender_email, subject, preview[:200],
                  date[:7], int(item.get("HasAttachments", False))))

            row = conn.execute("SELECT id FROM mails WHERE date=? AND sender_name=? AND subject=?",
                             (date, sender_name, subject)).fetchone()
            if row:
                conn_arch.execute("INSERT OR IGNORE INTO mails_volltext (mail_id, body_full) VALUES (?, ?)",
                                (row[0], body[:50000] if body else preview))
                inserted += 1
        except sqlite3.IntegrityError:
            pass

    conn.commit()
    conn_arch.commit()
    conn.close()
    conn_arch.close()
    return inserted


async def main():
    if len(sys.argv) < 2:
        print("Usage: python fetch_year.py <YEAR>")
        sys.exit(1)

    year = int(sys.argv[1])
    start = f"{year}-01-01T00:00:00Z"
    end = f"{year+1}-01-01T00:00:00Z"

    print(f"📬 TRACE: Mails {year} importieren (Inbox + Sent)")
    print("=" * 50)

    token, cookies = await get_token(headless=True)
    headers = {"Authorization": token, "Cookie": cookies}

    # Inbox
    print(f"\n1️⃣ Inbox {year}...")
    inbox = await fetch_folder(headers, "inbox", start, end, "ReceivedDateTime")

    # Token refreshen vor zweitem Folder
    token, cookies = await get_token(headless=True)
    headers = {"Authorization": token, "Cookie": cookies}

    # Sent
    print(f"\n2️⃣ Sent {year}...")
    sent = await fetch_folder(headers, "sentitems", start, end, "SentDateTime")

    # Import
    print(f"\n3️⃣ Importiere...")
    inbox_count = import_mails(inbox, is_sent=False)
    sent_count = import_mails(sent, is_sent=True)
    print(f"  ✅ Inbox: {inbox_count} neu | Sent: {sent_count} neu")

    # FTS5
    print("4️⃣ FTS5-Rebuild...")
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=30)
    conn_arch.execute("INSERT INTO fts_mails(fts_mails) VALUES('rebuild');")
    conn_arch.commit()
    conn_arch.close()

    print(f"\n🎉 {year} fertig: {inbox_count + sent_count} neue Mails importiert")


if __name__ == "__main__":
    asyncio.run(main())
