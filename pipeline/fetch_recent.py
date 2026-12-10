"""Holt Mails der letzten N Tage (Inbox + Sent). Nutzt o365_token_manager fuer Token-Refresh."""
import json, sys, asyncio, argparse
from pathlib import Path
from datetime import datetime, timedelta
import httpx

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token, load_cached_token, token_is_valid

SCRIPT_DIR = Path(__file__).parent
MY_EMAIL = "peter-paul.binnewerg@deutschebahn.com"


def business_days_ago(n):
    """Berechnet das Datum von n Arbeitstagen in der Vergangenheit."""
    current = datetime.utcnow()
    days_counted = 0
    while days_counted < n:
        current -= timedelta(days=1)
        if current.weekday() < 5:
            days_counted += 1
    return current


async def fetch_folder(client, headers, folder: str, since: str, date_field: str) -> list[dict]:
    """Holt alle Mails aus einem Outlook-Ordner seit einem Datum."""
    url = (
        f"https://outlook.office.com/api/v2.0/me/mailfolders/{folder}/messages"
        f"?$top=50&$orderby={date_field} desc"
        f"&$filter={date_field} ge {since}"
        f"&$select=Id,ChangeKey,Subject,From,ToRecipients,CcRecipients,"
        f"{date_field},HasAttachments,IsRead,Body,BodyPreview,ConversationId"
    )
    items = []
    next_url = url
    while next_url:
        resp = await client.get(next_url, headers=headers)
        if resp.status_code != 200:
            print(json.dumps({"error": f"HTTP {resp.status_code} ({folder})", "body": resp.text[:300]}))
            break
        data = resp.json()
        items.extend(data.get("value", []))
        next_url = data.get("@odata.nextLink", "")
        if not next_url:
            break
    return items


def parse_mail(item, folder: str, date_field: str) -> dict:
    """Parsed ein Outlook-Mail-Item in unser internes Format."""
    from_data = item.get("From", {}).get("EmailAddress", {})
    to_list = [{"name": r.get("EmailAddress", {}).get("Name", ""), "email": r.get("EmailAddress", {}).get("Address", "")} for r in item.get("ToRecipients", [])]
    cc_list = [{"name": r.get("EmailAddress", {}).get("Name", ""), "email": r.get("EmailAddress", {}).get("Address", "")} for r in item.get("CcRecipients", [])]
    return {
        "item_id": {"Id": item.get("Id", ""), "ChangeKey": item.get("ChangeKey", "")},
        "subject": item.get("Subject", ""),
        "from": {"name": from_data.get("Name", ""), "email": from_data.get("Address", "")},
        "to": to_list,
        "cc": cc_list,
        "date": item.get(date_field, ""),
        "preview": item.get("BodyPreview", "")[:200],
        "body": item.get("Body", {}).get("Content", ""),
        "is_read": item.get("IsRead", False),
        "has_attachments": item.get("HasAttachments", False),
        "is_meeting_request": item.get("@odata.type", "") == "#Microsoft.OutlookServices.EventMessage",
        "folder": folder,
    }


async def main():
    parser = argparse.ArgumentParser(description="TRACE: Mails fetchen (Inbox + Sent)")
    parser.add_argument("--days", type=int, default=3, help="Anzahl Arbeitstage zurück (default 3)")
    args = parser.parse_args()

    # Token holen (refresht automatisch wenn noetig)
    try:
        token, cookies = await get_token(headless=True)
    except Exception as e:
        print(json.dumps({"error": f"Token-Refresh fehlgeschlagen: {e}"}))
        sys.exit(1)

    headers = {"Authorization": token, "Cookie": cookies}

    since = business_days_ago(args.days).strftime("%Y-%m-%dT00:00:00Z")

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Inbox holen
            inbox_items = await fetch_folder(client, headers, "inbox", since, "ReceivedDateTime")
            # Sent holen
            sent_items = await fetch_folder(client, headers, "sentitems", since, "SentDateTime")

            mails = []
            for item in inbox_items:
                mails.append(parse_mail(item, "inbox", "ReceivedDateTime"))
            for item in sent_items:
                mails.append(parse_mail(item, "sent", "SentDateTime"))

            out = Path.home() / "KIRO" / "mail_cache.json"
            result = {"mails": mails, "count": len(mails), "last_fetch": datetime.now().isoformat()}
            out.write_text(json.dumps(result, ensure_ascii=False, indent=2))
            print(json.dumps({"status": "ok", "count_inbox": len(inbox_items), "count_sent": len(sent_items), "count_total": len(mails)}))

    except Exception as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
