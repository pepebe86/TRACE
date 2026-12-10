# TRACE – Entwicklungs-Roadmap zur Marktreife

## Methodik

Abgeleitet aus dem Delta zwischen:
- **IST:** TRACE Briefing (technischer Status 15.08.2026)
- **SOLL:** Zielgruppen-Anforderungsmatrix (Marktanalyse)

Drei Zielgruppen, drei Reifegrade. Priorisiert nach: (1) Blockern für zahlende Kunden, (2) Differenzierungswert, (3) Aufwand.

---

## Zielgruppe 1: Führungskräfte (Executives)

### Was schon da ist ✓
- Meeting-Prep via `trace_briefing(typ="meeting_prep")`
- Vergesslichkeits-Radar via `trace_forgotten`
- Beziehungsnetzwerk via `trace_network`
- Microsoft Graph API Integration (Mails, Kalender)
- 100% lokale Datenspeicherung

### Was fehlt → Entwicklungsbedarf

| # | Gap | Begründung | Aufwand | Priorität |
|---|-----|-----------|---------|-----------|
| E1 | **Menu-Bar App (Zero Terminal)** | Executives öffnen kein Terminal. Brauchen 1-Click-Zugang: Tray-Icon → Chat-Fenster oder Dashboard. | Hoch (Electron/Tauri App) | 🔴 Blocker |
| E2 | **Guided Onboarding / Setup-Wizard** | OAuth-Token holen, LLM-Server konfigurieren, erster Import – muss geführt sein, keine CLI-Steps. | Mittel | 🔴 Blocker |
| E3 | **SQLCipher (DB-Verschlüsselung)** | Compliance-Anforderung. Unverschlüsselte SQLite mit 82k Mails auf dem Rechner ist ein Dealbreaker für CISO-Freigabe. | Mittel (Migration + Performance-Test) | 🔴 Blocker |
| E4 | **Push-Notifications / Proaktive Alerts** | Executives wollen nicht aktiv fragen. System soll pushen: "Du hast seit 3 Wochen nicht auf X reagiert." | Mittel (macOS Notifications API) | 🟡 Hoch |
| E5 | **Natürlichsprachlicher Chat ohne MCP-Wissen** | User muss nicht wissen, dass es MCP-Tools gibt. Einfach fragen → Antwort. Eigener Chat-Layer nötig. | Mittel (lokales LLM + Tool-Router) | 🟡 Hoch |
| E6 | **Zusammenfassungs-Mails / Daily Digest** | Morgendliches Briefing als formatierte Mail oder Notification statt Chat-Interaktion. | Niedrig | 🟢 Nice-to-have |

---

## Zielgruppe 2: Middle Management (PO, Projektleiter)

### Was schon da ist ✓
- Passives Capture (Cron, Self-Healing, inkrementell)
- Themen-Radar via `trace_topics`
- Projekt-Health im Web-UI (API: `/api/analytics/project-health`)
- Inkrementelles Auto-Tagging (3 parallele Worker)
- Teams Token Interceptor
- OneNote Importer
- Bildbeschreibung via Vision-LLM
- REST-API (FastAPI)

### Was fehlt → Entwicklungsbedarf

| # | Gap | Begründung | Aufwand | Priorität |
|---|-----|-----------|---------|-----------|
| M1 | **Heatmap / Themen-Radar im UI produktreif machen** | Existiert als API-Endpoint, aber UI-Qualität muss "zeigbar" sein – kein Dev-Dashboard-Look. | Mittel (Frontend-Polish) | 🟡 Hoch |
| M2 | **Action Items / Follow-Up Extraktion** | Aus Mails und Meeting-Transcripts automatisch To-Dos extrahieren und tracken. Aktuell nicht implementiert. | Hoch (LLM-Prompt + neues Datenmodell) | 🟡 Hoch |
| M3 | **Projekt-Zuordnung automatisieren** | Aktuell wird `projekt` in Mails manuell/per Tag gesetzt. Für Projektleiter muss das automatisch laufen (Classifier). | Mittel (LLM-Prompt erweitern) | 🟡 Hoch |
| M4 | **Team-View (Multi-User light)** | Ein Projektleiter will nicht nur seinen Kontext, sondern den seines Teams sehen. Shared Context. | Hoch (Architektur-Entscheidung: getrennte DBs vs. merged) | 🟠 Mittel |
| M5 | **Export / Reporting** | Wöchentliche PDF/PPTX-Reports: "Status meiner 5 Projekte", "Stale Threads", "Risiko-Themen" | Mittel | 🟠 Mittel |
| M6 | **Kalender-Integration bidirektional** | Nicht nur lesen, sondern Follow-Up-Termine vorschlagen/anlegen. | Niedrig (Graph API write) | 🟢 Nice-to-have |

---

## Zielgruppe 3: Entwickler & Tech-Power-User

### Was schon da ist ✓
- 16 MCP-Tools (stdio/JSON-RPC) – vollständig
- Hybrid-Suche (FTS5 <5ms + VSS <500ms) – vollständig
- Admin-Panel & Query-Browser im UI
- Dual-DB Architektur
- Nomic 768-dim Embeddings
- HDBSCAN Clustering
- Entkoppelter lokaler LLM-Server

### Was fehlt → Entwicklungsbedarf

