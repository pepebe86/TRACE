"""
Baut eine Wissensbasis aus Teams-Chats auf.

Strategie:
- Fetcht alle Chats, an denen Paul teilnimmt
- Lädt die Nachrichten der letzten 6 Monate (initial) oder 7 Tage (weekly)
- Filtert Bot-/System-Nachrichten raus
- Gruppiert nach Monat → eine Markdown-Datei pro Monat

Nutzung:
    # Initialer Lauf (6 Monate):
    python3 build_teams_kontext.py --full

    # Täglicher Lauf (letzte 7 Tage ergänzen):
    python3 build_teams_kontext.py --daily

Output: ~/Documents/TRACE/data/tageskontext/teams/YYYY-MM.md
"""
import json, sys, asyncio, argparse, re
from pathlib import Path
from datetime import datetime, timedelta
from html.parser import HTMLParser
import httpx

sys.path.insert(0, str(Path(__file__).parent))

OUTPUT_DIR = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "teams"
MAX_BODY_LEN = 500
MAX_CHATS = 200  # Safety limit for number of chats to process
MAX_MESSAGES_PER_CHAT = 200  # Max messages to fetch per chat

# Filter: Bots und System-Nachrichten ignorieren
FILTER_SENDERS = {'unknown', 'system', 'bot'}
FILTER_MESSAGE_TYPES = {'systemEventMessage'}


class HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.skip = False
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip = True
    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = False
    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)
    def get_text(self):
        return re.sub(r'\s+', ' ', ' '.join(self.text)).strip()


def strip_html(html_str):
    if not html_str:
        return ""
    s = HTMLStripper()
    try:
        s.feed(html_str)
    except Exception:
        return ""
    return s.get_text()


async def get_token():
    """Versucht Teams-Token per Browser-Automation zu holen."""
    # Teams braucht eigenen Token (Chat.Read scope)
    teams_cache = Path.home() / "Documents" / "TRACE" / "inbox" / "teams_token_cache.json"
    if teams_cache.exists():
        try:
            data = json.loads(teams_cache.read_text())
            ts = datetime.fromisoformat(data.get("timestamp", ""))
            age = (datetime.now() - ts).total_seconds()
            if age < 3300:  # < 55 min
                return data["auth_token"]
        except Exception:
            pass

    # Frischer Token per Playwright (Teams Web)
    from fetch_teams_chats import get_teams_token
    return await get_teams_token(headless=True)


async def fetch_all_chats(token):
    """Holt alle Chats an denen Paul teilnimmt."""
    headers = {"Authorization": token}
    chats = []
    url = "https://graph.microsoft.com/v1.0/me/chats?$top=50&$orderby=lastMessagePreview/createdDateTime desc"

    async with httpx.AsyncClient(timeout=30.0) as client:
        page = 0
        while url and page < 10:  # Max 500 Chats
            page += 1
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                print(f"  ⚠️ Chats fetch HTTP {resp.status_code}")
                break
            data = resp.json()
            items = data.get("value", [])
            if not items:
                break
            for chat in items:
                chats.append({
                    "id": chat.get("id", ""),
                    "topic": chat.get("topic", ""),
                    "type": chat.get("chatType", ""),  # oneOnOne, group, meeting
                })
            url = data.get("@odata.nextLink", "")

    print(f"  {len(chats)} Chats gefunden")
    return chats[:MAX_CHATS]


async def fetch_chat_messages(client, headers, chat_id, since_date):
    """Holt Nachrichten eines Chats seit einem Datum."""
    messages = []
    url = (
        f"https://graph.microsoft.com/v1.0/me/chats/{chat_id}/messages"
        f"?$top=50&$orderby=createdDateTime desc"
        f"&$filter=createdDateTime ge {since_date}"
    )

    pages = 0
    while url and pages < 5:  # Max 250 Nachrichten pro Chat
        pages += 1
        try:
            resp = await client.get(url, headers=headers, timeout=15.0)
        except Exception:
            break
        if resp.status_code != 200:
            break
        data = resp.json()
        items = data.get("value", [])
        if not items:
            break
        for msg in items:
            msg_type = msg.get("messageType", "")
            if msg_type in FILTER_MESSAGE_TYPES:
                continue
            
            from_data = msg.get("from", {})
            user_data = from_data.get("user", {}) if from_data else {}
            sender = user_data.get("displayName", "") if user_data else ""
            
            if not sender or sender.lower() in FILTER_SENDERS:
                continue

            body_content = msg.get("body", {}).get("content", "")
            body_text = strip_html(body_content)

            if not body_text or len(body_text) < 3:
                continue

            messages.append({
                "sender": sender,
                "date": msg.get("createdDateTime", "")[:19],
                "month": msg.get("createdDateTime", "")[:7],
                "body": body_text[:MAX_BODY_LEN],
            })
        url = data.get("@odata.nextLink", "")

    return messages


