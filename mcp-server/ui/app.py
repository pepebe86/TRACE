"""
TRACE UI – FastAPI Backend
===========================
Web-Dashboard für die TRACE Kontext-Engine.
Stellt REST-API bereit für Suche, Stats, Kalender, Personen, Bilder.

Start:
    cd /Users/peter-paulbinnewerg/KIRO/mcp-servers/trace-server
    .venv/bin/python ui/app.py

Dann: http://localhost:8080
"""
import sqlite3
import json
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
import uvicorn

# --- Pfade ---
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = BASE_DIR / "data" / "kontext.db"
ARCHIV_PATH = BASE_DIR / "data" / "kontext_archiv.db"
UI_DIR = Path(__file__).parent

app = FastAPI(title="TRACE UI", version="1.0.0")


def get_db():
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def get_archiv():
    conn = sqlite3.connect(str(ARCHIV_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


# --- Frontend ---
@app.get("/", response_class=HTMLResponse)
async def index():
    return FileResponse(UI_DIR / "index.html")


@app.get("/architecture.jpeg")
async def architecture_img():
    return FileResponse(UI_DIR / "architecture.jpeg")

@app.get("/bg.jpeg")
async def bg_img():
    return FileResponse(UI_DIR / "bg.jpeg")

@app.get("/logo.svg")
async def logo_img():
    return FileResponse(UI_DIR / "logo.svg")

@app.get("/arch_{n}.jpeg")
async def arch_img(n: int):
    return FileResponse(UI_DIR / f"arch_{n}.jpeg")


# --- API: Suche ---
@app.get("/api/search")
async def search(q: str, limit: int = Query(default=10)):
    results = []
    conn = get_db()
    archiv = get_archiv()
    try:
        # FTS5 Mails
        mail_rows = archiv.execute(
            "SELECT mv.mail_id FROM fts_mails f JOIN mails_volltext mv ON mv.id = f.rowid WHERE fts_mails MATCH ? LIMIT ?",
            (q, limit)).fetchall()
        if mail_rows:
            ids = [r["mail_id"] for r in mail_rows]
            ph = ",".join("?" * len(ids))
            for m in conn.execute(f"SELECT date, sender_name, subject, summary, tags FROM mails WHERE id IN ({ph}) ORDER BY date DESC", ids):
                results.append({"typ": "Mail", "datum": (m["date"] or "")[:10], "von": m["sender_name"], "betreff": m["subject"], "summary": m["summary"], "tags": m["tags"]})

        # FTS5 Dokumente
        doc_rows = archiv.execute(
            "SELECT dv.dokument_id FROM fts_dokumente f JOIN dokumente_volltext dv ON dv.id = f.rowid WHERE fts_dokumente MATCH ? LIMIT ?",
            (q, limit)).fetchall()
        if doc_rows:
            ids = [r["dokument_id"] for r in doc_rows]
            ph = ",".join("?" * len(ids))
            for d in conn.execute(f"SELECT dateiname, summary, tags, personen, fakten FROM dokumente WHERE id IN ({ph})", ids):
                results.append({"typ": "Dokument", "dateiname": d["dateiname"], "summary": d["summary"], "tags": d["tags"], "personen": d["personen"]})

        # Bilder
        imgs = conn.execute("SELECT dateiname, beschreibung, pfad FROM bilder_beschreibungen WHERE beschreibung LIKE ? LIMIT ?", (f"%{q}%", 5)).fetchall()
        for img in imgs:
            results.append({"typ": "Bild", "dateiname": img["dateiname"], "beschreibung": img["beschreibung"], "pfad": img["pfad"]})
    finally:
        conn.close()
        archiv.close()
    return results


# --- API: Stats ---
@app.get("/api/stats")
async def stats():
    conn = get_db()
    try:
        mails_gesamt = conn.execute("SELECT COUNT(*) as c FROM mails").fetchone()["c"]
        mails_mit_body = conn.execute("SELECT COUNT(*) as c FROM mails WHERE body IS NOT NULL AND body != ''").fetchone()["c"]
        mails_mit_summary = conn.execute("SELECT COUNT(*) as c FROM mails WHERE summary IS NOT NULL").fetchone()["c"]
        return {
            "mails": mails_gesamt,
            "mails_mit_body": mails_mit_body,
            "mails_ohne_body": mails_gesamt - mails_mit_body,
            "mails_mit_summary": mails_mit_summary,
            "dokumente": conn.execute("SELECT COUNT(*) as c FROM dokumente").fetchone()["c"],
            "dokumente_mit_summary": conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE summary IS NOT NULL AND summary != '[leer/unlesbar]'").fetchone()["c"],
            "bilder_beschrieben": conn.execute("SELECT COUNT(*) as c FROM bilder_beschreibungen").fetchone()["c"],
            "kontakte": conn.execute("SELECT COUNT(*) as c FROM kontakte").fetchone()["c"],
            "kalender": conn.execute("SELECT COUNT(*) as c FROM kalender").fetchone()["c"],
            "db_mb": round(DB_PATH.stat().st_size / 1024 / 1024),
            "archiv_mb": round(ARCHIV_PATH.stat().st_size / 1024 / 1024),
            "embeddings": conn.execute("SELECT COUNT(*) as c FROM embeddings").fetchone()["c"],
        }
    finally:
        conn.close()


# --- API: Kalender ---
@app.get("/api/calendar")
async def calendar(days: int = Query(default=7)):
    conn = get_db()
    now = datetime.utcnow()
    end = (now + timedelta(days=days)).isoformat()
    try:
        termine = conn.execute(
            "SELECT start_time, subject, organizer, attendees, location FROM kalender WHERE start_time >= ? AND start_time <= ? ORDER BY start_time",
            (now.isoformat(), end)).fetchall()
        results = []
        for t in termine:
            try:
                dt = datetime.fromisoformat(t["start_time"].replace("Z", ""))
                zeit = (dt + timedelta(hours=2)).strftime("%a %d.%m. %H:%M")
            except:
                zeit = t["start_time"]
            results.append({"zeit": zeit, "betreff": t["subject"], "organisator": t["organizer"], "ort": t["location"]})
        return results
    finally:
        conn.close()


# --- API: Personen ---
@app.get("/api/persons")
async def persons(limit: int = Query(default=20)):
    conn = get_db()
    try:
        kontakte = conn.execute("SELECT name, email, mail_count, last_contact, oe FROM kontakte ORDER BY mail_count DESC LIMIT ?", (limit,)).fetchall()
        return [dict(k) for k in kontakte]
    finally:
        conn.close()


@app.get("/api/person/{name}")
async def person(name: str):
    conn = get_db()
    try:
        kontakte = conn.execute("SELECT * FROM kontakte WHERE name LIKE ? LIMIT 5", (f"%{name}%",)).fetchall()
        mails = conn.execute("SELECT date, subject, summary FROM mails WHERE sender_name LIKE ? ORDER BY date DESC LIMIT 10", (f"%{name}%",)).fetchall()
        docs = conn.execute("SELECT dateiname, summary FROM dokumente WHERE personen LIKE ? LIMIT 10", (f"%{name}%",)).fetchall()
        return {
            "kontakte": [dict(k) for k in kontakte],
            "mails": [{"datum": (m["date"] or "")[:10], "betreff": m["subject"], "summary": m["summary"]} for m in mails],
            "dokumente": [{"dateiname": d["dateiname"], "summary": d["summary"]} for d in docs],
        }
    finally:
        conn.close()


# --- API: Mails ---
@app.get("/api/mails")
async def mails(sender: str = "", thema: str = "", days: int = 0, limit: int = 20):
    conn = get_db()
    conditions, params = [], []
    if sender:
        conditions.append("sender_name LIKE ?")
        params.append(f"%{sender}%")
    if thema:
        conditions.append("(subject LIKE ? OR tags LIKE ?)")
        params.extend([f"%{thema}%", f"%{thema}%"])
    if days > 0:
        conditions.append("date >= ?")
        params.append((datetime.now() - timedelta(days=days)).isoformat())
    if not conditions:
        conditions.append("1=1")
    params.append(limit)
    try:
        rows = conn.execute(f"SELECT date, sender_name, subject, summary, tags FROM mails WHERE {' AND '.join(conditions)} ORDER BY date DESC LIMIT ?", params).fetchall()
        return [{"datum": (r["date"] or "")[:10], "von": r["sender_name"], "betreff": r["subject"], "summary": r["summary"], "tags": r["tags"]} for r in rows]
    finally:
        conn.close()


# --- API: Bilder ---
@app.get("/api/images")
async def images(q: str = "", limit: int = 20):
    conn = get_db()
    try:
        if q:
            rows = conn.execute("SELECT dateiname, beschreibung, tags, pfad, groesse_kb FROM bilder_beschreibungen WHERE beschreibung LIKE ? OR tags LIKE ? ORDER BY groesse_kb DESC LIMIT ?",
                              (f"%{q}%", f"%{q}%", limit)).fetchall()
        else:
            rows = conn.execute("SELECT dateiname, beschreibung, tags, pfad, groesse_kb FROM bilder_beschreibungen ORDER BY groesse_kb DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# --- API: Changelog ---
@app.get("/api/changelog")
async def changelog(days: int = 7):
    conn = get_db()
    since = (datetime.now() - timedelta(days=days)).isoformat()
    try:
        recent_docs = conn.execute("SELECT dateiname, indexiert_am, typ FROM dokumente WHERE indexiert_am >= ? ORDER BY indexiert_am DESC LIMIT 50", (since,)).fetchall()
        recent_imgs = conn.execute("SELECT dateiname, erstellt_am FROM bilder_beschreibungen WHERE erstellt_am >= ? ORDER BY erstellt_am DESC LIMIT 50", (since,)).fetchall()
        return {
            "dokumente": [{"dateiname": d["dateiname"], "zeit": d["indexiert_am"], "typ": d["typ"]} for d in recent_docs],
            "bilder": [{"dateiname": i["dateiname"], "zeit": i["erstellt_am"]} for i in recent_imgs],
        }
    finally:
        conn.close()


# --- API: Auswertungen (neu) ---
@app.get("/api/charts/trending")
async def trending_topics(limit: int = 15):
    """Themen-Radar: Tags diese Woche vs. letzte Woche mit Trend-Indikator."""
    conn = get_db()
    now = datetime.now()
    this_week_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0).isoformat()
    last_week_start = (now - timedelta(days=now.weekday() + 7)).replace(hour=0, minute=0, second=0).isoformat()

    # Stoppwörter: generische Tags die kein echtes Thema sind
    STOP_TAGS = {
        # Kommunikationstypen
        'besprechung', 'meeting', 'termin', 'workshop', 'abstimmung', 'call',
        'einladung', 'absage', 'zusage', 'angenommen', 'abgelehnt',
        'weiterleitung', 'automatische_antwort', 'abwesenheit',
        'info', 'fyi', 'regeltermin', 'jour fixe', 'weekly', 'daily', 'status',
        'dank', 'danke', 'antwort', 'rückmeldung', 'bestätigung',
        'erinnerung', 'feedback', 'kommentar', 'rückantwort',
        # Organisationsnamen (keine Themen)
        'db systel', 'db', 'systel', 'deutsche bahn', 'db intern',
        'intern', 'extern', 'teams', 'microsoft teams',
        # Meta-Begriffe
        'e-mail', 'kommunikation', 'zusammenarbeit', 'update', 'db update',
        'sprechstunde', 'webcast', 'einheiten-team',
    }

    try:
        this_week = conn.execute(
            "SELECT tags FROM mails WHERE tags IS NOT NULL AND date >= ?", (this_week_start,)).fetchall()
        tw_counts = {}
        for r in this_week:
            for tag in r["tags"].split(","):
                tag = tag.strip().lower()
                if tag and len(tag) > 2 and tag not in STOP_TAGS:
                    tw_counts[tag] = tw_counts.get(tag, 0) + 1

        last_week = conn.execute(
            "SELECT tags FROM mails WHERE tags IS NOT NULL AND date >= ? AND date < ?",
            (last_week_start, this_week_start)).fetchall()
        lw_counts = {}
        for r in last_week:
            for tag in r["tags"].split(","):
                tag = tag.strip().lower()
                if tag and len(tag) > 2 and tag not in STOP_TAGS:
                    lw_counts[tag] = lw_counts.get(tag, 0) + 1

        all_tags = set(list(tw_counts.keys())[:50] + list(lw_counts.keys())[:50])
        results = []
        for tag in all_tags:
            tw = tw_counts.get(tag, 0)
            lw = lw_counts.get(tag, 0)
            if tw + lw < 2:
                continue
            if lw == 0 and tw >= 2:
                trend = "neu"
                sort_order = 0
            elif tw > lw * 1.5:
                trend = "steigend"
                sort_order = 1
            elif tw < lw * 0.5:
                trend = "fallend"
                sort_order = 3
            else:
                trend = "stabil"
                sort_order = 2
            results.append({"tag": tag, "diese_woche": tw, "letzte_woche": lw, "trend": trend, "_sort": sort_order})

        # Sortierung: neu → steigend → stabil → fallend, innerhalb nach Häufigkeit
        results.sort(key=lambda x: (x["_sort"], -x["diese_woche"]))
        for r in results:
            del r["_sort"]
        return results[:limit]
    finally:
        conn.close()


@app.get("/api/charts/attention")
async def attention_heatmap(weeks: int = 8, top_tags: int = 10):
    """Attention Heatmap: Top-Themen x Wochen Matrix."""
    from collections import defaultdict
    conn = get_db()
    now = datetime.now()
    start = (now - timedelta(weeks=weeks)).isoformat()

    STOP_TAGS = {
        # Kommunikationstypen
        'besprechung', 'meeting', 'termin', 'workshop', 'abstimmung', 'call',
        'einladung', 'absage', 'zusage', 'angenommen', 'abgelehnt',
        'weiterleitung', 'automatische_antwort', 'abwesenheit',
        'info', 'fyi', 'regeltermin', 'jour fixe', 'weekly', 'daily', 'status',
        'dank', 'danke', 'antwort', 'rückmeldung', 'bestätigung',
        'erinnerung', 'feedback', 'kommentar', 'rückantwort',
        # Organisationsnamen (keine Themen)
        'db systel', 'db', 'systel', 'deutsche bahn', 'db intern',
        'intern', 'extern', 'teams', 'microsoft teams',
        # Meta-Begriffe
        'e-mail', 'kommunikation', 'zusammenarbeit', 'update', 'db update',
        'sprechstunde', 'webcast', 'einheiten-team',
    }

    try:
        rows = conn.execute(
            "SELECT substr(date, 1, 10) as tag, tags FROM mails WHERE tags IS NOT NULL AND date >= ? ORDER BY date",
            (start,)).fetchall()

        week_tags = defaultdict(lambda: defaultdict(int))
        global_tags = defaultdict(int)

        for r in rows:
            try:
                d = datetime.fromisoformat(r["tag"])
                kw = f"KW{d.isocalendar()[1]:02d}"
            except:
                continue
            for tag in r["tags"].split(","):
                tag = tag.strip().lower()
                if tag and len(tag) > 2 and tag not in STOP_TAGS:
                    week_tags[kw][tag] += 1
                    global_tags[tag] += 1

        top = [t for t, _ in sorted(global_tags.items(), key=lambda x: x[1], reverse=True)[:top_tags]]
        kws = sorted(week_tags.keys())
        matrix = []
        for tag in top:
            row = {"tag": tag, "wochen": {}}
            for kw in kws:
                row["wochen"][kw] = week_tags[kw].get(tag, 0)
            matrix.append(row)

        return {"kalenderwochen": kws, "themen": matrix}
    finally:
        conn.close()


@app.get("/api/charts/attention-detail")
async def attention_detail(tag: str = Query(default=""), kw: str = Query(default=""), kw_start: str = Query(default=""), kw_end: str = Query(default="")):
    """Detail-Ansicht für Heatmap: Mails/Dokumente zu Thema × KW."""
    conn = get_db()
    try:
        results = []
        
        def kw_to_dates(kw_str):
            """KW-String (z.B. 'KW32') → (start_date, end_date)."""
            from datetime import date
            kw_num = int(kw_str.replace("KW", ""))
            year = datetime.now().year
            jan1 = date(year, 1, 1)
            start = jan1 + timedelta(weeks=kw_num - 1, days=-jan1.weekday())
            end = start + timedelta(days=7)
            return start, end
        
        if tag and kw:
            # Klick auf Zelle: Thema + einzelne KW
            start, end = kw_to_dates(kw)
            mails = conn.execute("""
                SELECT date as datum, subject as titel, summary, 'mail' as typ
                FROM mails WHERE tags LIKE ? AND date >= ? AND date < ?
                ORDER BY date DESC LIMIT 15
            """, (f"%{tag}%", start.isoformat(), end.isoformat())).fetchall()
            docs = conn.execute("""
                SELECT indexiert_am as datum, dateiname as titel, summary, 'dokument' as typ
                FROM dokumente WHERE tags LIKE ? AND indexiert_am >= ? AND indexiert_am < ?
                ORDER BY indexiert_am DESC LIMIT 10
            """, (f"%{tag}%", start.isoformat(), end.isoformat())).fetchall()
            results = [dict(r) for r in mails] + [dict(r) for r in docs]
            
        elif tag and kw_start and kw_end:
            # Klick auf Thema: Quellen im sichtbaren Heatmap-Zeitraum
            start, _ = kw_to_dates(kw_start)
            _, end = kw_to_dates(kw_end)
            mails = conn.execute("""
                SELECT date as datum, subject as titel, summary, 'mail' as typ
                FROM mails WHERE tags LIKE ? AND date >= ? AND date < ? AND summary IS NOT NULL
                ORDER BY date DESC LIMIT 25
            """, (f"%{tag}%", start.isoformat(), end.isoformat())).fetchall()
            docs = conn.execute("""
                SELECT indexiert_am as datum, dateiname as titel, summary, 'dokument' as typ
                FROM dokumente WHERE tags LIKE ? AND indexiert_am >= ? AND indexiert_am < ? AND summary IS NOT NULL
                ORDER BY indexiert_am DESC LIMIT 15
            """, (f"%{tag}%", start.isoformat(), end.isoformat())).fetchall()
            results = [dict(r) for r in mails] + [dict(r) for r in docs]
            
        elif tag:
            # Fallback: Thema ohne Zeitbegrenzung (sollte nicht mehr passieren)
            mails = conn.execute("""
                SELECT date as datum, subject as titel, summary, tags, 'mail' as typ
                FROM mails WHERE tags LIKE ? AND summary IS NOT NULL
                ORDER BY date DESC LIMIT 20
            """, (f"%{tag}%",)).fetchall()
            docs = conn.execute("""
                SELECT indexiert_am as datum, dateiname as titel, summary, tags, 'dokument' as typ
                FROM dokumente WHERE tags LIKE ? AND summary IS NOT NULL
                ORDER BY indexiert_am DESC LIMIT 10
            """, (f"%{tag}%",)).fetchall()
            results = [dict(r) for r in mails] + [dict(r) for r in docs]
            
        elif kw:
            # Klick auf KW: Alle Aktivität in dieser Woche
            start, end = kw_to_dates(kw)
            mails = conn.execute("""
                SELECT date as datum, subject as titel, summary, tags, 'mail' as typ
                FROM mails WHERE date >= ? AND date < ? AND summary IS NOT NULL
                ORDER BY date DESC LIMIT 25
            """, (start.isoformat(), end.isoformat())).fetchall()
            results = [dict(r) for r in mails]
        
        return results
    finally:
        conn.close()


@app.get("/api/charts/stale-threads")
async def stale_threads(days_inactive: int = 14, limit: int = 15):
    """Offene Fäden: Projekte die verstummt sind – mit Handlungsempfehlung."""
    conn = get_db()
    now = datetime.now()
    cutoff_recent = (now - timedelta(days=days_inactive)).isoformat()
    cutoff_old = (now - timedelta(days=90)).isoformat()
    try:
        projects = conn.execute("""
            SELECT projekt, MAX(date) as letzte, COUNT(*) as mails
            FROM mails
            WHERE projekt IS NOT NULL AND projekt != ''
              AND date >= ? AND date < ?
            GROUP BY projekt
            HAVING mails >= 2
            ORDER BY letzte DESC
            LIMIT ?
        """, (cutoff_old, cutoff_recent, limit)).fetchall()

        results = []
        for p in projects:
            try:
                letzte = datetime.fromisoformat(p["letzte"].replace("Z", ""))
                tage_still = (now - letzte).days
            except:
                tage_still = 0

            # Handlungsempfehlung basierend auf Stillstand-Dauer und Mail-Volumen
            if tage_still > 30 and p["mails"] >= 5:
                aktion = "Nachfassen – war aktives Thema, jetzt seit >4 Wochen still"
            elif tage_still > 30:
                aktion = "Prüfen ob abgeschlossen oder vergessen"
            elif tage_still > 14 and p["mails"] >= 3:
                aktion = "Follow-up sinnvoll – letzte Aktivität >2 Wochen her"
            else:
                aktion = "Beobachten"

            results.append({
                "projekt": p["projekt"],
                "letzte_aktivitaet": p["letzte"][:10],
                "mails_gesamt": p["mails"],
                "tage_still": tage_still,
                "empfehlung": aktion
            })

        results.sort(key=lambda x: x["tage_still"], reverse=True)
        return results
    finally:
        conn.close()


@app.get("/api/charts/communication-balance")
async def communication_balance(limit: int = 20):
    """Kommunikations-Balance: Wer bekommt Aufmerksamkeit, wer nicht? Mit Handlungsempfehlung."""
    conn = get_db()
    now = datetime.now()
    recent_30 = (now - timedelta(days=30)).isoformat()
    try:
        kontakte = conn.execute("""
            SELECT name, mail_count, last_contact, oe, person_type
            FROM kontakte
            WHERE mail_count >= 10 AND name != ''
              AND person_type NOT IN ('system', 'newsletter', 'noreply')
            ORDER BY mail_count DESC
            LIMIT ?
        """, (limit,)).fetchall()

        results = []
        for k in kontakte:
            try:
                lc = datetime.fromisoformat(k["last_contact"].replace("Z", ""))
                tage_seit = (now - lc).days
            except:
                tage_seit = 999

            recent = conn.execute(
                "SELECT COUNT(*) as cnt FROM mails WHERE sender_name = ? AND date >= ?",
                (k["name"], recent_30)).fetchone()["cnt"]

            # Status + Handlungsempfehlung
            if tage_seit < 14:
                status = "aktiv"
                empfehlung = ""
            elif tage_seit < 30:
                status = "ruhig"
                empfehlung = "Kein Kontakt seit 2+ Wochen – ggf. proaktiv melden"
            elif tage_seit < 60:
                status = "still"
                empfehlung = "Seit >1 Monat kein Kontakt – Beziehung pflegen?"
            else:
                status = "verloren"
                empfehlung = f"Seit {tage_seit} Tagen kein Kontakt – noch relevant?"

            results.append({
                "name": k["name"],
                "gesamt": k["mail_count"],
                "letzte_30_tage": recent,
                "tage_seit_kontakt": tage_seit,
                "status": status,
                "oe": k["oe"] or "",
                "typ": k["person_type"] or "",
                "empfehlung": empfehlung
            })

        return results
    finally:
        conn.close()


@app.get("/api/charts/quality")
async def quality_overview():
    """Qualitäts-Übersicht für das UI. Zählt nur verarbeitbare Einträge (mit Body/Rohtext)."""
    conn = get_db()
    try:
        # Mails: nur solche mit Body zählen (body-lose Kalender-Antworten ausblenden)
        mails_total = conn.execute("SELECT COUNT(*) as c FROM mails WHERE body IS NOT NULL AND body != ''").fetchone()["c"]
        mails_summary = conn.execute("SELECT COUNT(*) as c FROM mails WHERE summary IS NOT NULL AND summary != '' AND body IS NOT NULL AND body != ''").fetchone()["c"]
        mails_tags = conn.execute("SELECT COUNT(*) as c FROM mails WHERE tags IS NOT NULL AND tags != '' AND body IS NOT NULL AND body != ''").fetchone()["c"]

        # Dokumente: nur solche mit Rohtext zählen (leere/unlesbare ausblenden)
        docs_total = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE rohtext IS NOT NULL AND rohtext != '' AND length(rohtext) > 20").fetchone()["c"]
        docs_summary = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE summary IS NOT NULL AND summary != '' AND summary != '[leer/unlesbar]'").fetchone()["c"]
        docs_tags = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE tags IS NOT NULL AND tags != '' AND rohtext IS NOT NULL AND rohtext != '' AND length(rohtext) > 20").fetchone()["c"]
        # Fakten: nur Dokumente die auch ein Summary haben als Basis (Fakten werden nur bei reichhaltigem Inhalt extrahiert)
        docs_mit_summary = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE summary IS NOT NULL AND summary != '' AND summary != '[leer/unlesbar]'").fetchone()["c"]
        docs_fakten = conn.execute("SELECT COUNT(*) as c FROM dokumente WHERE fakten IS NOT NULL AND fakten != ''").fetchone()["c"]

        # Bilder: Tatsächliche relevante Bilder aus der DB (nicht hardcoded)
        bilder_beschrieben = conn.execute("SELECT COUNT(*) as c FROM bilder_beschreibungen").fetchone()["c"]
        
        # Embeddings
        embeddings = conn.execute("SELECT COUNT(*) as c FROM embeddings").fetchone()["c"]
        embed_basis = mails_summary + docs_summary + bilder_beschrieben

        def pct(part, total):
            return min(round(part / total * 100, 1), 100.0) if total > 0 else 0

        return {
            "mails": {"total": mails_total, "summary": pct(mails_summary, mails_total), "tags": pct(mails_tags, mails_total)},
            "dokumente": {"total": docs_total, "summary": pct(docs_summary, docs_total), "tags": pct(docs_tags, docs_total), "fakten": pct(docs_fakten, docs_mit_summary)},
            "bilder": {"total": bilder_beschrieben, "beschrieben": bilder_beschrieben, "coverage": pct(bilder_beschrieben, bilder_beschrieben) if bilder_beschrieben > 0 else 0},
            "embeddings": {"total": embeddings, "coverage": pct(embeddings, embed_basis)},
        }
    finally:
        conn.close()


@app.get("/api/charts/graph")
async def graph_data(person: str = "", limit: int = 15):
    """Graph-Daten für vis.js Visualisierung."""
    conn = get_db()
    try:
        if person:
            kanten = conn.execute("""
                SELECT person_a, person_b, gewicht, mail_count, doc_count, meeting_count, themen
                FROM graph_kanten
                WHERE person_a LIKE ? OR person_b LIKE ?
                ORDER BY gewicht DESC LIMIT ?
            """, (f"%{person}%", f"%{person}%", limit)).fetchall()
        else:
            kanten = conn.execute("""
                SELECT person_a, person_b, gewicht, mail_count, doc_count, meeting_count, themen
                FROM graph_kanten ORDER BY gewicht DESC LIMIT ?
            """, (limit,)).fetchall()

        # Knoten und Kanten für vis.js
        nodes_set = set()
        edges = []
        for k in kanten:
            nodes_set.add(k["person_a"])
            nodes_set.add(k["person_b"])
            edges.append({
                "from": k["person_a"], "to": k["person_b"],
                "value": k["gewicht"],
                "title": f"Mails: {k['mail_count']}, Docs: {k['doc_count']}, Meetings: {k['meeting_count']}\nThemen: {k['themen'] or '-'}"
            })

        # Cluster-Info pro Knoten
        nodes = []
        for name in nodes_set:
            cluster = conn.execute("SELECT cluster_id FROM graph_cluster WHERE person = ?", (name,)).fetchone()
            nodes.append({
                "id": name, "label": name.split(" ")[0] if len(name) > 15 else name,
                "title": name,
                "group": cluster["cluster_id"] if cluster else 0
            })

        return {"nodes": nodes, "edges": edges}
    finally:
        conn.close()


@app.get("/api/charts/project-health")
async def project_health():
    """Projekt-Health: Ampel-Status pro Projekt."""
    conn = get_db()
    now = datetime.now()
    try:
        projects = conn.execute("""
            SELECT projekt, MAX(date) as letzte, COUNT(*) as mails
            FROM mails
            WHERE projekt IS NOT NULL AND projekt != ''
            GROUP BY projekt
            HAVING mails >= 2
            ORDER BY letzte DESC
            LIMIT 30
        """).fetchall()

        results = []
        for p in projects:
            try:
                letzte = datetime.fromisoformat(p["letzte"].replace("Z", ""))
                tage_seit = (now - letzte).days
            except:
                tage_seit = 999

            if tage_seit <= 7:
                ampel = "gruen"
            elif tage_seit <= 30:
                ampel = "gelb"
            else:
                ampel = "rot"

            results.append({
                "projekt": p["projekt"],
                "mails": p["mails"],
                "letzte_aktivitaet": p["letzte"][:10],
                "tage_seit": tage_seit,
                "ampel": ampel
            })

        return results
    finally:
        conn.close()


# --- API: Admin ---
@app.get("/api/admin/untagged")
async def untagged():
    conn = get_db()
    try:
        mails = conn.execute("SELECT id, date, sender_name, subject FROM mails WHERE summary IS NULL LIMIT 20").fetchall()
        docs = conn.execute("SELECT id, dateiname, typ FROM dokumente WHERE summary IS NULL AND rohtext IS NOT NULL LIMIT 20").fetchall()
        return {
            "mails": [dict(m) for m in mails],
            "dokumente": [dict(d) for d in docs],
        }
    finally:
        conn.close()


@app.post("/api/admin/run-cron/{job}")
async def run_cron(job: str):
    """Manuell einen Cron-Job triggern."""
    import subprocess
    
    jobs = {
        "daily": "/Users/peter-paulbinnewerg/KIRO/mcp-servers/outlook-server/daily_kontext.sh",
        "weekly-docs": "/Users/peter-paulbinnewerg/KIRO/mcp-servers/outlook-server/weekly_dokumente.sh",
        "weekly-mails": "/Users/peter-paulbinnewerg/KIRO/mcp-servers/outlook-server/daily_kontext.sh",  # Same script
        "tag-untagged": "/Users/peter-paulbinnewerg/KIRO/mcp-servers/outlook-server/tag_untagged_docs.py",
        "describe-images": "/Users/peter-paulbinnewerg/KIRO/mcp-servers/outlook-server/describe_images.py",
    }
    
    if job not in jobs:
        return {"error": f"Unbekannter Job: {job}", "available": list(jobs.keys())}
    
    script = jobs[job]
    if script.endswith(".sh"):
        cmd = ["/bin/bash", script]
    else:
        cmd = ["/Users/peter-paulbinnewerg/KIRO/mcp-servers/trace-server/.venv/bin/python3", script]
    
    # Starte im Hintergrund
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    return {"status": "gestartet", "job": job, "pid": proc.pid}


@app.get("/api/admin/browse")
async def browse(path: str = Query(default="~")):
    """Datei-Browser: Listet Ordner-Inhalte für den In-Browser-Navigator."""
    import os
    target = Path(path).expanduser()
    
    if not target.exists():
        return {"error": f"Pfad nicht gefunden: {path}", "items": []}
    
    if target.is_file():
        return {"path": str(target), "is_file": True, "name": target.name, "size_kb": target.stat().st_size // 1024}
    
    items = []
    try:
        for entry in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
            if entry.name.startswith('.') and entry.name not in ('.ME',):
                continue
            items.append({
                "name": entry.name,
                "path": str(entry),
                "is_dir": entry.is_dir(),
                "size_kb": entry.stat().st_size // 1024 if entry.is_file() else None,
                "ext": entry.suffix.lower() if entry.is_file() else None,
            })
    except PermissionError:
        return {"error": "Keine Berechtigung", "items": []}
    
    return {"path": str(target), "parent": str(target.parent), "items": items[:100]}


@app.post("/api/admin/add-text")
async def add_text(data: dict):
    """Freitext manuell in die DB einfügen (z.B. Transcript, Notiz)."""
    title = data.get("title", "Manueller Eintrag")
    text = data.get("text", "")
    tags = data.get("tags", "manuell")
    
    if not text or len(text) < 10:
        return {"error": "Text zu kurz (min 10 Zeichen)"}
    
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=10)
    
    pfad = f"manuell://{datetime.now().strftime('%Y%m%d_%H%M%S')}_{title[:30]}"
    conn.execute("""INSERT OR IGNORE INTO dokumente
        (pfad, dateiname, ordner, typ, rohtext, tags, indexiert_am)
        VALUES (?,?,?,?,?,?,?)""",
        (pfad, title, "manuell", ".txt", text[:200], tags, datetime.now().isoformat()))
    conn.commit()
    
    doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (pfad,)).fetchone()
    if doc_id:
        conn_arch.execute("INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                        (doc_id[0], text))
        conn_arch.commit()
    
    conn.close()
    conn_arch.close()
    return {"status": "ok", "pfad": pfad, "zeichen": len(text)}


@app.post("/api/admin/add-file")
async def add_file(data: dict):
    """Datei aus dem Filesystem indexieren (Pfad angeben)."""
    filepath = data.get("path", "")
    
    if not filepath:
        return {"error": "Kein Pfad angegeben"}
    
    fp = Path(filepath).expanduser()
    if not fp.exists():
        return {"error": f"Datei nicht gefunden: {filepath}"}
    
    ext = fp.suffix.lower()
    if ext not in ('.docx', '.pptx', '.pdf', '.md', '.txt', '.html', '.json'):
        return {"error": f"Dateityp nicht unterstützt: {ext}"}
    
    # Text extrahieren
    text = ""
    try:
        if ext in ('.md', '.txt', '.html'):
            text = fp.read_text(encoding='utf-8', errors='ignore')
        elif ext == '.json':
            data_json = json.loads(fp.read_text())
            text = data_json.get("text", json.dumps(data_json, ensure_ascii=False))
        elif ext == '.pdf':
            from PyPDF2 import PdfReader
            reader = PdfReader(str(fp))
            text = '\n'.join(p.extract_text() or "" for p in reader.pages[:30])
        elif ext == '.docx':
            from docx import Document
            doc = Document(str(fp))
            text = '\n'.join(p.text for p in doc.paragraphs if p.text.strip())
        elif ext == '.pptx':
            from pptx import Presentation
            prs = Presentation(str(fp))
            parts = []
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            if para.text.strip():
                                parts.append(para.text.strip())
            text = '\n'.join(parts)
    except Exception as e:
        return {"error": f"Extraktionsfehler: {str(e)[:100]}"}
    
    if len(text) < 10:
        return {"error": "Kein Text extrahierbar"}
    
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=10)
    
    conn.execute("""INSERT OR IGNORE INTO dokumente
        (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, indexiert_am)
        VALUES (?,?,?,?,?,?,?,?)""",
        (str(fp), fp.name, str(fp.parent), ext, fp.stat().st_size // 1024,
         datetime.fromtimestamp(fp.stat().st_mtime).isoformat(), text[:200],
         datetime.now().isoformat()))
    conn.commit()
    
    doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (str(fp),)).fetchone()
    if doc_id:
        conn_arch.execute("INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                        (doc_id[0], text))
        conn_arch.commit()
    
    conn.close()
    conn_arch.close()
    return {"status": "ok", "datei": fp.name, "zeichen": len(text), "hinweis": "Summary wird beim nächsten LLM-Tagging-Lauf ergänzt"}


@app.post("/api/admin/add-folder")
async def add_folder(data: dict):
    """Ganzen Ordner indexieren (alle unterstützten Dateien)."""
    folder_path = data.get("path", "")
    
    if not folder_path:
        return {"error": "Kein Ordner-Pfad angegeben"}
    
    fp = Path(folder_path).expanduser()
    if not fp.exists() or not fp.is_dir():
        return {"error": f"Ordner nicht gefunden: {folder_path}"}
    
    SUPPORTED = {'.docx', '.pptx', '.pdf', '.md', '.txt', '.html', '.json'}
    IGNORE_DIRS = {'node_modules', '.git', 'venv', '__pycache__', '.kiro', 'dist', '.wrangler'}
    
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=10)
    existing = set(r[0] for r in conn.execute("SELECT pfad FROM dokumente").fetchall())
    
    indexed = 0
    skipped = 0
    errors = 0
    
    import os
    for root, dirs, files in os.walk(str(fp)):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith('.')]
        for f in files:
            file_path = Path(root) / f
            ext = file_path.suffix.lower()
            if ext not in SUPPORTED or f.startswith('~$'):
                continue
            if str(file_path) in existing:
                skipped += 1
                continue
            
            text = ""
            try:
                if ext in ('.md', '.txt', '.html'):
                    text = file_path.read_text(encoding='utf-8', errors='ignore')
                elif ext == '.json':
                    d = json.loads(file_path.read_text())
                    text = d.get("text", json.dumps(d, ensure_ascii=False))
                elif ext == '.pdf':
                    from PyPDF2 import PdfReader
                    reader = PdfReader(str(file_path))
                    text = '\n'.join(p.extract_text() or "" for p in reader.pages[:30])
                elif ext == '.docx':
                    from docx import Document
                    doc = Document(str(file_path))
                    text = '\n'.join(p.text for p in doc.paragraphs if p.text.strip())
                elif ext == '.pptx':
                    from pptx import Presentation
                    prs = Presentation(str(file_path))
                    parts = []
                    for slide in prs.slides:
                        for shape in slide.shapes:
                            if shape.has_text_frame:
                                for para in shape.text_frame.paragraphs:
                                    if para.text.strip():
                                        parts.append(para.text.strip())
                    text = '\n'.join(parts)
            except:
                errors += 1
                continue
            
            if len(text) < 10:
                continue
            
            conn.execute("""INSERT OR IGNORE INTO dokumente
                (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, indexiert_am)
                VALUES (?,?,?,?,?,?,?,?)""",
                (str(file_path), file_path.name, str(file_path.parent), ext,
                 file_path.stat().st_size // 1024,
                 datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
                 text[:200], datetime.now().isoformat()))
            
            doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (str(file_path),)).fetchone()
            if doc_id:
                conn_arch.execute("INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                                (doc_id[0], text))
            indexed += 1
    
    conn.commit()
    conn_arch.commit()
    conn.close()
    conn_arch.close()
    return {"status": "ok", "indexiert": indexed, "übersprungen": skipped, "fehler": errors, "hinweis": "Summaries werden beim nächsten LLM-Tagging-Lauf ergänzt"}


@app.post("/api/admin/add-image")
async def add_image(data: dict):
    """Einzelnes Bild manuell hinzufügen (kopiert in bilder/ und registriert)."""
    import shutil
    filepath = data.get("path", "")
    beschreibung = data.get("beschreibung", "")
    
    if not filepath:
        return {"error": "Kein Bild-Pfad angegeben"}
    
    fp = Path(filepath).expanduser()
    if not fp.exists():
        return {"error": f"Bild nicht gefunden: {filepath}"}
    
    ext = fp.suffix.lower()
    if ext not in ('.png', '.jpg', '.jpeg', '.gif', '.tiff', '.bmp'):
        return {"error": f"Kein unterstütztes Bildformat: {ext}"}
    
    # In bilder/ Ordner kopieren
    BILDER_DIR = Path.home() / "KIRO" / "Kontexte" / "bilder"
    dest_dir = BILDER_DIR / "manuell"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / fp.name
    if not dest.exists():
        shutil.copy2(str(fp), str(dest))
    
    # In DB registrieren
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.execute("""INSERT OR IGNORE INTO bilder_beschreibungen
        (pfad, ordner, dateiname, beschreibung, tags, groesse_kb, erstellt_am)
        VALUES (?,?,?,?,?,?,?)""",
        (str(dest), "manuell", fp.name, beschreibung or "Manuell hinzugefügt – Beschreibung ausstehend",
         "", fp.stat().st_size // 1024, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    
    return {"status": "ok", "datei": fp.name, "ziel": str(dest), "hinweis": "Vision-Beschreibung wird beim nächsten Bilder-Lauf ergänzt" if not beschreibung else "Mit Beschreibung gespeichert"}


@app.get("/api/admin/cron-status")
async def cron_status():
    """Status der Cron-Jobs (letzter Lauf, Logs)."""
    import subprocess
    
    log_files = {
        "daily": Path.home() / "Documents/TRACE/data/tageskontext/daily_kontext.log",
        "weekly-docs": Path.home() / "Documents/TRACE/data/tageskontext/weekly_dokumente.log",
        "describe-images": Path.home() / "Documents/TRACE/data/tageskontext/describe_images.log",
    }
    
    status = {}
    for name, log in log_files.items():
        if log.exists():
            mtime = datetime.fromtimestamp(log.stat().st_mtime).isoformat()[:16]
            last_line = log.read_text(encoding="utf-8", errors="ignore").strip().split("\n")[-1][:100]
            status[name] = {"letzter_lauf": mtime, "letzte_zeile": last_line}
        else:
            status[name] = {"letzter_lauf": "nie", "letzte_zeile": ""}
    
    # Prüfe ob Prozesse laufen
    try:
        ps = subprocess.check_output(["ps", "aux"]).decode()
        status["laufende_prozesse"] = []
        for keyword in ["describe_images", "index_dokumente", "fetch_mail", "tag_untagged", "daily_kontext"]:
            if keyword in ps:
                status["laufende_prozesse"].append(keyword)
    except:
        pass
    
    return status


# --- API: Charts ---
@app.get("/api/charts/top-senders")
async def top_senders(limit: int = 10):
    conn = get_db()
    try:
        rows = conn.execute("SELECT sender_name, COUNT(*) as cnt FROM mails WHERE sender_name != '' GROUP BY sender_name ORDER BY cnt DESC LIMIT ?", (limit,)).fetchall()
        return [{"name": r["sender_name"], "count": r["cnt"]} for r in rows]
    finally:
        conn.close()


@app.get("/api/charts/activity")
async def activity(days: int = 30):
    conn = get_db()
    since = (datetime.now() - timedelta(days=days)).isoformat()
    try:
        rows = conn.execute("SELECT substr(date, 1, 10) as tag, COUNT(*) as cnt FROM mails WHERE date >= ? GROUP BY tag ORDER BY tag", (since,)).fetchall()
        return [{"tag": r["tag"], "count": r["cnt"]} for r in rows]
    finally:
        conn.close()


@app.get("/api/charts/tags")
async def tag_distribution(limit: int = 20):
    conn = get_db()
    try:
        # Tags aus Dokumenten zählen
        rows = conn.execute("SELECT tags FROM dokumente WHERE tags IS NOT NULL AND tags != ''").fetchall()
        tag_counts = {}
        for r in rows:
            for tag in r["tags"].split(","):
                tag = tag.strip()
                if tag and len(tag) > 2:
                    tag_counts[tag] = tag_counts.get(tag, 0) + 1
        sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:limit]
        return [{"tag": t, "count": c} for t, c in sorted_tags]
    finally:
        conn.close()

@app.get("/api/search-rag")
async def search_rag(q: str = Query(...)):
    """RAG-Suche: Semantische Suche + LLM-Zusammenfassung mit Fallback-Chain."""
    import httpx
    
    config = load_llm_config()
    conn = get_db()
    archiv = get_archiv()
    
    try:
        all_results = []
        
        # 1a. FTS5-Suche in Archiv (wie normale Suche – robust bei natürlicher Sprache)
        # Extrahiere Schlüsselwörter aus der Query (Stoppwörter entfernen)
        STOP = {'wer', 'ist', 'was', 'wie', 'wo', 'wann', 'warum', 'der', 'die', 'das', 'ein', 'eine', 
                'und', 'oder', 'in', 'von', 'zu', 'mit', 'für', 'auf', 'an', 'bei', 'über', 'hat', 'habe',
                'ich', 'du', 'er', 'sie', 'es', 'wir', 'mein', 'dein', 'mir', 'dir', 'sich', 'nicht',
                'auch', 'noch', 'schon', 'mal', 'zum', 'zur', 'dem', 'den', 'des', 'im', 'am', 'um'}
        keywords = [w for w in q.lower().split() if w not in STOP and len(w) > 2]
        fts_query = " OR ".join(keywords) if keywords else q
        
        try:
            mail_rows = archiv.execute(
                "SELECT mv.mail_id FROM fts_mails f JOIN mails_volltext mv ON mv.id = f.rowid WHERE fts_mails MATCH ? LIMIT 8",
                (fts_query,)).fetchall()
            if mail_rows:
                ids = [r["mail_id"] for r in mail_rows]
                ph = ",".join("?" * len(ids))
                for m in conn.execute(f"SELECT summary, tags, subject as titel, 'mail' as typ FROM mails WHERE id IN ({ph}) AND summary IS NOT NULL ORDER BY date DESC", ids):
                    all_results.append(dict(m))
        except:
            pass
        
        try:
            doc_rows = archiv.execute(
                "SELECT dv.dokument_id FROM fts_dokumente f JOIN dokumente_volltext dv ON dv.id = f.rowid WHERE fts_dokumente MATCH ? LIMIT 5",
                (fts_query,)).fetchall()
            if doc_rows:
                ids = [r["dokument_id"] for r in doc_rows]
                ph = ",".join("?" * len(ids))
                for d in conn.execute(f"SELECT summary, tags, dateiname as titel, 'dokument' as typ FROM dokumente WHERE id IN ({ph}) AND summary IS NOT NULL", ids):
                    all_results.append(dict(d))
        except:
            pass
        
        # 1b. Fallback: LIKE-Suche auf summary/tags falls FTS5 nichts findet
        if not all_results:
            for kw in keywords[:3]:
                rows = conn.execute("""
                    SELECT summary, tags, subject as titel, 'mail' as typ FROM mails 
                    WHERE summary IS NOT NULL AND (summary LIKE ? OR tags LIKE ? OR subject LIKE ?)
                    ORDER BY date DESC LIMIT 3
                """, (f"%{kw}%", f"%{kw}%", f"%{kw}%")).fetchall()
                all_results.extend([dict(r) for r in rows])
                
                docs = conn.execute("""
                    SELECT summary, tags, dateiname as titel, 'dokument' as typ FROM dokumente
                    WHERE summary IS NOT NULL AND (summary LIKE ? OR tags LIKE ? OR dateiname LIKE ?)
                    ORDER BY indexiert_am DESC LIMIT 2
                """, (f"%{kw}%", f"%{kw}%", f"%{kw}%")).fetchall()
                all_results.extend([dict(r) for r in docs])
        
        # Deduplizieren
        seen = set()
        unique_results = []
        for r in all_results:
            key = (r.get("titel", ""), r.get("typ", ""))
            if key not in seen:
                seen.add(key)
                unique_results.append(r)
        all_results = unique_results[:10]
        
        if not all_results:
            return {"answer": None, "error": "Keine relevanten Ergebnisse in der Wissensbasis gefunden", "sources": []}
        
        # 2. Kontext zusammenbauen
        context_parts = []
        sources = []
        for i, r in enumerate(all_results[:8]):
            context_parts.append(f"[{i+1}] ({r['typ']}) {r['titel']}: {r['summary']}")
            sources.append(f"{r['titel'][:50]}")
        context = "\n".join(context_parts)
        
        # 3. LLM-Call mit Fallback-Chain
        FALLBACK_PORTS = [1234, 11434, 8080, 10242, 5000, 8000]
        
        # Kandidaten: Konfigurierter Server zuerst, dann localhost-Fallbacks
        candidates = [config["url"]]
        for port in FALLBACK_PORTS:
            url = f"http://127.0.0.1:{port}"
            if url != config["url"]:
                candidates.append(url)
        
        messages = [
            {"role": "system", "content": "Du bist ein Wissens-Assistent. Beantworte die Frage basierend auf dem gegebenen Kontext. Antworte auf Deutsch, kurz und präzise (3-5 Sätze). Verweise auf Quellen mit [1], [2] etc. Wenn der Kontext die Frage nicht beantwortet, sage das ehrlich."},
            {"role": "user", "content": f"Kontext:\n{context}\n\nFrage: {q}"}
        ]
        
        used_server = None
        for server_url in candidates:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    # Erst prüfen welches Modell verfügbar ist
                    models_resp = await client.get(f"{server_url}/v1/models")
                    if models_resp.status_code != 200:
                        continue
                    available = [m["id"] for m in models_resp.json().get("data", [])]
                    if not available:
                        continue
                    
                    # Passendes Text-Modell wählen (kein embedding, kein vision)
                    text_model = None
                    preferred = config.get("model_text", "")
                    for m in available:
                        if preferred.lower() in m.lower():
                            text_model = m
                            break
                    if not text_model:
                        # Fallback: erstes Modell das kein embedding/vision ist
                        for m in available:
                            if "embed" not in m.lower() and "vl" not in m.lower() and "vision" not in m.lower():
                                text_model = m
                                break
                    if not text_model:
                        continue
                    
                    # LLM-Call
                    resp = await client.post(f"{server_url}/v1/chat/completions", json={
                        "model": text_model,
                        "messages": messages,
                        "temperature": 0.2,
                        "max_tokens": 400,
                    }, timeout=30.0)
                    
                    if resp.status_code == 200:
                        answer = resp.json()["choices"][0]["message"]["content"]
                        used_server = server_url
                        return {"answer": answer, "sources": sources, "server": used_server, "model": text_model}
            except:
                continue
        
        return {"answer": None, "error": "Kein LLM-Server erreichbar", "sources": sources}
    
    finally:
        conn.close()
        archiv.close()


# --- API: LLM Pipeline ---
LLM_CONFIG_PATH = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "llm_config.json"
PIPELINE_LOG_PATH = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "pipeline_status.json"


def load_llm_config():
    """Lädt LLM-Server-Konfiguration."""
    if LLM_CONFIG_PATH.exists():
        return json.loads(LLM_CONFIG_PATH.read_text())
    return {"url": "http://127.0.0.1:4711", "model_text": "qwen3-coder-30b-a3b-instruct-mlx", "model_vision": "qwen/qwen3-vl-8b", "model_embed": "text-embedding-nomic-embed-text-v1.5"}


def save_llm_config(config):
    LLM_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    LLM_CONFIG_PATH.write_text(json.dumps(config, indent=2))


@app.get("/api/admin/llm-health")
async def llm_health():
    """Echtzeit Health-Check gegen den LLM-Server."""
    import httpx
    config = load_llm_config()
    url = config["url"]
    try:
        start = datetime.now()
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{url}/v1/models")
        latency_ms = int((datetime.now() - start).total_seconds() * 1000)
        if resp.status_code == 200:
            models = [m["id"] for m in resp.json().get("data", [])]
            return {"status": "online", "url": url, "latency_ms": latency_ms, "models": models}
        return {"status": "error", "url": url, "error": f"HTTP {resp.status_code}"}
    except Exception as e:
        return {"status": "offline", "url": url, "error": str(e)[:100]}


@app.get("/api/admin/llm-scan")
async def llm_scan():
    """Scannt das lokale Netzwerk nach OpenAI-kompatiblen LLM-Servern.
    Netzwerkagnostisch: Ermittelt aktive Hosts aus ARP-Tabelle, dann prüft bekannte LLM-Ports.
    Funktioniert in jedem Subnetz ohne hardcodierte IPs.
    """
    import httpx
    import asyncio
    import socket
    import subprocess
    import re
    
    KNOWN_PORTS = [10242, 1234, 11434, 8080, 5000, 8000, 3000]
    
    # Eigene IP ermitteln
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except:
        local_ip = "127.0.0.1"
    
    # Aktive Hosts aus ARP-Tabelle (plattformübergreifend)
    active_hosts = set()
    try:
        arp_output = subprocess.check_output(["arp", "-a"], timeout=5, stderr=subprocess.DEVNULL).decode(errors="ignore")
        # Verschiedene ARP-Formate parsen (macOS, Linux)
        for ip_match in re.findall(r'\((\d+\.\d+\.\d+\.\d+)\)', arp_output):
            active_hosts.add(ip_match)
        # Linux-Format: "192.168.1.1  ether aa:bb:cc..."
        for ip_match in re.findall(r'^(\d+\.\d+\.\d+\.\d+)\s', arp_output, re.MULTILINE):
            active_hosts.add(ip_match)
        # Incomplete/unvollständige Einträge entfernen (kein echtes Gerät)
        incomplete_ips = set()
        for line in arp_output.split("\n"):
            if "incomplete" in line.lower() or "(incomplete)" in line:
                for ip_match in re.findall(r'\((\d+\.\d+\.\d+\.\d+)\)', line):
                    incomplete_ips.add(ip_match)
        active_hosts -= incomplete_ips
    except:
        pass
    
    # Multicast/Broadcast rausfiltern
    active_hosts = {ip for ip in active_hosts if not ip.startswith("224.") and not ip.endswith(".255") and ip != local_ip}
    
    # Localhost immer prüfen
    active_hosts.add("127.0.0.1")
    
    # Bekannten Server aus Config mitprüfen
    config = load_llm_config()
    if config.get("url"):
        try:
            from urllib.parse import urlparse
            parsed = urlparse(config["url"])
            if parsed.hostname:
                active_hosts.add(parsed.hostname)
        except:
            pass
    
    # Kandidaten: Aktive Hosts × bekannte Ports
    candidates = []
    for ip in active_hosts:
        for port in KNOWN_PORTS:
            candidates.append(f"http://{ip}:{port}")
    
    found = []
    
    async def check_one(url):
        try:
            async with httpx.AsyncClient(timeout=1.0) as client:
                start = datetime.now()
                resp = await client.get(f"{url}/v1/models")
                latency = int((datetime.now() - start).total_seconds() * 1000)
                if resp.status_code == 200:
                    data = resp.json()
                    models = [m["id"] for m in data.get("data", [])]
                    if models:
                        found.append({"url": url, "latency": latency, "models": models})
        except:
            pass
    
    sem = asyncio.Semaphore(50)
    async def check_limited(url):
        async with sem:
            await check_one(url)
    
    await asyncio.gather(*[check_limited(url) for url in candidates])
    
    found.sort(key=lambda x: x["latency"])
    return {"found": found, "scanned": len(candidates), "active_hosts": len(active_hosts), "local_ip": local_ip}


@app.get("/api/admin/llm-config")
async def get_llm_config():
    return load_llm_config()


@app.put("/api/admin/llm-config")
async def update_llm_config(data: dict):
    """LLM-Server-URL und Modelle ändern."""
    config = load_llm_config()
    if "url" in data:
        config["url"] = data["url"].rstrip("/")
    if "model_text" in data:
        config["model_text"] = data["model_text"]
    if "model_vision" in data:
        config["model_vision"] = data["model_vision"]
    if "model_embed" in data:
        config["model_embed"] = data["model_embed"]
    save_llm_config(config)
    return {"status": "ok", "config": config}


@app.get("/api/admin/pipeline-status")
async def pipeline_status():
    """Pipeline-Status: Pending/Done/Errors pro Stufe."""

    def _check_model_availability():
        """Prüft ob die benötigten Modelle auf dem Server verfügbar sind."""
        config = load_llm_config()
        try:
            import httpx as _httpx
            resp = _httpx.get(f"{config['url']}/v1/models", timeout=3)
            if resp.status_code != 200:
                return {}
            available_models = [m["id"].lower() for m in resp.json().get("data", [])]
            needed = {
                "text": {"role": "Tagging (Summary + Tags)", "needed": config.get("model_text", "qwen3-coder-30b"), "available": False},
                "vision": {"role": "Bilder-Beschreibung", "needed": config.get("model_vision", "qwen3-vl-8b"), "available": False},
                "embed": {"role": "Embeddings", "needed": config.get("model_embed", "nomic-embed-text"), "available": False},
            }
            for key, info in needed.items():
                search = info["needed"].lower()
                for am in available_models:
                    if search in am or am in search:
                        needed[key]["available"] = True
                        needed[key]["matched"] = am
                        break
            return needed
        except:
            return {}

    conn = get_db()
    try:
        # Mails
        mails_total = conn.execute("SELECT COUNT(*) FROM mails").fetchone()[0]
        mails_tagged = conn.execute("SELECT COUNT(*) FROM mails WHERE summary IS NOT NULL AND summary != ''").fetchone()[0]
        mails_body = conn.execute("SELECT COUNT(*) FROM mails WHERE body IS NOT NULL AND body != '' AND (summary IS NULL OR summary = '')").fetchone()[0]

        # Dokumente
        docs_total = conn.execute("SELECT COUNT(*) FROM dokumente").fetchone()[0]
        docs_tagged = conn.execute("SELECT COUNT(*) FROM dokumente WHERE summary IS NOT NULL AND summary != ''").fetchone()[0]

        # Embeddings
        embed_total = conn.execute("SELECT COUNT(*) FROM embeddings").fetchone()[0]
        embed_needed = mails_tagged + docs_tagged + bilder_total  # Mails + Docs + Bilder werden embedded

        # Bilder
        bilder_total = conn.execute("SELECT COUNT(*) FROM bilder_beschreibungen").fetchone()[0]

        # Graph
        graph_kanten = conn.execute("SELECT COUNT(*) FROM graph_kanten").fetchone()[0]

        # Topics
        topics_count = conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0]

        # Laufende Prozesse
        import subprocess
        try:
            ps = subprocess.check_output(["ps", "aux"]).decode()
            running = []
            checks = {
                "tagging": ["tag_mails", "tag_untagged"],
                "embeddings": ["build_embeddings"],
                "vision": ["describe_images"],
                "graph": ["build_graph"],
                "topics": ["build_topics"],
            }
            for stage, keywords in checks.items():
                for kw in keywords:
                    if kw in ps:
                        running.append(stage)
                        break
        except:
            running = []

        # Log-Timestamps für "letzter Lauf"
        log_files = {
            "tagging": Path.home() / "Documents/TRACE/data/tageskontext/daily_kontext.log",
            "embeddings": Path.home() / "Documents/TRACE/data/tageskontext/weekly_enrichment.log",
            "vision": Path.home() / "Documents/TRACE/data/tageskontext/weekly_enrichment.log",
        }
        last_runs = {}
        for stage, lf in log_files.items():
            if lf.exists():
                last_runs[stage] = datetime.fromtimestamp(lf.stat().st_mtime).isoformat()[:16]

        return {
            "stages": {
                "tagging": {
                    "label": "Tagging",
                    "done": mails_tagged + docs_tagged,
                    "pending": mails_body + (docs_total - docs_tagged),
                    "total": mails_total + docs_total,
                    "running": "tagging" in running,
                    "last_run": last_runs.get("tagging"),
                },
                "embeddings": {
                    "label": "Embeddings",
                    "done": embed_total,
                    "pending": max(0, embed_needed - embed_total),
                    "total": embed_needed,
                    "running": "embeddings" in running,
                    "last_run": last_runs.get("embeddings"),
                },
                "vision": {
                    "label": "Bilder-Vision",
                    "done": bilder_total,
                    "pending": 0,  # Hard to know without scanning filesystem
                    "total": bilder_total,
                    "running": "vision" in running,
                    "last_run": last_runs.get("vision"),
                },
                "graph": {
                    "label": "Graph",
                    "done": graph_kanten,
                    "pending": 0,
                    "total": graph_kanten,
                    "running": "graph" in running,
                },
                "topics": {
                    "label": "Topics",
                    "done": topics_count,
                    "pending": 0,
                    "total": topics_count,
                    "running": "topics" in running,
                },
            },
            "running_any": len(running) > 0,
            "running_stages": running,
            "model_status": _check_model_availability(),
        }
    finally:
        conn.close()


@app.post("/api/admin/pipeline/start/{stage}")
async def pipeline_start(stage: str):
    """Startet einen Pipeline-Schritt im Hintergrund."""
    import subprocess

    config = load_llm_config()
    python = str(Path.home() / "Documents/TRACE/mcp-server/.venv/bin/python3")
    base = str(Path.home() / "Documents/TRACE/pipeline")

    scripts = {
        "tagging": [python, "-u", f"{base}/tag_mails_single.py"],
        "embeddings": [python, "-u", f"{base}/build_embeddings.py"],
        "vision": [python, "-u", f"{base}/describe_images.py", "--workers", "1"],
        "graph": [python, "-u", f"{base}/build_graph.py"],
        "topics": [python, "-u", f"{base}/build_topics.py"],
    }

    if stage not in scripts:
        return {"error": f"Unbekannte Stufe: {stage}", "available": list(scripts.keys())}

    # Prüfe ob schon läuft
    try:
        ps = subprocess.check_output(["ps", "aux"]).decode()
        for kw in scripts[stage]:
            if kw.endswith(".py") and Path(kw).name in ps:
                return {"error": f"{stage} läuft bereits", "status": "already_running"}
    except:
        pass

    # Starte mit caffeinate
    cmd = ["caffeinate", "-i"] + scripts[stage]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                           env={**__import__('os').environ, "LLM_URL": config["url"]})
    return {"status": "gestartet", "stage": stage, "pid": proc.pid}


