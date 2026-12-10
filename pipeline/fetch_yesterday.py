"""Holt Mails des letzten Arbeitstages und schreibt sie in mail_cache.json.
Prueft vorher ob der Token noch gueltig ist. Falls nicht, wird graph_mail.py fetch aufgerufen (oeffnet Browser fuer Zertifikat-Login).
"""
import json, sys, subprocess
from pathlib import Path
from datetime import datetime, timedelta
import httpx

WORKSPACE_DIR = Path.home() / "Einheiten PO Workspace"
TOKEN_CACHE_PATH = WORKSPACE_DIR / "mail_token_cache.json"
SCRIPT_DIR = Path(__file__).parent


def token_is_valid():
    """Pruefe ob gespeicherter Token noch gueltig ist (< 55 Min alt)."""
    if not TOKEN_CACHE_PATH.exists():
        return False
    try:
        d = json.loads(TOKEN_CACHE_PATH.read_text())
        ts = datetime.fromisoformat(d.get("timestamp", ""))
        age = datetime.now() - ts
        return age.total_seconds() < 3300  # 55 Minuten
    except Exception:
        return False


def refresh_token():
    """Starte graph_mail.py fetch um neuen Token zu holen (oeffnet Browser)."""
    print("Token abgelaufen – starte Browser-Login...", file=sys.stderr)
    proc = subprocess.run(
        ["python3", str(SCRIPT_DIR / "graph_mail.py"), "fetch"],
        capture_output=True, text=True, timeout=120
    )
    if proc.returncode != 0:
        print(json.dumps({"error": "Token-Refresh fehlgeschlagen", "detail": proc.stderr[:300]}))
        sys.exit(1)

# Letzten Arbeitstag bestimmen (Mo-Fr)
today = datetime.now()
if today.weekday() == 0:  # Montag -> Freitag holen
    days_back = 3
elif today.weekday() == 6:  # Sonntag -> Freitag
    days_back = 2
elif today.weekday() == 5:  # Samstag -> Freitag
    days_back = 1
else:  # Di-Fr -> Vortag
    days_back = 1

last_workday = today - timedelta(days=days_back)
since = last_workday.strftime("%Y-%m-%dT00:00:00Z")
until = (last_workday + timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")

# Token laden – falls abgelaufen, automatisch erneuern
if not token_is_valid():
    refresh_token()

p = TOKEN_CACHE_PATH
if not p.exists():
    print(json.dumps({"error": "Kein Token gefunden. Bitte erst graph_mail.py fetch ausfuehren."}))
    sys.exit(1)

d = json.loads(p.read_text())
token = d["auth_token"]
cookies = d.get("cookie_str", "")
headers = {"Authorization": token, "Cookie": cookies}

url = (
    "https://outlook.office.com/api/v2.0/me/mailfolders/inbox/messages"
    f"?$top=100&$orderby=ReceivedDateTime desc"
    f"&$filter=ReceivedDateTime ge {since} and ReceivedDateTime lt {until}"
    f"&$select=Id,ChangeKey,Subject,From,ToRecipients,CcRecipients,"
    f"ReceivedDateTime,HasAttachments,IsRead,BodyPreview,ConversationId"
)

try:
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(url, headers=headers)
        if resp.status_code != 200:
            print(json.dumps({"error": f"HTTP {resp.status_code}", "body": resp.text[:300]}))
            sys.exit(1)

        items = resp.json().get("value", [])
        mails = []
        for item in items:
            from_data = item.get("From", {}).get("EmailAddress", {})
            to_list = [{"name": r.get("EmailAddress",{}).get("Name",""), "email": r.get("EmailAddress",{}).get("Address","")} for r in item.get("ToRecipients", [])]
            cc_list = [{"name": r.get("EmailAddress",{}).get("Name",""), "email": r.get("EmailAddress",{}).get("Address","")} for r in item.get("CcRecipients", [])]
            mails.append({
                "subject": item.get("Subject", ""),
                "from": {"name": from_data.get("Name",""), "email": from_data.get("Address","")},
                "to": to_list,
                "cc": cc_list,
                "date": item.get("ReceivedDateTime", ""),
                "preview": item.get("BodyPreview", "")[:200],
                "is_read": item.get("IsRead", False),
                "has_attachments": item.get("HasAttachments", False),
            })

        out = Path.home() / "Documents" / "TRACE" / "inbox" / "mail_cache.json"
        result = {"mails": mails, "count": len(mails), "last_fetch": datetime.now().isoformat(), "period": f"{last_workday.strftime('%Y-%m-%d')}"}
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2))
        print(json.dumps({"status": "ok", "count": len(mails), "period": last_workday.strftime("%Y-%m-%d")}))

except Exception as e:
    print(json.dumps({"error": str(e)}))
    sys.exit(1)
