#!/usr/bin/env python3
"""
Taggt alle ungetaggten Dokumente mit 2 Workern parallel + Prefetch.
Kein Limit – läuft bis alles getaggt ist.
"""
import sqlite3
import json
import time
import sys
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from threading import Thread

import httpx
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
LLM_ENDPOINT = "http://127.0.0.1:4711/v1/chat/completions"
LLM_MODEL = _CENTRAL_MODEL
N_WORKERS = 2
PREFETCH_SIZE = 20


def get_untagged_ids():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    rows = conn.execute(
        "SELECT id FROM dokumente WHERE (summary IS NULL OR summary = '') AND rohtext IS NOT NULL AND rohtext != ''"
    ).fetchall()
    conn.close()
    return [r[0] for r in rows]


def prefetch_worker(ids: list, queue: Queue):
    """Prefetcht Dokument-Daten in eine Queue."""
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=30)
    conn_arch.row_factory = sqlite3.Row

    for doc_id in ids:
        row = conn.execute("SELECT id, dateiname, rohtext, typ FROM dokumente WHERE id=?", (doc_id,)).fetchone()
        if not row:
            continue
        # Volltext aus Archiv holen falls vorhanden
        vt = conn_arch.execute("SELECT volltext FROM dokumente_volltext WHERE dokument_id=?", (doc_id,)).fetchone()
        text = vt["volltext"][:2000] if vt else (row["rohtext"] or "")[:500]
        queue.put({"id": row["id"], "dateiname": row["dateiname"], "text": text, "typ": row["typ"]})

    conn.close()
    conn_arch.close()
    queue.put(None)  # Sentinel


def tag_worker(queue: Queue, worker_id: int) -> int:
    """Taggt Dokumente aus der Queue."""
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    client = httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=60)
    tagged = 0

    while True:
        item = queue.get()
        if item is None:
            queue.put(None)  # Für den anderen Worker
            break

        prompt = f"""Analysiere dieses Dokument und erstelle:
1. Summary (2-3 Sätze)
2. Tags (kommasepariert, lowercase, max 6)
3. Personen (kommasepariert, falls erkennbar)

Datei: {item['dateiname']} (Typ: {item['typ']})
Inhalt:
{item['text']}

Antworte NUR:
SUMMARY: ...
TAGS: ...
PERSONEN: ..."""

        try:
            resp = client.post(LLM_ENDPOINT, json={
                "model": LLM_MODEL,
                "messages": [
                    {"role": "system", "content": "Du analysierst Dokumente. Antworte nur im vorgegebenen Format."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.2,

                "chat_template_kwargs": {"enable_thinking": False},
                "max_tokens": 250
            }, timeout=30)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]

            summary = tags = personen = ""
            for line in content.split("\n"):
                if line.startswith("SUMMARY:"):
                    summary = line[8:].strip()
                elif line.startswith("TAGS:"):
                    tags = line[5:].strip()
                elif line.startswith("PERSONEN:"):
                    personen = line[9:].strip()

            if summary:
                conn.execute("UPDATE dokumente SET summary=?, tags=?, personen=? WHERE id=?",
                           (summary, tags, personen, item["id"]))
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


def main():
    ids = get_untagged_ids()
    if not ids:
        print("✅ Alle Dokumente bereits getaggt")
        return

    print(f"🏷️ {len(ids)} Dokumente zu taggen mit {N_WORKERS} Workern + Prefetch")
    print(f"   LLM: {LLM_MODEL}")
    print(f"   Geschätzte Dauer: ~{len(ids) * 4 / N_WORKERS / 60:.0f} Min")

    # Prefetch-Queue
    queue = Queue(maxsize=PREFETCH_SIZE)

    # Prefetch starten
    prefetch_thread = Thread(target=prefetch_worker, args=(ids, queue), daemon=True)
    prefetch_thread.start()

    # Worker starten
    start = time.time()
    with ThreadPoolExecutor(max_workers=N_WORKERS) as executor:
        futures = [executor.submit(tag_worker, queue, i + 1) for i in range(N_WORKERS)]
        total = sum(f.result() for f in futures)

    elapsed = time.time() - start
    print(f"\n\n✅ {total} Dokumente getaggt in {elapsed/60:.1f} Min ({total/(elapsed/60):.0f}/Min)")


if __name__ == "__main__":
    main()
