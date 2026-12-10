"""
Holt Teams-Chats über den internen chatsvc-Endpoint.
Fängt den Bearer-Token aus dem Teams-Web-Client per Playwright ab.

Usage:
    python3 fetch_teams_chats.py                # Headless, letzte 30 Chats
    python3 fetch_teams_chats.py --visible      # Mit Browser (für Debug/Login)
    python3 fetch_teams_chats.py --full         # Alle Chats mit Nachrichten
"""
import asyncio
import json
import sys
import argparse
from pathlib import Path
from datetime import datetime

import httpx
from playwright.async_api import async_playwright

BROWSER_DATA_DIR = Path.home() / "Documents" / "TRACE" / "pipeline" / "teams_browser_data"
TEAMS_TOKEN_CACHE = Path.home() / "Einheiten PO Workspace" / "teams_chatsvc_token.json"
CHATSVC_BASE = "https://teams.microsoft.com/api/chatsvc/emea/v1"
OUTPUT_DIR = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "teams"

CERT_ARGS = [
    "--auto-select-certificate-for-urls=*login.microsoftonline.com*",
    "--auto-select-certificate-for-urls=*deutschebahn.com*",
    "--auto-select-certificate-for-urls=*microsoft.com*",
]


def load_cached_token():
    if not TEAMS_TOKEN_CACHE.exists():
        return None
    try:
        data = json.loads(TEAMS_TOKEN_CACHE.read_text())
        ts = datetime.fromisoformat(data.get("timestamp", ""))
        age = (datetime.now() - ts).total_seconds()
        if age < 3300:  # < 55 min
            return data["token"]
    except Exception:
        pass
    return None


async def get_chatsvc_token(headless=True):
    """Öffnet Teams Web und fängt den chatsvc Bearer-Token ab."""
    cached = load_cached_token()
    if cached:
        print("  ✅ Cached Token verwendet")
        return cached

    print("  🔑 Extrahiere Token aus Teams Web...")
    token = [None]

    async with async_playwright() as p:
        BROWSER_DATA_DIR.mkdir(parents=True, exist_ok=True)
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DATA_DIR),
            headless=headless,
            args=CERT_ARGS,
            viewport={"width": 1400, "height": 900},
        )
        page = context.pages[0] if context.pages else await context.new_page()

        async def intercept(request):
            if "chatsvc" in request.url and not token[0]:
                auth = request.headers.get("authorization", "")
                if auth.startswith("Bearer "):
                    token[0] = auth

        page.on("request", intercept)

        try:
            await page.goto("https://teams.microsoft.com/v2/", wait_until="domcontentloaded", timeout=60000)
        except Exception:
            pass

        # Warte auf Token (max 30s)
        for _ in range(30):
            if token[0]:
                break
            await asyncio.sleep(1)

        await context.close()

    if not token[0]:
        if headless:
            print("  ⚠️ Headless fehlgeschlagen, versuche sichtbar...")
            return await get_chatsvc_token(headless=False)
        raise RuntimeError("Teams chatsvc-Token konnte nicht extrahiert werden.")

    # Cache speichern
    TEAMS_TOKEN_CACHE.parent.mkdir(parents=True, exist_ok=True)
    TEAMS_TOKEN_CACHE.write_text(json.dumps({
        "token": token[0],
        "timestamp": datetime.now().isoformat()
    }, indent=2))

    print(f"  ✅ Token extrahiert und gecached")
    return token[0]


async def fetch_conversations(token: str, limit: int = 30) -> list[dict]:
    """Holt die Chat-Liste über den chatsvc-Endpoint."""
    headers = {"Authorization": token}
    url = f"{CHATSVC_BASE}/users/ME/conversations?view=msnp24Equivalent&pageSize={limit}"

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, headers=headers)
        if resp.status_code == 401:
            # Token abgelaufen
            raise RuntimeError("Token expired")
        if resp.status_code != 200:
            print(f"  ❌ Conversations: HTTP {resp.status_code}")
            return []

        data = resp.json()
        conversations = data.get("conversations", [])
        print(f"  💬 {len(conversations)} Conversations geladen")
        return conversations


async def fetch_messages(token: str, conversation_id: str, limit: int = 30) -> list[dict]:
    """Holt Nachrichten aus einer Conversation."""
    headers = {"Authorization": token}
    url = f"{CHATSVC_BASE}/users/ME/conversations/{conversation_id}/messages?view=msnp24Equivalent&pageSize={limit}"

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, headers=headers)
        if resp.status_code != 200:
            return []
        data = resp.json()
        return data.get("messages", [])


