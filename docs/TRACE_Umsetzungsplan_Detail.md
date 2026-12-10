# TRACE – Detaillierter Umsetzungsplan

Stand: 15.08.2026
Basis: TRACE_Entwicklungs_Roadmap.md + aktueller Projektstatus

---

## Übersicht der Phasen

```
Phase A ─── Developer Preview ───── Wochen 1–4  ─── MVP für Devs
Phase B ─── Pro Edition ──────────── Wochen 5–10 ─── Dashboard für Manager
Phase C ─── Executive Edition ────── Wochen 11–18 ── Native App + Chat
Phase D ─── Enterprise & Scale ──── Wochen 19–30 ── Multi-User + Plattformen
```

---

## Phase A – "Developer Preview" (Wochen 1–4)

**Ziel:** Ein externer Entwickler kann TRACE in 10 Minuten aufsetzen, konfigurieren und mit seinem LLM nutzen.

**Voraussetzung:** Phase 16 (Open-Source-Paketierung) aus dem bestehenden Plan wird hier vollständig umgesetzt.

---

### A1 – Zentrale Konfigurationsdatei (Woche 1, Tag 1–2)

**IST:** Pfade, LLM-URLs, DB-Pfade sind über ~15 Scripts verstreut hardcoded.
**SOLL:** Eine einzige `~/.trace/config.toml` als Single Source of Truth.

**Arbeitspakete:**
1. Schema definieren (`config.toml`):
   ```toml
   [general]
   data_dir = "~/.trace/data"
   log_level = "info"
   language = "de"  # de | en

   [database]
   main_db = "${data_dir}/kontext.db"
   archive_db = "${data_dir}/kontext_archiv.db"

   [llm]
   provider = "openai-compatible"  # openai-compatible | ollama | llama-cpp
   base_url = "http://192.168.178.100:1234/v1"
   model_text = "qwen3-coder-30b-a3b"
   model_vision = "Qwen3-VL-8B"
   model_embed = "nomic-embed-text-v1.5"

   [llm.embed_fallback]
   provider = "sentence-transformers"
   model = "nomic-ai/nomic-embed-text-v1.5"

   [microsoft]
   client_id = "..."
   tenant_id = "..."
   token_cache = "${data_dir}/tokens/"

   [automation]
   cron_enabled = true
   fetch_lookback_days = 60
   tagging_workers = 3

   [mcp]
   transport = "stdio"  # stdio | sse
   port = 8765  # nur für sse
   ```
2. `trace.config` Python-Modul: Lädt TOML, merged mit Defaults, validiert
3. Alle Scripts refactoren: `from trace.config import cfg` statt hardcoded Pfade
4. CLI-Befehl: `trace config init` → erstellt Template mit Kommentaren

**Deliverable:** Jedes Script liest Pfade/URLs aus `config.toml`. Keine Hardcodes mehr.
**Abhängigkeiten:** Keine.

---

### A2 – Paketstruktur & Installer (Woche 1, Tag 2–5)

**IST:** Lose Python-Scripts in `mcp-servers/trace-server/` und `mcp-servers/outlook-server/`.
**SOLL:** Installierbar via `pip install trace-engine` oder `brew install trace`.

**Arbeitspakete:**
1. Monorepo-Struktur definieren:
   ```
   trace-engine/
   ├── pyproject.toml          # PEP 621, hatchling
   ├── src/
   │   └── trace/
   │       ├── __init__.py
   │       ├── config.py       # (A1)
   │       ├── cli.py          # Entry-Point
   │       ├── mcp/
   │       │   ├── server.py   # MCP-Server (16 Tools)
   │       │   └── tools/      # Ein File pro Tool
   │       ├── pipeline/
   │       │   ├── fetch_mails.py
   │       │   ├── fetch_calendar.py
   │       │   ├── fetch_teams.py
   │       │   ├── fetch_attachments.py
   │       │   ├── import_onenote.py
   │       │   ├── tag_mails.py
   │       │   ├── build_embeddings.py
   │       │   ├── describe_images.py
   │       │   ├── build_graph.py
   │       │   └── build_topics.py
   │       ├── db/
   │       │   ├── schema.sql
   │       │   ├── migrations/
   │       │   └── connection.py
   │       ├── ui/
   │       │   ├── app.py      # FastAPI
   │       │   └── static/     # HTML/JS/CSS
   │       └── utils/
   │           ├── llm.py      # Provider-Abstraction (A4/Q1)
   │           ├── auth.py     # Microsoft Auth
   │           └── logging.py
   ├── tests/
   ├── docs/
   ├── Dockerfile
   └── README.md
   ```
2. `pyproject.toml` mit Entry-Points:
   ```toml
   [project.scripts]
   trace = "trace.cli:main"
   trace-mcp = "trace.mcp.server:main"
   trace-ui = "trace.ui.app:main"
   ```
3. CLI-Kommandos definieren (Click/Typer):
   - `trace init` → Setup-Wizard (DB erstellen, Config Template, Auth starten)
   - `trace fetch` → Manueller Daten-Import
   - `trace tag` → Manuelles Tagging
   - `trace serve` → MCP-Server starten
   - `trace ui` → Web-UI starten
   - `trace status` → Systemstatus (letzer Fetch, untagged Count, DB-Größe)
   - `trace config init|show|validate`
   - `trace doctor` → Selbstdiagnose (LLM erreichbar? Token gültig? DB integer?)
4. Dependencies pinnen (requirements-lock oder hatch environments)
5. PyPI-Testrelease auf TestPyPI

