# Architektur: Kontext-Datenbanken & Medien

> Erstellt: 12.08.2026
> Status: Geplant (Umsetzung nach Abschluss Mail-Tagging)

---

## Überblick

```
Kontexte/
├── kontext.db                    # Haupt-DB (schnell, ~10 MB)
│   ├── mails (summary, tags)
│   ├── dokumente (summary, tags, fakten, personen)
│   ├── kontakte (name, oe, email)
│   ├── kalender (termine)
│   └── gruppen (verteiler)
│
├── kontext_archiv.db             # Volltext-DB (groß, ~200 MB)
│   ├── mails_volltext (full body)
│   ├── dokumente_volltext (kompletter extrahierter Text)
│   └── FTS5-Index (Volltextsuche < 5 ms)
│
├── bilder/                       # Extrahierte Bilder aus PPTX/DOCX
│   ├── {dokument_id}/           # Pro Dokument ein Unterordner
│   │   ├── folie_01.png
│   │   ├── folie_02.png
│   │   └── ...
│   └── index.json               # Mapping: bild_pfad → dokument_id + folie_nr
│
└── tageskontext/
    ├── aktuell.md                # Morningbriefing (täglich 6:00)
    ├── mail_historie.md          # Statistik
    └── mails/                    # Monats-Markdown (Archiv)
```

---

## Haupt-DB (kontext.db) – Schema

Schnelle Abfragen (< 10 ms). Enthält nur komprimierte/strukturierte Daten.

```sql
-- Mails: Summary + Tags (kein voller Body)
CREATE TABLE mails (
    id INTEGER PRIMARY KEY,
    date TEXT, sender_name TEXT, sender_email TEXT,
    subject TEXT, body TEXT,  -- body = nur Preview (200 Zeichen)
    month TEXT, is_read INTEGER, has_attachments INTEGER,
    summary TEXT, tags TEXT, projekt TEXT,
    -- Verweis auf Archiv:
    archiv_id INTEGER  -- → kontext_archiv.db / mails_volltext.id
);

-- Dokumente: Summary + Fakten (kein voller Rohtext)
CREATE TABLE dokumente (
    id INTEGER PRIMARY KEY,
    pfad TEXT UNIQUE, dateiname TEXT, ordner TEXT, typ TEXT,
    groesse_kb INTEGER, geaendert TEXT,
    rohtext_kurz TEXT,  -- Erste 1000 Zeichen (für Quick-Preview)
    summary TEXT,       -- 5-10 Sätze, detailliert
    tags TEXT,          -- Kommaseparierte Keywords
    personen TEXT,      -- "Name (Rolle), Name2 (Rolle)"
    fakten TEXT,        -- Explizite Fakten/Zahlen/Entscheidungen
    projekt TEXT,       -- Projektzuordnung
    hat_bilder INTEGER DEFAULT 0,  -- Flag: Bilder extrahiert?
    indexiert_am TEXT
);

-- Kontakte, Kalender, Gruppen: wie bisher
```

---

## Archiv-DB (kontext_archiv.db) – Schema

Volltext + FTS5. Wird nur abgefragt wenn Details gebraucht werden.

```sql
-- Voller Mail-Body
CREATE TABLE mails_volltext (
    id INTEGER PRIMARY KEY,
    mail_id INTEGER,        -- → kontext.db / mails.id
    body_full TEXT          -- Kompletter HTML/Text-Body
);

-- Voller Dokument-Text
CREATE TABLE dokumente_volltext (
    id INTEGER PRIMARY KEY,
    dokument_id INTEGER,    -- → kontext.db / dokumente.id
    volltext TEXT           -- Kompletter extrahierter Text (unbegrenzt)
);

-- FTS5 Volltextsuche (automatisch aktualisiert)
CREATE VIRTUAL TABLE fts_mails USING fts5(
    body_full, 
    content='mails_volltext', 
    content_rowid='id'
);

CREATE VIRTUAL TABLE fts_dokumente USING fts5(
    volltext,
    content='dokumente_volltext',
    content_rowid='id'
);
```

**Abfrage-Beispiel:**
```sql
-- Schnell (< 5 ms selbst bei 200 MB):
SELECT d.id, d.dateiname, d.summary 
FROM fts_dokumente f
JOIN dokumente_volltext dv ON dv.id = f.rowid
JOIN dokumente d ON d.id = dv.dokument_id
WHERE fts_dokumente MATCH 'Entflechtung AND Schenker';
```

---

## Bilder-Extraktion

### Quellen
- PPTX: Jede Folie als PNG (python-pptx → Pillow/pdf2image)
- DOCX: Eingebettete Bilder (aus media/ Ordner im ZIP)
- PDF: Seiten als PNG (pdf2image)

### Speicherung
```
Kontexte/bilder/
├── dok_0042/              # dokument_id = 42
│   ├── folie_01.png       # 1920x1080, ~200 KB
│   ├── folie_02.png
│   └── folie_03.png
├── dok_0043/
│   └── seite_01.png
└── index.json
```

