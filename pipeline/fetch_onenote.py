"""
OneNote Indexing für TRACE
==========================
Holt alle OneNote-Seiten via Graph API, extrahiert Text,
generiert LLM-Summaries und speichert in kontext.db + kontext_archiv.db.

Ablauf:
1. Graph-Token laden (aus graph_token_cache.json)
2. Notebooks → Sections → Pages auflisten
3. Page-Content als HTML holen
4. HTML → Text konvertieren
5. LLM-Summary + Tags generieren
6. In kontext.db (Tabelle: onenote) + kontext_archiv.db (Volltext + FTS5)

Nutzung:
    python3 fetch_onenote.py              # Alles indexieren
    python3 fetch_onenote.py --check 10   # Nur 10 Seiten (Test)
    python3 fetch_onenote.py --list       # Nur Notebooks/Sections auflisten
"""
import asyncio
import json
import re
import sqlite3
import sys
import argparse
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

import httpx
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

# --- Pfade ---
DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
GRAPH_TOKEN_CACHE = Path.home() / "Einheiten PO Workspace" / "graph_token_cache.json"

REMOTE_LLM = "http://127.0.0.1:4711/v1/chat/completions"
MODEL = _CENTRAL_MODEL
MAX_TEXT_LEN = 30000
REQUEST_TIMEOUT = 90.0

GRAPH_BASE = "https://graph.microsoft.com/v1.0"


# --- HTML to Text ---
class HTMLTextExtractor(HTMLParser):
    """Einfacher HTML→Text Konverter."""
    def __init__(self):
        super().__init__()
        self.result = []
        self.skip_tags = {'script', 'style', 'head'}
        self.current_skip = False

    def handle_starttag(self, tag, attrs):
        if tag in self.skip_tags:
            self.current_skip = True
        if tag in ('br', 'p', 'div', 'h1', 'h2', 'h3', 'h4', 'li', 'tr'):
            self.result.append('\n')
        if tag == 'td':
            self.result.append(' | ')

    def handle_endtag(self, tag):
        if tag in self.skip_tags:
            self.current_skip = False
        if tag in ('p', 'div', 'h1', 'h2', 'h3', 'h4', 'ul', 'ol', 'table'):
            self.result.append('\n')

    def handle_data(self, data):
        if not self.current_skip:
            self.result.append(data)

    def get_text(self):
        text = ''.join(self.result)
        # Mehrfache Leerzeilen reduzieren
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()


def html_to_text(html: str) -> str:
    """Konvertiert HTML zu sauberem Text."""
    parser = HTMLTextExtractor()
    parser.feed(html)
    return parser.get_text()


# --- Token ---
def load_graph_token() -> str:
    """Lade Graph-Token aus Cache."""
    if not GRAPH_TOKEN_CACHE.exists():
        print("❌ Kein Graph-Token gefunden. Bitte erst ausführen:")
        print("   python3 get_graph_token.py")
        sys.exit(1)

    data = json.loads(GRAPH_TOKEN_CACHE.read_text(encoding="utf-8"))
    from datetime import timedelta
    ts = datetime.fromisoformat(data["timestamp"])
    age = datetime.now() - ts
    if age > timedelta(minutes=55):
        print("⚠️  Graph-Token abgelaufen. Bitte neu holen:")
        print("   python3 get_graph_token.py")
        sys.exit(1)

    return data["token"]


# --- Graph API ---
async def get_notebooks(client: httpx.AsyncClient, token: str) -> list:
    """Hole alle Notebooks."""
    resp = await client.get(
        f"{GRAPH_BASE}/me/onenote/notebooks",
        headers={"Authorization": token},
    )
    if resp.status_code != 200:
        print(f"❌ Notebooks laden fehlgeschlagen: {resp.status_code}")
        return []
    return resp.json().get("value", [])


async def get_sections(client: httpx.AsyncClient, token: str, notebook_id: str) -> list:
    """Hole alle Sections eines Notebooks."""
    resp = await client.get(
        f"{GRAPH_BASE}/me/onenote/notebooks/{notebook_id}/sections",
        headers={"Authorization": token},
    )
    if resp.status_code != 200:
        return []
    return resp.json().get("value", [])