**Deliverable:** `pip install trace-engine && trace init` funktioniert auf einer frischen macOS-Maschine.
**Abhängigkeiten:** A1 (Config).

---

### A3 – Developer-Dokumentation (Woche 2)

**IST:** Internes Briefing-Dokument, kein öffentliches Docs-Set.
**SOLL:** Vollständige Docs, gehostet (MkDocs + GitHub Pages oder ReadTheDocs).

**Arbeitspakete:**
1. **Getting Started Guide** (30 Min bis erster Query):
   - Voraussetzungen (Python 3.12+, LLM-Server)
   - Installation (`pip install`)
   - `trace init` Walkthrough
   - Erster Microsoft-Login
   - Erster Fetch + Tag
   - MCP in Kiro/Claude einbinden
2. **Architecture Overview:**
   - Datenfluss-Diagramm (bereits im Briefing, als SVG exportieren)
   - Dual-DB Erklärung
   - Pipeline-Schritte
3. **MCP-Tools Referenz** (alle 16 Tools):
   - Parameter, Return-Typen, Beispiele
   - Generiert aus Docstrings (auto-docs)
4. **Configuration Reference:**
   - Alle `config.toml` Optionen mit Defaults und Erklärung
5. **API Reference (REST):**
   - FastAPI auto-docs (`/docs`) + exportierte OpenAPI-Spec
6. **Architecture Decision Records (ADRs):**
   - ADR-001: Warum SQLite statt Postgres
   - ADR-002: Warum Dual-DB
   - ADR-003: Warum MCP statt REST-only
   - ADR-004: Warum lokales LLM
7. **Contributing Guide:**
   - Code-Style, PR-Prozess, Commit-Konventionen
8. Tooling: MkDocs Material Theme, `mkdocstrings` für Auto-API-Docs

**Deliverable:** `docs/` Ordner, gehostet unter `trace-engine.dev` oder `docs.trace-engine.dev`.
**Abhängigkeiten:** A2 (Paketstruktur für korrektes Referenzieren).

---

### A4 – LLM-Provider-Abstraktion (Woche 2–3)

**IST:** Direkte httpx-Calls an eine hardcodierte URL mit OpenAI-kompatiblem Format.
**SOLL:** Austauschbarer Provider-Layer, der verschiedene Backends unterstützt.

**Arbeitspakete:**
1. Interface definieren:
   ```python
   class LLMProvider(Protocol):
       async def complete(self, messages: list[dict], **kwargs) -> str: ...
       async def embed(self, texts: list[str]) -> list[list[float]]: ...
       async def describe_image(self, image_bytes: bytes, prompt: str) -> str: ...
   ```
2. Implementierungen:
   - `OpenAICompatibleProvider` (funktioniert mit LM Studio, Ollama OpenAI-Mode, vLLM, llama-server)
   - `OllamaProvider` (native Ollama API, `/api/generate`)
   - `SentenceTransformersProvider` (nur Embeddings, lokaler Fallback)
3. Factory basierend auf `config.toml [llm].provider`
4. Retry-Logic + Timeout-Handling (aktuell fehlt robustes Error-Handling)
5. Health-Check: `trace doctor` prüft LLM-Erreichbarkeit

**Deliverable:** `trace.utils.llm` Modul mit austauschbarem Backend. Config-Änderung reicht zum Wechsel.
**Abhängigkeiten:** A1 (Config).

---

### A5 – Docker-Support (Woche 3–4)

**IST:** Nur native macOS-Installation.
**SOLL:** `docker compose up` → TRACE läuft (MCP-Server + UI + Cron).

**Arbeitspakete:**
1. **Dockerfile** (Multi-Stage):
   ```dockerfile
   FROM python:3.12-slim AS base
   # Install sqlite-vss, FTS5 Extensions
   # Install trace-engine from local wheel
   # Expose ports: 8080 (UI), 8765 (MCP-SSE)
   ```
2. **docker-compose.yml:**
   ```yaml
   services:
     trace:
       build: .
       volumes:
         - ~/.trace/data:/data
         - ~/.trace/config.toml:/etc/trace/config.toml
       ports:
         - "8080:8080"
         - "8765:8765"
       environment:
         - TRACE_CONFIG=/etc/trace/config.toml
   ```
3. Entscheidung: LLM-Server in separatem Container oder externer Service?
   → **Empfehlung:** Extern. User bringt eigenen LLM-Server mit (Ollama, LM Studio, etc.)
4. Volume-Mounting für DB-Persistenz
5. Health-Check Endpoint (`/health`)
6. Cron innerhalb Container (supercronic oder Python APScheduler)
7. Doku: Docker Getting Started Guide

**Deliverable:** `docker compose up` startet TRACE. DB + Config werden als Volume gemountet.
**Abhängigkeiten:** A1, A2, A4.

---

### A6 – Basis-Testsuite (Woche 4)

**IST:** Keine automatisierten Tests.
**SOLL:** Grundlegende Testsuite für CI-Fähigkeit.

**Arbeitspakete:**
1. Test-Framework: pytest + pytest-asyncio
2. **Unit-Tests:**
   - Config-Parsing (valide/invalide TOML)
   - LLM-Provider Mock-Tests
   - DB-Query-Builder
   - FTS5-Suchlogik
3. **Integration-Tests:**
   - MCP-Tool-Aufrufe gegen Test-DB (Fixture mit 100 Beispiel-Mails)
   - API-Endpoints (FastAPI TestClient)
