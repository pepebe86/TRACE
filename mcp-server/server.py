"""
TRACE MCP-Server (Total Recall And Context Engine)
===================================================
Persönliches Wissen aus Mails, Dokumenten, Kontakten und Kalender
als MCP-Tools. Kapselt alle SQLite-Queries.

Tools:
  - trace_search:   Volltextsuche (FTS5) über Mails + Dokumente
  - trace_person:   Profil einer Person
  - trace_document: Dokumente zu einem Thema
  - trace_mail:     Mails suchen
  - trace_calendar: Termine anzeigen
  - trace_stats:    DB-Statistiken
"""
import asyncio
import sqlite3
import json
from datetime import datetime, timedelta
from pathlib import Path

import httpx
try:
    import sqlite_vss
except ImportError:
    sqlite_vss = None
from mcp.server import MCPServer
from mcp.server.stdio import stdio_server
from mcp.server.lowlevel import Server
import mcp.types as types

# --- Pfade ---
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "kontext.db"
ARCHIV_PATH = BASE_DIR / "data" / "kontext_archiv.db"
EMBEDDING_ENDPOINT = "http://127.0.0.1:4711/v1/embeddings"
EMBEDDING_MODEL = "bge-m3"
LLM_ENDPOINT = "http://127.0.0.1:4711/v1/chat/completions"
LLM_MODEL = "Qwen3.6-35B-A3B-MLX-4bit"

# Lokales Embedding-Modell (lazy loaded, nur als Fallback)
_local_embed_model = None


def get_local_embedding(text: str) -> list[float]:
    """Lokales Embedding als Fallback wenn Remote-Server nicht erreichbar."""
    global _local_embed_model
    if _local_embed_model is None:
        from sentence_transformers import SentenceTransformer
        _local_embed_model = SentenceTransformer('BAAI/bge-m3', trust_remote_code=True)
    emb = _local_embed_model.encode([text])
    return emb[0].tolist()


def get_query_embedding(query: str) -> list[float]:
    """Holt Embedding: Remote-Server zuerst, lokaler Fallback wenn nicht erreichbar."""
    try:
        client = httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=5)
        resp = client.post(
            EMBEDDING_ENDPOINT,
            json={"model": EMBEDDING_MODEL, "input": [query]},
            timeout=8
        )
        resp.raise_for_status()
        emb = resp.json()["data"][0]["embedding"]
        client.close()
        return emb
    except Exception:
        # Fallback: lokales Modell
        return get_local_embedding(query)


def get_db():
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.enable_load_extension(True)
    if sqlite_vss is not None:
        sqlite_vss.load(conn)
    return conn


def get_archiv():
    conn = sqlite3.connect(str(ARCHIV_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn

# --- Server ---
server = Server("trace")


# --- Tool-Definitionen ---
TOOLS = [
    types.Tool(
        name="trace_search",
        description="Volltextsuche (FTS5) über alle Mails und Dokumente. Gibt Summaries zurück.",
        inputSchema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Suchbegriff(e). Unterstützt AND, OR, NOT."},
                "limit": {"type": "integer", "description": "Max Ergebnisse (default 10)", "default": 10}
            },
            "required": ["query"]
        }
    ),
    types.Tool(
        name="trace_person",
        description="Profil einer Person: Kontaktdaten, letzte Mails, erwähnt in Dokumenten, Termine.",
        inputSchema={
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Name oder Teilname der Person"}
            },
            "required": ["name"]
        }
    ),
    types.Tool(
        name="trace_document",
        description="Dokumente zu einem Thema finden. Durchsucht Tags, Summary, Personen, Fakten.",
        inputSchema={
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "description": "Suchbegriff"},
                "limit": {"type": "integer", "description": "Max Ergebnisse (default 10)", "default": 10},
                "volltext": {"type": "boolean", "description": "Wenn true, Volltext mitliefern", "default": False}
            },
            "required": ["keyword"]
        }
    ),
    types.Tool(
        name="trace_mail",
        description="Mails suchen nach Absender, Thema oder Zeitraum.",
        inputSchema={
            "type": "object",
            "properties": {
                "sender": {"type": "string", "description": "Name des Absenders (Teilname)", "default": ""},
                "thema": {"type": "string", "description": "Suchbegriff in Betreff/Tags/Summary", "default": ""},
                "zeitraum_tage": {"type": "integer", "description": "Nur Mails der letzten N Tage", "default": 0},
                "limit": {"type": "integer", "description": "Max Ergebnisse (default 10)", "default": 10}
            }
        }
    ),
    types.Tool(
        name="trace_calendar",
        description="Termine aus dem Kalender. Zeiten in deutscher Lokalzeit (CEST).",
        inputSchema={
            "type": "object",
            "properties": {
                "tage_voraus": {"type": "integer", "description": "Termine der nächsten N Tage", "default": 7},
                "tage_zurueck": {"type": "integer", "description": "Termine der letzten N Tage", "default": 0}
            }
        }
    ),
    types.Tool(
        name="trace_project",
        description="Informationen zu einem KIRO-Projekt. Liest Projekt-READMEs und Kontext aus .ME/projects/ und ~/KIRO/.",
        inputSchema={
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Projektname oder Suchbegriff (z.B. 'systel-next', 'termitebot', 'trading')"},
                "list_all": {"type": "boolean", "description": "Wenn true, alle Projekte auflisten", "default": False}
            }
        }
    ),
    types.Tool(
        name="trace_image",
        description="Sucht Bilder/Grafiken anhand ihrer Beschreibung. Findet Organigramme, Diagramme, Charts, Folien. Gibt Beschreibung + Dateipfad zurück.",
        inputSchema={
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "description": "Suchbegriff (z.B. 'Organigramm', 'InfraGO', 'Umsatz', 'Architektur')"},
                "limit": {"type": "integer", "description": "Max Ergebnisse (default 5)", "default": 5}
            },
            "required": ["keyword"]
        }
    ),
    types.Tool(
        name="trace_stats",
        description="Statistiken zur TRACE Kontext-Datenbank.",
        inputSchema={"type": "object", "properties": {}}
    ),
    types.Tool(
        name="trace_semantic",
        description="Semantische Suche über Bedeutung (nicht Wortlaut). Findet ähnliche Inhalte auch wenn andere Begriffe verwendet werden. Nutzt Embedding-Vektoren. Ideal für: 'Finde alles zu Budgetproblemen' (findet auch 'Kostenüberschreitung').",
        inputSchema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Suchanfrage in natürlicher Sprache"},
                "limit": {"type": "integer", "description": "Max Ergebnisse (default 10)", "default": 10}
            },
            "required": ["query"]
        }
    ),
    types.Tool(
        name="trace_ask",
        description="RAG-Frage an die Wissensbasis: Sucht semantisch relevante Quellen und generiert eine zusammengefasste Antwort mit Quellenangabe per LLM. Ideal für komplexe Fragen wie 'Was war der letzte Stand beim Thema X?' oder 'Fasse die Diskussion zu Y zusammen'.",
        inputSchema={
            "type": "object",
            "properties": {
                "frage": {"type": "string", "description": "Frage in natürlicher Sprache an die Wissensbasis"},
                "kontext_limit": {"type": "integer", "description": "Anzahl Quellen für Kontext (default 8)", "default": 8}
            },
            "required": ["frage"]
        }
    ),
    types.Tool(
        name="trace_network",
        description="Netzwerk-Umfeld einer Person: Zeigt die stärksten Beziehungen, gemeinsame Themen und Cluster-Zugehörigkeit. Basiert auf Mails, Dokumenten und Kalender-Einträgen.",
        inputSchema={
            "type": "object",
            "properties": {
                "person": {"type": "string", "description": "Name der Person (Teilname reicht)"},
                "limit": {"type": "integer", "description": "Max Verbindungen (default 15)", "default": 15}
            },
            "required": ["person"]
        }
    ),
    types.Tool(
        name="trace_timeline",
        description="Zeitreise: Zeigt chronologisch alle Informationen zu einem Thema in einem Zeitraum. Beantwortet 'Was wusste ich am Datum X über Thema Y?' oder 'Wann fiel die Entscheidung zu Z?'. Durchsucht Mails, Dokumente und Termine.",
        inputSchema={
            "type": "object",
            "properties": {
                "thema": {"type": "string", "description": "Thema oder Suchbegriff"},
                "von": {"type": "string", "description": "Startdatum (YYYY-MM-DD). Default: vor 90 Tagen", "default": ""},
                "bis": {"type": "string", "description": "Enddatum (YYYY-MM-DD). Default: heute", "default": ""},
                "limit": {"type": "integer", "description": "Max Einträge (default 30)", "default": 30}
            },
            "required": ["thema"]
        }
    ),
    types.Tool(
        name="trace_briefing",
        description="Proaktives Briefing: Liefert kontextreiche Zusammenfassung für den Tag, die Woche oder ein bevorstehendes Meeting. Typ 'daily' = heutige Termine + aktive Themen + Action-Items. Typ 'weekly' = Wochenrückblick + Trending + stille Projekte. Typ 'meeting_prep' = Kontext zu Teilnehmern + Thema eines Termins.",
        inputSchema={
            "type": "object",
            "properties": {
                "typ": {"type": "string", "description": "'daily', 'weekly', oder 'meeting_prep'", "default": "daily"},
                "meeting_betreff": {"type": "string", "description": "Betreff des Meetings (nur für meeting_prep)", "default": ""}
            }
        }
    ),
    types.Tool(
        name="trace_forgotten",
        description="Vergesslichkeits-Schutz: Findet Projekte und Themen die aus der Aufmerksamkeit gerutscht sind. Zeigt was früher aktiv war und jetzt verstummt ist – mit Kontext zum letzten Stand. Ideal für: 'Was habe ich vergessen?' oder 'Welche Themen brauchen Aufmerksamkeit?'",
        inputSchema={
            "type": "object",
            "properties": {
                "tage_schwelle": {"type": "integer", "description": "Ab wie vielen Tagen Stille gilt ein Thema als vergessen (default 21)", "default": 21},
                "limit": {"type": "integer", "description": "Max Ergebnisse (default 10)", "default": 10}
            }
        }
    ),
    types.Tool(
        name="trace_topics",
        description="Zeigt automatisch erkannte Themen-Cluster aus der Wissensbasis. Basiert auf Embedding-Clustering. Zeigt Größe, Trend und Keywords pro Thema. Ideal für: 'Welche Themen dominieren gerade?' oder 'Zeig mir alle erkannten Themenbereiche'.",
        inputSchema={
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Max Topics (default 20)", "default": 20},
                "trend_filter": {"type": "string", "description": "Optional: 'steigend', 'fallend' oder 'stabil' filtern", "default": ""}
            }
        }
    ),
    types.Tool(
        name="trace_quality",
        description="Qualitäts-Dashboard: Zeigt Datenqualität der Wissensbasis. Coverage-Metriken, Lücken, Ausreißer. Bereiche: 'gesamt', 'mails', 'dokumente', 'bilder'.",
        inputSchema={
            "type": "object",
            "properties": {
                "bereich": {"type": "string", "description": "'gesamt', 'mails', 'dokumente' oder 'bilder'", "default": "gesamt"}
            }
        }
    ),
]


