#!/bin/bash
# ============================================================
# Täglicher Kontext-Update (Split-Architektur) – Robust Edition
# ============================================================
# DIESES MacBook: Sammelt Rohdaten (Mails, Kalender, Teams, OneNote)
# MAC MINI (192.168.178.56): Verarbeitet + speichert in DB
#
# Ablauf:
#   1. Lokal: Token refresh + Daten fetchen → JSON/Dateien (IMMER)
#   2. Lokale Zwischenspeicherung in STAGING_DIR
#   3. rsync: Staging → Mac Mini Inbox (wenn erreichbar)
#   4. Bei Erfolg: lokales Staging leeren
#   5. Falls Mac Mini nicht erreichbar: Daten bleiben lokal,
#      werden beim nächsten erfolgreichen Lauf übertragen
#
# Wird per Launchd täglich um 6:00 ausgeführt.
# NICHT am Wochenende (Sa/So).
# ============================================================

set -uo pipefail

# Wochenend-Guard: 6=Samstag, 7=Sonntag
DAY_OF_WEEK=$(date +%u)
if [ "$DAY_OF_WEEK" -ge 6 ]; then
    echo "$(date) – Wochenende, überspringe." >> "$HOME/KIRO/Kontexte/tageskontext/daily_kontext.log"
    exit 0
fi

DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON="/usr/bin/python3"
LOG="$HOME/KIRO/Kontexte/tageskontext/daily_kontext.log"
REMOTE="peter-paulbinnewerg@192.168.178.56"
REMOTE_TRACE="~/Documents/TRACE"
STAGING_DIR="$HOME/KIRO/Kontexte/tageskontext/.staging"

echo "$(date) – Starte täglichen Kontext-Update (Split-Modus)..." > "$LOG"

# ============================================================
# PHASE 1: Lokal sammeln (IMMER – unabhängig vom Mac Mini)
# ============================================================

# 1. Token refreshen
echo "  → Token refreshen..." >> "$LOG"
rm -f "$HOME/Einheiten PO Workspace/mail_token_cache.json"
if ! $PYTHON "$DIR/o365_token_manager.py" refresh >> "$LOG" 2>&1; then
    echo "$(date) – ❌ Token-Refresh fehlgeschlagen, Abbruch." >> "$LOG"
    osascript -e 'display notification "Token-Refresh fehlgeschlagen!" with title "TRACE" sound name "Basso"' 2>/dev/null || true
    exit 1
fi

# 2. Mails seit letztem Lauf holen
echo "  → Mails fetchen..." >> "$LOG"
LAST_RUN_FILE="$HOME/KIRO/Kontexte/tageskontext/.last_daily_run"
if [ -f "$LAST_RUN_FILE" ]; then
    DAYS_SINCE=$(( ( $(date +%s) - $(stat -f %m "$LAST_RUN_FILE") ) / 86400 + 1 ))
    if [ $DAYS_SINCE -lt 3 ]; then DAYS_SINCE=3; fi
    if [ $DAYS_SINCE -gt 60 ]; then DAYS_SINCE=60; fi
else
    DAYS_SINCE=3
fi
echo "    (hole Mails der letzten $DAYS_SINCE Tage)" >> "$LOG"
$PYTHON "$DIR/fetch_recent.py" --days $DAYS_SINCE >> "$LOG" 2>&1

# 3. Kalender holen
echo "  → Kalender fetchen..." >> "$LOG"
$PYTHON "$DIR/fetch_calendar.py" >> "$LOG" 2>&1

# 4. Teams-Chats holen
echo "  → Teams-Chats fetchen..." >> "$LOG"
$PYTHON "$DIR/fetch_teams_chats.py" --full --limit 50 >> "$LOG" 2>&1

# 5. Mail-Attachments sammeln (nur Download, kein DB-Write)
echo "  → Mail-Attachments sammeln (letzte $DAYS_SINCE Tage)..." >> "$LOG"
SINCE_DATE=$(date -v-${DAYS_SINCE}d +%Y-%m-%dT00:00:00Z)
$PYTHON "$DIR/collect_mail_attachments.py" --since "$SINCE_DATE" >> "$LOG" 2>&1 || true

echo "  ✅ Phase 1 abgeschlossen (Daten lokal gesammelt)" >> "$LOG"

# ============================================================
# PHASE 2: In lokales Staging kopieren (akkumuliert)
# ============================================================
echo "  → Staging aktualisieren..." >> "$LOG"
mkdir -p "$STAGING_DIR/teams" "$STAGING_DIR/mails" "$STAGING_DIR/attachments"

# JSON-Caches kopieren (immer überschreiben mit neuester Version)
cp -f "$HOME/KIRO/mail_cache.json" "$STAGING_DIR/" 2>/dev/null || true
cp -f "$HOME/KIRO/calendar_cache.json" "$STAGING_DIR/" 2>/dev/null || true
cp -f "$HOME/KIRO/teams_cache.json" "$STAGING_DIR/" 2>/dev/null || true

# Teams-Daten (akkumulieren)
if [ -d "$HOME/KIRO/Kontexte/tageskontext/teams" ]; then
    rsync -a --exclude '.DS_Store' \
        "$HOME/KIRO/Kontexte/tageskontext/teams/" \
        "$STAGING_DIR/teams/" 2>> "$LOG"
