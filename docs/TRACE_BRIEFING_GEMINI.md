# TRACE – Umfassendes Briefing für Gemini

## Was ist TRACE?

**TRACE** steht für **T**otal **R**ecall **A**nd **C**ontext **E**ngine. Es ist ein vollständig selbstgebautes, persönliches Wissensmanagement-System, das automatisch alle beruflichen Informationsquellen eines Knowledge Workers erfasst, versteht, verknüpft und auf Abruf bereitstellt.

TRACE ist kein Notiz-Tool. Es ist ein **persönliches Gedächtnis** – ein System, das permanent im Hintergrund arbeitet und auf jede Frage zu vergangenen Mails, Dokumenten, Kontakten, Meetings oder Entscheidungen eine fundierte Antwort liefern kann. Es vergisst nichts, erkennt Zusammenhänge und warnt proaktiv, wenn Themen aus der Aufmerksamkeit rutschen.

---

## Wofür wird TRACE genutzt?

### Primäre Use Cases

1. **Termin-Vorbereitung:** Vor einem Meeting fragt der User "Bereite mich auf den Termin mit X vor" → TRACE liefert: alle vergangenen Mails mit den Teilnehmern, relevante Dokumente, offene Themen, letzte Entscheidungen.

2. **Personenkontext:** "Was weiß ich über Rene Schneider?" → Kontaktdaten, alle Mails (gesendet/empfangen), erwähnt in welchen Dokumenten, gemeinsame Termine, Beziehungsnetzwerk, Cluster-Zugehörigkeit.

3. **Themen-Recherche:** "Was war der Stand beim Thema Entflechtung?" → Chronologische Timeline aller Mails, Dokumente, Meetings zum Thema. RAG-gestützte Zusammenfassung mit Quellenangabe.

4. **Vergesslichkeits-Schutz:** "Was habe ich vergessen?" → Themen und Projekte, die früher aktiv waren und seit >21 Tagen keine Aktivität mehr zeigen.

5. **Proaktives Briefing:** Automatisches Daily/Weekly Briefing mit heutigen Terminen, aktiven Themen, Action Items, Trending Topics.

6. **Semantische Suche:** Suche nach Bedeutung, nicht Wortlaut. "Finde alles zu Budgetproblemen" findet auch "Kostenüberschreitung" oder "Finanzengpass".

7. **Beziehungsnetzwerk:** Wer kommuniziert mit wem worüber? Welche Cluster gibt es? Wie stark sind Beziehungen gewichtet?

8. **Bild-/Diagrammsuche:** "Zeig mir das Organigramm von IT-Finanzen" → Findet Bilder anhand ihrer KI-generierten Beschreibungen.

### Sekundäre Use Cases

- Dokumente wiederfinden (auch aus Mail-Attachments)
- Teams-Chat-Inhalte durchsuchen
- OneNote-Inhalte integriert abfragen
- Meeting-Transcripts durchsuchen
- Trending Topics erkennen
- Datenqualität überwachen

---

## Wie wird TRACE genutzt?

### Primäre Schnittstelle: MCP (Model Context Protocol)

TRACE wird **nicht direkt vom User bedient**, sondern von einem KI-Assistenten (Kiro/Claude) über 16 MCP-Tools aufgerufen. Der User stellt natürlichsprachliche Fragen im Chat, der Assistent wählt automatisch das passende Tool:

| User fragt... | Assistent nutzt... |
|---|---|
| "Was weiß du über Rene Schneider?" | `trace_person("Rene Schneider")` |
| "Suche alles zum Thema Entflechtung" | `trace_search("Entflechtung")` |
| "Was hat Lars letzte Woche geschrieben?" | `trace_mail(sender="Lars", zeitraum_tage=7)` |
| "Bereite mich auf den Termin mit X vor" | `trace_briefing(typ="meeting_prep", meeting_betreff="X")` |
| "Was habe ich vergessen?" | `trace_forgotten(tage_schwelle=21)` |
| "Zeig mir das Organigramm" | `trace_image("Organigramm")` |
| "Wie hat sich das Thema Budget entwickelt?" | `trace_timeline(thema="Budget")` |

### Sekundäre Schnittstelle: Web-UI (Dashboard)

Ein lokales Web-Dashboard (localhost:8080) bietet:
- Visuelle Suche
- Kalenderansicht
- Auswertungen (Themen-Radar, Attention Heatmap, Beziehungsnetzwerk)
- Admin-Panel (Quellen hinzufügen, Cron-Status, DB-Qualität)
- Dokumentation

### Automatisierung (Hintergrund)