async def get_pages(client: httpx.AsyncClient, token: str, section_id: str) -> list:
    """Hole alle Pages einer Section (mit Pagination)."""
    pages = []
    url = f"{GRAPH_BASE}/me/onenote/sections/{section_id}/pages?$top=100&$select=id,title,createdDateTime,lastModifiedDateTime"

    while url:
        resp = await client.get(url, headers={"Authorization": token})
        if resp.status_code != 200:
            break
        data = resp.json()
        pages.extend(data.get("value", []))
        url = data.get("@odata.nextLink")

    return pages


async def get_page_content(client: httpx.AsyncClient, token: str, page_id: str) -> str:
    """Hole den HTML-Content einer Page."""
    resp = await client.get(
        f"{GRAPH_BASE}/me/onenote/pages/{page_id}/content",
        headers={"Authorization": token},
    )
    if resp.status_code != 200:
        return ""
    return resp.text


# --- LLM ---
async def generate_summary(text: str, title: str, notebook: str, section: str, client: httpx.AsyncClient) -> dict:
    """Generiert Summary+Tags per Remote-LLM."""
    truncated = text[:MAX_TEXT_LEN]

    prompt = f"""Analysiere diese OneNote-Notiz und antworte NUR im exakten JSON-Format (keine Erklärung):

Notebook: {notebook}
Section: {section}
Titel: {title}
Inhalt:
{truncated}

Antwort als JSON:
{{"summary": "3-8 Sätze deutsch, Kerninhalt der Notiz", "tags": "tag1,tag2,tag3,tag4,tag5", "personen": "Name1 (Rolle/Kontext), Name2 (Rolle/Kontext)", "fakten": "Fakt1; Fakt2; Fakt3 (konkrete Ergebnisse, Entscheidungen, Zahlen)", "projekt": "projektname oder leer"}}"""

    try:
        resp = await asyncio.wait_for(
            client.post(REMOTE_LLM, json={
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 600,
                "temperature": 0.1,
            }),
            timeout=REQUEST_TIMEOUT,
        )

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
    except asyncio.TimeoutError:
        print(f"    ⏱️  TIMEOUT: {title[:50]}")
    except Exception as e:
        print(f"    ❌ LLM-Fehler: {str(e)[:80]}")

    return None


# --- DB ---
def ensure_schema(conn: sqlite3.Connection):
    """Erstellt onenote-Tabelle."""
    conn.execute("""CREATE TABLE IF NOT EXISTS onenote (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        page_id TEXT UNIQUE,
        notebook TEXT,
        section TEXT,
        titel TEXT,
        erstellt TEXT,
        geaendert TEXT,
        text_kurz TEXT,
        summary TEXT,
        tags TEXT,
        personen TEXT,
        fakten TEXT,
        projekt TEXT,
        indexiert_am TEXT
    )""")
    conn.commit()