4. **Test-Fixtures:**
   - `tests/fixtures/test_kontext.db` (minimale DB mit Seed-Daten)
   - Mock-LLM-Server (httpx MockTransport)
5. GitHub Actions Workflow:
   ```yaml
   on: [push, pull_request]
   jobs:
     test:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/setup-python@v5
         - run: pip install -e ".[dev]"
         - run: pytest --cov=trace
   ```

**Deliverable:** `pytest` läuft grün. GitHub Badge zeigt Coverage.
**Abhängigkeiten:** A2 (Paketstruktur).

---

### Phase A – Zusammenfassung

| Woche | Fokus | Deliverables |
|-------|-------|-------------|
| 1 | Config + Paketierung | `config.toml`, `pyproject.toml`, CLI-Grundgerüst |
| 2 | Docs + LLM-Abstraktion | MkDocs-Site, Provider-Interface |
| 3 | LLM fertig + Docker | Provider-Implementierungen, Dockerfile |
| 4 | Docker fertig + Tests | docker-compose, pytest-Suite, CI |

**Exit-Kriterium Phase A:**
- [ ] `pip install trace-engine && trace init && trace serve` funktioniert
- [ ] `docker compose up` funktioniert
- [ ] Docs unter URL erreichbar
- [ ] LLM-Provider wechselbar via Config
- [ ] Tests grün in CI

---

## Phase B – "Pro Edition" (Wochen 5–10)

**Ziel:** Manager und Projektleiter bekommen ein Dashboard, das sie ihrem Team zeigen können. Action Items werden automatisch extrahiert. Reports sind exportierbar.

---

### B1 – UI-Polish & Design-System (Woche 5–6)

**IST:** Funktionierendes Glass-Dark-Theme mit Chart.js + vis.js. Aber: Dev-Dashboard-Ästhetik.
**SOLL:** Professionelle, zeigbare UI die wie ein Produkt aussieht.

**Arbeitspakete:**
1. **Design-System definieren:**
   - Farb-Palette formalisieren (CSS Custom Properties)
   - Typography Scale (Inter/System Font)
   - Spacing/Grid-System (8px Base)
   - Component Library: Cards, Badges, Tables, Charts, Modals
2. **Dashboard überarbeiten:**
   - Hero-Metrik-Karten (Mails, Dokumente, Kontakte, Untagged) mit Trend-Pfeil
   - Universelle Suche prominent (Spotlight-Style)
   - Heutige Termine als Timeline-Komponente
   - "Letzte Aktivität" Feed