Ein täglicher Cron-Job (LaunchAgent, 6:00 Uhr) holt automatisch:
- Neue Mails (mit Self-Healing: holt bis 60 Tage nach)
- Kalender-Updates
- Teams-Chats
- OneNote-Seiten
- Mail-Attachments (Dokumente + Bilder)
- Tagging per LLM
- FTS5-Index-Rebuild

---

## Die 16 MCP-Tools

| Tool | Funktion |
|------|----------|
| `trace_search` | FTS5-Volltextsuche über Mails + Dokumente |
| `trace_person` | Personenprofil (Kontakt, Mails, Dokumente, Termine, Netzwerk) |
| `trace_document` | Dokumente nach Thema/Tags |
| `trace_mail` | Mails filtern (Sender, Thema, Zeitraum) |
| `trace_calendar` | Termine (vor/zurück) |
| `trace_image` | Bilder/Diagramme per Beschreibung finden |
| `trace_project` | Projekt-Kontext laden |
| `trace_stats` | DB-Statistiken |
| `trace_semantic` | Semantische Suche (Embedding-basiert, Bedeutung statt Wortlaut) |
| `trace_ask` | RAG: Frage → semantische Suche → LLM-Zusammenfassung mit Quellen |
| `trace_network` | Beziehungsnetzwerk einer Person (Top-Verbindungen, Cluster) |
| `trace_timeline` | Chronologische Entwicklung eines Themas |
| `trace_briefing` | Proaktives Briefing (daily/weekly/meeting_prep) |
| `trace_forgotten` | Vergessene Themen aufspüren |
| `trace_topics` | Automatisch erkannte Themen-Cluster |
| `trace_quality` | Datenqualitäts-Dashboard |

---

## Architektur

### Systemübersicht

```
┌────────────────────────────────────────────────────────────────────┐
│  User                                                              │
│  ↕ Natürliche Sprache                                              │
├────────────────────────────────────────────────────────────────────┤
│  KI-Assistent (Kiro/Claude)                                        │
│  ↕ MCP Protocol (JSON-RPC, stdio)                                  │
├────────────────────────────────────────────────────────────────────┤
│  TRACE MCP-Server (Python, 16 Tools)                               │
│  ↕ SQLite                                                          │
├─────────────────────────┬──────────────────────────────────────────┤
│  kontext.db (447 MB)    │  kontext_archiv.db (1 GB)                │
│  - 82.353 Mails         │  - Volle Mail-Bodies (FTS5)              │
│  - Summaries + Tags     │  - Volle Dokument-Texte (FTS5)          │
│  - 46.557 Embeddings    │  - OneNote-Volltexte (FTS5)             │
│  - 16.965 Dokumente     │                                          │
│  - 4.558 Bilder         │                                          │
│  - 4.744 Kontakte       │                                          │
│  - Relationship Graph   │                                          │
│  - Topic Clusters       │                                          │
│  - VSS-Index            │                                          │
└─────────────────────────┴──────────────────────────────────────────┘
        ↑                           ↑
        │                           │
┌───────┴───────────────────────────┴────────────────────────────────┐
│  Data Pipeline (Daily Cron + manuelle Scripts)                      │
│  - fetch_recent.py (Outlook Graph API)                             │
│  - fetch_calendar.py                                               │
│  - fetch_teams_chats.py (Token-Interception)                       │
│  - import_onenote_local.py (lokale App-DB)                         │
│  - fetch_mail_attachments.py                                       │
│  - tag_mails_3worker.py (LLM-Tagging)                             │
│  - build_embeddings.py (nomic-embed-text-v1.5)                     │
│  - describe_images.py (Vision-LLM)                                 │
│  - build_graph.py (Relationship Graph)                             │
│  - build_topics.py (HDBSCAN + LLM-Labels)                         │
└────────────────────────────────────────────────────────────────────┘
        ↑
┌───────┴────────────────────────────────────────────────────────────┐
│  LLM-Server (Mac Mini M4, lokales Netzwerk)                        │
│  - qwen3-coder-30b-a3b (Text-Tagging)                             │
│  - Qwen3-VL-8B (Vision/Bildbeschreibung)                          │
│  - nomic-embed-text-v1.5 (Embeddings)                             │
└────────────────────────────────────────────────────────────────────┘
```

### Datenfluss

```
Outlook/Teams/OneNote → Fetch-Scripts → Roh-Daten in DB
                                            ↓
                                      LLM-Tagging (Summary + Tags)
                                            ↓
                                      Embeddings (768-dim Vektoren)
                                            ↓
                                      Graph + Topics (Clustering)
                                            ↓
                                      MCP-Tools → KI-Assistent → User
```

