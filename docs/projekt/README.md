# TRACE (Total Recall And Context Engine)

Persönliche Wissens-Datenbank die automatisch Kontext aus Mails, Dokumenten, Kontakten, Kalender und kaufmännischen Systemen sammelt.

- **Status:** aktiv, alle 15 Phasen abgeschlossen, nur noch Phase 16 (Open-Source) offen
- **Tech-Stack:** Python 3.12, SQLite + FTS5 + sqlite-vss, MCP-Server, asyncio/httpx, FastAPI, HTML/JS, sentence-transformers
- **LLM:** Qwen3-VL-8B (Vision), qwen3-coder-30b-a3b-instruct-mlx (Text + Labels)
- **Embedding:** nomic-embed-text-v1.5 (768 Dim, lokal + remote), sentence-transformers als Fallback
- **Letzte Aktivität:** 17.08.2026

## Komponenten

| Komponente | Pfad | Status |
|-----------|------|--------|
| Haupt-DB | `Kontexte/kontext.db` (1.2 GB nach Embedding-Rebuild) | ✅ |
| Archiv-DB | `Kontexte/kontext_archiv.db` (1.1 GB) | ✅ |
| Bilder | `Kontexte/bilder/` (nach Bereinigung: EMF/WMF gelöscht, 3.179 Duplikate entfernt) | ✅ |
| MCP-Server (16 Tools) | `mcp-servers/trace-server/` | ✅ |
| TRACE UI | FastAPI + HTML/JS Frontend (7 Tabs) | ✅ |
| Dokument-Indexer | `mcp-servers/outlook-server/index_dokumente_fast.py` | ✅ |
| Mail-Attachment-Indexer | `mcp-servers/outlook-server/fetch_mail_attachments.py` | ✅ |
| Outlook Token-Manager | `mcp-servers/outlook-server/o365_token_manager.py` | ✅ |
| Daily Cron (Self-Healing) | `mcp-servers/outlook-server/daily_kontext.sh` | ✅ |
| Weekly Enrichment Cron | Mo 04:00 (Embeddings + Vision + Graph + Topics) | ✅ |
| kontext-update Agent | Hook + Agent | ✅ |
| Sparring-Agent | 22 Personas, moderiertes Experten-Panel | ✅ |
| Coaching-Agent | Persönliche Themen (Stress, Konflikte, Elternschaft) | ✅ |
| Reverse-VNC-Tunnel | LaunchAgent | ✅ |
| TRACE UI LaunchAgent | Systemstart (unabhängig von Kiro) | ✅ |

## MCP-Tools (16)

`trace_search`, `trace_person`, `trace_document`, `trace_mail`, `trace_calendar`, `trace_stats`, `trace_project`, `trace_image`, `trace_semantic`, `trace_ask`, `trace_network`, `trace_timeline`, `trace_briefing`, `trace_forgotten`, `trace_topics`, `trace_quality`

## TRACE UI Features

- Glass Dark Theme, Brain-Circuit Hintergrund (45% Overlay, 3px blur – Gehirn sichtbar)
- SVG-Icons durchgehend (keine Emojis)
- 7 Tabs: Start (3x2 Grid), Suche, Pipeline, Quellen, Qualität, Auswertungen, Doku
- Sub-Tab-Navigation (sticky Header-Menüs) pro Seite
- LLM-Server Management: Health-Check, Netzwerk-Scan (ARP-basiert, netzwerkagnostisch), Konfiguration
- Pipeline-Steuerung: 5 Stufen-Karten (SVG-Icons, Modell-Erkennung), Start/Stop
- RAG-Suche (Checkbox "LLM nutzen, falls verfügbar") mit Fallback-Chain
- Attention Heatmap klickbar (Drill-Down auf Mails/Docs)
- Doku: "Über TRACE" + Architektur-Bilder + 16 MCP-Tools + Automatisierungs-Tabelle
- UseCases-Dokumentation (7 Accordions: Sparring, Meeting-Prep, Timeline, Forgotten, Person, Semantic, Transfer)
- Dynamische Zahlen in der Doku-Sektion (aus /api/stats)
- Auswertungen: Themen-Radar, Attention Heatmap, Projekt-Health, Offene Fäden, Beziehungsnetzwerk (vis.js)
- Datenqualitäts-Dashboard (zeigt nur verarbeitbare Einträge, Fakten-Erklärung)