def ensure_archiv_schema(conn_arch: sqlite3.Connection):
    """Erstellt onenote_volltext Tabelle + FTS5 in Archiv-DB."""
    conn_arch.execute("""CREATE TABLE IF NOT EXISTS onenote_volltext (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        page_id TEXT UNIQUE,
        volltext TEXT
    )""")
    # FTS5 Index
    conn_arch.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS fts_onenote
        USING fts5(volltext, content='onenote_volltext', content_rowid='id')""")
    conn_arch.commit()


# --- Main ---
async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=int, default=0, help="Nur N Seiten (Test)")
    parser.add_argument("--list", action="store_true", help="Nur Notebooks auflisten")
    args = parser.parse_args()

    token = load_graph_token()
    print(f"✅ Graph-Token geladen")

    conn = sqlite3.connect(str(DB_PATH), timeout=60)
    ensure_schema(conn)

    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=60)
    ensure_archiv_schema(conn_arch)

    # Bereits indexierte Page-IDs
    existing = set(row[0] for row in conn.execute("SELECT page_id FROM onenote").fetchall())
    print(f"📚 Bereits indexiert: {len(existing)} OneNote-Seiten")

    async with httpx.AsyncClient(headers={"Authorization": "Bearer 5201"}, timeout=httpx.Timeout(30.0, connect=10.0)) as client:
        # Notebooks laden
        notebooks = await get_notebooks(client, token)
        print(f"📓 {len(notebooks)} Notebooks gefunden")
        print()

        # Alle Pages sammeln
        all_pages = []  # (page_info, notebook_name, section_name)

        for nb in notebooks:
            nb_name = nb["displayName"]
            sections = await get_sections(client, token, nb["id"])

            if args.list:
                print(f"  📓 {nb_name} ({len(sections)} Sections)")

            for sec in sections:
                sec_name = sec["displayName"]
                pages = await get_pages(client, token, sec["id"])

                if args.list:
                    print(f"      📑 {sec_name} ({len(pages)} Pages)")

                for page in pages:
                    if page["id"] not in existing:
                        all_pages.append((page, nb_name, sec_name))

        if args.list:
            print(f"\n📊 Gesamt: {len(all_pages)} neue Seiten zu indexieren")
            conn.close()
            conn_arch.close()
            return

        print(f"📄 {len(all_pages)} neue Seiten zu indexieren")

        if not all_pages:
            print("✅ Alles bereits indexiert.")
            conn.close()
            conn_arch.close()
            return

        limit = args.check if args.check > 0 else len(all_pages)
        work = all_pages[:limit]
        print(f"🔄 Indexiere {len(work)} Seiten...")
        print()

        indexed = 0
        errors = 0
        start_time = datetime.now()

        for i, (page, nb_name, sec_name) in enumerate(work):
            title = page.get("title", "Untitled")
            page_id = page["id"]
            created = page.get("createdDateTime", "")
            modified = page.get("lastModifiedDateTime", "")

            # Content holen
            html = await get_page_content(client, token, page_id)
            if not html:
                errors += 1
                continue

            text = html_to_text(html)
            if len(text) < 10:
                # Leere Seite, trotzdem markieren
                conn.execute("""INSERT OR IGNORE INTO onenote
                    (page_id, notebook, section, titel, erstellt, geaendert, text_kurz, summary, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?,?)""",
                    (page_id, nb_name, sec_name, title, created, modified, "", "[leer]", datetime.now().isoformat()))
                conn.commit()
                continue

            # LLM-Summary
            result = await generate_summary(text, title, nb_name, sec_name, client)

            if result:
                conn.execute("""INSERT OR IGNORE INTO onenote
                    (page_id, notebook, section, titel, erstellt, geaendert, text_kurz, summary, tags, personen, fakten, projekt, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (page_id, nb_name, sec_name, title, created, modified,
                     text[:1000], result["summary"], result["tags"],
                     result["personen"], result["fakten"], result["projekt"],
                     datetime.now().isoformat()))
                indexed += 1
            else:
                conn.execute("""INSERT OR IGNORE INTO onenote
                    (page_id, notebook, section, titel, erstellt, geaendert, text_kurz, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (page_id, nb_name, sec_name, title, created, modified,
                     text[:1000], datetime.now().isoformat()))
                errors += 1

            conn.commit()

            # Volltext in Archiv-DB
            try:
                conn_arch.execute(
                    "INSERT OR IGNORE INTO onenote_volltext (page_id, volltext) VALUES (?,?)",
                    (page_id, text))
                conn_arch.commit()
            except Exception:
                pass

            # Progress
            if (i + 1) % 10 == 0 or (i + 1) == len(work):
                elapsed = (datetime.now() - start_time).total_seconds()
                rate = (i + 1) / elapsed * 60 if elapsed > 0 else 0
                print(f"  [{i+1}/{len(work)}] {indexed} indexiert, {errors} Fehler – {rate:.1f} Pages/Min – {title[:40]}")

    # FTS5 rebuild
    try:
        conn_arch.execute("INSERT INTO fts_onenote(fts_onenote) VALUES('rebuild')")
        conn_arch.commit()
    except Exception:
        pass

    total = conn.execute("SELECT COUNT(*) FROM onenote").fetchone()[0]
    elapsed = (datetime.now() - start_time).total_seconds()
    print(f"\n✅ Fertig in {elapsed:.0f}s")
    print(f"   Indexiert: {indexed}, Fehler: {errors}")
    print(f"   DB total: {total} OneNote-Seiten")

    conn.close()
    conn_arch.close()


if __name__ == "__main__":
    asyncio.run(main())