### index.json Format
```json
{
  "42": {
    "dateiname": "20260513_TP_Aufbau-Organisation.pptx",
    "bilder": [
      {"pfad": "dok_0042/folie_01.png", "folie": 1, "beschreibung": null},
      {"pfad": "dok_0042/folie_02.png", "folie": 2, "beschreibung": null}
    ]
  }
}
```

### Spätere Erweiterung: Vision-Beschreibung
Wenn ein Vision-Modell verfügbar ist (gemma4 oder qwen-vl):
```json
{"pfad": "dok_0042/folie_01.png", "folie": 1, 
 "beschreibung": "Organigramm: Cluster SI mit 5 Einheiten (INF1-INF5), je 8-12 Teams. Gesamtleitung Thorsten Ziegler."}
```

---

## Ablaufplan

### Phase 1: Mail-Tagging ✅ (komplett)
- 21.659 Mails getaggt (Jan 2024 – Aug 2026)
- FTS5 rebuilt, DB clean
- API-URL Fix: alle Scripts auf `outlook.office.com` umgestellt

### Phase 2: Dokument-Indexing ✅ (97% komplett)
- **7.738 Dokumente** mit Summary + Tags + Fakten + Personen
- 210 nicht lesbar (Cloud-Platzhalter, geschützte Dateien)
- Excel-Dateien ausgelassen (Parsing-Probleme, separate Behandlung geplant)
- Paralleles Script: 2 Worker + 50 Prefetch (4 parallel) + 90s Timeout
- Remote-LLM: `qwen3-coder-30b-a3b-instruct-mlx` auf 192.168.178.56:10242
- Neue SharePoint-Mounts dynamisch gescannt
- Bilder-Extraktion für neue Dokumente noch ausstehend

### Phase 2b: Mail-Attachments indexieren ✅ (fertig)
1. ✅ Script `fetch_mail_attachments.py` gebaut + getestet
2. ✅ Filter: nur .docx/.pptx/.pdf, >5KB, nicht inline, ab 01.01.2024
3. ✅ Dedup gegen alle bereits indexierten Dokumente (Dateiname+Größe)
4. ✅ In-Memory-Verarbeitung (keine lokale Speicherung)
5. ✅ Bilder-Extraktion aus PPTX/DOCX integriert (1.470 Bilder extrahiert)
6. ✅ Volltext → kontext_archiv.db
7. ✅ Auto-Token-Refresh alle 30 Min + bei 401 sofort
8. 🔄 643 von geschätzt ~1.500 indexiert, Lauf aktiv
9. Geschätzte Restlaufzeit: ~2-3h

### Phase 3: Bilder extrahieren ✅ (fertig!)
1. ✅ PPTX/DOCX: Eingebettete Bilder aus media/ extrahiert
2. ✅ PDF: Bilder per PyMuPDF extrahiert
3. ✅ Duplikat-Bereinigung: 2x durchgeführt (20.195 + 4.767 gelöscht, ~4 GB gespart)
4. ✅ **10.660 unique Bilder** in `Kontexte/bilder/` + `index.json`
5. ⏳ Neue Dokumente (aus SharePoint-Mounts) brauchen noch Bilder-Extraktion

### Phase 4: Haupt-DB bereinigen ✅ (fertig)
1. `body`-Feld in mails auf Preview (200 Zeichen) kürzen
2. `rohtext`-Feld in dokumente auf 1000 Zeichen kürzen
3. Volle Texte nur noch in Archiv-DB
4. Indizes optimieren (ANALYZE)
5. Ziel: Haupt-DB ≤ 15 MB

### Phase 5: Vision-Beschreibung 🔄 (läuft, ~50% done)
1. Extrahierte Bilder per multimodalem LLM beschreiben
2. Beschreibung → `index.json` + kontext.db (durchsuchbar)
3. Modell: gemma4 (Vision) oder qwen3-vl (wenn verfügbar)
4. Ermöglicht: "Zeig mir das Organigramm von MCS" → Bild + Beschreibung

### Phase 6: Embedding-Vektoren / Semantische Suche (geplant)
1. Text-Embeddings per `text-embedding-nomic-embed-text-v1.5` (auf zweitem Mac verfügbar!)
2. Vektoren in separater DB/Tabelle speichern
3. Ermöglicht: "Was ähnelt dem Thema Aufnahmefähigkeit?" → semantische Nähe statt Keyword
4. Chunking-Strategie: 500 Tokens pro Chunk, Overlap 50

### Phase 7: Automatisierung & Wartung ✅ (fertig)
1. ✅ **Täglicher Cron (6:00):** `daily_kontext.sh`
   - Token refreshen
   - Neue Mails fetchen (letzte 3 Tage)
   - Kalender aktualisieren (14 Tage)
   - Kontext-DB updaten
   - Mail-Attachments holen + Text extrahieren + Bilder ziehen (KEIN LLM nötig)
   - Falls LLM erreichbar: Mails taggen + ungetaggte Dokumente nachtaggen (max 100/Lauf)
   - FTS5-Rebuild
   - Morningbriefing erzeugen
