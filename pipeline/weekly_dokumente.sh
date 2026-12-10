#!/bin/bash
# ============================================================
# Wöchentliches Dokument-Indexing (läuft remote auf Mac Mini)
# ============================================================
# Indexiert neue/geänderte Dateien. Läuft komplett auf dem Mac Mini.
# Wird per Launchd montags um 03:00 ausgeführt.
# ============================================================

# Wochenend-Guard
DAY_OF_WEEK=$(date +%u)
if [ "$DAY_OF_WEEK" -ge 6 ]; then
    echo "$(date) – Wochenende, überspringe." >> "$HOME/KIRO/Kontexte/tageskontext/weekly_dokumente.log"
    exit 0
fi

REMOTE="peter-paulbinnewerg@192.168.178.56"
LOG="$HOME/KIRO/Kontexte/tageskontext/weekly_dokumente.log"

echo "$(date) – Triggere Weekly Dokumente auf Mac Mini..." > "$LOG"

# Prüfe Erreichbarkeit
if ! ssh -o ConnectTimeout=5 "$REMOTE" "echo ok" &>/dev/null; then
    echo "$(date) – ⚠️  Mac Mini nicht erreichbar, Abbruch." >> "$LOG"
    exit 1
fi

ssh "$REMOTE" bash -s << 'REMOTE_SCRIPT'
set -e
TRACE="$HOME/Documents/TRACE"
PIPELINE="$TRACE/pipeline"
PYTHON="$TRACE/mcp-server/.venv/bin/python3"
LOG="$TRACE/data/tageskontext/weekly_dokumente.log"

echo "$(date) – Starte wöchentliches Dokument-Indexing..." > "$LOG"

# Prüfe LLM
LLM_CHECK=$(curl -s --connect-timeout 5 http://127.0.0.1:4711/v1/models 2>&1)
if [ $? -ne 0 ]; then
    echo "$(date) – LLM-Server nicht erreichbar, Abbruch." >> "$LOG"
    exit 1
fi
echo "  → LLM-Server erreichbar" >> "$LOG"

cd "$PIPELINE"

# Dokumente indexieren
echo "  → Indexiere neue Dokumente..." >> "$LOG"
$PYTHON index_dokumente_fast.py --workers 2 >> "$LOG" 2>&1

# FTS5-Rebuild
echo "  → FTS5-Rebuild..." >> "$LOG"
sqlite3 "$TRACE/data/kontext_archiv.db" "INSERT INTO fts_dokumente(fts_dokumente) VALUES('rebuild');" 2>> "$LOG"
sqlite3 "$TRACE/data/kontext.db" "ANALYZE;" 2>> "$LOG"

echo "$(date) – Fertig." >> "$LOG"
REMOTE_SCRIPT

# Lokales Log
ssh "$REMOTE" "cat ~/Documents/TRACE/data/tageskontext/weekly_dokumente.log" >> "$LOG" 2>/dev/null
echo "$(date) – Done." >> "$LOG"
