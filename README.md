# TRACE v1 (Beta)

Local context and knowledge management system (emails, calendar, documents, notes) with an MCP server, web dashboard, and local embedding/graph pipeline.

> **Beta Notice:** All production database contents have been removed and replaced with fictional dummy data (`Acme Tech GmbH`: 350 emails, 50 documents, 24 calendar events, 10 contacts).

## Structure

- `mcp-server/` – MCP server (`server.py`, `server_sse.py`, 16 MCP tools) and web dashboard (`ui/app.py`, EN/DE toggle, English default)
- `pipeline/` – Python scripts for data ingestion, tagging, embeddings, and relationship graph generation
- `data/` – SQLite databases (`kontext.db`, `kontext_archiv.db` with FTS5) and daily context
- `scripts/seed_dummy_data.py` – Generates fresh databases with fictional demo data
- `launchagents/` – Example macOS `launchd` configurations

## Quick Start

1. **Regenerate dummy databases (optional, already included):**
   ```bash
   python3 scripts/seed_dummy_data.py
   ```

2. **Configure environment variables:**
   ```bash
   cp pipeline/.env.example pipeline/.env
   ```

3. **Start the MCP server:**
   ```bash
   cd mcp-server
   uv run server.py
   ```

4. **Start the Web Dashboard:**
   ```bash
   cd mcp-server
   uv run ui/app.py
   ```
   Open **http://localhost:8080** in your browser.