def parse_message(msg: dict) -> dict:
    """Extrahiert relevante Felder aus einer Nachricht."""
    content = msg.get("content", "") or ""
    # HTML-Tags entfernen (einfach)
    import re
    content = re.sub(r'<[^>]+>', '', content).strip()

    return {
        "von": msg.get("imdisplayname", "") or msg.get("from", ""),
        "zeit": msg.get("originalarrivaltime", "") or msg.get("composetime", ""),
        "text": content[:500],
        "typ": msg.get("messagetype", ""),
    }


async def main():
    parser = argparse.ArgumentParser(description="TRACE: Teams-Chats holen")
    parser.add_argument("--visible", action="store_true", help="Browser sichtbar")
    parser.add_argument("--full", action="store_true", help="Alle Chats mit Nachrichten")
    parser.add_argument("--limit", type=int, default=30, help="Max Chats")
    args = parser.parse_args()

    print("💬 TRACE: Teams-Chats importieren")
    print("=" * 50)

    # 1. Token holen
    token = await get_chatsvc_token(headless=not args.visible)

    # 2. Conversations laden
    try:
        conversations = await fetch_conversations(token, limit=args.limit)
    except RuntimeError:
        # Token expired, Cache löschen und neu holen
        TEAMS_TOKEN_CACHE.unlink(missing_ok=True)
        token = await get_chatsvc_token(headless=not args.visible)
        conversations = await fetch_conversations(token, limit=args.limit)

    if not conversations:
        print("  ❌ Keine Conversations gefunden")
        return

    # 3. Nachrichten pro Chat holen (falls --full)
    results = []
    for i, conv in enumerate(conversations):
        conv_id = conv.get("id", "")
        members = conv.get("members", [])
        topic = conv.get("threadProperties", {}).get("topic", "")
        member_names = [m.get("friendlyName", "") for m in members if m.get("friendlyName")]

        chat_name = topic or ", ".join(member_names[:3]) or conv_id[:20]
        print(f"  [{i+1}/{len(conversations)}] {chat_name[:40]}", end="\r")

        chat_entry = {
            "id": conv_id,
            "name": chat_name,
            "members": member_names,
            "last_message": "",
        }

        if args.full:
            messages = await fetch_messages(token, conv_id, limit=20)
            parsed = [parse_message(m) for m in messages if m.get("messagetype") in ("Text", "RichText/Html", "")]
            chat_entry["messages"] = parsed
            if parsed:
                chat_entry["last_message"] = parsed[0].get("text", "")[:100]
        else:
            # Nur letzte Nachricht aus der Conversation-Preview
            last_msg = conv.get("lastMessage", {})
            chat_entry["last_message"] = (last_msg.get("content", "") or "")[:100]

        results.append(chat_entry)

    print(f"\n  ✅ {len(results)} Chats verarbeitet")

    # 4. Speichern
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # JSON für DB-Import
    cache_path = Path.home() / "Documents" / "TRACE" / "inbox" / "teams_cache.json"
    cache_path.write_text(json.dumps({
        "chats": results,
        "count": len(results),
        "last_fetch": datetime.now().isoformat()
    }, ensure_ascii=False, indent=2))

    # Markdown für Lesbarkeit
    md_path = OUTPUT_DIR / f"{datetime.now().strftime('%Y-%m')}_chats.md"
    lines = [f"# Teams-Chats ({datetime.now().strftime('%d.%m.%Y %H:%M')})", "", f"> {len(results)} Chats", "", "---", ""]
    for chat in results:
        lines.append(f"## 💬 {chat['name']}")
        lines.append(f"Teilnehmer: {', '.join(chat['members'][:5])}")
        lines.append("")
        if "messages" in chat:
            for msg in chat["messages"][:10]:
                if msg["text"]:
                    lines.append(f"**{msg['von']}** ({msg['zeit'][:16]}): {msg['text'][:200]}")
                    lines.append("")
        elif chat["last_message"]:
            lines.append(f"Letzte Nachricht: {chat['last_message']}")
            lines.append("")
        lines.append("---")
        lines.append("")

    md_path.write_text("\n".join(lines))
    print(f"  📄 JSON: {cache_path}")
    print(f"  📄 Markdown: {md_path}")
    print(f"\n🎉 Fertig: {len(results)} Teams-Chats importiert")


if __name__ == "__main__":
    asyncio.run(main())