fi

# Mail-Rohdaten (akkumulieren)
if [ -d "$HOME/KIRO/Kontexte/tageskontext/mails" ]; then
    rsync -a --exclude '.DS_Store' \
        "$HOME/KIRO/Kontexte/tageskontext/mails/" \
        "$STAGING_DIR/mails/" 2>> "$LOG"
fi

# Attachments (akkumulieren)
if [ -d "$HOME/KIRO/Kontexte/tageskontext/attachments_inbox" ]; then
    rsync -a --exclude '.DS_Store' \
        "$HOME/KIRO/Kontexte/tageskontext/attachments_inbox/" \
        "$STAGING_DIR/attachments/" 2>> "$LOG"
fi

echo "  ✅ Staging bereit" >> "$LOG"

# ============================================================
# PHASE 3: Zum Mac Mini synchen (mit Retry)
# ============================================================
SYNC_OK=false
MAX_RETRIES=3
RETRY_WAIT=60  # Sekunden zwischen Retries

for attempt in $(seq 1 $MAX_RETRIES); do
    echo "  → Sync-Versuch $attempt/$MAX_RETRIES..." >> "$LOG"

    if ! ssh -o ConnectTimeout=10 -o ServerAliveInterval=5 "$REMOTE" "echo ok" &>/dev/null; then
        echo "    ⚠️  Mac Mini nicht erreichbar (Versuch $attempt)" >> "$LOG"
        if [ $attempt -lt $MAX_RETRIES ]; then
            sleep $RETRY_WAIT
        fi
        continue
    fi

    # Mac Mini erreichbar → Sync starten
    echo "    → Mac Mini erreichbar, starte Sync..." >> "$LOG"

    SYNC_FAILED=false

    # JSON-Caches
    rsync -az \
        "$STAGING_DIR/mail_cache.json" \
        "$STAGING_DIR/calendar_cache.json" \
        "$STAGING_DIR/teams_cache.json" \
        "$REMOTE:$REMOTE_TRACE/inbox/" 2>> "$LOG" || SYNC_FAILED=true

    # Teams-Daten
    if [ -d "$STAGING_DIR/teams" ] && [ "$(ls -A "$STAGING_DIR/teams" 2>/dev/null)" ]; then
        rsync -az --exclude '.DS_Store' \
            "$STAGING_DIR/teams/" \
            "$REMOTE:$REMOTE_TRACE/inbox/teams/" 2>> "$LOG" || SYNC_FAILED=true
    fi

    # Mails
    if [ -d "$STAGING_DIR/mails" ] && [ "$(ls -A "$STAGING_DIR/mails" 2>/dev/null)" ]; then
        rsync -az --exclude '.DS_Store' \
            "$STAGING_DIR/mails/" \
            "$REMOTE:$REMOTE_TRACE/inbox/mails/" 2>> "$LOG" || SYNC_FAILED=true
    fi

    # Attachments
    if [ -d "$STAGING_DIR/attachments" ] && [ "$(ls -A "$STAGING_DIR/attachments" 2>/dev/null)" ]; then
        rsync -az --exclude '.DS_Store' \
            "$STAGING_DIR/attachments/" \
            "$REMOTE:$REMOTE_TRACE/inbox/attachments/" 2>> "$LOG" || SYNC_FAILED=true
    fi

    if [ "$SYNC_FAILED" = true ]; then
        echo "    ⚠️  Sync teilweise fehlgeschlagen (Versuch $attempt)" >> "$LOG"
        if [ $attempt -lt $MAX_RETRIES ]; then
            sleep $RETRY_WAIT
        fi
        continue
    fi

    SYNC_OK=true
    echo "    ✅ Sync erfolgreich" >> "$LOG"
    break
done

# ============================================================
# PHASE 4: Aufräumen + Status
# ============================================================
if [ "$SYNC_OK" = true ]; then
    # Staging leeren (Daten sind sicher auf dem Mac Mini)
    rm -rf "$STAGING_DIR"
    echo "  → Staging geleert" >> "$LOG"
    echo "$(date) – ✅ Sammlung + Übergabe abgeschlossen. Mac Mini verarbeitet autonom." >> "$LOG"
    touch "$HOME/KIRO/Kontexte/tageskontext/.last_daily_run"
else
    # Daten bleiben im Staging für den nächsten Versuch
    STAGING_SIZE=$(du -sh "$STAGING_DIR" 2>/dev/null | cut -f1)
    echo "$(date) – ⚠️  Mac Mini nach $MAX_RETRIES Versuchen nicht erreichbar." >> "$LOG"
    echo "  → Daten bleiben lokal im Staging ($STAGING_SIZE)." >> "$LOG"
    echo "  → Werden beim nächsten erfolgreichen Lauf übertragen." >> "$LOG"
    # Trotzdem .last_daily_run setzen (Fetch war erfolgreich)
    touch "$HOME/KIRO/Kontexte/tageskontext/.last_daily_run"
    # macOS-Notification
    osascript -e 'display notification "Mac Mini nicht erreichbar – Daten warten lokal." with title "TRACE ⚠️" sound name "Basso"' 2>/dev/null || true
fi
