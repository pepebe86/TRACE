# TRACE UI

Web-Dashboard für die TRACE Kontext-Engine.

## Architektur

```
Browser (HTML/JS/CSS)
    ↓ HTTP (localhost:8080)
FastAPI Backend (Python)
    ↓ SQLite
kontext.db + kontext_archiv.db
```

## Starten

```bash
cd /Users/peter-paulbinnewerg/KIRO/mcp-servers/trace-server
.venv/bin/python ui/app.py
# → http://localhost:8080
```

## Bereiche

| Tab | Funktion |
|-----|----------|
| Dashboard | Universelle Suche, Kalender heute, Quick-Stats |
| Admin | DB-Status, Changelog, Indexierung, Fehler, Einträge verwalten |
| Auswertungen | Themen-Trends, Kommunikation Top-10, Aktivitäts-Heatmap |
| Doku | Architektur, Phasenplan, MCP-Tools Referenz |

## API-Endpoints

| Endpoint | Methode | Beschreibung |
|----------|---------|-------------|
| `/api/search` | GET | Volltextsuche (?q=keyword&limit=10) |
| `/api/stats` | GET | DB-Statistiken |
| `/api/calendar` | GET | Termine (?days=7) |
| `/api/persons` | GET | Top-Kontakte (?limit=10) |
| `/api/person/{name}` | GET | Personenprofil |
| `/api/mails` | GET | Mails (?sender=X&thema=Y&days=7) |
| `/api/images` | GET | Bilder suchen (?q=keyword) |
| `/api/changelog` | GET | Letzte Änderungen |
| `/api/admin/untagged` | GET | Einträge ohne Summary |
| `/api/charts/tags` | GET | Tag-Verteilung für Charts |
| `/api/charts/activity` | GET | Mail-Aktivität pro Tag |
| `/api/charts/top-senders` | GET | Top-10 Kommunikationspartner |

## Tech-Stack

- Backend: FastAPI (Python 3.12)
- Frontend: HTML + Vanilla JS + Chart.js
- Datenbank: SQLite (read-only)
- Charts: Chart.js 4.x (CDN)
- CSS: Minimal, custom (kein Framework)
