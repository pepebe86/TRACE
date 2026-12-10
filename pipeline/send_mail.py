"""Sendet eine neue Mail über die Outlook REST API v2."""
import json, sys
from pathlib import Path
import httpx

WORKSPACE_DIR = Path.home() / "Einheiten PO Workspace"
TOKEN_CACHE_PATH = WORKSPACE_DIR / "mail_token_cache.json"
REST_BASE = "https://outlook.office.com/api/v2.0/me"


def load_token():
    d = json.loads(TOKEN_CACHE_PATH.read_text())
    return d["auth_token"], d.get("cookie_str", "")


def send_mail(to_email, to_name, subject, body_html):
    token, cookies = load_token()
    headers = {
        "Authorization": token,
        "Cookie": cookies,
        "Content-Type": "application/json",
    }

    payload = {
        "Message": {
            "Subject": subject,
            "Body": {
                "ContentType": "HTML",
                "Content": body_html,
            },
            "ToRecipients": [
                {"EmailAddress": {"Name": to_name, "Address": to_email}}
            ],
        },
        "SaveToSentItems": "true",
    }

    with httpx.Client(timeout=30.0) as client:
        resp = client.post(f"{REST_BASE}/sendmail", headers=headers, json=payload)
        if resp.status_code == 202:
            print(json.dumps({"status": "sent", "to": to_email, "subject": subject}))
        else:
            print(json.dumps({"error": f"HTTP {resp.status_code}", "body": resp.text[:300]}))
            sys.exit(1)


if __name__ == "__main__":
    # Argumente: to_email to_name subject body_html
    if len(sys.argv) < 5:
        print(json.dumps({"error": "Usage: send_mail.py <to_email> <to_name> <subject> <body_html>"}))
        sys.exit(1)
    send_mail(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