2. ✅ **Wöchentlicher Cron (Mo 7:45):** `weekly-mail-historie` – Mail-Bodies ergänzen
3. ✅ **Wöchentlicher Cron (So 3:00):** `weekly_dokumente.sh` – Neue/geänderte Dokumente indexieren + FTS5
4. ✅ **Hooks:** Session-Kontext-Update (userTriggered), Projekt-Sync
5. ✅ **Agent:** `kontext-update` – Session-Zusammenfassung + DB-Indexierung auf Knopfdruck
6. ✅ **Self-Healing:** Token-Refresh automatisch, LLM-Tagging wird nachgeholt wenn Server offline war, nach Rechner-Ausfall werden bis zu 60 Tage Mails + Attachments nachgeholt
7. ✅ **LaunchAgents:** `com.kiro.daily-kontext`, `com.kiro.weekly-mail-historie`, `com.kiro.weekly-dokumente`

Scripts:
- `daily_kontext.sh` – Täglicher Gesamt-Update
- `fetch_mail_attachments_nollm.py` – Attachments ohne LLM (Text + Bilder)
- `tag_untagged_docs.py` – Nachträgliches LLM-Tagging für alle Einträge ohne Summary
- `weekly_dokumente.sh` – Wöchentliches Dokument-Indexing

### Phase 8: TRACE UI ✅ (fertig)
1. Schlankes Web-UI (lokaler Server, wie WM-Dashboard)
2. Name: **TRACE** – **T**otal **R**ecall **A**nd **C**ontext **E**ngine
3. Features:
   - Suchfeld (durchsucht alle DBs: Mails, Dokumente, Kontakte)
   - Personenprofile auf Knopfdruck
   - Kalender + Action-Required Übersicht
   - Dokument-Browser mit Bilder-Preview
   - TM1-KPIs live (wenn VPN aktiv)
4. Tech: HTML + JS (wie Dashboard), Python-Backend (Flask/FastAPI)
5. Design: Clean, schnell, keine Ablenkung

### Phase 9: TRACE MCP-Server ✅ (fertig)
1. ✅ Python MCP-Server gebaut (`mcp-servers/trace-server/server.py`)
2. ✅ 8 Tools: trace_search, trace_person, trace_document, trace_mail, trace_calendar, trace_project, trace_image, trace_stats
3. ✅ In Kiro konfiguriert (`.kiro/settings/mcp.json`, autoApprove für alle Tools)
4. ✅ Startet über `run.sh` (Wrapper für venv Python 3.12)
5. ✅ Getestet: Initialize + tools/list + tools/call funktioniert
6. ✅ Steering aktualisiert: Kiro nutzt MCP statt sqlite3-Befehle
7. ✅ `trace_image` – sucht Bilder/Grafiken nach Vision-Beschreibung
8. ✅ Transcripts (35 Meeting-Aufzeichnungen) indexiert und durchsuchbar
9. ✅ Reverse-VNC-Tunnel als LaunchAgent (persistent nach Reboot)
10. Pfad: `/Users/peter-paulbinnewerg/KIRO/mcp-servers/trace-server/`
11. Kompatibel mit jedem MCP-fähigen Client (Kiro, Claude, Cursor, etc.)

---

## Design-Prinzipien

1. **Performance:** Haupt-DB ≤ 15 MB, Abfragen < 10 ms, FTS5 für Volltext
2. **Dokumentation:** Jede Phase dokumentiert, Architektur-Datei aktuell
3. **Wartbarkeit:** Ein Script pro Job, klare Trennung, idempotent (Neustart = kein Datenverlust)
4. **Aktualität:** Tägliche/wöchentliche Crons halten alles frisch
5. **Resilienz:** nohup + disown + caffeinate, INSERT OR IGNORE, Token-Auto-Refresh

---

## Nutzung im Alltag

| Frage | DB | Speed |
|-------|-----|-------|
| "Worum ging es in der Mail von Lars?" | kontext.db (summary) | < 5 ms |
| "Zeig mir das Organigramm von MCS" | bilder/ (PNG) | Datei lesen |
| "Suche alles zum Thema CENELEC" | kontext_archiv.db (FTS5) | < 5 ms |
| "Was genau steht im Vertrag mit Deloitte?" | kontext_archiv.db (volltext) | < 10 ms |
| "Wer ist für Shoring verantwortlich?" | kontext.db (personen-Feld) | < 5 ms |

---

## Abhängigkeiten

- `python-pptx` ✅ (installiert)
- `Pillow` (für PNG-Export) → `pip3 install Pillow`
- `pdf2image` (für PDF→PNG) → `pip3 install pdf2image` + `brew install poppler`
- FTS5 → in SQLite standardmäßig enthalten ✅