3. **Heatmap produktreif:**
   - Attention-Heatmap: Wochen × Top-Tags, Farbintensität = Aktivität
   - Interaktiv: Hover zeigt Details, Klick filtert
   - Responsive (funktioniert auf 13" Laptop)
4. **Themen-Radar produktreif:**
   - Bubble-Chart oder Force-Layout statt simpler Tag-Cloud
   - Größe = Häufigkeit, Farbe = Trend (steigend/fallend)
   - Klick → Drill-Down in Topic-Details
5. **Beziehungsnetzwerk überarbeiten:**
   - Bessere Initial-Positionierung (aktuell manchmal chaotisch)
   - Legende, Zoom-Controls, Fullscreen-Mode
   - Performance bei >100 Knoten optimieren (WebGL Fallback?)
6. **Responsive Design:**
   - Sidebar collapsible auf kleinen Screens
   - Mobile-taugliche Ansicht für Tablet-Nutzung

**Deliverable:** UI sieht nach Produkt aus, nicht nach Dev-Experiment.
**Abhängigkeiten:** Keine (Frontend-only).

---

### B2 – Action-Item-Extraktion (Woche 6–7)

**IST:** Nicht vorhanden. Mails werden getaggt (Summary + Tags), aber keine To-Dos extrahiert.
**SOLL:** Automatische Erkennung von Aufgaben, Fristen, Zusagen aus Mails + Meeting-Transcripts.

**Arbeitspakete:**
1. **Datenmodell erweitern:**
   ```sql
   CREATE TABLE action_items (
       id INTEGER PRIMARY KEY,
       source_type TEXT NOT NULL,  -- 'mail' | 'transcript' | 'document'
       source_id TEXT NOT NULL,    -- mail_id / dokument_id
       beschreibung TEXT NOT NULL,
       verantwortlich TEXT,        -- Person
       frist DATE,                 -- Deadline (falls erkannt)
       status TEXT DEFAULT 'offen', -- offen | erledigt | irrelevant
       erstellt_am DATETIME DEFAULT CURRENT_TIMESTAMP,
       erledigt_am DATETIME
   );
   ```
2. **LLM-Prompt für Extraktion:**
   - Input: Mail-Body oder Transcript-Abschnitt
   - Output: JSON-Array mit `{beschreibung, verantwortlich, frist}`
   - Prompt-Engineering: Nur echte Action Items, keine allgemeinen Aussagen
3. **Pipeline-Integration:**
   - Nach dem Tagging-Schritt: Action-Item-Extraktion als optionaler Step
   - Inkrementell: Nur neue/unverarbeitete Mails
4. **MCP-Tool:** `trace_actions(status="offen", person=None, projekt=None)`
5. **UI-Komponente:**
   - Action-Items-Liste im Dashboard
   - Filter: Person, Projekt, Status, Deadline
   - Quick-Actions: "Erledigt markieren", "Ignorieren"
6. **Automatische Erinnerung:**
   - Action Items mit überschrittener Frist → in `trace_forgotten` integrieren

**Deliverable:** Neue Tabelle, LLM-Extraktion, MCP-Tool, UI-Ansicht.
**Abhängigkeiten:** A4 (LLM-Abstraction), A1 (Config für neuen Pipeline-Step).

---

### B3 – Automatische Projekt-Zuordnung (Woche 7–8)

**IST:** `projekt`-Feld in Mails wird beim Tagging über den LLM-Prompt gesetzt, aber unzuverlässig. Viele Mails haben `projekt = NULL`.
**SOLL:** Zuverlässiger Multi-Label-Classifier der jede Mail einem oder mehreren Projekten zuordnet.

**Arbeitspakete:**
1. **Projekt-Registry definieren:**
   ```toml
   # In config.toml oder separater projects.toml
   [[projects]]
   id = "systel-next"
   name = "Systel next"
   keywords = ["Systel next", "Entflechtung", "Business-IT-Fusion", "Carve-out"]
   
   [[projects]]
   id = "shoring"
   name = "Essential Shoring"
   keywords = ["Shoring", "Nearshore", "Offshore", "Capgemini"]
   ```
2. **Zwei-Stufen-Classifier:**
   - Stufe 1 (schnell, regelbasiert): Keyword-Matching in Subject + Body → direkte Zuordnung
   - Stufe 2 (LLM, für unklare Fälle): Prompt mit Projekt-Liste + Mail-Summary → Zuordnung
3. **Rückwirkende Zuordnung:**
   - Script für Bulk-Zuordnung bestehender Mails (per Keyword-Stufe, kein LLM-Call nötig)
4. **UI:**
   - Projekt-Dropdown in Mail-Detailansicht (manuelles Override)
   - Projekt-Filter in allen Views
5. **Validierung:** Stichprobe von 100 Mails manuell prüfen → Precision/Recall messen

**Deliverable:** >80% der Mails korrekt zugeordnet. Neue Mails automatisch klassifiziert.
**Abhängigkeiten:** A1 (Config für Projekt-Registry).

---

### B4 – Export & Reporting (Woche 8–9)

**IST:** Nur Live-Views im UI und MCP-Tools.
**SOLL:** Generierbare Reports als PDF/HTML für Stakeholder.

**Arbeitspakete:**
1. **Report-Templates definieren:**
   - Weekly Summary: Top-Themen, Aktivitäts-Trend, Stale Threads, Action Items
   - Projekt-Status: Health, offene Actions, letzte Aktivitäten, Risiken
   - Personen-Dossier: Für Meeting-Prep (alles über Person X auf einer Seite)
2. **Technologie-Entscheidung:**
   - HTML-Template (Jinja2) → Rendered mit WeasyPrint zu PDF
   - Alternativ: Markdown → Pandoc → PDF
   - **Empfehlung:** Jinja2 + WeasyPrint (volle Layout-Kontrolle, kein LaTeX nötig)
3. **API-Endpoints:**
   - `POST /api/reports/weekly` → generiert + liefert PDF
   - `POST /api/reports/project/{id}` → Projekt-Report
   - `POST /api/reports/person/{name}` → Personen-Dossier
4. **Scheduled Reports:**
   - Config-Option: Wöchentlicher Report automatisch generiert + als Datei gespeichert
   - Optional: als E-Mail verschickt (Graph API Send)
5. **UI-Integration:**
   - "Export"-Button in relevanten Views
   - Report-Historie im Admin-Bereich

**Deliverable:** PDF-Reports generierbar via API und UI.
**Abhängigkeiten:** B2 (Action Items für vollständige Reports), A4 (LLM für Summary-Generierung).

---

### B5 – Monitoring & Alerting (Woche 9–10)

**IST:** `trace_quality` zeigt DB-Statistiken. Kein proaktives Alerting.
**SOLL:** System warnt bei Problemen, bevor der User sie bemerkt.

**Arbeitspakete:**
1. **Health-Checks definieren:**
   | Check | Schwellwert | Severity |
   |-------|------------|----------|
   | Letzter erfolgreicher Fetch | >24h | Warning, >72h Critical |
   | Microsoft Token Gültigkeit | <24h bis Ablauf | Warning |
   | Untagged Mail Backlog | >500 | Warning |
   | DB-Integrität (PRAGMA integrity_check) | Fehler | Critical |
   | LLM-Server erreichbar | Timeout >5s | Critical |
   | Disk Space (data_dir) | <1 GB frei | Warning |
   | Cron Last Run | >26h | Warning |
2. **Health-Endpoint:** `GET /api/health` → JSON mit allen Checks + Status
3. **MCP-Tool erweitern:** `trace_quality` um Health-Status ergänzen
4. **Alerting-Kanäle:**
   - macOS Notification Center (pyobjc)
   - Optional: Webhook (für Slack/Teams/Discord)
   - Optional: Status-Badge im UI (rotes Warn-Icon wenn Health != OK)
5. **`trace doctor` CLI-Befehl:**
   - Alle Health-Checks durchlaufen
   - Reparatur-Vorschläge ausgeben ("Token abgelaufen → `trace auth refresh`")

**Deliverable:** Proaktive Warnungen bei Systemdegradation.
**Abhängigkeiten:** A1 (Config für Schwellwerte), A2 (CLI für `trace doctor`).

---

### Phase B – Zusammenfassung

| Woche | Fokus | Deliverables |
|-------|-------|-------------|
| 5–6 | UI-Polish | Design-System, Dashboard-Redesign, Heatmap/Radar |
| 6–7 | Action Items | Datenmodell, LLM-Extraktion, MCP-Tool, UI |
| 7–8 | Projekt-Classifier | Registry, Zwei-Stufen-Zuordnung, Bulk-Migration |
| 8–9 | Reporting | PDF-Templates, API, Export-Buttons |
| 9–10 | Monitoring | Health-Checks, Alerting, `trace doctor` |

**Exit-Kriterium Phase B:**
- [ ] UI sieht nach Produkt aus (Screenshot-Test: würde man dafür zahlen?)
- [ ] Action Items werden automatisch extrahiert
- [ ] >80% der Mails haben Projekt-Zuordnung
- [ ] PDF-Report generierbar
- [ ] System warnt bei Problemen

---

## Phase C – "Executive Edition" (Wochen 11–18)

**Ziel:** Ein Nicht-Techniker installiert TRACE in 5 Minuten, chattet natürlichsprachlich, bekommt proaktive Alerts – ohne jemals ein Terminal zu sehen.

---

### C1 – Natürlichsprachlicher Chat-Layer (Woche 11–13)

**IST:** TRACE wird über MCP-Tools von externen Assistenten (Kiro, Claude) aufgerufen.
**SOLL:** Eingebauter Chat: User tippt Frage → TRACE antwortet direkt (mit eigenem LLM + Tool-Router).

**Arbeitspakete:**
1. **Architektur-Entscheidung:**
   - Option A: Eigener Agent-Loop (System-Prompt + Tool-Calling via lokales LLM)
   - Option B: Lightweight Router (Regex/Classifier → Tool-Auswahl → LLM für Antwort-Formulierung)
   - **Empfehlung:** Option A. Function-Calling mit Qwen3 ist stabil genug. Gibt maximale Flexibilität.
2. **Agent-Loop implementieren:**
   ```python
   class TraceAgent:
       system_prompt: str  # "Du bist TRACE, ein persönlicher Wissensassistent..."
       tools: list[Tool]   # Die 16 MCP-Tools als Function-Definitions
       
       async def chat(self, user_message: str) -> str:
           # 1. LLM aufrufen mit System-Prompt + Tools
           # 2. Wenn Tool-Call → ausführen → Ergebnis als Context zurück
           # 3. LLM formuliert finale Antwort
           # 4. Multi-Turn: Conversation-History halten
   ```
3. **System-Prompt optimieren:**
   - Rolle, verfügbare Tools, Beispiel-Interaktionen
   - Sprache: deutsch, Stil: kompakt und hilfreich
4. **Chat-UI:**
   - WebSocket-basiert (streaming)
   - Markdown-Rendering in Antworten
   - Conversation-History (lokal gespeichert)
   - "Neuer Chat" Button
5. **Chat-API:** `POST /api/chat` (Streaming via SSE)
6. **Fallback:** Wenn lokales LLM nicht erreichbar → graceful Error mit Hinweis

**Deliverable:** Eingebauter Chat im Web-UI. Frage rein → Antwort raus, ohne MCP-Wissen.
**Abhängigkeiten:** A4 (LLM-Provider, Function-Calling-Support).

**Aufwand:** 2–3 Wochen (Agent-Loop + Chat-UI + Streaming + Testing).

---

### C2 – Menu-Bar App / Desktop-Wrapper (Woche 13–15)

**IST:** Zugriff nur via Browser (localhost:8080) oder Terminal (MCP).
**SOLL:** Native Desktop-Präsenz. Tray-Icon, globaler Hotkey, Spotlight-Style Suche.

**Arbeitspakete:**
1. **Technologie-Entscheidung:**
   - Electron: Battle-tested, aber 150+ MB Bundle
   - Tauri: Rust-basiert, ~5 MB Bundle, nutzt System-WebView
   - **Empfehlung:** Tauri v2. Leichtgewichtig, native Menüleiste, macOS-nativ.
2. **Features:**
   - Tray-Icon (Gehirn-Icon, zeigt Status: grün/gelb/rot)
   - Globaler Hotkey (z.B. `⌘+Shift+Space`) → öffnet Spotlight-Suchfeld
   - Quick-Chat: Frage eintippen → Antwort als Popup
   - Notification-Integration (nutzt macOS Notification Center)
   - "Open Dashboard" → öffnet volle Web-UI im System-Browser
   - Auto-Start bei Login (ersetzt LaunchAgent)
3. **Backend-Verbindung:**
   - Tauri-App startet TRACE-Backend als Child-Process (oder verbindet sich zum laufenden)
   - Health-Check: Icon wird rot wenn Backend nicht erreichbar
4. **Installer:**
   - `.dmg` für macOS (Tauri bringt das mit)
   - Später: `.msi` für Windows, `.AppImage` für Linux
5. **Auto-Updater:**
   - Tauri-Updater-Plugin (überprüft GitHub Releases)

**Deliverable:** `TRACE.app` in `/Applications`. Tray-Icon, Hotkey, Quick-Chat.
**Abhängigkeiten:** C1 (Chat-Layer muss existieren für Quick-Chat).

**Aufwand:** 2–3 Wochen (Tauri-Setup + Features + Packaging).

---

### C3 – Guided Onboarding / Setup-Wizard (Woche 15–16)

**IST:** Setup erfordert: Python installieren, pip install, config.toml editieren, OAuth Device Code Flow manuell durchlaufen, LLM-Server konfigurieren.
**SOLL:** 5-Klick-Setup für Non-Devs.

**Arbeitspakete:**
1. **Wizard-Flow (in der Tauri-App):**
   - Schritt 1: Willkommen + "Was ist TRACE?" (30 Sek. Animation/Video)
   - Schritt 2: Microsoft-Konto verbinden (OAuth Redirect, kein Device Code)
   - Schritt 3: LLM-Auswahl:
     - "Lokaler Server" → URL eingeben + Test-Button
     - "Ollama (Auto-Install)" → Prüft ob Ollama installiert, sonst Download-Link
     - "Cloud-LLM nutzen" → API-Key eingeben (OpenAI, Anthropic)
   - Schritt 4: Erster Import starten (Progress-Bar, ~2–5 Min für letzte 30 Tage)
   - Schritt 5: "Fertig! Stelle mir deine erste Frage." → Chat öffnet sich
2. **OAuth2 mit Redirect (statt Device Code):**
   - Lokaler HTTP-Server auf Port 8401 für Redirect
   - `http://localhost:8401/callback` als Redirect-URI registrieren
   - Automatisches Token-Caching
3. **Fortschritts-Anzeige während erstem Import:**
   - WebSocket-Push: "50 Mails geladen...", "Tagging läuft...", "Fertig!"
4. **"Wie soll ich dich nennen?"-Personalisierung:**
   - Name, Abteilung, Sprache – wird in System-Prompt eingebaut

**Deliverable:** Non-Dev kann TRACE in 5 Minuten aufsetzen. Kein Terminal nötig.
**Abhängigkeiten:** C2 (Tauri-App als Host), A4 (LLM-Provider für Auswahl).

---

### C4 – SQLCipher DB-Verschlüsselung (Woche 16–17)

**IST:** SQLite-Datenbanken unverschlüsselt auf der Festplatte (~1.5 GB sensible Daten).
**SOLL:** AES-256 Verschlüsselung at-rest via SQLCipher.

**Arbeitspakete:**
1. **SQLCipher als Dependency:**
   - `pysqlcipher3` oder `sqlcipher` + custom `sqlite3` build
   - Docker: `apt-get install sqlcipher libsqlcipher-dev`
   - macOS: `brew install sqlcipher`
2. **Schlüsselmanagement:**
   - Passwort bei erstem Setup festlegen (oder Auto-Generate + Keychain)
   - macOS: Schlüssel im System Keychain speichern (via `keyring` Paket)
   - Linux/Docker: Schlüssel aus Environment-Variable oder Secrets-File
3. **Migration bestehender DBs:**
   - `trace migrate-encrypt` CLI-Befehl
   - Erstellt verschlüsselte Kopie, verifiziert, ersetzt Original
   - Rollback-Option (behält unverschlüsselte Kopie bis Bestätigung)
4. **Performance-Test:**
   - FTS5-Queries mit SQLCipher benchmarken (<5ms Ziel halten?)
   - VSS-Queries benchmarken
   - Ergebnis: Erwartbar ~5–10% Overhead, akzeptabel
5. **Fallback:** Config-Option `encryption = false` für Dev-Umgebungen

**Deliverable:** Alle DBs verschlüsselt. Performance innerhalb Toleranz. Schlüssel sicher gespeichert.
**Abhängigkeiten:** A1 (Config), A2 (CLI für Migration).

---

### C5 – Push-Notifications & Daily Digest (Woche 17–18)

**IST:** Proaktive Intelligenz existiert (Briefings, Forgotten), aber nur on-demand via MCP.
**SOLL:** System pusht relevante Info ohne dass User fragt.

**Arbeitspakete:**
1. **Notification-Engine:**
   - Scheduler (APScheduler oder Cron-Hook):
     - 07:00: Morning Briefing
     - 12:00: Mittagspause-Reminder für Stale Items
     - 17:00: EOD-Summary (was war heute los?)
   - Event-basiert:
     - Action Item mit Frist heute → sofortige Notification
     - Thema >21 Tage inaktiv → einmalige Warnung
2. **Kanäle:**
   - macOS Notification Center (über Tauri-App oder pyobjc)
   - Optional: Webhook für externe Systeme
   - Optional: E-Mail-Digest (Graph API SendMail)
3. **Daily Digest Mail:**
   - HTML-Template (schön formatiert, Mobile-optimiert)
   - Inhalt: Heutige Termine, Top-3 offene Actions, vergessene Themen, Trending
   - Versendet via Microsoft Graph SendMail (an sich selbst)
4. **Konfigurierbar:**
   ```toml
   [notifications]
   enabled = true
   morning_briefing = "07:00"
   channels = ["native", "email"]  # native | email | webhook
   quiet_hours = ["22:00", "07:00"]
   ```
5. **UI-Einstellungen:** Toggle für jeden Notification-Typ

**Deliverable:** System pusht proaktiv. Morning Briefing als Notification + optional als Mail.
**Abhängigkeiten:** C2 (Tauri für native Notifications), A1 (Config).

---

### C6 – Lizenzierung (Woche 18)

**IST:** Keine Zugangsbeschränkung.
**SOLL:** License-Key-System für kostenpflichtige Editionen.

**Arbeitspakete:**
1. **Lizenzmodell definieren:**
   - Free: Community Edition (16 MCP-Tools, CLI, keine UI, keine Notifications)
   - Pro: + Web-UI, + Action Items, + Reporting, + Monitoring
   - Executive: + Native App, + Chat-Layer, + Push-Notifications, + Encryption
2. **Offline-fähige License-Key-Validierung:**
   - Ed25519-signierte License-Keys (kein Phone-Home nötig)
   - Key enthält: Edition, Ablaufdatum, User-ID (gehashed)
   - Validierung: Signatur prüfen + Ablauf prüfen, alles offline
3. **Keygen-Service:**
   - Kleiner Web-Service (Cloudflare Worker?) für Key-Generierung nach Kauf
   - Gumroad/Lemonsqueezy Webhook → generiert + mailt Key
4. **Feature-Gating:**
   - Decorator `@requires_edition("pro")` auf Endpoints/Tools
   - Graceful: Feature zeigt "Upgrade to Pro" statt Fehler
5. **Trial:**
   - 14 Tage volles Executive ohne Key
   - Nach Trial → Community-Features bleiben aktiv

**Deliverable:** Lizenz-System implementiert. Keys generierbar. Feature-Gating aktiv.
**Abhängigkeiten:** Alle vorherigen Phasen (definiert, was in welche Edition gehört).

---

### Phase C – Zusammenfassung

| Woche | Fokus | Deliverables |
|-------|-------|-------------|
| 11–13 | Chat-Layer | Agent-Loop, Chat-UI, Streaming |
| 13–15 | Desktop-App | Tauri-App, Tray, Hotkey, Quick-Chat |
| 15–16 | Onboarding | Setup-Wizard, OAuth-Redirect, Progress |
| 16–17 | Encryption | SQLCipher, Migration, Keychain |
| 17–18 | Notifications + Lizenz | Push-Engine, Digest, License-Keys |

**Exit-Kriterium Phase C:**
- [ ] Non-Dev installiert TRACE in <5 Minuten (User-Test mit 3 Personen)
- [ ] Chat funktioniert natürlichsprachlich ohne MCP-Wissen
- [ ] App sitzt in Menüleiste, Hotkey funktioniert
- [ ] DB verschlüsselt
- [ ] Proaktive Notifications kommen
- [ ] Lizenz-System aktiv, Payment-Flow funktioniert

---

## Phase D – "Enterprise & Scale" (Wochen 19–30)

**Ziel:** Multi-User, Plugin-Ökosystem, Cross-Platform.

---

### D1 – Plugin-System / Custom Connectors (Woche 19–22)

**IST:** Datenquellen sind als individuelle Scripts implementiert. Neue Quelle = neues Script schreiben.
**SOLL:** Definierte Connector-Schnittstelle. Community kann eigene Quellen schreiben.

**Arbeitspakete:**
1. **Connector-Interface:**
   ```python
   class TraceConnector(ABC):
       name: str
       version: str
       
       @abstractmethod
       async def fetch(self, since: datetime) -> list[TraceDocument]: ...
       
       @abstractmethod
       def configure(self, config: dict) -> None: ...
       
       @abstractmethod
       async def health_check(self) -> bool: ...
   ```
2. **TraceDocument Schema:**
   ```python
   @dataclass
   class TraceDocument:
       source: str          # "slack", "jira", "github"
       external_id: str     # Deduplizierung
       title: str
       body: str
       author: str
       date: datetime
       tags: list[str]      # Optional, vom Connector vorbelegt
       metadata: dict       # Connector-spezifisch
   ```
3. **Plugin-Discovery:**
   - Installierbar als separate pip-Pakete: `pip install trace-connector-slack`
   - Entry-Point Registrierung via `pyproject.toml` (`trace.connectors`)
   - `trace connectors list` zeigt verfügbare + aktive
4. **Mitgelieferte Connectors (als Referenz-Implementierungen):**
   - `trace-connector-outlook` (refactored aus bestehendem Code)
   - `trace-connector-teams`
   - `trace-connector-onenote`
   - `trace-connector-filesystem`
5. **Community-Connectors (Prio für Nachfrage):**
   - Slack, Jira, Confluence, GitHub Issues, Notion, Google Workspace
6. **Connector-SDK Dokumentation:**
   - Tutorial: "Build your own connector in 30 minutes"
   - Template-Repository auf GitHub

**Deliverable:** Plugin-System, 4 Referenz-Connectors, SDK-Doku.
**Aufwand:** 4 Wochen.

---

### D2 – Team-View / Multi-User (Woche 22–26)

**IST:** Single-User. Eine DB pro Person.
**SOLL:** Team-Kontext: Ein Projektleiter sieht auch relevante Infos seines Teams (opt-in).

**Arbeitspakete:**
1. **Architektur-Entscheidung:**
   - Option A: Shared DB (alle Daten in einer DB, Access Control per User)
   - Option B: Federated (jeder hat eigene DB, Query-Layer aggregiert)
   - **Empfehlung:** Option B (Federated). Respektiert Privacy, kein zentraler Server nötig.
2. **Federated Query Layer:**
   - User A shared bestimmte Projekte/Tags mit User B
   - Sharing = Read-Only Zugriff auf gefilterte Subset der DB
   - Technisch: Export als SQLite-Partial-Dump oder REST-API-Zugriff
3. **Sharing-Model:**
   ```toml
   [sharing]
   enabled = true
   
   [[sharing.grants]]
   to = "team-lead@example.com"
   scope = "projekt:systel-next"  # Nur Mails/Docs zu diesem Projekt
   
   [[sharing.grants]]
   to = "colleague@example.com"
   scope = "tag:shoring"
   ```
4. **Team-Dashboard:**
   - Aggregierte Ansicht: "Status aller Projekte meines Teams"
   - Keine Individual-Mails sichtbar, nur Summaries + Actions
5. **Sync-Mechanismus:**
   - Peer-to-Peer im lokalen Netzwerk (mDNS Discovery)
   - Oder: Shared Folder (OneDrive/Dropbox) als Transportschicht

**Deliverable:** Opt-in Team-Sharing. Projektleiter sieht aggregierten Team-Status.
**Aufwand:** 4–5 Wochen (komplexeste Feature).

---

### D3 – Windows & Linux Support (Woche 24–28)

**IST:** macOS-only (LaunchAgent, Keychain, lokale OneNote-DB).
**SOLL:** Cross-Platform.

**Arbeitspakete:**
1. **Plattform-Abstraktionen:**
   | Feature | macOS | Windows | Linux |
   |---------|-------|---------|-------|
   | Autostart | LaunchAgent | Task Scheduler | systemd |
   | Keychain | macOS Keychain | Windows Credential Manager | libsecret |
   | Notifications | NSUserNotification | Windows Toast | libnotify |
   | OneNote | Lokale App-DB | OneNote API | OneNote API |
2. **`keyring`-Paket:** Abstracts alle Keychain-Varianten
3. **`platformdirs`-Paket:** Korrekte Pfade (`%APPDATA%`, `~/.local/share/`, etc.)
4. **Windows-spezifisch:**
   - MSI-Installer oder WinGet-Paket
   - Tauri-App kompiliert für Windows
   - PowerShell-Alternative zu Shell-Scripts
5. **Linux-spezifisch:**
   - AppImage oder Flatpak
   - systemd-Service für Cron-Alternative
6. **CI: Cross-Platform-Builds:**
   - GitHub Actions: Matrix (macos, ubuntu, windows)
   - Tauri-App Release-Builds für alle 3

**Deliverable:** TRACE läuft auf macOS, Windows, Linux.
**Aufwand:** 4–5 Wochen (parallel mit D2).

---

### D4 – Backup, Migration & Datenpflege (Woche 26–28)

**Arbeitspakete:**
1. `trace backup create` → verschlüsselter Snapshot (DB + Config + Keys)
2. `trace backup restore <file>` → Wiederherstellung
3. Automatische Backup-Rotation (täglich, 7 aufbewahren)
4. `trace export` → Portables Format (JSON-Lines) für Migration
5. `trace import` → Daten aus Export oder aus anderer TRACE-Instanz
6. DB-Maintenance: `VACUUM`, `REINDEX`, Orphan-Cleanup automatisiert

**Deliverable:** Backup-System, Export/Import, automatische Wartung.
**Aufwand:** 2 Wochen.

---

### D5 – Mehrsprachigkeit (Woche 28–30)

**Arbeitspakete:**
1. UI-Texte in i18n-Dateien (JSON: `de.json`, `en.json`)
2. LLM-Prompts parametrierbar nach Sprache
3. Tagging-Sprache konfigurierbar (Tags deutsch oder englisch)
4. Docs auf Englisch (primär) + Deutsch (sekundär)

**Deliverable:** TRACE nutzbar in EN und DE. Weitere Sprachen community-driven.
**Aufwand:** 2 Wochen.

---

### Phase D – Zusammenfassung

| Woche | Fokus | Deliverables |
|-------|-------|-------------|
| 19–22 | Plugin-System | Connector-Interface, SDK, 4 Referenz-Plugins |
| 22–26 | Multi-User | Federated Sharing, Team-Dashboard |
| 24–28 | Cross-Platform | Windows + Linux Support, Installer |
| 26–28 | Backup | Backup/Restore, Export/Import |
| 28–30 | i18n | EN/DE UI + Prompts |

**Exit-Kriterium Phase D:**
- [ ] Mindestens 2 Community-Connectors existieren
- [ ] Team-Sharing funktioniert (Demo mit 2 Usern)
- [ ] TRACE läuft auf Windows + Linux
- [ ] Backup + Restore getestet
- [ ] UI + Docs in EN verfügbar

---

## Gesamtübersicht Timeline

```
Aug 2026                                                    Feb 2027
│                                                               │
├── Phase A (W1–4) ──┤
│   Developer Preview │
│                     ├── Phase B (W5–10) ────────┤
│                     │   Pro Edition              │
│                     │                            ├── Phase C (W11–18) ────────────┤
│                     │                            │   Executive Edition             │
│                     │                            │                                 ├── Phase D (W19–30) ──
│                     │                            │                                 │   Enterprise & Scale
```

| Phase | Zeitraum | Go-Live |
|-------|----------|---------|
| A | Mitte August – Mitte September 2026 | Developer Preview Release |
| B | Mitte September – Ende Oktober 2026 | Pro Edition Beta |
| C | November – Mitte Dezember 2026 | Executive Edition Launch |
| D | Januar – März 2027 | Enterprise Features |

---

## Nächste konkrete Schritte (diese Woche)

1. **Repository-Struktur anlegen** (A2) – Monorepo mit `src/trace/` Package
2. **`config.toml` Schema definieren** (A1) – Alle aktuellen Hardcodes inventarisieren
3. **Bestehende Scripts inventarisieren** – Was wird refactored, was wird neu gebaut?
4. **GitHub-Repo erstellen** (privat zunächst) – mit README, LICENSE, .gitignore
5. **Entscheidung: Projektname** – "TRACE" als Marke? Namens-Check (PyPI, npm, Domain)
