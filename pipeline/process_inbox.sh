#!/bin/bash
# ============================================================
# TRACE Inbox-Processor (läuft autonom auf dem Mac Mini)
# Robust Edition v2 – kein set -e, trap-Cleanup, Schritt-Timeouts
# ============================================================
# Prüft ob neue Daten in ~/Documents/TRACE/inbox/ liegen.
# Wenn ja: verarbeitet sie, schreibt in DB, räumt IMMER auf.
# Wird alle 5 Minuten per LaunchAgent (com.trace.inbox-processor) ausgeführt.
# ============================================================

TRACE="$HOME/Documents/TRACE"
INBOX="$TRACE/inbox"
PIPELINE="$TRACE/pipeline"
PYTHON="$TRACE/mcp-server/.venv/bin/python3"
LOG="$TRACE/data/tageskontext/inbox_processing.log"
LOCKFILE="$INBOX/.processing_lock"

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"; }

# --- run_step: führt einen Schritt mit hartem Timeout aus.
# Ein hängender/fehlschlagender Schritt blockiert NIE die Pipeline.
run_step() {
    local name="$1"; local timeout_s="$2"; shift 2
    log "  → $name"
    # Perl-basierter Timeout (macOS hat kein GNU 'timeout')
    perl -e 'my $t=shift; my $pid=fork; if($pid==0){exec @ARGV or exit 127;} local $SIG{ALRM}=sub{kill 9,$pid; exit 124}; alarm $t; waitpid($pid,0); exit($?>>8);' \
        "$timeout_s" "$@" >> "$LOG" 2>&1
    local rc=$?
    if [ $rc -eq 124 ]; then
        log "  ⚠️ $name TIMEOUT nach ${timeout_s}s – übersprungen"
    elif [ $rc -ne 0 ]; then
        log "  ⚠️ $name Exit $rc – übersprungen"
    fi
    return 0
}

# --- Nichts zu tun wenn kein mail_cache.json vorhanden
if [ ! -f "$INBOX/mail_cache.json" ]; then
    exit 0
fi

# --- Lock gegen parallele Ausführung (max 30 Min alt)
if [ -f "$LOCKFILE" ]; then
    LOCK_AGE=$(( $(date +%s) - $(stat -f %m "$LOCKFILE") ))
    if [ $LOCK_AGE -gt 1800 ]; then
        rm -f "$LOCKFILE"
    else
        exit 0
    fi
fi
touch "$LOCKFILE"

# --- Cleanup läuft IMMER, egal wie das Skript endet (trap)
cleanup() {
    rm -f "$INBOX/mail_cache.json" "$INBOX/calendar_cache.json" "$INBOX/teams_cache.json"
    rm -rf "$INBOX/attachments" "$INBOX/teams" "$INBOX/mails"
    rm -f "$LOCKFILE"
    log "– Verarbeitung abgeschlossen (Cleanup ausgeführt)."
}
trap cleanup EXIT

log ""
log "– Neue Daten erkannt, starte Verarbeitung..."
cd "$PIPELINE" || { log "  ⚠️ pipeline-Ordner fehlt"; exit 1; }

# 1. DB-Update (Mails + Kalender aus Caches)
run_step "build_kontext_db.py --update" 300 "$PYTHON" build_kontext_db.py --update

# 2. Attachments importieren
if [ -f "$INBOX/attachments/manifest.json" ]; then
    run_step "import_attachments_inbox.py" 300 "$PYTHON" import_attachments_inbox.py
fi

# 3. Teams importieren
if [ -f "$INBOX/teams_cache.json" ]; then
    run_step "import_teams_to_db.py" 180 "$PYTHON" import_teams_to_db.py
fi

# 4. OneNote – DEAKTIVIERT (macOS Popup-Problem, hing >600s)

# 5. Tagging + Embeddings (nur wenn LLM erreichbar)
LLM_CHECK=$(curl -s --connect-timeout 5 -H "Authorization: Bearer 5201" http://127.0.0.1:4711/v1/models 2>&1)
if echo "$LLM_CHECK" | grep -q "data"; then
    run_step "tag_mails_llm.py"      600 "$PYTHON" tag_mails_llm.py
    run_step "tag_untagged_docs.py"  600 "$PYTHON" tag_untagged_docs.py
    run_step "build_embeddings.py"   600 "$PYTHON" build_embeddings.py
else
    log "  → LLM nicht erreichbar, Tagging/Embeddings übersprungen"
fi

# 6. FTS5-Rebuild (Mails)
run_step "FTS5-Rebuild mails" 120 sqlite3 "$TRACE/data/kontext_archiv.db" \
    "INSERT INTO fts_mails(fts_mails) VALUES('rebuild');"

# trap cleanup() räumt jetzt auf
