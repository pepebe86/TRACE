#!/usr/bin/env python3
"""Mail-Tagging: 1 Worker, robust mit Retry/Backoff."""
import sqlite3, httpx, time, random
from pathlib import Path
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
LLM = "http://127.0.0.1:4711/v1/chat/completions"
MODEL = _CENTRAL_MODEL

MAX_RETRIES = 5
BASE_BACKOFF = 10

def get_ids():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    ids = [r[0] for r in conn.execute(
        "SELECT id FROM mails WHERE summary IS NULL "
        "AND date >= '2019-01-01' AND date < '2024-01-01' "
        "AND body IS NOT NULL AND body != ''"
    ).fetchall()]
    conn.close()
    return ids

def call_llm(client, text, retries=0):
    try:
        resp = client.post(LLM, json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": (
                    "Du analysierst E-Mails. Antworte AUSSCHLIESSLICH in exakt diesem Format, "
                    "ohne Markdown, ohne Nummerierung:\n"
                    "SUMMARY: <zusammenfassung>\nTAGS: <tag1,tag2,tag3>"
                )},
                {"role": "user", "content": f"Analysiere diese E-Mail:\n\n{text[:1500]}"}
            ],
            "temperature": 0.1,

            "chat_template_kwargs": {"enable_thinking": False},
            "max_tokens": 150
        }, timeout=60)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        if retries >= MAX_RETRIES:
            return None
        wait = BASE_BACKOFF * (2 ** retries) + random.uniform(0, 5)
        print(f"  ⚠️ Retry {retries+1}/{MAX_RETRIES} nach {wait:.0f}s ({type(e).__name__})", flush=True)
        time.sleep(wait)
        return call_llm(client, text, retries + 1)

def parse_response(content):
    summary = tags = ""
    if not content or "SUMMARY:" not in content:
        return None, None
    after_summary = content.split("SUMMARY:", 1)[1]
    if "TAGS:" in after_summary:
        summary = after_summary.split("TAGS:", 1)[0].strip()
        tags = after_summary.split("TAGS:", 1)[1].strip().split("\n")[0].strip()
    else:
        summary = after_summary.strip().split("\n")[0].strip()
    if not summary or len(summary) < 10:
        return None, None
    return summary, tags

ids = get_ids()
print(f"🏷️ {len(ids)} Mails (ohne body-lose), 1 Worker", flush=True)

conn = sqlite3.connect(str(DB_PATH), timeout=60)
client = httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=60)
tagged = 0
skipped = 0
errors = 0
start_time = time.time()

for mail_id in ids:
    row = conn.execute(
        "SELECT subject, body FROM mails WHERE id=? AND summary IS NULL",
        (mail_id,)
    ).fetchone()
    if not row:
        skipped += 1
        continue

    subject, body = row
    if not body or len(body.strip()) < 20:
        skipped += 1
        continue

    text = f"Betreff: {subject}\nText: {body}" if body else f"Betreff: {subject}"
    content = call_llm(client, text)
    summary, tags = parse_response(content)

    if summary:
        conn.execute("UPDATE mails SET summary=?, tags=? WHERE id=?", (summary, tags, mail_id))
        tagged += 1
        if tagged % 20 == 0:
            conn.commit()
            elapsed = (time.time() - start_time) / 60
            rate = tagged / max(elapsed, 0.1)
            remaining = (len(ids) - tagged - skipped) / max(rate, 0.1)
            print(f"  ✅ {tagged} getaggt ({rate:.1f}/min, ~{remaining:.0f}min übrig)", flush=True)
    else:
        errors += 1

conn.commit()
conn.close()
client.close()

elapsed = (time.time() - start_time) / 60
print(f"\n✅ Fertig: {tagged} getaggt, {skipped} übersprungen, {errors} Fehler in {elapsed:.0f}min")