---

## Software-Konzeption

### Technologie-Stack

| Schicht | Technologie |
|---------|-------------|
| Datenbank | SQLite 3 + FTS5 (Volltext) + sqlite-vss (Vektorsuche) |
| Backend (MCP) | Python 3.12, mcp[cli], asyncio |
| Backend (UI) | FastAPI, uvicorn |
| Frontend | HTML + Vanilla JS + Chart.js + vis.js |
| Embedding-Modell | nomic-embed-text-v1.5 (768 Dim), sentence-transformers Fallback |
| LLM (lokal) | qwen3-coder-30b-a3b-instruct-mlx, Qwen3-VL-8B |
| Data Pipeline | Python-Scripts, httpx, sqlite3 |
| Automatisierung | macOS LaunchAgent (Cron), Shell-Scripts |
| Auth (Microsoft) | OAuth2 via Graph API + Device Code Flow |

### Design-Prinzipien

1. **Offline-First:** Alles lokal. Keine Cloud-Abhängigkeit für Abfragen. LLM läuft auf lokalem Mac Mini.
2. **Zwei-DB-Architektur:** Haupt-DB (kompakt, schnell) + Archiv-DB (Volltexte, FTS5). Trennung für Performance.
3. **MCP als primäre Schnittstelle:** Der User interagiert nie direkt mit der DB. Der KI-Assistent wählt das richtige Tool.
4. **Self-Healing Automation:** Cron mit 60-Tage-Nachholregel. Wenn ein Tag ausfällt, wird beim nächsten Lauf nachgeholt.
5. **Inkrementell:** Jeder Prozess verarbeitet nur neue/unverarbeitete Einträge (`WHERE summary IS NULL`).
6. **Separation of Concerns:** Fetch → Store → Tag → Embed → Cluster → Serve. Jeder Schritt ist ein eigenständiges Script.

### Datenbank-Design (kontext.db)

**Tabellen:**
- `mails` – 82.353 E-Mails mit Summary, Tags, Projekt
- `dokumente` – 16.965 Dateien (PDFs, DOCX, XLSX, etc.)
- `bilder_beschreibungen` – 4.558 Bilder mit KI-Beschreibung
- `onenote` – 1.448 OneNote-Seiten
- `kalender` – Termine
- `kontakte` – 4.744 Personen mit Metadaten
- `gruppen` – Verteilergruppen
- `projekte` – Projektübersicht
- `embeddings` – 46.557 Vektoren (768 Dim, BLOB)
- `graph_kanten` – 5.834 Beziehungen (Person↔Person, gewichtet)
- `graph_cluster` – Personen-Cluster (47 Cluster)
- `topics` – 139 Themen-Cluster (HDBSCAN-Labels)
- `embedding_topics` – Zuordnung Embedding → Topic

**Indizes:** FTS5 (Volltext), sqlite-vss (Vektorsuche), partielle Indizes (z.B. `WHERE summary IS NULL`)

---

## Das UI

### Design

- **Glass Dark Theme** mit Brain-Circuit-Hintergrundbild (45% schwarzes Overlay, 3px Blur)
- SVG-Icons (keine Emojis)
- Responsive, Single-Page-Application Gefühl
- Willkommensseite ohne Sidebar, danach Navigation über Sidebar-Tabs

### Bereiche

| Tab | Inhalt |
|-----|--------|
| **Dashboard** | Universelle Suche, heutige Termine, Quick-Stats (Mails, Dokumente, Kontakte) |
| **Admin** | DB-Status, Quellen hinzufügen (Text/Datei/Ordner/Bild), Cron-Trigger, Changelog, Datei-Browser, Qualitäts-Dashboard mit Progress-Bars |
| **Auswertungen** | Themen-Radar (Tag-Wolke), Attention Heatmap (Wochen × Tags), Projekt-Health, Offene Fäden, Beziehungsnetzwerk (interaktiver vis.js Graph mit Klick-Navigation + Kanten-Details) |
| **Doku** | "Über TRACE" (Idee, Umsetzung, Fähigkeiten, Datenschutz, Philosophie), Architektur-Bilder, MCP-Tools Referenz, Automatisierungs-Tabelle |

### API-Endpoints (FastAPI)

Das UI kommuniziert mit dem Backend über REST-Endpoints:
- `/api/search`, `/api/stats`, `/api/calendar`, `/api/persons`, `/api/mails`, `/api/images`
- `/api/charts/tags`, `/api/charts/activity`, `/api/charts/top-senders`
- `/api/analytics/trending`, `/api/analytics/heatmap`, `/api/analytics/stale-threads`
- `/api/analytics/balance`, `/api/analytics/graph`, `/api/analytics/project-health`
- `/api/admin/untagged`, `/api/admin/browse`, `/api/admin/add-text`, `/api/admin/run-cron`
- `/api/quality`

