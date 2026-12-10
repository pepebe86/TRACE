#!/bin/bash
# Warte auf Topics, dann tagge Dokumente, dann Embeddings nochmal
DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON="$HOME/KIRO/mcp-servers/trace-server/.venv/bin/python3"

echo "$(date) – Warte auf Topics..."
while pgrep -f "build_topics.py" > /dev/null 2>&1; do
    sleep 10
done
echo "$(date) – Topics fertig. Starte Dokument-Tagging (1.362 Docs)..."

$PYTHON -u "$DIR/tag_untagged_docs.py"
echo "$(date) – Dokument-Tagging fertig. Starte Embeddings (inkrementell)..."

$PYTHON -u "$DIR/build_embeddings.py"
echo "$(date) – Embeddings fertig. VACUUM..."

sqlite3 "$HOME/KIRO/Kontexte/kontext.db" "VACUUM;"
echo "$(date) – Alles fertig. Pipeline komplett."
