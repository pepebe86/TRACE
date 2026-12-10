# TRACE MCP-Server

**T**otal **R**ecall **A**nd **C**ontext **E**ngine – persönliche Wissens-Datenbank als MCP-Tools.

## Was es tut

Stellt Zugriff auf 21.000+ Mails, 8.000+ Dokumente, 4.700+ Kontakte und Kalender
als saubere MCP-Tools bereit. Kiro nutzt diese Tools statt roher sqlite3-Befehle.

## Tools

| Tool | Funktion |
|------|----------|
| `trace_search(query)` | FTS5-Volltextsuche über Mails + Dokumente |
| `trace_person(name)` | Personenprofil (Kontakte, Mails, Dokumente, Termine) |
| `trace_document(keyword)` | Dokumente nach Thema suchen (mit optionalem Volltext) |
| `trace_mail(sender, thema, zeitraum_tage)` | Mails filtern |
| `trace_calendar(tage_voraus, tage_zurueck)` | Kalender-Termine |
| `trace_stats()` | DB-Statistiken |

## Installation

### 1. Abhängigkeiten (bereits installiert)
```bash
cd /Users/peter-paulbinnewerg/KIRO/mcp-servers/trace-server
~/.local/bin/uv add "mcp[cli]" pydantic-settings
```

### 2. MCP-Konfiguration in Kiro
In `.kiro/settings/mcp.json`:

```json
{
  "mcpServers": {
    "trace": {
      "command": "/Users/peter-paulbinnewerg/KIRO/mcp-servers/trace-server/run.sh",
      "args": [],
      "disabled": false,
      "autoApprove": ["trace_search", "trace_person", "trace_document", "trace_mail", "trace_calendar", "trace_stats"]
    }
  }
}
```

### 3. Testen
```bash
echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"1.0"}}}' | ./run.sh
```

## Datenbanken

- **kontext.db** (~60 MB): Summaries, Tags, Kontakte, Kalender
- **kontext_archiv.db** (~220 MB): Volle Texte + FTS5-Index

Pfad: `/Users/peter-paulbinnewerg/KIRO/Kontexte/`

## Beispiel-Nutzung (im Chat)

- "Was weiß du über Rene Schneider?" → `trace_person("Rene Schneider")`
- "Suche alles zum Thema Entflechtung" → `trace_search("Entflechtung")`
- "Was hat Lars letzte Woche geschrieben?" → `trace_mail(sender="Lars", zeitraum_tage=7)`
- "Was steht heute im Kalender?" → `trace_calendar(tage_voraus=1)`
