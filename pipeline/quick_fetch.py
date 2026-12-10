"""
quick_fetch.py – Holt Mails direkt mit gespeichertem Token (ohne Playwright).
Nutzt die REST API v2.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import httpx

WORKSPACE_DIR = Path.home() / "Einheiten PO Workspace"
TOKEN_CACHE_PATH = WORKSPACE_DIR / "mail_token_cache.json"
MAIL_CACHE_PATH = WORKSPACE_DIR / "mail_cache.json"
REST_BASE = "https://outlook.office.com/api/v2.0/me"
PAGE_SIZE = 200


def load_token():
    if not TOKEN_CACHE_PATH.exists():
        print("FEHLER: Kein Token-Cache gefunden.", file=sys.stderr)
        sys.exit(1)
    data = json.loads(TOKEN_CACHE_PATH.read_text(encoding="utf-8"))
    return data["auth_token"], data.get("cookie_str", "")


def normalize_mail(item):
    from_data = item.get("From", {}).get("EmailAddress", {})
    from_info = {"name": from_data.get("Name", ""), "email": from_data.get("Address", "")}

    to_list = [{"name": r.get("EmailAddress", {}).get("Name", ""), "email": r.get("EmailAddress", {}).get("Address", "")} for r in item.get("ToRecipients", [])]
    cc_list = [{"name": r.get("EmailAddress", {}).get("Name", ""), "email": r.get("EmailAddress", {}).get("Address", "")} for r in item.get("CcRecipients", [])]

    preview = item.get("BodyPreview", "")[:300]

    return {
        "id": {"__type": "ItemId:#Exchange", "Id": item.get("Id", ""), "ChangeKey": item.get("ChangeKey", "")},
        "subject": item.get("Subject", "(kein Betreff)"),
        "from": from_info,
        "to": to_list,
        "cc": cc_list,
        "bcc": [],
        "date": item.get("ReceivedDateTime", ""),
        "preview": preview,
        "body": "",
        "has_attachments": item.get("HasAttachments", False),
        "is_read": item.get("IsRead", False),
        "conversation_id": item.get("ConversationId", ""),
        "category": None,
        "category_reason": None,
        "processed": False,
        "todo_id": None,
        "priority_score": None,
        "priority_level": None,
        "priority_details": None,
        "deadline": None,
    }


def main():
    auth_token, cookie_str = load_token()
    headers = {
        "Content-Type": "application/json",
        "Authorization": auth_token,
        "Cookie": cookie_str,
    }

    all_mails = []
    offset = 0

    with httpx.Client(timeout=60.0) as client:
        while True:
            url = (
                f"{REST_BASE}/mailfolders/inbox/messages"
                f"?$top={PAGE_SIZE}&$skip={offset}"
                f"&$orderby=ReceivedDateTime desc"
                f"&$select=Id,ChangeKey,Subject,From,ToRecipients,CcRecipients,"
                f"ReceivedDateTime,HasAttachments,IsRead,BodyPreview,ConversationId"
            )

            resp = client.get(url, headers=headers)

            if resp.status_code != 200:
                print(json.dumps({"error": f"HTTP {resp.status_code}", "detail": resp.text[:500]}))
                sys.exit(1)

            data = resp.json()
            items = data.get("value", [])

            for item in items:
                all_mails.append(normalize_mail(item))

            if len(items) < PAGE_SIZE:
                break
            offset += PAGE_SIZE

    # Merge mit bestehendem Cache
    existing = {"mails": [], "count": 0}
    if MAIL_CACHE_PATH.exists():
        try:
            existing = json.loads(MAIL_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass

    # Einfaches Merge: neue Mails überschreiben, KI-Felder aus Cache behalten
    cached_by_id = {m["id"]["Id"]: m for m in existing.get("mails", []) if isinstance(m.get("id"), dict)}
    for mail in all_mails:
        mid = mail["id"]["Id"]
        if mid in cached_by_id:
            for field in ["category", "category_reason", "processed", "todo_id", "priority_score", "priority_level", "priority_details", "confidence", "deadline", "body"]:
                if cached_by_id[mid].get(field) and not mail.get(field):
                    mail[field] = cached_by_id[mid][field]

    result = {
        "mails": all_mails,
        "count": len(all_mails),
        "last_fetch": datetime.now().isoformat(),
    }

    MAIL_CACHE_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": "ok", "count": len(all_mails), "last_fetch": result["last_fetch"]}))


if __name__ == "__main__":
    main()
