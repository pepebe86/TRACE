"""Sendet eine Antwort auf eine Mail via REST API v2.
Aufruf: python3 reply_mail.py <payload_file.json>

Payload-Format:
{
  "item_id": {"Id": "...", "ChangeKey": "..."},
  "body": "<html body>"
}
"""
import json, sys
from pathlib import Path
from datetime import datetime
import httpx

WORKSPACE_DIR = Path.home() / "Einheiten PO Workspace"
TOKEN_CACHE_PATH = WORKSPACE_DIR / "mail_token_cache.json"
SCRIPT_DIR = Path(__file__).parent


def get_auth():
    """Token und Cookies aus Cache laden."""
    if not TOKEN_CACHE_PATH.exists():
        print(json.dumps({"error": "Kein Token-Cache vorhanden"}))
        sys.exit(1)
    d = json.loads(TOKEN_CACHE_PATH.read_text())
    ts = datetime.fromisoformat(d.get("timestamp", ""))
    age = datetime.now() - ts
    if age.total_seconds() > 3300:
        print(json.dumps({"error": "Token abgelaufen. Bitte Mails neu laden."}))
        sys.exit(1)
    return d["auth_token"], d.get("cookie_str", "")


if len(sys.argv) < 2:
    print(json.dumps({"error": "Usage: reply_mail.py <payload_file.json>"}))
    sys.exit(1)

# Payload aus Datei lesen
payload_file = Path(sys.argv[1])
if not payload_file.exists():
    print(json.dumps({"error": f"Payload-Datei nicht gefunden: {payload_file}"}))
    sys.exit(1)

payload = json.loads(payload_file.read_text(encoding="utf-8"))
item_id = payload.get("item_id", {})
body_html = payload.get("body", "")
msg_id = item_id.get("Id", "")

if not msg_id:
    print(json.dumps({"error": "Keine gueltige item_id im Payload"}))
    sys.exit(1)

token, cookies = get_auth()
headers = {
    "Authorization": token,
    "Cookie": cookies,
    "Content-Type": "application/json",
}

# REST API v2: Reply in einem Schritt
url = f"https://outlook.office.com/api/v2.0/me/messages/{msg_id}/reply"
reply_payload = {
    "Comment": body_html
}

try:
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(url, headers=headers, json=reply_payload)

        if resp.status_code == 202 or resp.status_code == 200:
            print(json.dumps({"status": "sent"}))
        else:
            # Fallback: Versuche ReplyAll endpoint
            print(json.dumps({
                "error": f"HTTP {resp.status_code}",
                "detail": resp.text[:300]
            }))
            sys.exit(1)

except Exception as e:
    print(json.dumps({"error": str(e)}))
    sys.exit(1)