async def handle_list_tools(ctx, params) -> types.ListToolsResult:
    return types.ListToolsResult(tools=TOOLS)


async def handle_call_tool(ctx, params) -> types.CallToolResult:
    name = params.name
    args = params.arguments or {}

    if name == "trace_search":
        result = do_search(args.get("query", ""), args.get("limit", 10))
    elif name == "trace_person":
        result = do_person(args.get("name", ""))
    elif name == "trace_document":
        result = do_document(args.get("keyword", ""), args.get("limit", 10), args.get("volltext", False))
    elif name == "trace_mail":
        result = do_mail(args.get("sender", ""), args.get("thema", ""), args.get("zeitraum_tage", 0), args.get("limit", 10))
    elif name == "trace_calendar":
        result = do_calendar(args.get("tage_voraus", 7), args.get("tage_zurueck", 0))
    elif name == "trace_project":
        result = do_project(args.get("name", ""), args.get("list_all", False))
    elif name == "trace_image":
        result = do_image(args.get("keyword", ""), args.get("limit", 5))
    elif name == "trace_stats":
        result = do_stats()
    elif name == "trace_semantic":
        result = do_semantic(args.get("query", ""), args.get("limit", 10))
    elif name == "trace_ask":
        result = do_ask(args.get("frage", ""), args.get("kontext_limit", 8))
    elif name == "trace_network":
        result = do_network(args.get("person", ""), args.get("limit", 15))
    elif name == "trace_timeline":
        result = do_timeline(args.get("thema", ""), args.get("von", ""), args.get("bis", ""), args.get("limit", 30))
    elif name == "trace_briefing":
        result = do_briefing(args.get("typ", "daily"), args.get("meeting_betreff", ""))
    elif name == "trace_forgotten":
        result = do_forgotten(args.get("tage_schwelle", 21), args.get("limit", 10))
    elif name == "trace_topics":
        result = do_topics(args.get("limit", 20), args.get("trend_filter", ""))
    elif name == "trace_quality":
        result = do_quality(args.get("bereich", "gesamt"))
    else:
        result = f"Unbekanntes Tool: {name}"

    return types.CallToolResult(content=[types.TextContent(type="text", text=result)])


server.add_request_handler("tools/list", types.ListToolsRequest, handle_list_tools)
server.add_request_handler("tools/call", types.CallToolRequestParams, handle_call_tool)


# --- Implementierungen ---

def do_search(query: str, limit: int) -> str:
    results = []
    conn = get_db()
    archiv = get_archiv()
    try:
        # FTS5 Mails
        mail_rows = archiv.execute(
            "SELECT mv.mail_id FROM fts_mails f JOIN mails_volltext mv ON mv.id = f.rowid WHERE fts_mails MATCH ? LIMIT ?",
            (query, limit)).fetchall()
        if mail_rows:
            ids = [r["mail_id"] for r in mail_rows]
            ph = ",".join("?" * len(ids))
            for m in conn.execute(f"SELECT date, sender_name, subject, summary, tags FROM mails WHERE id IN ({ph}) ORDER BY date DESC", ids):
                results.append({"typ": "Mail", "datum": (m["date"] or "")[:10], "von": m["sender_name"], "betreff": m["subject"], "summary": m["summary"], "tags": m["tags"]})

        # FTS5 Dokumente
        doc_rows = archiv.execute(
            "SELECT dv.dokument_id FROM fts_dokumente f JOIN dokumente_volltext dv ON dv.id = f.rowid WHERE fts_dokumente MATCH ? LIMIT ?",
            (query, limit)).fetchall()
        if doc_rows:
            ids = [r["dokument_id"] for r in doc_rows]
            ph = ",".join("?" * len(ids))
            for d in conn.execute(f"SELECT dateiname, summary, tags, personen, fakten FROM dokumente WHERE id IN ({ph})", ids):
                results.append({"typ": "Dokument", "dateiname": d["dateiname"], "summary": d["summary"], "tags": d["tags"], "personen": d["personen"], "fakten": d["fakten"]})
    finally:
        conn.close()
        archiv.close()
    return json.dumps(results, ensure_ascii=False, indent=2) if results else f"Keine Ergebnisse für '{query}'"


def do_person(name: str) -> str:
    conn = get_db()
    result = {}
    try:
        kontakte = conn.execute("SELECT * FROM kontakte WHERE name LIKE ? LIMIT 5", (f"%{name}%",)).fetchall()
        # Fix: Bei 0 Treffern einzelne Namensbestandteile versuchen (OR-Suche)
        if not kontakte and " " in name.strip():
            parts = name.strip().split()
            or_clause = " OR ".join(["name LIKE ?"] * len(parts))
            params = [f"%{p}%" for p in parts]
            kontakte = conn.execute(f"SELECT * FROM kontakte WHERE {or_clause} LIMIT 5", params).fetchall()
        if kontakte:
            result["kontakte"] = [dict(k) for k in kontakte]

        mails = conn.execute("SELECT date, subject, summary FROM mails WHERE sender_name LIKE ? ORDER BY date DESC LIMIT 10", (f"%{name}%",)).fetchall()
        if mails:
            result["letzte_mails"] = [{"datum": (m["date"] or "")[:10], "betreff": m["subject"], "summary": m["summary"]} for m in mails]

        docs = conn.execute("SELECT dateiname, summary, tags FROM dokumente WHERE personen LIKE ? OR summary LIKE ? LIMIT 10", (f"%{name}%", f"%{name}%")).fetchall()
        if docs:
            result["dokumente"] = [{"dateiname": d["dateiname"], "summary": d["summary"]} for d in docs]

        termine = conn.execute("SELECT start_time, subject FROM kalender WHERE organizer LIKE ? OR attendees LIKE ? ORDER BY start_time DESC LIMIT 5", (f"%{name}%", f"%{name}%")).fetchall()
        if termine:
            result["termine"] = [{"zeit": t["start_time"], "betreff": t["subject"]} for t in termine]
    finally:
        conn.close()
    return json.dumps(result, ensure_ascii=False, indent=2) if result else f"Keine Daten zu '{name}'"


