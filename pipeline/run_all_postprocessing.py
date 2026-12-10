#!/usr/bin/env python3
"""
Wartet auf Abschluss des Doc-Taggings, dann iterativ:
1. describe_images.py (Vision)
2. build_embeddings.py (inkrementell)
3. Mails 2019-2023 taggen (2 Worker, Prefetch)

Bei LLM-Ausfall: 3 Retry-Versuche (je 60s warten), dann pausieren.
"""
import subprocess
import time
import sys
import os
import sqlite3
from pathlib import Path
from datetime import datetime

import httpx
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

VENV_PYTHON = "/Users/peter-paulbinnewerg/KIRO/mcp-servers/trace-server/.venv/bin/python"
SYS_PYTHON = "/usr/bin/python3"
SCRIPTS_DIR = Path(__file__).parent
DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
LLM_ENDPOINT = "http://127.0.0.1:4711/v1/models"
LOG = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "postprocessing.log"

MAX_RETRIES = 3
RETRY_WAIT = 60


def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def check_llm():
    """Prüft ob der LLM-Server erreichbar ist."""
    try:
        resp = httpx.get(LLM_ENDPOINT, timeout=5)
        return resp.status_code == 200
    except:
        return False


def wait_for_llm():
    """Wartet bis LLM erreichbar, gibt auf nach MAX_RETRIES."""
    for attempt in range(MAX_RETRIES):
        if check_llm():
            return True
        log(f"  ⚠️ LLM nicht erreichbar (Versuch {attempt+1}/{MAX_RETRIES}), warte {RETRY_WAIT}s...")
        time.sleep(RETRY_WAIT)
    return False


def is_process_running(name):
    result = subprocess.run(["pgrep", "-f", name], capture_output=True)
    return result.returncode == 0


def untagged_docs():
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    c = conn.execute("SELECT COUNT(*) FROM dokumente WHERE (summary IS NULL OR summary='') AND rohtext IS NOT NULL").fetchone()[0]
    conn.close()
    return c


def untagged_mails():
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    c = conn.execute("SELECT COUNT(*) FROM mails WHERE summary IS NULL AND date >= '2019-01-01' AND date < '2024-01-01'").fetchone()[0]
    conn.close()
    return c


# === MAIN ===
log("🚀 Postprocessing Pipeline gestartet")
log(f"   Warte auf Abschluss von tag_docs_parallel.py...")

# Warte auf Doc-Tagging
while is_process_running("tag_docs_parallel"):
    time.sleep(30)

log("✅ Doc-Tagging abgeschlossen")
remaining_docs = untagged_docs()
log(f"   Verbleibende ungetaggte Docs: {remaining_docs}")

# === 1. Bilder beschreiben ===
log("\n" + "=" * 50)
log("1️⃣ describe_images.py (Vision-Beschreibung)")
log("=" * 50)

if not wait_for_llm():
    log("❌ LLM nicht erreichbar nach 3 Versuchen. Bilder-Beschreibung übersprungen.")
else:
    result = subprocess.run([VENV_PYTHON, str(SCRIPTS_DIR / "describe_images.py")],
                          capture_output=False, timeout=None)
    if result.returncode != 0:
        log("⚠️ describe_images.py beendet (ggf. LLM-Absturz)")

# === 2. Embeddings ===
log("\n" + "=" * 50)
log("2️⃣ build_embeddings.py (inkrementell)")
log("=" * 50)

if not wait_for_llm():
    log("❌ LLM nicht erreichbar. Embeddings übersprungen.")
else:
    result = subprocess.run([VENV_PYTHON, str(SCRIPTS_DIR / "build_embeddings.py")],
                          capture_output=False, timeout=600)
    log("✅ Embeddings fertig")

# === 3. Mails 2019-2023 taggen ===
log("\n" + "=" * 50)
log("3️⃣ Mails 2019-2023 taggen (2 Worker)")
log("=" * 50)

total_mails = untagged_mails()
log(f"   {total_mails} Mails zu taggen")

if total_mails == 0:
    log("   Keine ungetaggten Mails – übersprungen")
else:
    if not wait_for_llm():
        log("❌ LLM nicht erreichbar. Mail-Tagging pausiert.")
    else:
        # Tag Mails mit dem parallelen Script (angepasst für Mails)
        from concurrent.futures import ThreadPoolExecutor
        from queue import Queue
        from threading import Thread

        LLM_URL = "http://127.0.0.1:4711/v1/chat/completions"
        LLM_MODEL = _CENTRAL_MODEL

        def get_untagged_mail_ids():
            conn = sqlite3.connect(str(DB_PATH), timeout=30)
            rows = conn.execute(
                "SELECT id FROM mails WHERE summary IS NULL AND date >= '2019-01-01' AND date < '2024-01-01'"
            ).fetchall()
            conn.close()
            return [r[0] for r in rows]

        def mail_tag_worker(ids, worker_id):
            conn = sqlite3.connect(str(DB_PATH), timeout=30)
            conn.row_factory = sqlite3.Row
            client = httpx.Client(timeout=60)
            tagged = 0
            errors = 0

            for mail_id in ids:
                row = conn.execute("SELECT subject, body FROM mails WHERE id=? AND summary IS NULL", (mail_id,)).fetchone()
                if not row:
                    continue

                text = f"Betreff: {row['subject']}\nText: {row['body']}" if row['body'] else f"Betreff: {row['subject']}"

                prompt = f"""Analysiere diese E-Mail:
1. Summary (1-2 Sätze)
2. Tags (kommasepariert, lowercase, max 5)

Mail:
{text[:1500]}

Antworte NUR:
SUMMARY: ...
TAGS: ..."""

                try:
                    resp = client.post(LLM_URL, json={
                        "model": LLM_MODEL,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2, "max_tokens": 200
                    }, timeout=30)
                    resp.raise_for_status()
                    content = resp.json()["choices"][0]["message"]["content"]

                    summary = tags = ""
                    for line in content.split("\n"):
                        if line.startswith("SUMMARY:"):
                            summary = line[8:].strip()
                        elif line.startswith("TAGS:"):
                            tags = line[5:].strip()

                    if summary:
                        conn.execute("UPDATE mails SET summary=?, tags=? WHERE id=?", (summary, tags, mail_id))
                        tagged += 1
                        if tagged % 20 == 0:
                            conn.commit()
                            log(f"  [Worker {worker_id}] {tagged} Mails getaggt")

                except httpx.ConnectError:
                    errors += 1
                    if errors >= 3:
                        log(f"  ⚠️ Worker {worker_id}: LLM-Verbindung verloren, warte 60s...")
                        time.sleep(60)
                        if not check_llm():
                            log(f"  ❌ Worker {worker_id}: LLM endgültig nicht erreichbar, stoppe")
                            break
                        errors = 0
                except Exception:
                    continue

            conn.commit()
            conn.close()
            client.close()
            return tagged

        ids = get_untagged_mail_ids()
        log(f"   Starte 2 Worker für {len(ids)} Mails...")

        # IDs auf 2 Worker verteilen
        chunks = [[], []]
        for i, mail_id in enumerate(ids):
            chunks[i % 2].append(mail_id)

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(mail_tag_worker, chunk, i+1) for i, chunk in enumerate(chunks)]
            total_tagged = sum(f.result() for f in futures)

        log(f"\n✅ {total_tagged} Mails getaggt")

log("\n" + "=" * 50)
log("🎉 Postprocessing Pipeline komplett!")
log(f"   Zeitstempel: {datetime.now().isoformat()}")
