#!/bin/bash
# ============================================================
# TRACE Inbox-Processor (läuft autonom auf dem Mac Mini)
# ============================================================
# Prüft ob neue Daten in ~/Documents/TRACE/inbox/ liegen.
# Wenn ja: verarbeitet sie, schreibt in DB, räumt auf.
# Wird alle 5 Minuten per LaunchAgent ausgeführt.
# ============================================================

set -e

TRACE="$HOME/Documents/TRACE"
INBOX="$TRACE/inbox"
PIPELINE="$TRACE/pipeline"
PYTHON="$TRACE/mcp-server/.venv/bin/python3"
LOG="$TRACE/data/tageskontext/inbox_processing.log"
LOCKFILE="$TRACE/inbox/.processing_lock"

# Nichts zu tun wenn kein mail_cache.json vorhanden
if [ ! -f "$INBOX/mail_cache.json" ]; then
    exit 0
fi

# Schutz gegen parallele Ausführung
if [ -f "$LOCKFILE" ]; then
    LOCK_AGE=$(( $(date +%s) - $(stat -f %m "$LOCKFILE") ))
    if [ $LOCK_AGE -gt 1800 ]; then
        rm -f "$LOCKFILE"
    else
        exit 0
    fi
fi
touch "$LOCKFILE"

echo "" >> "$LOG"
echo "$(date) – Neue Daten erkannt, starte Verarbeitung..." >> "$LOG"

cd "$PIPELINE"

# 1. DB-Update (Mails + Kalender aus Caches)
echo "  → build_kontext_db.py --update" >> "$LOG"
$PYTHON build_kontext_db.py --update >> "$LOG" 2>&1

# 2. Attachments importieren
if [ -f "$INBOX/attachments/manifest.json" ]; then
    echo "  → import_attachments_inbox.py" >> "$LOG"
    $PYTHON import_attachments_inbox.py >> "$LOG" 2>&1 || true
fi

# 3. Teams importieren
if [ -f "$INBOX/teams_cache.json" ]; then
    echo "  → import_teams_to_db.py" >> "$LOG"
    $PYTHON import_teams_to_db.py >> "$LOG" 2>&1 || true
fi

# 4. OneNote importieren
echo "  → import_onenote_local.py" >> "$LOG"
$PYTHON import_onenote_local.py >> "$LOG" 2>&1 || true

# 5. Tagging per LLM (falls erreichbar)
LLM_CHECK=$(curl -s --connect-timeout 5 http://localhost:10242/v1/models 2>&1)
if echo "$LLM_CHECK" | grep -q "data"; then
    echo "  → tag_mails_llm.py" >> "$LOG"
    $PYTHON tag_mails_llm.py >> "$LOG" 2>&1 || true
    echo "  → tag_untagged_docs.py" >> "$LOG"
    $PYTHON tag_untagged_docs.py >> "$LOG" 2>&1 || true
else
    echo "  → LLM nicht erreichbar, Tagging übersprungen" >> "$LOG"
fi

# 5b. Embeddings (nur wenn LLM erreichbar war und neue Tags erzeugt wurden)
if echo "$LLM_CHECK" | grep -q "data"; then
    echo "  → build_embeddings.py" >> "$LOG"
    $PYTHON build_embeddings.py >> "$LOG" 2>&1 || true
fi

# 6. FTS5-Rebuild
echo "  → FTS5-Rebuild" >> "$LOG"
sqlite3 "$TRACE/data/kontext_archiv.db" "INSERT INTO fts_mails(fts_mails) VALUES('rebuild');" 2>> "$LOG" || true

# 7. Aufräumen: verarbeitete Inbox-Dateien entfernen
rm -f "$INBOX/mail_cache.json"
rm -f "$INBOX/calendar_cache.json"
rm -f "$INBOX/teams_cache.json"
rm -rf "$INBOX/attachments"
rm -rf "$INBOX/teams"
rm -rf "$INBOX/mails"

echo "$(date) – Verarbeitung abgeschlossen." >> "$LOG"

# Lock freigeben
rm -f "$LOCKFILE"
