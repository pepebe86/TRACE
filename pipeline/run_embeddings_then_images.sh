#!/bin/bash
# Embeddings abwarten, dann Bilder beschreiben
DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON="$HOME/KIRO/mcp-servers/trace-server/.venv/bin/python3"

# Warte bis Embeddings fertig (Prozess läuft bereits)
echo "$(date) – Warte auf Embeddings-Prozess..."
while pgrep -f "build_embeddings.py" > /dev/null 2>&1; do
    sleep 30
done
echo "$(date) – Embeddings fertig, starte Bilder-Beschreibung..."

# Bilder beschreiben
$PYTHON -u "$DIR/describe_images.py" --workers 1
echo "$(date) – Bilder-Beschreibung fertig."
