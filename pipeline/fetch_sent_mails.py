#!/usr/bin/env python3
"""
Holt gesendete Mails aus Outlook (sentItems) und importiert sie in die TRACE DB.
Parallel-Verarbeitung mit 2 Workern für LLM-Tagging.

Usage:
    python fetch_sent_mails.py                  # Alle seit 2024-01-01
    python fetch_sent_mails.py --since 2026-01-01  # Ab bestimmtem Datum
    python fetch_sent_mails.py --no-tag         # Ohne LLM-Tagging (nur Import)
"""
import asyncio
import json
import sys
import argparse
import sqlite3
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
LLM_ENDPOINT = "http://127.0.0.1:4711/v1/chat/completions"
LLM_MODEL = _CENTRAL_MODEL
MY_NAME = "Peter-Paul Binnewerg"


async def fetch_all_sent(since: str) -> list[dict]:
    """Holt alle gesendeten Mails seit einem Datum über die Outlook API."""
    token, cookies = await get_token(headless=True)
    headers = {"Authorization": token, "Cookie": cookies}

    url = (
        "https://outlook.office.com/api/v2.0/me/mailfolders/sentitems/messages"
        f"?$top=50&$orderby=SentDateTime desc"
        f"&$filter=SentDateTime ge {since}T00:00:00Z"
        f"&$select=Id,Subject,ToRecipients,CcRecipients,"
        f"SentDateTime,HasAttachments,Body,BodyPreview"
    )

    items = []
    async with httpx.AsyncClient(headers={"Authorization": "Bearer 5201"}, timeout=30.0) as client:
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
            print(f"  📥 Seite {page}: {len(batch)} Mails (gesamt: {len(items)})", end="\r")
            next_url = data.get("@odata.nextLink", "")
            if not next_url:
                break

    print(f"\n  ✅ {len(items)} gesendete Mails geholt")
    return items


def import_to_db(mails: list[dict]) -> int:
    """Importiert Mails in die Haupt-DB + Archiv-DB."""
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=30)
    inserted = 0

    for item in mails:
        date = item.get("SentDateTime", "")
        subject = item.get("Subject", "") or "(kein Betreff)"
        body = item.get("Body", {}).get("Content", "")
        preview = item.get("BodyPreview", "")
        to_list = [r.get("EmailAddress", {}).get("Name", "") for r in item.get("ToRecipients", [])]
        to_str = ", ".join(to_list[:5])

        try:
            conn.execute("""
                INSERT OR IGNORE INTO mails (date, sender_name, sender_email, subject, body, month, is_read, has_attachments)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """, (date, MY_NAME, "peter-paul.binnewerg@deutschebahn.com", subject,
                  preview[:200], date[:7], int(item.get("HasAttachments", False))))

            # Prüfen ob eingefügt
            row = conn.execute("SELECT id FROM mails WHERE date=? AND sender_name=? AND subject=?",
                             (date, MY_NAME, subject)).fetchone()
            if row:
                mail_id = row[0]
                # Body in Archiv
                conn_arch.execute("INSERT OR IGNORE INTO mails_volltext (mail_id, body_full) VALUES (?, ?)",
                                (mail_id, body[:50000] if body else preview))
                inserted += 1
        except sqlite3.IntegrityError:
            pass

    conn.commit()
    conn_arch.commit()
    conn.close()
    conn_arch.close()
    return inserted


