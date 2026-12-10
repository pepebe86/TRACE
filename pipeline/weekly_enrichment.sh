#!/bin/bash
# ============================================================
# Wöchentliches Enrichment (läuft remote auf Mac Mini)
# ============================================================
# Embeddings, Bilder-Vision, Graph, Topics
# Wird per Launchd montags um 04:00 ausgeführt.
# Triggert die Verarbeitung auf dem Mac Mini via SSH.
# ============================================================

# Wochenend-Guard
DAY_OF_WEEK=$(date +%u)
if [ "$DAY_OF_WEEK" -ge 6 ]; then
    echo "$(date) – Wochenende, überspringe." >> "$HOME/KIRO/Kontexte/tageskontext/weekly_enrichment.log"
    exit 0
fi

REMOTE="peter-paulbinnewerg@192.168.178.56"
LOG="$HOME/KIRO/Kontexte/tageskontext/weekly_enrichment.log"

echo "$(date) – Triggere Weekly Enrichment auf Mac Mini..." > "$LOG"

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
LOG="$TRACE/data/tageskontext/weekly_enrichment.log"

echo "$(date) – Starte wöchentliches Enrichment..." > "$LOG"

# Prüfe LLM
LLM_CHECK=$(curl -s --connect-timeout 5 http://127.0.0.1:4711/v1/models 2>&1)
if ! echo "$LLM_CHECK" | grep -q "data"; then
    echo "$(date) – LLM-Server nicht erreichbar, Abbruch." >> "$LOG"
    exit 1
fi
echo "  → LLM-Server erreichbar" >> "$LOG"

cd "$PIPELINE"

# 1. Embeddings
echo "  → Embeddings erzeugen..." >> "$LOG"
$PYTHON build_embeddings.py >> "$LOG" 2>&1
echo "  → Embeddings fertig: $(date)" >> "$LOG"

# 2. Bilder beschreiben
echo "  → Neue Bilder beschreiben (Vision)..." >> "$LOG"
$PYTHON describe_images.py --workers 1 >> "$LOG" 2>&1
echo "  → Bilder-Vision fertig: $(date)" >> "$LOG"

# 3. Graph
echo "  → Relationship Graph updaten..." >> "$LOG"
$PYTHON build_graph.py >> "$LOG" 2>&1
echo "  → Graph fertig: $(date)" >> "$LOG"

# 4. Topics
echo "  → Topic Clusters berechnen..." >> "$LOG"
$PYTHON build_topics.py >> "$LOG" 2>&1
echo "  → Topics fertig: $(date)" >> "$LOG"

echo "$(date) – Enrichment komplett." >> "$LOG"
REMOTE_SCRIPT

# Lokales Log aktualisieren
ssh "$REMOTE" "cat ~/Documents/TRACE/data/tageskontext/weekly_enrichment.log" >> "$LOG" 2>/dev/null
echo "$(date) – Done." >> "$LOG"
