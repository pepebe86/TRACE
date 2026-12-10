"""
Taggt Dokumente die noch keine Summary haben (per LLM).
Wird aufgerufen wenn der LLM-Server erreichbar ist.
Verarbeitet max. 100 Dokumente pro Lauf (~10 Min).
"""
import sqlite3
import json
import httpx
from pathlib import Path
from datetime import datetime
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
REMOTE_LLM = "http://127.0.0.1:4711/v1/chat/completions"
MODEL = _CENTRAL_MODEL
MAX_PER_RUN = 2000


def generate_summary(text: str, filename: str, client: httpx.Client) -> dict:
    prompt = f"""Analysiere dieses Dokument und antworte NUR im exakten JSON-Format:

Dateiname: {filename}
Inhalt:
{text[:30000]}

Antwort als JSON:
{{"summary": "5-10 Sätze deutsch", "tags": "tag1,tag2,tag3,tag4,tag5", "personen": "Name1 (Rolle), Name2 (Rolle)", "fakten": "Fakt1; Fakt2; Fakt3", "projekt": "projektname oder leer"}}"""

    try:
        resp = client.post(REMOTE_LLM, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 800,
            "temperature": 0.1,

            "chat_template_kwargs": {"enable_thinking": False},
        }, timeout=90.0)
        if resp.status_code != 200:
            return None
        content = resp.json()["choices"][0]["message"]["content"].strip()
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            data = json.loads(content[start:end])
            return {
                "summary": data.get("summary", "")[:500],
                "tags": data.get("tags", "")[:200],
                "personen": data.get("personen", "")[:300],
                "fakten": data.get("fakten", "")[:500],
                "projekt": data.get("projekt", "")[:100],
            }
    except Exception:
        pass
    return None


def main():
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    archiv = sqlite3.connect(str(ARCHIV_PATH), timeout=10)
    archiv.row_factory = sqlite3.Row

    # Finde Dokumente ohne Summary
    untagged = conn.execute("""
        SELECT id, dateiname, rohtext FROM dokumente 
        WHERE summary IS NULL AND rohtext IS NOT NULL AND length(rohtext) > 20
        LIMIT ?
    """, (MAX_PER_RUN,)).fetchall()

    if not untagged:
        print("  Keine ungetaggten Dokumente.")
        return

    print(f"  {len(untagged)} Dokumente zu taggen...")
    tagged = 0

    with httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=90.0) as client:
        for doc in untagged:
            # Volltext aus Archiv holen (falls vorhanden)
            vt = archiv.execute("SELECT volltext FROM dokumente_volltext WHERE dokument_id=?", (doc["id"],)).fetchone()
            text = vt["volltext"] if vt else (doc["rohtext"] or "")

            if len(text) < 20:
                continue

            result = generate_summary(text, doc["dateiname"] or "", client)
            if result:
                conn.execute("""UPDATE dokumente SET summary=?, tags=?, personen=?, fakten=?, projekt=? WHERE id=?""",
                    (result["summary"], result["tags"], result["personen"], result["fakten"], result["projekt"], doc["id"]))
                conn.commit()
                tagged += 1

    print(f"  {tagged} Dokumente getaggt.")
    conn.close()
    archiv.close()


if __name__ == "__main__":
    main()
