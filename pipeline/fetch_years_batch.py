#!/usr/bin/env python3
"""Holt Mails für mehrere Jahre sequentiell mit Token-Refresh dazwischen."""
import subprocess
import sys
import time
from pathlib import Path

PYTHON = "/usr/bin/python3"
SCRIPT = str(Path(__file__).parent / "fetch_year.py")
TOKEN_MGR = str(Path(__file__).parent / "o365_token_manager.py")

years = [2021, 2020, 2019]

for year in years:
    print(f"\n{'='*50}")
    print(f"📅 Starte Jahr {year}...")
    print(f"{'='*50}")
    
    # Token refreshen
    subprocess.run([PYTHON, "-c", """
import asyncio, sys
sys.path.insert(0, '/Users/peter-paulbinnewerg/KIRO/mcp-servers/outlook-server')
from o365_token_manager import get_token
async def r():
    t, c = await get_token(headless=True)
    print(f'Token OK')
asyncio.run(r())
"""], timeout=60)
    
    # Jahr fetchen
    result = subprocess.run([PYTHON, SCRIPT, str(year)], timeout=600)
    
    if result.returncode != 0:
        print(f"⚠️ Jahr {year} fehlgeschlagen, überspringe...")
    
    time.sleep(5)

print(f"\n🎉 Alle Jahre fertig!")

# Attachments für den gesamten Zeitraum holen
print(f"\n{'='*50}")
print(f"📎 Hole Attachments (seit 2019-01-01)...")
print(f"{'='*50}")
subprocess.run([PYTHON, "-c", """
import asyncio, sys
sys.path.insert(0, '/Users/peter-paulbinnewerg/KIRO/mcp-servers/outlook-server')
from o365_token_manager import get_token
async def r():
    t, c = await get_token(headless=True)
    print('Token OK')
asyncio.run(r())
"""], timeout=60)

subprocess.run([PYTHON, str(Path(__file__).parent / "fetch_mail_attachments_nollm.py"),
                "--since", "2019-01-01T00:00:00Z"], timeout=3600)

print(f"\n🎉 Alle Jahre + Attachments fertig!")
