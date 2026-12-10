# TRACE v1 (Beta)

Lokales Kontext- und Wissensmanagement-System (E-Mails, Kalender, Dokumente, Notizen) mit MCP-Server, Web-UI und lokaler Embedding-/Graph-Pipeline.

> **Hinweis zur Beta-Version:** Alle produktiven Datenbankinhalte wurden entfernt und durch fiktive Dummy-Daten (`Acme Tech GmbH`) ersetzt.

## Struktur

- `mcp-server/` – MCP-Server (`server.py`, `server_sse.py`) und Web-UI (`ui/app.py`)
- `pipeline/` – Python-Skripte für Datenimport, Tagging, Embeddings und Graph-Aufbau
- `data/` – SQLite-Datenbanken (`kontext.db`, `kontext_archiv.db`) und Tageskontext
- `scripts/seed_dummy_data.py` – Erzeugt frische Datenbanken mit fiktiven Demo-Daten
- `launchagents/` – Beispiel-Konfigurationen für macOS `launchd`

## Schnellstart

1. **Dummy-Datenbanken neu erzeugen (optional, bereits enthalten):**
   ```bash
   python3 scripts/seed_dummy_data.py
   ```

2. **Umgebungsvariablen konfigurieren:**
   ```bash
   cp pipeline/.env.example pipeline/.env
   ```

3. **MCP-Server starten:**
   ```bash
   cd mcp-server
   uv run server.py
   ```

4. **Web-UI starten:**
   ```bash
   cd mcp-server
   uv run ui/app.py
   ```
