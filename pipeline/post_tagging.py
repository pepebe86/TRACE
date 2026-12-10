#!/usr/bin/env python3
"""
Wartet bis das Sent-Mail-Tagging fertig ist, dann:
1. Embeddings inkrementell
2. Graph-Rebuild
3. Topic-Rebuild
"""
import sqlite3
import time
import subprocess
import sys
from pathlib import Path

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
VENV_PYTHON = "/Users/peter-paulbinnewerg/KIRO/mcp-servers/trace-server/.venv/bin/python"
SCRIPTS_DIR = Path(__file__).parent


def untagged_count():
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    count = conn.execute(
        "SELECT COUNT(*) FROM mails WHERE sender_name = 'Peter-Paul Binnewerg' AND summary IS NULL"
    ).fetchone()[0]
    conn.close()
    return count


print("⏳ Warte auf Tagging-Abschluss...")
while True:
    remaining = untagged_count()
    if remaining == 0:
        break
    print(f"   Noch {remaining} offen...", end="\r")
    time.sleep(30)

print("\n✅ Tagging abgeschlossen. Starte Nacharbeiten...")

# 1. Embeddings
print("\n1️⃣ Embeddings (inkrementell)...")
result = subprocess.run([VENV_PYTHON, str(SCRIPTS_DIR / "build_embeddings.py")],
                       capture_output=True, text=True, timeout=600)
print(result.stdout[-200:] if result.stdout else result.stderr[-200:])

# 2. Graph
print("\n2️⃣ Graph-Rebuild...")
result = subprocess.run([VENV_PYTHON, str(SCRIPTS_DIR / "build_graph.py"), "--rebuild"],
                       capture_output=True, text=True, timeout=120)
print(result.stdout[-200:] if result.stdout else result.stderr[-200:])

# 3. Topics
print("\n3️⃣ Topic-Rebuild...")
result = subprocess.run([VENV_PYTHON, str(SCRIPTS_DIR / "build_topics.py")],
                       capture_output=True, text=True, timeout=600)
print(result.stdout[-200:] if result.stdout else result.stderr[-200:])

print("\n🎉 Alle Nacharbeiten abgeschlossen!")