async def fetch_messages_for_chats(token, chats, since_date):
    """Fetcht Nachrichten für alle Chats seit einem Datum."""
    headers = {"Authorization": token}
    all_messages = []

    async with httpx.AsyncClient(timeout=30.0) as client:
        for i, chat in enumerate(chats):
            if i % 20 == 0:
                print(f"  Chat {i+1}/{len(chats)}... ({len(all_messages)} Nachrichten)")
            
            messages = await fetch_chat_messages(client, headers, chat["id"], since_date)
            
            for msg in messages:
                msg["chat_topic"] = chat.get("topic", "")
                msg["chat_type"] = chat.get("type", "")
            
            all_messages.extend(messages)
            
            # Rate limiting
            await asyncio.sleep(0.2)

    print(f"  ✅ {len(all_messages)} Nachrichten total")
    return all_messages


def write_monthly_files(messages):
    """Schreibt Nachrichten als monatliche Markdown-Dateien."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Gruppiere nach Monat
    by_month = {}
    for msg in messages:
        month = msg["month"]
        if month not in by_month:
            by_month[month] = []
        by_month[month].append(msg)

    for month, month_msgs in sorted(by_month.items()):
        filepath = OUTPUT_DIR / f"{month}.md"
        
        # Sortiere chronologisch
        month_msgs.sort(key=lambda m: m["date"])
        
        lines = [
            f"# Teams-Chats {month}",
            f"",
            f"> {len(month_msgs)} Nachrichten",
            f"",
            f"---",
            f"",
        ]

        current_chat = None
        for msg in month_msgs:
            chat_label = msg["chat_topic"] or f"({msg['chat_type']})"
            if chat_label != current_chat:
                current_chat = chat_label
                lines.append(f"## 💬 {chat_label}")
                lines.append(f"")

            date_short = msg["date"][5:16].replace("T", " ")
            sender = msg["sender"]
            body = msg["body"]
            
            lines.append(f"**[{date_short}] {sender}:** {body}")
            lines.append(f"")

        filepath.write_text("\n".join(lines))
        print(f"  📄 {filepath.name}: {len(month_msgs)} Nachrichten")


def append_daily(messages):
    """Ergänzt neue Nachrichten zum aktuellen Monats-File."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    added = 0
    for msg in messages:
        month = msg["month"]
        filepath = OUTPUT_DIR / f"{month}.md"

        date_short = msg["date"][5:16].replace("T", " ")
        sender = msg["sender"]
        body = msg["body"]

        # Duplikat-Check
        existing = filepath.read_text() if filepath.exists() else ""
        check_str = f"[{date_short}] {sender}:"
        if check_str in existing:
            continue

        entry = f"\n**[{date_short}] {sender}:** {body}\n"

        if not filepath.exists():
            header = f"# Teams-Chats {month}\n\n> Nachrichten\n\n---\n"
            filepath.write_text(header + entry)
        else:
            with open(filepath, "a") as f:
                f.write(entry)
        added += 1

    print(f"  ✅ {added} neue Nachrichten ergänzt")


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="Komplett: Letzte 6 Monate")
    parser.add_argument("--daily", action="store_true", help="Nur letzte 7 Tage ergänzen")
    args = parser.parse_args()

    if not args.full and not args.daily:
        print("Bitte --full oder --daily angeben.")
        print("  --full   Letzte 6 Monate komplett laden")
        print("  --daily  Letzte 7 Tage ergänzen (für täglichen Cron)")
        sys.exit(1)

    if args.full:
        since = (datetime.utcnow() - timedelta(days=180)).strftime("%Y-%m-%dT00:00:00Z")
        print(f"💬 Lade Teams-Chats der letzten 6 Monate (seit {since[:10]})...")
    else:
        since = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%dT00:00:00Z")
        print(f"💬 Lade Teams-Chats der letzten 7 Tage (seit {since[:10]})...")

    print("  Token holen...")
    token = await get_token()

    print("  Chats auflisten...")
    chats = await fetch_all_chats(token)

    if not chats:
        print("❌ Keine Chats gefunden.")
        return

    print(f"  Nachrichten laden (seit {since[:10]})...")
    messages = await fetch_messages_for_chats(token, chats, since)

    if not messages:
        print("❌ Keine Nachrichten gefunden.")
        return

    if args.full:
        write_monthly_files(messages)
    else:
        append_daily(messages)

    print(f"\n✅ Fertig. Output: {OUTPUT_DIR}")


if __name__ == "__main__":
    asyncio.run(main())
