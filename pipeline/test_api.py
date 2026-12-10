"""Minimaler API-Test mit gespeichertem Token."""
import json, sys
from pathlib import Path
import httpx

p = Path.home() / "Einheiten PO Workspace" / "mail_token_cache.json"
d = json.loads(p.read_text())
token = d["auth_token"]
cookies = d.get("cookie_str", "")

headers = {"Authorization": token, "Cookie": cookies}

try:
    with httpx.Client(timeout=15.0) as client:
        # Nur 1 Mail holen als Test
        url = "https://outlook.office.com/api/v2.0/me/mailfolders/inbox/messages?$top=1&$select=Subject,ReceivedDateTime"
        resp = client.get(url, headers=headers)
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            data = resp.json()
            mails = data.get("value", [])
            if mails:
                print(f"Erste Mail: {mails[0].get('Subject', '?')}")
                print(f"Datum: {mails[0].get('ReceivedDateTime', '?')}")
            print(f"Erfolg! API funktioniert.")
        else:
            print(f"Fehler-Body: {resp.text[:300]}")
except Exception as e:
    print(f"Exception: {e}")
