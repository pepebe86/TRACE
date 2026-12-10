"""Holt Kalendereintraege der naechsten 14 Tage inkl. Teilnehmer und Body."""
import json, sys, asyncio
from pathlib import Path
from datetime import datetime, timedelta
import httpx

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token


async def main():
    try:
        token, cookies = await get_token(headless=True)
    except Exception as e:
        print(json.dumps({"error": f"Token-Refresh fehlgeschlagen: {e}"}))
        sys.exit(1)

    headers = {"Authorization": token, "Cookie": cookies}

    # Kalender: -14 bis +14 Tage
    start_time = (datetime.utcnow() - timedelta(days=14)).strftime("%Y-%m-%dT00:00:00Z")
    end_time = (datetime.utcnow() + timedelta(days=14)).strftime("%Y-%m-%dT23:59:59Z")

    url = (
        "https://outlook.office.com/api/v2.0/me/calendarview"
        f"?startDateTime={start_time}&endDateTime={end_time}"
        f"&$top=300&$orderby=Start/DateTime asc"
        f"&$select=Subject,Start,End,IsAllDay,IsCancelled,ShowAs,Location,Organizer,Attendees,Body"
    )

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                print(json.dumps({"error": f"HTTP {resp.status_code}", "body": resp.text[:300]}))
                sys.exit(1)

            items = resp.json().get("value", [])
            events = []
            for item in items:
                if item.get("IsCancelled", False):
                    continue

                # Teilnehmer mit Response-Status extrahieren
                attendees = []
                for att in item.get("Attendees", []):
                    ea = att.get("EmailAddress", {})
                    name = ea.get("Name", "")
                    email = ea.get("Address", "")
                    response = att.get("Status", {}).get("Response", "None")
                    if name or email:
                        attendees.append({"name": name, "email": email, "response": response})

                # Body extrahieren
                body_data = item.get("Body", {})
                body_html = body_data.get("Content", "") if body_data.get("ContentType") == "HTML" else ""
                body_text = body_data.get("Content", "") if body_data.get("ContentType") == "Text" else ""

                events.append({
                    "subject": item.get("Subject", ""),
                    "start": item.get("Start", {}).get("DateTime", ""),
                    "end": item.get("End", {}).get("DateTime", ""),
                    "is_all_day": item.get("IsAllDay", False),
                    "show_as": item.get("ShowAs", "Busy"),
                    "location": item.get("Location", {}).get("DisplayName", ""),
                    "organizer": item.get("Organizer", {}).get("EmailAddress", {}).get("Name", ""),
                    "organizer_email": item.get("Organizer", {}).get("EmailAddress", {}).get("Address", ""),
                    "attendees": attendees,
                    "body": body_html or body_text,
                })

            # In KIRO-Ordner schreiben
            out = Path.home() / "Documents" / "TRACE" / "inbox" / "calendar_cache.json"
            result = {"events": events, "count": len(events), "last_fetch": datetime.now().isoformat()}
            out.write_text(json.dumps(result, ensure_ascii=False, indent=2))
            print(json.dumps({"status": "ok", "count": len(events)}))

    except Exception as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
