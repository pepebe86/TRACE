#!/usr/bin/env python3
"""Wrapper für process_inbox.sh – umgeht macOS LaunchAgent Permission-Problem."""
import subprocess, sys, os
from pathlib import Path

TRACE = Path.home() / "Documents" / "TRACE"
SCRIPT = TRACE / "pipeline" / "process_inbox.sh"
LOG = TRACE / "data" / "tageskontext" / "inbox_processing.log"

def main():
    # Prüfe ob Inbox Daten hat
    inbox = TRACE / "inbox" / "mail_cache.json"
    if not inbox.exists():
        sys.exit(0)  # Nichts zu tun

    # Prüfe Lock
    lock = TRACE / "inbox" / ".processing_lock"
    if lock.exists():
        import time
        age = time.time() - lock.stat().st_mtime
        if age < 1800:  # <30 Min alt
            sys.exit(0)
        lock.unlink()  # Alter Lock, entfernen

    # Skript als subprocess ausführen
    result = subprocess.run(
        ["/bin/bash", str(SCRIPT)],
        cwd=str(TRACE / "pipeline"),
        capture_output=False,
        timeout=600,  # Max 10 Min
    )
    sys.exit(result.returncode)

if __name__ == "__main__":
    main()
