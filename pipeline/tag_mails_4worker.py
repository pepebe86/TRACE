#!/usr/bin/env python3
"""Mail-Tagging mit 4 Workern parallel."""
import sqlite3, httpx, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
LLM = "http://127.0.0.1:4711/v1/chat/completions"
MODEL = _CENTRAL_MODEL

NUM_WORKERS = 4

def get_ids():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    ids = [r[0] for r in conn.execute(
        "SELECT id FROM mails WHERE summary IS NULL AND date >= '2019-01-01' AND date < '2024-01-01'"
    ).fetchall()]
    conn.close()
    return ids

def worker(chunk, wid):
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    client = httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=60)
    tagged = 0
    for mail_id in chunk:
        row = conn.execute("SELECT subject, body FROM mails WHERE id=? AND summary IS NULL", (mail_id,)).fetchone()
        if not row:
            continue
        text = f"Betreff: {row[0]}\nText: {row[1]}" if row[1] else f"Betreff: {row[0]}"
        try:
            resp = client.post(LLM, json={"model": MODEL, "messages": [
                {"role": "system", "content": "Du analysierst E-Mails. Antworte AUSSCHLIESSLICH in exakt diesem Format, ohne Markdown, ohne Nummerierung:\nSUMMARY: <zusammenfassung>\nTAGS: <tag1,tag2,tag3>"},
                {"role": "user", "content": f"Analysiere diese E-Mail:\n\n{text[:1500]}"}
            ], "temperature": 0.1,
 "chat_template_kwargs": {"enable_thinking": False}, "max_tokens": 150}, timeout=30)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            # Toleranter Parser: einzeilige + mehrzeilige Antworten
            summary = tags = ""
            if "SUMMARY:" in content:
                after_summary = content.split("SUMMARY:", 1)[1]
                if "TAGS:" in after_summary:
                    summary = after_summary.split("TAGS:", 1)[0].strip()
                    tags = after_summary.split("TAGS:", 1)[1].strip().split("\n")[0].strip()
                else:
                    summary = after_summary.strip().split("\n")[0].strip()
            if summary:
                conn.execute("UPDATE mails SET summary=?, tags=? WHERE id=?", (summary, tags, mail_id))
                tagged += 1
                if tagged % 20 == 0:
                    conn.commit()
                    print(f"  [W{wid}] {tagged}", flush=True)
        except Exception as e:
            if "Connection" in str(e):
                time.sleep(60)
                try:
                    if httpx.get("http://127.0.0.1:4711/v1/models", headers={"Authorization": "Bearer 5201"}, timeout=5).status_code != 200:
                        break
                except:
                    break
            continue
    conn.commit()
    conn.close()
    client.close()
    return tagged

ids = get_ids()
print(f"🏷️ {len(ids)} Mails, {NUM_WORKERS} Worker", flush=True)
chunks = [[] for _ in range(NUM_WORKERS)]
for i, mid in enumerate(ids):
    chunks[i % NUM_WORKERS].append(mid)

with ThreadPoolExecutor(max_workers=NUM_WORKERS) as ex:
    futures = [ex.submit(worker, c, i+1) for i, c in enumerate(chunks)]
    total = sum(f.result() for f in futures)
print(f"\n✅ {total} Mails getaggt")