| # | Gap | Begründung | Aufwand | Priorität |
|---|-----|-----------|---------|-----------|
| D1 | **Installer / Package Manager** | `pip install trace-engine` oder Homebrew-Formula. Aktuell: manuelles Klonen + Konfiguration. | Mittel (PyPI-Paketierung + Setup-Script) | 🔴 Blocker |
| D2 | **Dokumentation (Developer Docs)** | API-Referenz, MCP-Tool-Doku, Architecture Decision Records, Getting Started Guide. | Mittel | 🔴 Blocker |
| D3 | **Plugin-System / Custom Connectors** | Devs wollen eigene Datenquellen anbinden (Slack, Jira, Confluence, GitHub). Braucht definierte Schnittstelle. | Hoch (Connector-Interface definieren) | 🟡 Hoch |
| D4 | **Docker / Container-Deployment** | Alternative zur nativen macOS-Installation. Ermöglicht Linux-Server, NAS, Homelab. | Mittel | 🟡 Hoch |
| D5 | **Konfiguration als YAML/TOML** | Aktuell: hartcodierte Pfade in Scripts. Muss eine zentrale `trace.toml` geben. | Niedrig | 🟡 Hoch |
| D6 | **Test-Suite & CI** | Für Open-Source-Beiträge und Stabilität: Unit-Tests, Integration-Tests, GitHub Actions. | Mittel | 🟠 Mittel |
| D7 | **Windows/Linux Support** | Aktuell nur macOS (LaunchAgent, lokale OneNote-DB). Plattformabstraktion nötig. | Hoch | 🟠 Mittel |

---

## Querschnitts-Themen (alle Zielgruppen)

| # | Thema | Status | Bedarf |
|---|-------|--------|--------|
| Q1 | **LLM-Austauschbarkeit** | Aktuell Qwen3 hardcoded | Konfigurierbar: Ollama, llama.cpp, OpenAI-API-kompatibel. Provider-Abstraction-Layer. |
| Q2 | **Tokenfluss Microsoft Graph** | Device Code Flow funktioniert | Für Produkt: Silent Auth + Auto-Refresh ohne User-Interaktion. Evtl. MSAL-Daemon. |
| Q3 | **Monitoring / Health-Check** | `trace_quality` existiert | Braucht Alerting: "Cron seit 3 Tagen nicht gelaufen", "Token abgelaufen", "DB korrupt". |
| Q4 | **Datenmigration / Backup** | Nicht vorhanden | Export/Import, Backup-Rotation, Restore-Prozess. |
| Q5 | **Lizenzierung & Telemetrie** | Nicht vorhanden | License-Key-Validierung (offline-fähig!), opt-in anonyme Usage-Stats. |
| Q6 | **Mehrsprachigkeit** | Deutsch-only (Tags, UI) | Englisch als zweite Sprache, LLM-Prompts parametrierbar. |

---

## Empfohlene Reihenfolge (Release-Phasen)

### Phase A – "Developer Preview" (Zielgruppe 3 zuerst)
**Ziel:** Erste zahlende Early Adopters aus der Tech-Community.

1. D1 – Installer (pip/brew)
2. D2 – Developer Docs
3. D5 – Zentrale Konfigurationsdatei
4. Q1 – LLM-Provider-Abstraktion
5. D4 – Docker-Support

**Ergebnis:** Devs können TRACE in 10 Minuten aufsetzen und mit ihrem bevorzugten LLM nutzen.

### Phase B – "Pro Edition" (Zielgruppe 2)
**Ziel:** Zahlende Prosumer / Manager mit Web-UI.

6. M1 – UI-Polish (Heatmap, Radar produktreif)
7. M2 – Action-Item-Extraktion
8. M3 – Auto-Projekt-Zuordnung
9. M5 – Export/Reporting
10. Q3 – Monitoring & Alerting

**Ergebnis:** Manager bekommen ein Dashboard, das sie ihrem Team zeigen können.

### Phase C – "Executive Edition" (Zielgruppe 1)
**Ziel:** Premium-Segment, höchster Preis.

11. E1 – Menu-Bar App
12. E2 – Setup-Wizard
13. E3 – SQLCipher-Verschlüsselung
14. E5 – Natürlichsprachlicher Chat-Layer
15. E4 – Push-Notifications
16. Q5 – Lizenzierung

**Ergebnis:** Ein Führungskraft installiert TRACE in 5 Minuten, chattet natürlichsprachlich, bekommt Alerts.

### Phase D – "Enterprise & Scale"
17. M4 – Team-View / Multi-User
18. D3 – Plugin-System
19. D7 – Windows/Linux
20. Q4 – Backup/Migration
21. Q6 – Mehrsprachigkeit

---

## Aufwandsschätzung (grob)

| Phase | Zeitraum (1 Person, fokussiert) | Kernlieferung |
|-------|-------------------------------|---------------|
| A | 3–4 Wochen | pip-Paket, Docs, Docker, Config |
| B | 4–6 Wochen | UI-Reife, Action Items, Reporting |
| C | 6–8 Wochen | Native App, Encryption, Chat-Layer |
| D | 8–12 Wochen | Multi-User, Plugins, Cross-Platform |

**Gesamt bis Vollprodukt:** ~6 Monate fokussierte Entwicklung.

---

## Zusammenfassung: Die 5 kritischsten Lücken

1. **Kein Installer** → Niemand außer dir kann TRACE aufsetzen
2. **Kein natürlichsprachlicher Chat-Layer** → Non-Devs brauchen MCP-Wissen
3. **Keine DB-Verschlüsselung** → Compliance-Blocker für Enterprise
4. **Keine Menu-Bar App** → Executives nutzen kein Terminal
5. **Keine Dokumentation** → Community kann nicht beitragen

Diese 5 Punkte zu lösen transformiert TRACE vom persönlichen Power-Tool zum verkaufbaren Produkt.