---

## Relevante Details

### Datenquellen & Anbindung

| Quelle | Methode | Besonderheit |
|--------|---------|-------------|
| Outlook Mails | Microsoft Graph API (OAuth2) | Device Code Flow, Token-Auto-Refresh |
| Outlook Kalender | Microsoft Graph API | 14 Tage voraus |
| Teams-Chats | chatsvc Token-Interception (Browser) | Nicht über Graph API (zu restriktiv) |
| OneNote | Direkt aus lokaler macOS App-DB | Kein API nötig, schneller |
| Dokumente | Lokaler Dateisystem-Scan | OneDrive-Sync-Ordner |
| Mail-Attachments | Graph API Download + Text-Extraktion | 7.673 Docs, 16.363 Bilder |
| Meeting-Transcripts | Audio → Whisper → Text | 35 Transcripts |

### LLM-Nutzung

| Aufgabe | Modell | Wo |
|---------|--------|-----|
| Mail-Tagging (Summary + Tags) | qwen3-coder-30b-a3b-instruct-mlx | Lokaler Mac Mini M4 |
| Bildbeschreibung | Qwen3-VL-8B | Lokaler Mac Mini M4 |
| RAG-Antworten | qwen3-coder-30b-a3b | Lokaler Mac Mini M4 |
| Topic-Labeling | qwen3-coder-30b-a3b | Lokaler Mac Mini M4 |
| Embeddings | nomic-embed-text-v1.5 | Lokal + Remote Fallback |

### Skalierung & Performance

- **82.353 Mails** verarbeitet (7 Jahre E-Mail-Historie)
- **Tagging-Speed:** 2.400 Mails/Stunde (3 parallele Worker)
- **Semantische Suche:** <500ms (sqlite-vss, vorberechnete Embeddings)
- **FTS5-Volltextsuche:** <5ms
- **DB-Größe:** 447 MB (nach VACUUM-Optimierung)
- **Komplett lokal:** Kein Internet für Abfragen nötig. LLM im lokalen Netzwerk.

### Datenschutz & Sicherheit

- **100% lokal:** Keine Daten verlassen den Rechner/das Heimnetz
- **Kein Cloud-LLM:** Alle KI-Inferenz auf eigenem Mac Mini
- **Keine externen APIs für Abfragen:** Nur für den initialen Daten-Fetch (Microsoft Graph)
- **SQLite:** Keine Netzwerk-DB, kein Server, kein Port offen

### Alleinstellungsmerkmale

1. **Vollautomatisch:** Nach Setup läuft alles ohne manuelle Intervention
2. **Multi-Source:** Mails + Teams + OneNote + Dokumente + Bilder + Kalender in einer DB
3. **KI-nativ:** Nicht nachträglich KI draufgesetzt, sondern von Grund auf für LLM-Nutzung gebaut (MCP, Embeddings, RAG)
4. **Proaktiv:** Warnt vor vergessenen Themen, liefert Briefings, erkennt Trends
5. **Offline-First:** Funktioniert ohne Internet (nach initialem Import)
6. **Privacy-First:** Alles lokal, kein Cloud-LLM
7. **Relational Intelligence:** Nicht nur Suche, sondern versteht Beziehungen, Cluster, zeitliche Entwicklung

### Aktueller Status (15.08.2026)

- **Phase 15 von 16 abgeschlossen** (nur Open-Source-Paketierung offen)
- **Laufendes Tagging:** 14.300/55.320 historische Mails getaggt, ETA Sonntagmorgen
- **16 MCP-Tools aktiv**, Daily Cron vollautomatisch
- **Nächste Schritte nach Tagging:** OneNote taggen → Bilder beschreiben → Embeddings → Graph/Topics rebuild

### Mögliche Vermarktungswinkel

- **Personal Knowledge Management für Wissensarbeiter** (Alternative zu Notion/Obsidian, aber automatisch + KI-nativ)
- **Enterprise "Second Brain"** (für Führungskräfte, Berater, Projektmanager die hunderte Mails/Tag bekommen)
- **Privacy-First KI-Assistent** (Differenzierung: kein Cloud-LLM, alles lokal)
- **MCP-Ökosystem:** Kann mit jedem MCP-fähigen Assistenten genutzt werden (Claude, GPT via Bridge, lokale LLMs)
- **Open-Source Plattform** (Phase 16 geplant: Paketierung für andere)
