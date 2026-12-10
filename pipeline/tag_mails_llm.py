"""
Generiert Summaries + Tags für alle Mails in der kontext.db per lokales LLM (Ollama).

Fügt zu jeder Mail hinzu:
- summary: 1-Satz-Zusammenfassung
- tags: kommaseparierte Schlagworte
- projekt: Projektzuordnung

Nutzung:
    python3 tag_mails_llm.py

Voraussetzung: ollama serve muss laufen (localhost:11434)
"""
import sqlite3, json, sys
from pathlib import Path
import httpx
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
OLLAMA_URL = "http://127.0.0.1:4711/v1/chat/completions"
MODEL = _CENTRAL_MODEL
BATCH_SIZE = 50  # Fortschritt alle 50 Mails anzeigen
USE_OPENAI_API = True  # LM Studio nutzt OpenAI-kompatible API


def ensure_columns(conn):
    """Fügt neue Spalten hinzu falls noch nicht vorhanden."""
    try:
        conn.execute("ALTER TABLE mails ADD COLUMN summary TEXT")
    except Exception:
        pass
    try:
        conn.execute("ALTER TABLE mails ADD COLUMN tags TEXT")
    except Exception:
        pass
    try:
        conn.execute("ALTER TABLE mails ADD COLUMN projekt TEXT")
    except Exception:
        pass
    conn.commit()


def generate_tags(sender, subject, body):
    """Ruft LM Studio auf um Summary + Tags zu generieren."""
    # Prompt kurz halten für Geschwindigkeit
    prompt = f"""Analysiere diese E-Mail und antworte NUR im exakten JSON-Format:

Von: {sender}
Betreff: {subject}
Inhalt: {body[:400]}

Antwort als JSON (keine Erklärung, nur JSON):
{{"summary": "1 Satz deutsch", "tags": "tag1,tag2,tag3", "projekt": "projektname oder leer"}}"""

    try:
        resp = httpx.post(OLLAMA_URL, headers={"Authorization": "Bearer 5201"}, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 150,
            "temperature": 0.1,

            "chat_template_kwargs": {"enable_thinking": False},
        }, timeout=30.0)
        
        if resp.status_code != 200:
            return None
        
        text = resp.json()["choices"][0]["message"]["content"].strip()
        
        # JSON extrahieren (auch wenn drumherum Text steht)
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            data = json.loads(text[start:end])
            return {
                "summary": data.get("summary", "")[:200],
                "tags": data.get("tags", "")[:200],
                "projekt": data.get("projekt", "")[:100],
            }
    except Exception as e:
        return None
    
    return None


def main():
    if not DB_PATH.exists():
        print("❌ kontext.db nicht gefunden. Erst build_kontext_db.py --init ausführen.")
        sys.exit(1)
    
    # Test ob LLM-Server läuft
    try:
        resp = httpx.get("http://127.0.0.1:4711/v1/models", headers={"Authorization": "Bearer 5201"}, timeout=5.0)
        if resp.status_code != 200:
            print(f"❌ LLM-Server nicht erreichbar: HTTP {resp.status_code}")
            sys.exit(1)
        print(f"✅ LLM-Server erreichbar ({MODEL})")
    except Exception:
        print("❌ LLM-Server nicht erreichbar (127.0.0.1:4711).")
        sys.exit(1)
    
    conn = sqlite3.connect(str(DB_PATH), timeout=60)
    ensure_columns(conn)
    
    # Nur Mails ohne Summary taggen
    cursor = conn.execute("""
        SELECT id, sender_name, subject, body 
        FROM mails 
        WHERE summary IS NULL OR summary = ''
        ORDER BY date DESC
    """)
    mails = cursor.fetchall()
    
    print(f"🏷️ Tagging mit {MODEL}: {len(mails)} Mails ohne Summary")
    print(f"   Geschätzte Dauer: ~{len(mails) * 3 // 60} Minuten")
    print()
    
    tagged = 0
    errors = 0
    
    for i, (mail_id, sender, subject, body) in enumerate(mails):
        result = generate_tags(sender, subject, body or "")
        
        if result:
            conn.execute("""
                UPDATE mails SET summary = ?, tags = ?, projekt = ?
                WHERE id = ?
            """, (result["summary"], result["tags"], result["projekt"], mail_id))
            tagged += 1
        else:
            errors += 1
        
        if (i + 1) % BATCH_SIZE == 0:
            conn.commit()
            print(f"  [{i+1}/{len(mails)}] {tagged} getaggt, {errors} Fehler – zuletzt: {subject[:50]}")
    
    conn.commit()
    conn.close()
    
    print(f"\n✅ Fertig: {tagged} getaggt, {errors} Fehler")
    print(f"   DB: {DB_PATH}")


if __name__ == "__main__":
    main()