def tag_mail_batch(mail_ids: list[int], worker_id: int) -> int:
    """Taggt eine Batch von Mails per LLM (Summary + Tags)."""
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    client = httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=60)
    tagged = 0

    for mail_id in mail_ids:
        row = conn.execute("SELECT subject, body, date FROM mails WHERE id=? AND summary IS NULL", (mail_id,)).fetchone()
        if not row:
            continue

        text = f"Betreff: {row[0]}\nText: {row[1]}" if row[1] else f"Betreff: {row[0]}"

        prompt = f"""Analysiere diese gesendete E-Mail und erstelle:
1. Eine kurze Summary (1-2 Sätze, was der Absender mitteilt/anfragt)
2. Relevante Tags (kommasepariert, lowercase, max 5)

Mail:
{text[:1500]}

Antworte NUR in diesem Format:
SUMMARY: ...
TAGS: ..."""

        try:
            resp = client.post(LLM_ENDPOINT, json={
                "model": LLM_MODEL,
                "messages": [
                    {"role": "system", "content": "Du analysierst E-Mails und erstellst kurze Summaries und Tags. Antworte nur im vorgegebenen Format."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.2,
                "max_tokens": 200
            }, timeout=30)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]

            # Parse response
            summary = ""
            tags = ""
            for line in content.split("\n"):
                if line.startswith("SUMMARY:"):
                    summary = line[8:].strip()
                elif line.startswith("TAGS:"):
                    tags = line[5:].strip()

            if summary:
                conn.execute("UPDATE mails SET summary=?, tags=? WHERE id=?", (summary, tags, mail_id))
                tagged += 1
                if tagged % 10 == 0:
                    conn.commit()
                    print(f"  [Worker {worker_id}] {tagged} getaggt", end="\r")

        except Exception as e:
            if "Connection" in str(e):
                print(f"\n  ⚠️ Worker {worker_id}: LLM nicht erreichbar, stoppe")
                break
            continue

    conn.commit()
    conn.close()
    client.close()
    return tagged


def run_tagging_parallel(n_workers: int = 2):
    """Taggt ungetaggte Mails mit N Workern parallel."""
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    untagged = conn.execute(
        "SELECT id FROM mails WHERE summary IS NULL AND sender_name = ?", (MY_NAME,)
    ).fetchall()
    conn.close()

    ids = [r[0] for r in untagged]
    if not ids:
        print("  ✅ Alle gesendeten Mails bereits getaggt")
        return 0

    print(f"  🏷️ {len(ids)} Mails zu taggen mit {n_workers} Workern...")

    # IDs gleichmäßig auf Worker verteilen
    chunks = [[] for _ in range(n_workers)]
    for i, mail_id in enumerate(ids):
        chunks[i % n_workers].append(mail_id)

    print(f"  Verteilung: {[len(c) for c in chunks]}")

    with ThreadPoolExecutor(max_workers=n_workers) as executor:
        futures = [executor.submit(tag_mail_batch, chunk, i + 1) for i, chunk in enumerate(chunks)]
        total = sum(f.result() for f in futures)

    print(f"\n  ✅ {total} Mails getaggt")
    return total


async def main():
    parser = argparse.ArgumentParser(description="TRACE: Gesendete Mails importieren")
    parser.add_argument("--since", default="2024-01-01", help="Ab welchem Datum (YYYY-MM-DD)")
    parser.add_argument("--no-tag", action="store_true", help="Ohne LLM-Tagging")
    parser.add_argument("--workers", type=int, default=2, help="Anzahl LLM-Worker")
    args = parser.parse_args()

    print("📤 TRACE: Gesendete Mails importieren")
    print("=" * 50)
    print(f"   Zeitraum: ab {args.since}")
    print(f"   LLM-Tagging: {'nein' if args.no_tag else f'ja ({args.workers} Worker)'}")
    print()

    # 1. Mails holen
    print("1️⃣ Mails aus Outlook holen...")
    mails = await fetch_all_sent(args.since)

    # 2. In DB importieren
    print("2️⃣ In DB importieren...")
    inserted = import_to_db(mails)
    print(f"  ✅ {inserted} neue Mails importiert (Duplikate übersprungen)")

    # 3. LLM-Tagging
    if not args.no_tag and inserted > 0:
        print("3️⃣ LLM-Tagging...")
        tagged = run_tagging_parallel(n_workers=args.workers)
    elif args.no_tag:
        print("3️⃣ LLM-Tagging übersprungen (--no-tag)")
    else:
        print("3️⃣ Keine neuen Mails → kein Tagging nötig")

    # 4. FTS5 Rebuild
    print("4️⃣ FTS5-Rebuild...")
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=30)
    conn_arch.execute("INSERT INTO fts_mails(fts_mails) VALUES('rebuild');")
    conn_arch.commit()
    conn_arch.close()
    print("  ✅ FTS5 aktualisiert")

    print(f"\n🎉 Fertig! {inserted} gesendete Mails importiert.")


if __name__ == "__main__":
    asyncio.run(main())