## Datenbestand (17.08.2026)

- 82.358 Mails gesamt (79.484 + 2.873 via Cron)
- 16.444 Dokumente (inkl. 1.154 OneNote mit vollem Text)
- 8.800 Bilder beschrieben
- 104.590 Embeddings (Rebuild mit reicherem Input: Subject + Summary + Tags + Fakten + Personen)
- 4.763 Kontakte
- 134 Termine
- 32.468 Graph-Kanten
- 377 Topic-Cluster
- Haupt-DB: 1.2 GB (nach Embedding-Rebuild + VACUUM)
- Archiv-DB: 1.1 GB
- Performance: Alle Queries <50ms

## Suche & Retrieval

- **Hybrid-Fusion:** FTS5 + Embedding + Reciprocal Rank Fusion + Zeitgewichtung
- **Zeitgewichtung:** 70% Semantik + 30% Aktualität (neuere Ergebnisse bevorzugt)
- **Embedding-Input:** Subject + Summary + Tags + Fakten + Personen (statt nur Summary)
- **Performance:** Suchanfragen unter 50ms

## Phasen-Status

| Phase | Thema | Status |
|-------|-------|--------|
| 1 | Mail-Import | ✅ |
| 2 | Dokument-Indexierung | ✅ |
| 3 | MCP-Server | ✅ |
| 4 | DB bereinigen | ✅ |
| 5 | Vision-Beschreibung (8.800 Bilder) | ✅ |
| 6 | Embedding-Vektoren (104.590, nomic-v1.5) | ✅ |
| 7 | Automatisierung & Wartung | ✅ |
| 8 | TRACE UI | ✅ |
| 9 | Semantische Suche & RAG | ✅ |
| 10 | Relationship Graph (32.468 Kanten) | ✅ |
| 11 | Proaktive Intelligenz (trace_briefing) | ✅ |
| 12 | Zeitreise / Kontext-Replay (trace_timeline) | ✅ |
| 13 | Topic Modeling (377 Cluster, LLM-Labels) | ✅ |
| 14 | Vergesslichkeits-Schutz (trace_forgotten) | ✅ |
| 15 | Qualitäts-Dashboard (trace_quality, UI-Bars) | ✅ |
| 16 | Open-Source-Paketierung | ⏳ |

## Automatisierung

- Daily Cron: Mails + Kalender + Teams + OneNote + Attachments + Tagging + FTS5 (MAX_PER_RUN Docs: 2000)
- Weekly Enrichment Cron (Mo 04:00): Embeddings + Vision + Graph + Topics
- Weekly Dokumente: Montag 03:00 (statt Sonntag)
- Wochenend-Guard für alle Crons (Sa/So keine Ausführung)
- Crons mit Self-Healing + 60-Tage-Nachholregel
- Token-Refresh automatisiert
- kontext-update Agent + Hook
- TRACE UI als LaunchAgent (Systemstart)
- OneNote-Import: rohtext auf 5000 Zeichen erweitert

## Modell-Benchmark (M5 Max MacBook Pro)

- Schnellstes: qwen2.5-coder-14b (5.0s), qwen3-coder-30b-a3b (5.2s, 25 tok/s)
- MoE-Modelle deutlich schneller als Dense
- Für Produktion: qwen3-coder-30b-a3b konfiguriert (bester Allrounder)

## Demo (18.08.2026, 11:00 – Fred Weber-Liel) → ✅ Erfolg

- Termin: "Fred, Paul und KIRO"
- Format: Reine Live-Demo, keine Slides
- Demo-Leitfaden: `.ME/projects/trace/demo-leitfaden-fred-2026-08-18.md`
- **Ergebnis:** Fred sehr beeindruckt, technisch interessiert (viele Deep-Dive-Fragen zur Architektur/Logik)
- **Vergleich Obsidian:** TRACE leichtgewichtiger + intuitiver, insb. wegen Semantik + technologieagnostischem Ansatz
- **Zahlungsbereitschaft:** Ja, grundsätzlich vorhanden. Startet mit Free-Tier (Vertrauensaufbau)
- **Nächster Schritt:** TRACE auf Mac Mini deployen → Fred als ersten Pilot-User aufsetzen
