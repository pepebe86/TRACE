"""ProcLib-Dokumente taggen (Summary + Tags per LLM)."""
import sqlite3, json, sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import httpx
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
LLM_ENDPOINT = "http://127.0.0.1:4711/v1/chat/completions"
LLM_MODEL = _CENTRAL_MODEL
WORKERS = 3

def tag_batch(doc_ids_texts, worker_id):
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    client = httpx.Client(timeout=45)
    tagged = 0
    errors = 0
    for doc_id, name, rohtext in doc_ids_texts:
        text = (rohtext or name or "")[:800]
        prompt = (
            "Analysiere diesen Prozess aus der DB Systel Process Library.\n"
            "Erstelle:\n1. Summary (1-2 Saetze)\n2. Tags (kommasepariert, lowercase, max 6)\n\n"
            f"Titel: {name}\nInhalt: {text}\n\n"
            "Antworte NUR so:\nSUMMARY: ...\nTAGS: ..."
        )
        try:
            resp = client.post(LLM_ENDPOINT, headers={"Authorization": "Bearer 5201"}, json={
                "model": LLM_MODEL,
                "messages": [
                    {"role": "system", "content": "Du analysierst Prozessdokumente. Antworte nur SUMMARY/TAGS. Kein think-Tag."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.1,

                "chat_template_kwargs": {"enable_thinking": False}, "max_tokens": 150,
            }, timeout=30)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            summary, tags = "", ""
            for line in content.split("\n"):
                l = line.strip()
                if l.upper().startswith("SUMMARY:"):
                    summary = l[8:].strip()
                elif l.upper().startswith("TAGS:"):
                    tags = l[5:].strip()
            if summary:
                conn.execute("UPDATE dokumente SET summary=?, tags=? WHERE id=?", (summary[:500], tags[:200], doc_id))
                tagged += 1
                if tagged % 20 == 0:
                    conn.commit()
                    print(f"  [W{worker_id}] {tagged} getaggt", flush=True)
        except Exception as e:
            errors += 1
            if "Connection" in str(e):
                print(f"  [W{worker_id}] LLM error, stop", flush=True)
                break
    conn.commit()
    conn.close()
    client.close()
    return tagged, errors

def main():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    rows = conn.execute(
        "SELECT id, dateiname, rohtext FROM dokumente "
        "WHERE ordner LIKE 'ProcLib%' AND (summary IS NULL OR summary LIKE '#%') ORDER BY id"
    ).fetchall()
    conn.close()
    if not rows:
        print("Alle ProcLib-Dokumente bereits getaggt.")
        return
    print(f"ProcLib Tagging: {len(rows)} Dokumente, {WORKERS} Worker, ~{len(rows)*1.5/WORKERS/60:.0f} Min", flush=True)
    t0 = time.time()
    chunks = [[] for _ in range(WORKERS)]
    for i, row in enumerate(rows):
        chunks[i % WORKERS].append(row)
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futures = [ex.submit(tag_batch, chunk, i+1) for i, chunk in enumerate(chunks)]
        results = [f.result() for f in futures]
    total_tagged = sum(r[0] for r in results)
    total_errors = sum(r[1] for r in results)
    elapsed = time.time() - t0
    print(f"\nFertig: {total_tagged} getaggt, {total_errors} Fehler in {elapsed:.0f}s ({total_tagged/max(elapsed,1)*60:.0f} Docs/Min)")

if __name__ == "__main__":
    main()