@app.post("/api/admin/pipeline/stop")
async def pipeline_stop(data: dict = None):
    """Stoppt laufende Pipeline-Prozesse."""
    import subprocess, signal

    stage = data.get("stage", "all") if data else "all"
    keywords = {
        "tagging": ["tag_mails"],
        "embeddings": ["build_embeddings"],
        "vision": ["describe_images"],
        "graph": ["build_graph"],
        "topics": ["build_topics"],
    }

    killed = []
    try:
        ps_output = subprocess.check_output(["ps", "aux"]).decode()
        for line in ps_output.split("\n"):
            check_keywords = keywords.get(stage, [kw for kws in keywords.values() for kw in kws])
            for kw in check_keywords:
                if kw in line and "grep" not in line:
                    parts = line.split()
                    if len(parts) > 1:
                        pid = int(parts[1])
                        try:
                            __import__('os').kill(pid, signal.SIGTERM)
                            killed.append({"pid": pid, "keyword": kw})
                        except ProcessLookupError:
                            pass
    except:
        pass

    return {"status": "ok", "killed": killed}


@app.post("/api/admin/pipeline/run-all")
async def pipeline_run_all():
    """Startet die gesamte Pipeline sequentiell (Tagging → Embeddings → Vision → Graph → Topics)."""
    import subprocess

    python = str(Path.home() / "Documents/TRACE/mcp-server/.venv/bin/python3")
    base = str(Path.home() / "Documents/TRACE/pipeline")
    enrichment = f"{base}/weekly_enrichment.sh"

    proc = subprocess.Popen(
        ["caffeinate", "-i", "/bin/bash", enrichment],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True
    )
    return {"status": "gestartet", "pid": proc.pid, "script": "weekly_enrichment.sh"}


# --- Start ---
if __name__ == "__main__":
    print(f"🌐 TRACE UI: http://localhost:8080")
    print(f"   DB: {DB_PATH} ({DB_PATH.stat().st_size // 1024 // 1024} MB)")
    print(f"   Archiv: {ARCHIV_PATH} ({ARCHIV_PATH.stat().st_size // 1024 // 1024} MB)")
    uvicorn.run(app, host="0.0.0.0", port=8080)
