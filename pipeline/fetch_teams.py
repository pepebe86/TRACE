"""Holt die letzten Teams-Chat-Nachrichten."""
import json, sys, asyncio, base64
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import BROWSER_DATA_DIR

async def get_teams_token():
    """Hole Teams Chat-Token via Playwright."""
    from playwright.async_api import async_playwright
    chat_token = None

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DATA_DIR),
            headless=True,
            args=['--auto-select-certificate-for-urls=*login.microsoftonline.com*',
                  '--auto-select-certificate-for-urls=*deutschebahn.com*',
                  '--auto-select-certificate-for-urls=*microsoft.com*'],
        )
        page = context.pages[0] if context.pages else await context.new_page()

        async def handle_request(request):
            nonlocal chat_token
            if 'chatsvc' in request.url and not chat_token:
                auth = request.headers.get('authorization', '')
                if auth.startswith('Bearer '):
                    chat_token = auth

        page.on('request', handle_request)
        try:
            await page.goto('https://teams.microsoft.com/v2/', wait_until='networkidle', timeout=40000)
        except:
            pass
        await asyncio.sleep(5)
        await context.close()

    return chat_token


async def main():
    import httpx

    token = await get_teams_token()
    if not token:
        print(json.dumps({"error": "Teams-Token konnte nicht geholt werden"}))
        sys.exit(1)

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            'https://teams.microsoft.com/api/chatsvc/emea/v1/users/ME/conversations?view=mychats&pageSize=20',
            headers={'Authorization': token, 'Content-Type': 'application/json'}
        )

        if resp.status_code != 200:
            print(json.dumps({"error": f"HTTP {resp.status_code}"}))
            sys.exit(1)

        data = resp.json()
        conversations = data.get('conversations', [])

        chats = []
        for conv in conversations:
            thread_props = conv.get('threadProperties', {})
            last_msg = conv.get('lastMessage', {})
            props = conv.get('properties', {})

            topic = thread_props.get('topic', '')
            thread_type = thread_props.get('productThreadType', '')
            from_name = last_msg.get('fromDisplayNameInToken', '')
            content = last_msg.get('content', last_msg.get('preview', ''))
            timestamp = props.get('lastimreceivedtime', '')

            # Nur 1:1 und Gruppen-Chats, keine Kanäle
            if thread_type in ('TeamsStandardChannel', 'TeamsPrivateChannel'):
                continue

            chats.append({
                "topic": topic,
                "from": from_name,
                "preview": (content or '')[:200],
                "timestamp": timestamp,
                "type": thread_type,
            })

    # Speichern
    out = Path.home() / "Documents" / "TRACE" / "inbox" / "teams_cache.json"
    result = {"chats": chats, "count": len(chats), "last_fetch": datetime.now().isoformat()}
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps({"status": "ok", "count": len(chats)}))


if __name__ == "__main__":
    asyncio.run(main())
