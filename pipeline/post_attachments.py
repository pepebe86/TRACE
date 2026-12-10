#!/usr/bin/env python3
"""
Wartet bis der Attachment-Fetch fertig ist, dann:
1. describe_images.py – neue Bilder beschreiben (Vision)
2. build_embeddings.py – neue Dokumente embedden
3. tag_untagged_docs.py – neue Dokumente per LLM taggen
"""
import subprocess
import time
import os
from pathlib import Path

VENV_PYTHON = "/Users/peter-paulbinnewerg/KIRO/mcp-servers/trace-server/.venv/bin/python"
SCRIPTS_DIR = Path(__file__).parent

def is_running(script_name):
    result = subprocess.run(["pgrep", "-f", script_name], capture_output=True)
    return result.returncode == 0

print("⏳ Warte auf Abschluss von fetch_mail_attachments_nollm.py...")
while is_running("fetch_mail_attachments_nollm"):
    time.sleep(15)

print("\n✅ Attachment-Fetch abgeschlossen. Starte Nacharbeiten...\n")

# 1. Bilder beschreiben
print("=" * 50)
print("1️⃣ describe_images.py (Vision-Beschreibung)")
print("=" * 50)
subprocess.run([VENV_PYTHON, str(SCRIPTS_DIR / "describe_images.py")])

# 2. Embeddings
print("\n" + "=" * 50)
print("2️⃣ build_embeddings.py (inkrementell)")
print("=" * 50)
subprocess.run([VENV_PYTHON, str(SCRIPTS_DIR / "build_embeddings.py")])

# 3. LLM-Tagging für neue Dokumente
print("\n" + "=" * 50)
print("3️⃣ tag_untagged_docs.py (LLM-Tagging)")
print("=" * 50)
subprocess.run(["/usr/bin/python3", str(SCRIPTS_DIR / "tag_untagged_docs.py")])

print("\n🎉 Alle Nacharbeiten abgeschlossen!")