def do_document(keyword: str, limit: int, volltext: bool) -> str:
    conn = get_db()
    try:
        docs = conn.execute(
            "SELECT id, dateiname, summary, tags, personen, fakten, ordner FROM dokumente WHERE tags LIKE ? OR summary LIKE ? OR personen LIKE ? OR fakten LIKE ? LIMIT ?",
            (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", limit)).fetchall()
        results = []
        for d in docs:
            entry = {"dateiname": d["dateiname"], "summary": d["summary"], "tags": d["tags"], "personen": d["personen"], "fakten": d["fakten"], "ordner": d["ordner"]}
            if volltext:
                archiv = get_archiv()
                vt = archiv.execute("SELECT volltext FROM dokumente_volltext WHERE dokument_id = ?", (d["id"],)).fetchone()
                if vt:
                    entry["volltext"] = vt["volltext"][:10000]
                archiv.close()
            results.append(entry)
    finally:
        conn.close()
    # Fix: OR-Fallback bei 0 Treffern und mehreren Wörtern
    if not results and " " in keyword.strip():
        parts = keyword.strip().split()
        or_clauses = " OR ".join(["(tags LIKE ? OR summary LIKE ?)"] * len(parts))
        params = []
        for p in parts:
            params.extend([f"%{p}%", f"%{p}%"])
        params.append(limit)
        try:
            conn2 = get_db()
            docs = conn2.execute(
                f"SELECT id, dateiname, summary, tags, personen, fakten, ordner FROM dokumente WHERE {or_clauses} LIMIT ?",
                params).fetchall()
            results = [{"dateiname": d["dateiname"], "summary": d["summary"], "tags": d["tags"], "personen": d["personen"], "fakten": d["fakten"], "ordner": d["ordner"]} for d in docs]
            conn2.close()
        except:
            pass
    return json.dumps(results, ensure_ascii=False, indent=2) if results else f"Keine Dokumente zu '{keyword}'"


def do_mail(sender: str, thema: str, zeitraum_tage: int, limit: int) -> str:
    conn = get_db()
    conditions, params = [], []
    if sender:
        conditions.append("sender_name LIKE ?")
        params.append(f"%{sender}%")
    if thema:
        conditions.append("(subject LIKE ? OR tags LIKE ? OR summary LIKE ?)")
        params.extend([f"%{thema}%"] * 3)
    if zeitraum_tage > 0:
        conditions.append("date >= ?")
        params.append((datetime.now() - timedelta(days=zeitraum_tage)).isoformat())
    if not conditions:
        return "Bitte mindestens einen Filter angeben (sender, thema oder zeitraum_tage)"
    params.append(limit)
    try:
        mails = conn.execute(f"SELECT date, sender_name, subject, summary, tags FROM mails WHERE {' AND '.join(conditions)} ORDER BY date DESC LIMIT ?", params).fetchall()
        results = [{"datum": (m["date"] or "")[:10], "von": m["sender_name"], "betreff": m["subject"], "summary": m["summary"], "tags": m["tags"]} for m in mails]
    finally:
        conn.close()
    return json.dumps(results, ensure_ascii=False, indent=2) if results else "Keine Mails gefunden"


def do_calendar(tage_voraus: int, tage_zurueck: int) -> str:
    conn = get_db()
    now = datetime.now(tz=None)
    start = (now - timedelta(days=tage_zurueck)).isoformat()
    end = (now + timedelta(days=tage_voraus)).isoformat()
    try:
        termine = conn.execute("SELECT start_time, subject, organizer, attendees, location FROM kalender WHERE start_time >= ? AND start_time <= ? ORDER BY start_time", (start, end)).fetchall()
        results = []
        for t in termine:
            try:
                dt = datetime.fromisoformat(t["start_time"].replace("Z", ""))
                zeit_str = (dt + timedelta(hours=2)).strftime("%a %d.%m. %H:%M")
            except:
                zeit_str = t["start_time"]
            results.append({"zeit": zeit_str, "betreff": t["subject"], "organisator": t["organizer"], "teilnehmer": t["attendees"], "ort": t["location"]})
    finally:
        conn.close()
    return json.dumps(results, ensure_ascii=False, indent=2) if results else "Keine Termine"


def do_image(keyword: str, limit: int) -> str:
    """Sucht Bilder anhand ihrer Vision-Beschreibung."""
    conn = get_db()
    try:
        images = conn.execute("""
            SELECT pfad, dateiname, beschreibung, tags, groesse_kb, ordner
            FROM bilder_beschreibungen
            WHERE beschreibung LIKE ? OR tags LIKE ? OR dateiname LIKE ?
            ORDER BY 
                CASE WHEN dateiname LIKE ? THEN 0 ELSE 1 END,
                CASE WHEN beschreibung LIKE ? THEN 0 ELSE 1 END,
                groesse_kb DESC
            LIMIT ?
        """, (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", limit)).fetchall()

        results = []
        for img in images:
            results.append({
                "dateiname": img["dateiname"],
                "pfad": img["pfad"],
                "beschreibung": img["beschreibung"],
                "tags": img["tags"],
                "groesse_kb": img["groesse_kb"],
                "ordner": img["ordner"]
            })
    finally:
        conn.close()

    if not results:
        return f"Keine Bilder zu '{keyword}' gefunden"

    return json.dumps(results, ensure_ascii=False, indent=2)


def do_project(name: str, list_all: bool) -> str:
    """Findet Projekt-Informationen aus .ME/projects/, ~/KIRO/ READMEs und Steering."""
    HOME = Path.home()
    KIRO_DIR = HOME / "KIRO"
    ME_PROJECTS = KIRO_DIR / ".ME" / "projects"
    
    results = {}
    
    if list_all or not name:
        # Alle Projekte auflisten
        projects = []
        
        # .ME/projects
        if ME_PROJECTS.exists():
            for d in ME_PROJECTS.iterdir():
                if d.is_dir():
                    readme = d / "README.md"
                    desc = ""
                    if readme.exists():
                        lines = readme.read_text(encoding="utf-8", errors="ignore").split("\n")
                        desc = " ".join(l for l in lines[2:6] if l.strip())[:200]
                    projects.append({"name": d.name, "quelle": ".ME/projects", "beschreibung": desc})
        
        # ~/KIRO/ Top-Level-Ordner mit README
        if KIRO_DIR.exists():
            for d in KIRO_DIR.iterdir():
                if d.is_dir() and not d.name.startswith(".") and d.name != "Kontexte" and d.name != "mcp-servers":
                    readme = d / "README.md"
                    if readme.exists():
                        lines = readme.read_text(encoding="utf-8", errors="ignore").split("\n")
                        desc = " ".join(l for l in lines[:5] if l.strip() and not l.startswith("#"))[:200]
                        projects.append({"name": d.name, "quelle": "KIRO/", "beschreibung": desc})
        
        return json.dumps(projects, ensure_ascii=False, indent=2)
    
    # Spezifisches Projekt suchen
    name_lower = name.lower().replace(" ", "-").replace("_", "-")
    
    # 1. Suche in .ME/projects
    if ME_PROJECTS.exists():
        for d in ME_PROJECTS.iterdir():
            if d.is_dir() and name_lower in d.name.lower():
                readme = d / "README.md"
                if readme.exists():
                    results["me_readme"] = readme.read_text(encoding="utf-8", errors="ignore")[:5000]
                # Weitere MD-Dateien im Ordner
                for f in d.glob("*.md"):
                    if f.name != "README.md":
                        results[f"me_{f.name}"] = f.read_text(encoding="utf-8", errors="ignore")[:3000]
    
    # 2. Suche in ~/KIRO/ Ordnern
    if KIRO_DIR.exists():
        for d in KIRO_DIR.iterdir():
            if d.is_dir() and name_lower in d.name.lower().replace("_", "-"):
                readme = d / "README.md"
                if readme.exists():
                    results["projekt_readme"] = readme.read_text(encoding="utf-8", errors="ignore")[:5000]
            # Package.json für Tech-Stack
            pkg = d / "package.json"
            if pkg.exists():
                try:
                    pkg_data = json.loads(pkg.read_text())
                    results["tech_stack"] = {
                        "name": pkg_data.get("name"),
                        "description": pkg_data.get("description"),
                        "dependencies": list(pkg_data.get("dependencies", {}).keys())[:15]
                    }
                except:
                    pass
            # Cargo.toml für Rust-Projekte
            cargo = d / "Cargo.toml"
            if cargo.exists():
                results["cargo"] = cargo.read_text(encoding="utf-8", errors="ignore")[:1000]
            break
    
    # 3. Suche in Kontext-DB (nur wenn noch keine Ergebnisse aus .ME/KIRO)
    if not results:
        conn = get_db()
        try:
            docs = conn.execute(
                "SELECT dateiname, summary, tags FROM dokumente WHERE projekt LIKE ? OR tags LIKE ? LIMIT 5",
                (f"%{name}%", f"%{name}%")).fetchall()
            if docs:
                results["dokumente"] = [{"dateiname": d["dateiname"], "summary": d["summary"]} for d in docs]
        finally:
            conn.close()
    
    if not results:
        return f"Kein Projekt '{name}' gefunden. Nutze list_all=true für eine Übersicht."
    
    return json.dumps(results, ensure_ascii=False, indent=2)


def do_stats() -> str:
    conn = get_db()
    try:
        stats = {
            "mails": conn.execute("SELECT COUNT(*) as c FROM mails").fetchone()["c"],
            "dokumente": conn.execute("SELECT COUNT(*) as c FROM dokumente").fetchone()["c"],
            "dokumente_mit_summary": conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE summary IS NOT NULL AND summary != '[leer/unlesbar]'").fetchone()["c"],
            "kontakte": conn.execute("SELECT COUNT(*) as c FROM kontakte").fetchone()["c"],
            "kalender": conn.execute("SELECT COUNT(*) as c FROM kalender").fetchone()["c"],
            "db_groesse_mb": round(DB_PATH.stat().st_size / 1024 / 1024, 1),
            "archiv_groesse_mb": round(ARCHIV_PATH.stat().st_size / 1024 / 1024, 1),
        }
        # Embedding-Stats falls vorhanden
        try:
            stats["embeddings"] = conn.execute("SELECT COUNT(*) as c FROM embeddings").fetchone()["c"]
        except:
            stats["embeddings"] = 0
    finally:
        conn.close()
    return json.dumps(stats, ensure_ascii=False, indent=2)


def do_semantic(query: str, limit: int) -> str:
    """Hybrid-Suche: FTS5 (exakt) + Embedding (semantisch) mit Reciprocal Rank Fusion + Zeitgewichtung."""
    if not query.strip():
        return "Bitte eine Suchanfrage angeben."

    from datetime import datetime, timedelta
    now = datetime.now()
    K = 60  # RRF-Konstante

    conn = get_db()
    archiv = get_archiv()

    # --- Pfad 1: FTS5 Volltextsuche ---
    fts_results = {}
    try:
        mail_rows = archiv.execute(
            "SELECT mv.mail_id FROM fts_mails f JOIN mails_volltext mv ON mv.id = f.rowid WHERE fts_mails MATCH ? LIMIT ?",
            (query, limit * 2)).fetchall()
        for rank, r in enumerate(mail_rows):
            fts_results[("mail", r["mail_id"])] = rank + 1

        doc_rows = archiv.execute(
            "SELECT dv.dokument_id FROM fts_dokumente f JOIN dokumente_volltext dv ON dv.id = f.rowid WHERE fts_dokumente MATCH ? LIMIT ?",
            (query, limit * 2)).fetchall()
        for rank, r in enumerate(doc_rows):
            fts_results[("dokument", r["dokument_id"])] = rank + 1
    except:
        pass
    archiv.close()

    # --- Pfad 2: Embedding-Suche ---
    emb_results = {}
    try:
        query_emb = get_query_embedding(query)
        results_raw = conn.execute("""
            SELECT e.quelle, e.quell_id, vss.distance
            FROM vss_embeddings vss
            JOIN embeddings e ON e.id = vss.rowid
            WHERE vss_search(vss.embedding, vss_search_params(?, ?))
        """, (json.dumps(query_emb), limit * 3)).fetchall()
        for rank, r in enumerate(results_raw):
            emb_results[(r["quelle"], r["quell_id"])] = rank + 1
    except:
        pass

    # Fallback: Wenn weder FTS noch Embedding Ergebnisse liefern
    if not fts_results and not emb_results:
        conn.close()
        return f"Keine Treffer für '{query}'."

    # --- Reciprocal Rank Fusion ---
    all_keys = set(fts_results.keys()) | set(emb_results.keys())
    scored = {}
    for key in all_keys:
        fts_rank = fts_results.get(key, 1000)
        emb_rank = emb_results.get(key, 1000)
        scored[key] = 1.0 / (K + fts_rank) + 1.0 / (K + emb_rank)

    # --- Kontext + Zeitgewichtung ---
    results = []
    for (quelle, quell_id), rrf_score in scored.items():
        entry = {"typ": quelle}
        datum_str = None

        if quelle == "mail":
            row = conn.execute(
                "SELECT date, sender_name, subject, summary, tags FROM mails WHERE id=?",
                (quell_id,)).fetchone()
            if not row or not row["summary"]:
                continue
            datum_str = row["date"]
            entry["datum"] = (row["date"] or "")[:10]
            entry["von"] = row["sender_name"]
            entry["betreff"] = row["subject"]
            entry["text"] = row["summary"]
            entry["tags"] = row["tags"]

        elif quelle == "dokument":
            row = conn.execute(
                "SELECT dateiname, summary, tags, personen, indexiert_am FROM dokumente WHERE id=?",
                (quell_id,)).fetchone()
            if not row or not row["summary"]:
                continue
            datum_str = row["indexiert_am"]
            entry["dateiname"] = row["dateiname"]
            entry["text"] = row["summary"]
            entry["tags"] = row["tags"]
            entry["personen"] = row["personen"]

        elif quelle == "bild":
            row = conn.execute(
                "SELECT dateiname, beschreibung, pfad, erstellt_am FROM bilder_beschreibungen WHERE id=?",
                (quell_id,)).fetchone()
            if not row:
                continue
            datum_str = row["erstellt_am"]
            entry["dateiname"] = row["dateiname"]
            entry["text"] = row["beschreibung"]
            entry["pfad"] = row["pfad"]

        # Zeitgewichtung
        recency_factor = 0.5
        if datum_str:
            try:
                doc_date = datetime.fromisoformat(datum_str.replace("Z", ""))
                days_ago = (now - doc_date).days
                recency_factor = max(0.3, 1.0 - (days_ago / 1095))
            except:
                pass

        # Finaler Score: 70% RRF + 30% Aktualität
        final_score = 0.7 * (rrf_score * 100) + 0.3 * recency_factor
        entry["relevanz"] = round(final_score, 3)
        results.append(entry)

    conn.close()

    results.sort(key=lambda x: x["relevanz"], reverse=True)
    results = results[:limit]

    return json.dumps(results, ensure_ascii=False, indent=2)

def do_ask(frage: str, kontext_limit: int) -> str:
    """RAG: Frage → semantische Suche → Kontext → LLM-Antwort mit Quellen."""
    if not frage.strip():
        return "Bitte eine Frage stellen."

    # 1. Semantische Suche nach relevantem Kontext (mit schnellem Timeout)
    try:
        query_emb = get_query_embedding(frage)
    except Exception as e:
        return json.dumps({
            "antwort": f"⚠️ Embedding nicht möglich (weder Remote noch lokal). Fallback auf Volltextsuche.",
            "quellen_fts": json.loads(do_search(frage, kontext_limit)),
            "hinweis": "sentence-transformers oder LLM-Server benötigt"
        }, ensure_ascii=False, indent=2)

    client = httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=60)

    conn = get_db()
    try:
        results_raw = conn.execute("""
            SELECT e.quelle, e.quell_id, e.text_preview, vss.distance
            FROM vss_embeddings vss
            JOIN embeddings e ON e.id = vss.rowid
            WHERE vss_search(vss.embedding, vss_search_params(?, ?))
        """, (json.dumps(query_emb), kontext_limit)).fetchall()

        if not results_raw:
            client.close()
            return f"Keine relevanten Quellen gefunden für: '{frage}'"

        # 2. Kontext-Texte sammeln mit Quellenangabe
        kontext_parts = []
        quellen = []
        for i, r in enumerate(results_raw, 1):
            source_info = ""
            if r["quelle"] == "mail":
                mail = conn.execute("SELECT date, sender_name, subject FROM mails WHERE id=?", (r["quell_id"],)).fetchone()
                if mail:
                    source_info = f"Mail von {mail['sender_name']} ({(mail['date'] or '')[:10]}): {mail['subject']}"
            elif r["quelle"] == "dokument":
                doc = conn.execute("SELECT dateiname FROM dokumente WHERE id=?", (r["quell_id"],)).fetchone()
                if doc:
                    source_info = f"Dokument: {doc['dateiname']}"
            elif r["quelle"] == "bild":
                img = conn.execute("SELECT dateiname FROM bilder_beschreibungen WHERE id=?", (r["quell_id"],)).fetchone()
                if img:
                    source_info = f"Bild: {img['dateiname']}"

            kontext_parts.append(f"[Quelle {i}] {source_info}\n{r['text_preview']}")
            quellen.append(f"[{i}] {source_info}")

    finally:
        conn.close()

    # 3. LLM-Anfrage mit Kontext
    kontext_text = "\n\n".join(kontext_parts)
    system_prompt = """Du bist ein Wissensassistent. Beantworte die Frage des Nutzers basierend NUR auf den bereitgestellten Quellen. 
Regeln:
- Antworte auf Deutsch, prägnant und strukturiert.
- Verweise auf Quellen mit [1], [2] etc.
- Wenn die Quellen die Frage nicht beantworten können, sage das ehrlich.
- Keine Informationen erfinden die nicht in den Quellen stehen.
- WICHTIG: Bevorzuge neuere Quellen (aktuelleres Datum = relevanter). Nenne immer das Datum der zitierten Quelle.
- Wenn Quellen widersprüchlich sind: Die neuere hat Vorrang."""

    user_prompt = f"""Frage: {frage}

Relevante Quellen aus meiner Wissensbasis:

{kontext_text}

Beantworte die Frage basierend auf diesen Quellen."""

    try:
        llm_resp = client.post(
            LLM_ENDPOINT,
            json={
                "model": LLM_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 1000
            },
            timeout=120
        )
        llm_resp.raise_for_status()
        antwort = llm_resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        # Fallback: Quellen ohne LLM-Zusammenfassung zurückgeben
        antwort = f"(LLM nicht erreichbar: {e})\n\nRelevante Quellen gefunden – hier die Auszüge:\n\n" + kontext_text
    finally:
        client.close()

    # 4. Antwort + Quellenliste
    result = {
        "antwort": antwort,
        "quellen": quellen,
        "anzahl_quellen": len(quellen)
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def do_network(person: str, limit: int) -> str:
    """Netzwerk einer Person: Stärkste Verbindungen, Themen, Cluster."""
    if not person.strip():
        return "Bitte einen Personennamen angeben."

    conn = get_db()
    try:
        # Kanten wo Person vorkommt (als A oder B)
        kanten = conn.execute("""
            SELECT person_a, person_b, gewicht, mail_count, doc_count, meeting_count,
                   letzte_interaktion, themen
            FROM graph_kanten
            WHERE person_a LIKE ? OR person_b LIKE ?
            ORDER BY gewicht DESC
            LIMIT ?
        """, (f"%{person}%", f"%{person}%", limit)).fetchall()

        if not kanten:
            return f"Keine Netzwerk-Daten zu '{person}' gefunden."

        # Cluster-Info
        cluster = conn.execute(
            "SELECT cluster_id, cluster_name FROM graph_cluster WHERE person LIKE ?",
            (f"%{person}%",)).fetchone()

        # Ergebnis aufbauen
        verbindungen = []
        for k in kanten:
            # Die "andere" Person bestimmen
            other = k["person_b"] if person.lower() in k["person_a"].lower() else k["person_a"]
            verbindungen.append({
                "person": other,
                "staerke": k["gewicht"],
                "mails": k["mail_count"],
                "dokumente": k["doc_count"],
                "meetings": k["meeting_count"],
                "letzte_interaktion": k["letzte_interaktion"],
                "themen": k["themen"]
            })

        # Cluster-Mitglieder (gleicher Cluster)
        cluster_members = []
        if cluster:
            members = conn.execute(
                "SELECT person FROM graph_cluster WHERE cluster_id = ? AND person NOT LIKE ?",
                (cluster["cluster_id"], f"%{person}%")).fetchall()
            cluster_members = [m["person"] for m in members[:20]]

        result = {
            "person": person,
            "verbindungen": verbindungen,
            "cluster": {
                "id": cluster["cluster_id"] if cluster else None,
                "mitglieder": cluster_members
            } if cluster else None,
            "gesamt_verbindungen": len(kanten)
        }
    finally:
        conn.close()

    return json.dumps(result, ensure_ascii=False, indent=2)


def do_timeline(thema: str, von: str, bis: str, limit: int) -> str:
    """Zeitreise: Chronologische Darstellung aller Infos zu einem Thema in einem Zeitraum."""
    if not thema.strip():
        return "Bitte ein Thema angeben."

    # Defaults für Zeitraum
    now = datetime.now()
    if not von:
        von = (now - timedelta(days=90)).strftime("%Y-%m-%d")
    if not bis:
        bis = now.strftime("%Y-%m-%d")

    conn = get_db()
    archiv = get_archiv()
    events = []

    try:
        # 1. Mails zum Thema im Zeitraum
        mails = conn.execute("""
            SELECT date, sender_name, subject, summary, tags
            FROM mails
            WHERE (subject LIKE ? OR tags LIKE ? OR summary LIKE ?)
              AND date >= ? AND date <= ?
            ORDER BY date
        """, (f"%{thema}%", f"%{thema}%", f"%{thema}%",
              von, bis + "T23:59:59")).fetchall()

        for m in mails:
            events.append({
                "datum": (m["date"] or "")[:10],
                "zeit": (m["date"] or "")[11:16],
                "typ": "mail",
                "titel": m["subject"],
                "inhalt": m["summary"] or "",
                "person": m["sender_name"],
                "tags": m["tags"]
            })

        # 2. FTS5-Suche für tiefere Treffer (falls wenige Ergebnisse)
        if len(events) < 5:
            try:
                fts_rows = archiv.execute(
                    "SELECT mv.mail_id FROM fts_mails f JOIN mails_volltext mv ON mv.id = f.rowid WHERE fts_mails MATCH ? LIMIT 20",
                    (thema,)).fetchall()
                if fts_rows:
                    ids = [r["mail_id"] for r in fts_rows]
                    ph = ",".join("?" * len(ids))
                    fts_mails = conn.execute(f"""
                        SELECT date, sender_name, subject, summary, tags
                        FROM mails WHERE id IN ({ph}) AND date >= ? AND date <= ?
                        ORDER BY date
                    """, ids + [von, bis + "T23:59:59"]).fetchall()
                    existing_titles = {e["titel"] for e in events}
                    for m in fts_mails:
                        if m["subject"] not in existing_titles:
                            events.append({
                                "datum": (m["date"] or "")[:10],
                                "zeit": (m["date"] or "")[11:16],
                                "typ": "mail",
                                "titel": m["subject"],
                                "inhalt": m["summary"] or "",
                                "person": m["sender_name"],
                                "tags": m["tags"]
                            })
            except:
                pass

        # 3. Dokumente zum Thema
        docs = conn.execute("""
            SELECT indexiert_am, dateiname, summary, tags, personen
            FROM dokumente
            WHERE (tags LIKE ? OR summary LIKE ? OR dateiname LIKE ?)
              AND indexiert_am >= ? AND indexiert_am <= ?
            ORDER BY indexiert_am
        """, (f"%{thema}%", f"%{thema}%", f"%{thema}%",
              von, bis + "T23:59:59")).fetchall()

        for d in docs:
            events.append({
                "datum": (d["indexiert_am"] or "")[:10],
                "zeit": (d["indexiert_am"] or "")[11:16],
                "typ": "dokument",
                "titel": d["dateiname"],
                "inhalt": d["summary"] or "",
                "person": d["personen"] or "",
                "tags": d["tags"]
            })

        # 4. Termine zum Thema
        termine = conn.execute("""
            SELECT start_time, subject, organizer, attendees
            FROM kalender
            WHERE subject LIKE ?
              AND start_time >= ? AND start_time <= ?
            ORDER BY start_time
        """, (f"%{thema}%", von, bis + "T23:59:59")).fetchall()

        for t in termine:
            events.append({
                "datum": (t["start_time"] or "")[:10],
                "zeit": (t["start_time"] or "")[11:16],
                "typ": "termin",
                "titel": t["subject"],
                "inhalt": "",
                "person": t["organizer"] or "",
                "tags": ""
            })

    finally:
        conn.close()
        archiv.close()

    if not events:
        return f"Keine Einträge zu '{thema}' im Zeitraum {von} bis {bis}."

    # Chronologisch sortieren
    events.sort(key=lambda e: e["datum"] + e.get("zeit", ""))

    # Zusammenfassung
    result = {
        "thema": thema,
        "zeitraum": f"{von} bis {bis}",
        "treffer": len(events),
        "erste_erwähnung": events[0]["datum"],
        "letzte_erwähnung": events[-1]["datum"],
        "timeline": events[:limit]
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def do_briefing(typ: str, meeting_betreff: str) -> str:
    """Proaktives Briefing: daily, weekly oder meeting_prep."""
    conn = get_db()
    now = datetime.now()

    try:
        if typ == "daily":
            return _briefing_daily(conn, now)
        elif typ == "weekly":
            return _briefing_weekly(conn, now)
        elif typ == "meeting_prep":
            return _briefing_meeting(conn, now, meeting_betreff)
        else:
            return f"Unbekannter Briefing-Typ: '{typ}'. Verfügbar: daily, weekly, meeting_prep"
    finally:
        conn.close()


def _briefing_daily(conn, now) -> str:
    """Tagesbriefing: Termine heute, aktive Themen, ungelesene Highlights."""
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")

    # 1. Termine heute
    termine = conn.execute("""
        SELECT start_time, subject, organizer, attendees, location
        FROM kalender WHERE start_time >= ? AND start_time < ?
        ORDER BY start_time
    """, (today, tomorrow)).fetchall()

    termine_out = []
    for t in termine:
        try:
            dt = datetime.fromisoformat(t["start_time"].replace("Z", ""))
            zeit = (dt + timedelta(hours=2)).strftime("%H:%M")
        except:
            zeit = "?"
        termine_out.append({
            "zeit": zeit,
            "betreff": t["subject"],
            "organisator": t["organizer"],
            "ort": t["location"] or ""
        })

    # 2. Mails seit gestern (Highlights: mit Projekt-Tag oder actionable)
    recent_mails = conn.execute("""
        SELECT date, sender_name, subject, summary, tags, projekt
        FROM mails WHERE date >= ? ORDER BY date DESC LIMIT 30
    """, (yesterday,)).fetchall()

    highlights = []
    for m in recent_mails:
        # Heuristik: Highlight wenn Projekt gesetzt oder bestimmte Keywords
        is_highlight = bool(m["projekt"]) or any(
            kw in (m["subject"] or "").lower()
            for kw in ["entscheidung", "dringend", "urgent", "eskalation", "deadline", "genehmig", "freigabe"]
        )
        if is_highlight:
            highlights.append({
                "von": m["sender_name"],
                "betreff": m["subject"],
                "summary": (m["summary"] or "")[:150],
                "projekt": m["projekt"] or ""
            })

    # 3. Aktive Themen (Tags der letzten 3 Tage)
    three_days = (now - timedelta(days=3)).isoformat()
    tag_rows = conn.execute(
        "SELECT tags FROM mails WHERE tags IS NOT NULL AND date >= ?", (three_days,)).fetchall()
    tag_counts = {}
    STOP = {'besprechung', 'meeting', 'termin', 'einladung', 'abgelehnt', 'angenommen',
            'db systel', 'db', 'teams', 'workshop', 'rückmeldung', 'erinnerung', 'update'}
    for r in tag_rows:
        for tag in r["tags"].split(","):
            tag = tag.strip().lower()
            if tag and len(tag) > 2 and tag not in STOP:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
    top_themen = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:8]

    result = {
        "typ": "daily",
        "datum": today,
        "termine_heute": termine_out,
        "highlights": highlights[:10],
        "aktive_themen": [{"thema": t, "mails": c} for t, c in top_themen],
        "mails_seit_gestern": len(recent_mails)
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def _briefing_weekly(conn, now) -> str:
    """Wochenbriefing: Rückblick, Trends, stille Projekte."""
    week_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0)
    last_week_start = (week_start - timedelta(days=7))

    # 1. Mail-Volumen diese vs. letzte Woche
    this_week_count = conn.execute(
        "SELECT COUNT(*) as c FROM mails WHERE date >= ?", (week_start.isoformat(),)).fetchone()["c"]
    last_week_count = conn.execute(
        "SELECT COUNT(*) as c FROM mails WHERE date >= ? AND date < ?",
        (last_week_start.isoformat(), week_start.isoformat())).fetchone()["c"]

    # 2. Trending Tags (gleiche Logik wie UI)
    STOP = {'besprechung', 'meeting', 'termin', 'einladung', 'abgelehnt', 'angenommen',
            'db systel', 'db', 'teams', 'workshop', 'rückmeldung', 'erinnerung', 'update',
            'db intern', 'intern', 'extern', 'e-mail', 'kommunikation', 'zusammenarbeit',
            'sprechstunde', 'webcast', 'einheiten-team', 'microsoft teams', 'absage',
            'zusage', 'weiterleitung', 'automatische_antwort', 'abwesenheit', 'feedback',
            'kommentar', 'dank', 'danke', 'antwort', 'bestätigung'}

    tw_rows = conn.execute(
        "SELECT tags FROM mails WHERE tags IS NOT NULL AND date >= ?", (week_start.isoformat(),)).fetchall()
    tw_counts = {}
    for r in tw_rows:
        for tag in r["tags"].split(","):
            tag = tag.strip().lower()
            if tag and len(tag) > 2 and tag not in STOP:
                tw_counts[tag] = tw_counts.get(tag, 0) + 1

    lw_rows = conn.execute(
        "SELECT tags FROM mails WHERE tags IS NOT NULL AND date >= ? AND date < ?",
        (last_week_start.isoformat(), week_start.isoformat())).fetchall()
    lw_counts = {}
    for r in lw_rows:
        for tag in r["tags"].split(","):
            tag = tag.strip().lower()
            if tag and len(tag) > 2 and tag not in STOP:
                lw_counts[tag] = lw_counts.get(tag, 0) + 1

    trending = []
    for tag in set(list(tw_counts.keys())[:30]):
        tw = tw_counts.get(tag, 0)
        lw = lw_counts.get(tag, 0)
        if tw + lw < 2:
            continue
        if lw == 0 and tw >= 2:
            trend = "neu"
        elif tw > lw * 1.5:
            trend = "steigend"
        elif tw < lw * 0.5:
            trend = "fallend"
        else:
            continue  # Nur Veränderungen zeigen
        trending.append({"thema": tag, "diese_woche": tw, "letzte_woche": lw, "trend": trend})
    trending.sort(key=lambda x: x["diese_woche"], reverse=True)

    # 3. Stille Projekte (waren aktiv, jetzt 14+ Tage still)
    cutoff = (now - timedelta(days=14)).isoformat()
    stille = conn.execute("""
        SELECT projekt, MAX(date) as letzte, COUNT(*) as cnt
        FROM mails WHERE projekt IS NOT NULL AND projekt != ''
          AND date < ? AND date >= ?
        GROUP BY projekt HAVING cnt >= 3
        ORDER BY letzte DESC LIMIT 5
    """, (cutoff, (now - timedelta(days=90)).isoformat())).fetchall()

    stille_out = []
    for s in stille:
        try:
            tage = (now - datetime.fromisoformat(s["letzte"].replace("Z", "")[:19])).days
        except:
            tage = 99
        stille_out.append({"projekt": s["projekt"], "letzte_aktivitaet": s["letzte"][:10], "tage_still": tage})

    # 4. Neue Kontakte diese Woche
    neue_kontakte = conn.execute("""
        SELECT DISTINCT sender_name FROM mails
        WHERE date >= ? AND sender_name NOT IN (
            SELECT sender_name FROM mails WHERE date < ? GROUP BY sender_name
        )
        LIMIT 10
    """, (week_start.isoformat(), week_start.isoformat())).fetchall()

    result = {
        "typ": "weekly",
        "woche": f"KW{now.isocalendar()[1]}",
        "mail_volumen": {"diese_woche": this_week_count, "letzte_woche": last_week_count},
        "trending": trending[:10],
        "stille_projekte": stille_out,
        "neue_kontakte": [k["sender_name"] for k in neue_kontakte]
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def _briefing_meeting(conn, now, meeting_betreff: str) -> str:
    """Meeting-Prep: Kontext zu einem bevorstehenden Termin sammeln."""
    if not meeting_betreff:
        # Nächsten Termin automatisch nehmen
        naechster = conn.execute("""
            SELECT start_time, subject, organizer, attendees, location
            FROM kalender WHERE start_time >= ? ORDER BY start_time LIMIT 1
        """, (now.isoformat(),)).fetchone()
        if not naechster:
            return json.dumps({"error": "Kein anstehender Termin gefunden."}, ensure_ascii=False)
        meeting_betreff = naechster["subject"]
        meeting_info = dict(naechster)
    else:
        # Termin nach Betreff suchen
        termin = conn.execute(
            "SELECT start_time, subject, organizer, attendees, location FROM kalender WHERE subject LIKE ? ORDER BY start_time DESC LIMIT 1",
            (f"%{meeting_betreff}%",)).fetchone()
        meeting_info = dict(termin) if termin else {"subject": meeting_betreff}

    # 1. Teilnehmer extrahieren
    teilnehmer = []
    if meeting_info.get("attendees"):
        try:
            attendees = json.loads(meeting_info["attendees"])
            teilnehmer = [a.get("name", "") for a in attendees if a.get("name")]
        except:
            pass

    # 2. Relevante Mails zum Thema (letzte 30 Tage)
    suchbegriff = meeting_betreff.split(":")[0].split("-")[0].strip()[:30]
    relevante_mails = conn.execute("""
        SELECT date, sender_name, subject, summary
        FROM mails WHERE (subject LIKE ? OR tags LIKE ?)
          AND date >= ?
        ORDER BY date DESC LIMIT 8
    """, (f"%{suchbegriff}%", f"%{suchbegriff}%",
          (now - timedelta(days=30)).isoformat())).fetchall()

    # 3. Kontext zu Teilnehmern (letzte Mails von ihnen)
    teilnehmer_kontext = []
    for name in teilnehmer[:5]:
        if not name or len(name) < 3:
            continue
        letzte_mail = conn.execute(
            "SELECT date, subject, summary FROM mails WHERE sender_name LIKE ? ORDER BY date DESC LIMIT 2",
            (f"%{name.split(' ')[0]}%",)).fetchall()
        if letzte_mail:
            teilnehmer_kontext.append({
                "name": name,
                "letzte_mails": [{"datum": (m["date"] or "")[:10], "betreff": m["subject"]} for m in letzte_mail]
            })

    # 4. Relevante Dokumente
    relevante_docs = conn.execute("""
        SELECT dateiname, summary FROM dokumente
        WHERE (tags LIKE ? OR summary LIKE ?) AND summary IS NOT NULL
        ORDER BY indexiert_am DESC LIMIT 5
    """, (f"%{suchbegriff}%", f"%{suchbegriff}%")).fetchall()

    result = {
        "typ": "meeting_prep",
        "meeting": meeting_info.get("subject", meeting_betreff),
        "zeit": meeting_info.get("start_time", ""),
        "organisator": meeting_info.get("organizer", ""),
        "teilnehmer": teilnehmer,
        "relevante_mails": [{"datum": (m["date"] or "")[:10], "von": m["sender_name"], "betreff": m["subject"], "summary": (m["summary"] or "")[:150]} for m in relevante_mails],
        "teilnehmer_kontext": teilnehmer_kontext,
        "relevante_dokumente": [{"datei": d["dateiname"], "summary": (d["summary"] or "")[:150]} for d in relevante_docs]
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def do_forgotten(tage_schwelle: int, limit: int) -> str:
    """Vergesslichkeits-Schutz: Findet Themen/Projekte die aus der Aufmerksamkeit gerutscht sind."""
    conn = get_db()
    now = datetime.now()
    cutoff = (now - timedelta(days=tage_schwelle)).isoformat()
    lookback = (now - timedelta(days=180)).isoformat()  # Max 6 Monate zurück

    try:
        vergessen = []

        # 1. Projekte die verstummt sind (waren aktiv mit ≥3 Mails, jetzt still)
        projekte = conn.execute("""
            SELECT projekt, MAX(date) as letzte, COUNT(*) as mails,
                   GROUP_CONCAT(DISTINCT sender_name) as beteiligte
            FROM mails
            WHERE projekt IS NOT NULL AND projekt != ''
              AND date >= ? AND date < ?
            GROUP BY projekt
            HAVING mails >= 3
            ORDER BY letzte DESC
        """, (lookback, cutoff)).fetchall()

        for p in projekte:
            try:
                letzte = datetime.fromisoformat(p["letzte"].replace("Z", "")[:19])
                tage_still = (now - letzte).days
            except:
                tage_still = 99

            # Letzten Stand holen (Summary der neuesten Mail)
            letzte_mail = conn.execute(
                "SELECT subject, summary FROM mails WHERE projekt = ? ORDER BY date DESC LIMIT 1",
                (p["projekt"],)).fetchone()

            vergessen.append({
                "typ": "projekt",
                "name": p["projekt"],
                "tage_still": tage_still,
                "mails_gesamt": p["mails"],
                "letzter_stand": (letzte_mail["summary"] or letzte_mail["subject"])[:150] if letzte_mail else "",
                "beteiligte": (p["beteiligte"] or "")[:100],
                "letzte_aktivitaet": p["letzte"][:10],
                "dringlichkeit": "hoch" if tage_still > 45 and p["mails"] >= 5 else ("mittel" if tage_still > 30 else "niedrig")
            })

        # 2. Häufige Tags die plötzlich verschwunden sind
        # Tags der letzten 2 Wochen VOR dem Stillstand (was war aktiv?)
        active_period_start = (now - timedelta(days=tage_schwelle + 14)).isoformat()
        active_period_end = cutoff

        active_tags = conn.execute("""
            SELECT tags FROM mails WHERE tags IS NOT NULL
              AND date >= ? AND date < ?
        """, (active_period_start, active_period_end)).fetchall()

        recent_tags = conn.execute("""
            SELECT tags FROM mails WHERE tags IS NOT NULL AND date >= ?
        """, (cutoff,)).fetchall()

        STOP = {'besprechung', 'meeting', 'termin', 'einladung', 'abgelehnt', 'angenommen',
                'db systel', 'db', 'teams', 'workshop', 'rückmeldung', 'erinnerung', 'update',
                'db intern', 'intern', 'extern', 'e-mail', 'kommunikation', 'zusammenarbeit'}

        # Zähle Tags in beiden Perioden
        old_counts = {}
        for r in active_tags:
            for tag in r["tags"].split(","):
                tag = tag.strip().lower()
                if tag and len(tag) > 2 and tag not in STOP:
                    old_counts[tag] = old_counts.get(tag, 0) + 1

        new_counts = {}
        for r in recent_tags:
            for tag in r["tags"].split(","):
                tag = tag.strip().lower()
                if tag and len(tag) > 2 and tag not in STOP:
                    new_counts[tag] = new_counts.get(tag, 0) + 1

        # Tags die vorher häufig waren und jetzt verschwunden/stark reduziert
        for tag, old_count in sorted(old_counts.items(), key=lambda x: x[1], reverse=True):
            if old_count < 3:
                continue
            new_count = new_counts.get(tag, 0)
            if new_count <= old_count * 0.2:  # 80% Rückgang
                vergessen.append({
                    "typ": "thema",
                    "name": tag,
                    "tage_still": tage_schwelle,
                    "vorher_frequenz": old_count,
                    "jetzt_frequenz": new_count,
                    "letzter_stand": "",
                    "dringlichkeit": "mittel" if old_count >= 5 else "niedrig"
                })

        # Sortieren: Projekte mit hoher Dringlichkeit zuerst
        dringlichkeit_order = {"hoch": 0, "mittel": 1, "niedrig": 2}
        vergessen.sort(key=lambda x: (dringlichkeit_order.get(x["dringlichkeit"], 3), -x.get("mails_gesamt", 0)))

        result = {
            "schwelle_tage": tage_schwelle,
            "gefunden": len(vergessen),
            "vergessene_themen": vergessen[:limit]
        }

    finally:
        conn.close()

    return json.dumps(result, ensure_ascii=False, indent=2)


def do_topics(limit: int, trend_filter: str) -> str:
    """Zeigt automatisch erkannte Themen-Cluster."""
    conn = get_db()
    try:
        if trend_filter:
            topics = conn.execute(
                "SELECT cluster_id, label, keywords, size, trend FROM topics WHERE trend = ? ORDER BY size DESC LIMIT ?",
                (trend_filter, limit)).fetchall()
        else:
            topics = conn.execute(
                "SELECT cluster_id, label, keywords, size, trend FROM topics ORDER BY size DESC LIMIT ?",
                (limit,)).fetchall()

        if not topics:
            return "Keine Topics gefunden. Bitte zuerst build_topics.py ausführen."

        result = {
            "anzahl_topics": len(topics),
            "topics": [{
                "id": t["cluster_id"],
                "label": t["label"],
                "keywords": t["keywords"],
                "groesse": t["size"],
                "trend": t["trend"]
            } for t in topics]
        }
    finally:
        conn.close()

    return json.dumps(result, ensure_ascii=False, indent=2)


def do_quality(bereich: str) -> str:
    """Qualitäts-Dashboard: Coverage, Lücken, Ausreißer."""
    conn = get_db()
    try:
        if bereich == "gesamt":
            return _quality_gesamt(conn)
        elif bereich == "mails":
            return _quality_mails(conn)
        elif bereich == "dokumente":
            return _quality_dokumente(conn)
        elif bereich == "bilder":
            return _quality_bilder(conn)
        else:
            return f"Unbekannter Bereich: '{bereich}'. Verfügbar: gesamt, mails, dokumente, bilder"
    finally:
        conn.close()


def _quality_gesamt(conn) -> str:
    """Gesamtübersicht der Datenqualität."""
    mails_total = conn.execute("SELECT COUNT(*) as c FROM mails").fetchone()["c"]
    mails_summary = conn.execute("SELECT COUNT(*) as c FROM mails WHERE summary IS NOT NULL AND summary != ''").fetchone()["c"]
    mails_tags = conn.execute("SELECT COUNT(*) as c FROM mails WHERE tags IS NOT NULL AND tags != ''").fetchone()["c"]

    docs_total = conn.execute("SELECT COUNT(*) as c FROM dokumente").fetchone()["c"]
    docs_summary = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE summary IS NOT NULL AND summary != '' AND summary != '[leer/unlesbar]'").fetchone()["c"]
    docs_tags = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE tags IS NOT NULL AND tags != ''").fetchone()["c"]
    docs_personen = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE personen IS NOT NULL AND personen != ''").fetchone()["c"]
    docs_fakten = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE fakten IS NOT NULL AND fakten != ''").fetchone()["c"]

    bilder_total = 5047  # Bekannt aus Phase 5
    bilder_beschrieben = conn.execute("SELECT COUNT(*) as c FROM bilder_beschreibungen").fetchone()["c"]

    embeddings = conn.execute("SELECT COUNT(*) as c FROM embeddings").fetchone()["c"]

    def pct(part, total):
        return round(part / total * 100, 1) if total > 0 else 0

    def ampel(pct_val):
        if pct_val >= 90:
            return "gruen"
        elif pct_val >= 70:
            return "gelb"
        else:
            return "rot"

    result = {
        "bereich": "gesamt",
        "bereiche": {
            "mails": {
                "total": mails_total,
                "summary_coverage": pct(mails_summary, mails_total),
                "tags_coverage": pct(mails_tags, mails_total),
                "ampel": ampel(pct(mails_summary, mails_total))
            },
            "dokumente": {
                "total": docs_total,
                "summary_coverage": pct(docs_summary, docs_total),
                "tags_coverage": pct(docs_tags, docs_total),
                "personen_coverage": pct(docs_personen, docs_total),
                "fakten_coverage": pct(docs_fakten, docs_total),
                "ampel": ampel(pct(docs_summary, docs_total))
            },
            "bilder": {
                "total": bilder_total,
                "beschrieben": bilder_beschrieben,
                "coverage": pct(bilder_beschrieben, bilder_total),
                "ampel": ampel(pct(bilder_beschrieben, bilder_total))
            },
            "embeddings": {
                "total": embeddings,
                "erwartete_basis": mails_summary + docs_summary + bilder_beschrieben,
                "coverage": pct(embeddings, mails_summary + docs_summary + bilder_beschrieben),
                "ampel": ampel(pct(embeddings, mails_summary + docs_summary + bilder_beschrieben))
            }
        }
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def _quality_mails(conn) -> str:
    """Detail-Qualität für Mails."""
    total = conn.execute("SELECT COUNT(*) as c FROM mails").fetchone()["c"]
    ohne_summary = conn.execute("SELECT COUNT(*) as c FROM mails WHERE summary IS NULL OR summary = ''").fetchone()["c"]
    ohne_tags = conn.execute("SELECT COUNT(*) as c FROM mails WHERE tags IS NULL OR tags = ''").fetchone()["c"]
    kurze_summary = conn.execute("SELECT COUNT(*) as c FROM mails WHERE summary IS NOT NULL AND LENGTH(summary) < 20").fetchone()["c"]
    avg_len = conn.execute("SELECT AVG(LENGTH(summary)) as avg FROM mails WHERE summary IS NOT NULL AND summary != ''").fetchone()["avg"]

    # Letzte Mails ohne Summary (Beispiele)
    beispiele = conn.execute(
        "SELECT date, sender_name, subject FROM mails WHERE summary IS NULL ORDER BY date DESC LIMIT 5"
    ).fetchall()

    result = {
        "bereich": "mails",
        "total": total,
        "ohne_summary": ohne_summary,
        "ohne_tags": ohne_tags,
        "kurze_summary_unter_20": kurze_summary,
        "durchschnittliche_summary_laenge": round(avg_len or 0),
        "beispiele_ohne_summary": [{"datum": (m["date"] or "")[:10], "von": m["sender_name"], "betreff": m["subject"]} for m in beispiele]
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def _quality_dokumente(conn) -> str:
    """Detail-Qualität für Dokumente."""
    total = conn.execute("SELECT COUNT(*) as c FROM dokumente").fetchone()["c"]
    ohne_summary = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE summary IS NULL OR summary = '' OR summary = '[leer/unlesbar]'").fetchone()["c"]
    ohne_tags = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE tags IS NULL OR tags = ''").fetchone()["c"]
    ohne_personen = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE personen IS NULL OR personen = ''").fetchone()["c"]
    ohne_fakten = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE fakten IS NULL OR fakten = ''").fetchone()["c"]
    kurze_summary = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE summary IS NOT NULL AND LENGTH(summary) < 30 AND summary != '[leer/unlesbar]'").fetchone()["c"]

    # Nach Dateityp
    by_typ = conn.execute("""
        SELECT typ, COUNT(*) as total,
               SUM(CASE WHEN summary IS NOT NULL AND summary != '' AND summary != '[leer/unlesbar]' THEN 1 ELSE 0 END) as mit_summary
        FROM dokumente GROUP BY typ ORDER BY total DESC LIMIT 8
    """).fetchall()

    result = {
        "bereich": "dokumente",
        "total": total,
        "ohne_summary": ohne_summary,
        "ohne_tags": ohne_tags,
        "ohne_personen": ohne_personen,
        "ohne_fakten": ohne_fakten,
        "kurze_summary_unter_30": kurze_summary,
        "nach_dateityp": [{"typ": t["typ"], "total": t["total"], "mit_summary": t["mit_summary"]} for t in by_typ]
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def _quality_bilder(conn) -> str:
    """Detail-Qualität für Bilder."""
    beschrieben = conn.execute("SELECT COUNT(*) as c FROM bilder_beschreibungen").fetchone()["c"]
    kurze_beschreibung = conn.execute("SELECT COUNT(*) as c FROM bilder_beschreibungen WHERE LENGTH(beschreibung) < 20").fetchone()["c"]
    avg_len = conn.execute("SELECT AVG(LENGTH(beschreibung)) as avg FROM bilder_beschreibungen").fetchone()["avg"]

    result = {
        "bereich": "bilder",
        "dateien_gesamt": 5047,
        "beschrieben": beschrieben,
        "unbeschrieben": 5047 - beschrieben,
        "kurze_beschreibung_unter_20": kurze_beschreibung,
        "durchschnittliche_laenge": round(avg_len or 0)
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


# --- Start ---
async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
