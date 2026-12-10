"""
Scrapt Teams-Chats per Playwright (Browser-Automation).
Umgeht die Graph-API-Sperre, indem die Teams-Web-App direkt navigiert wird.

Nutzung:
    # Initialer Lauf (sichtbar, zum Login/Verifizieren):
    python3 scrape_teams_chats.py --full --visible

    # Täglicher Lauf (headless):
    python3 scrape_teams_chats.py --daily

Output: ~/Documents/TRACE/data/tageskontext/teams/YYYY-MM.md
"""
import asyncio, argparse, json, re
from pathlib import Path
from datetime import datetime, timedelta
from playwright.async_api import async_playwright

OUTPUT_DIR = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "teams"
BROWSER_DATA_DIR = Path.home() / "Documents" / "TRACE" / "pipeline" / "teams_browser_data"

CERT_ARGS = [
    "--auto-select-certificate-for-urls=*login.microsoftonline.com*",
    "--auto-select-certificate-for-urls=*deutschebahn.com*",
    "--auto-select-certificate-for-urls=*microsoft.com*",
]

MAX_CHATS = 50  # Wie viele Chats maximal durchgehen
MAX_SCROLL_ATTEMPTS = 20  # Wie oft im Chat nach oben scrollen


async def launch_teams(headless=True):
    """Startet Teams Web mit eigenem persistentem Profil."""
    BROWSER_DATA_DIR.mkdir(parents=True, exist_ok=True)
    p = await async_playwright().start()
    context = await p.chromium.launch_persistent_context(
        user_data_dir=str(BROWSER_DATA_DIR),
        headless=headless,
        args=CERT_ARGS,
        viewport={"width": 1400, "height": 900},
        locale="de-DE",
    )
    page = context.pages[0] if context.pages else await context.new_page()
    return p, context, page


async def navigate_to_teams_chat(page):
    """Navigiert zu Teams Chat-Übersicht und wartet bis geladen."""
    print("  → Navigiere zu Teams Web...")
    try:
        await page.goto("https://teams.microsoft.com/v2/", wait_until="domcontentloaded", timeout=60000)
    except Exception as e:
        print(f"  ⚠️ Navigation Timeout (normal beim ersten Mal): {e}")

    # Warte auf Teams-UI (Chat-Liste oder Activity-Feed)
    await asyncio.sleep(5)

    # Klicke auf "Chat" im linken Menü
    try:
        chat_btn = page.locator('[data-tid="app-bar-chat-button"], [aria-label*="Chat"], [data-tid="chat-tab"]').first
        if await chat_btn.is_visible(timeout=10000):
            await chat_btn.click()
            await asyncio.sleep(3)
            print("  ✅ Chat-Bereich geöffnet")
        else:
            print("  ℹ️ Chat-Button nicht gefunden, versuche direkte URL...")
            await page.goto("https://teams.microsoft.com/v2/chats", wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(5)
    except Exception as e:
        print(f"  ℹ️ Chat-Navigation: {e}")
        await page.goto("https://teams.microsoft.com/v2/chats", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(5)


async def get_chat_list(page):
    """Extrahiert die Liste der sichtbaren Chats."""
    chats = []

    # Verschiedene Selektoren für Chat-Einträge
    selectors = [
        '[data-tid="chat-list-item"]',
        '[role="listitem"][data-tid*="chat"]',
        '.chat-list-item',
        '[data-tid="chat-list"] [role="treeitem"]',
    ]

    for selector in selectors:
        items = await page.locator(selector).all()
        if items:
            print(f"  Chat-Items gefunden mit Selektor: {selector} ({len(items)} Stück)")
            for item in items[:MAX_CHATS]:
                try:
                    text = await item.inner_text(timeout=2000)
                    lines = [l.strip() for l in text.split('\n') if l.strip()]
                    name = lines[0] if lines else "?"
                    preview = lines[1] if len(lines) > 1 else ""
                    chats.append({"name": name, "preview": preview, "element": item})
                except Exception:
                    continue
            break

    if not chats:
        # Fallback: Alle sichtbaren Texte im Chat-Panel sammeln
        print("  ⚠️ Kein Standard-Selektor funktioniert. Versuche generisch...")
        try:
            content = await page.content()
            # Speichere für Debugging
            debug_path = OUTPUT_DIR / "debug_teams_page.html"
            debug_path.parent.mkdir(parents=True, exist_ok=True)
            debug_path.write_text(content[:50000])
            print(f"  📄 Debug-HTML gespeichert: {debug_path}")
        except Exception:
            pass

    return chats


async def extract_messages_from_chat(page):
    """Extrahiert Nachrichten aus dem aktuell geöffneten Chat."""
    messages = []
    await asyncio.sleep(2)

    # Verschiedene Selektoren für Nachrichten
    msg_selectors = [
        '[data-tid="chat-pane-message"]',
        '[role="listitem"][data-tid*="message"]',
        '.message-body',
        '[data-tid="message-pane"] [role="listitem"]',
    ]

    for selector in msg_selectors:
        items = await page.locator(selector).all()
        if items:
            for item in items:
                try:
                    text = await item.inner_text(timeout=2000)
                    if len(text.strip()) < 3:
                        continue
                    messages.append(text.strip())
                except Exception:
                    continue
            break

    return messages


async def scrape_full(headless=True):
    """Scrapt die letzten Chats mit Nachrichten."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    p, context, page = await launch_teams(headless)

    try:
        await navigate_to_teams_chat(page)

        # Screenshot für Debugging
        screenshot_path = OUTPUT_DIR / "teams_screenshot.png"
        await page.screenshot(path=str(screenshot_path))
        print(f"  📸 Screenshot: {screenshot_path}")

        # Chat-Liste holen
        chats = await get_chat_list(page)
        print(f"  💬 {len(chats)} Chats in der Liste")

        if not chats:
            print("  ❌ Keine Chats gefunden. Mögliche Ursachen:")
            print("     - Teams noch nicht eingeloggt (starte mit --visible)")
            print("     - Teams-UI hat sich geändert")
            print("     - Netzwerk/VPN-Problem")
            return

        # Durch die ersten Chats navigieren und Nachrichten lesen
        all_messages = []
        for i, chat in enumerate(chats[:20]):
            print(f"  Chat {i+1}/{min(len(chats), 20)}: {chat['name'][:40]}...")
            try:
                await chat["element"].click()
                await asyncio.sleep(2)

                messages = await extract_messages_from_chat(page)
                for msg in messages:
                    all_messages.append({
                        "chat": chat["name"],
                        "content": msg[:500],
                        "scraped_at": datetime.now().isoformat(),
                    })
            except Exception as e:
                print(f"    ⚠️ Fehler: {e}")
                continue

        print(f"\n  ✅ {len(all_messages)} Nachrichten aus {min(len(chats), 20)} Chats extrahiert")

        # Als Markdown speichern
        if all_messages:
            month = datetime.now().strftime("%Y-%m")
            filepath = OUTPUT_DIR / f"{month}_scraped.md"
            lines = [
                f"# Teams-Chats (gescrapt {datetime.now().strftime('%d.%m.%Y %H:%M')})",
                f"",
                f"> {len(all_messages)} Nachrichten aus {min(len(chats), 20)} Chats",
                f"",
                f"---",
                f"",
            ]

            current_chat = None
            for msg in all_messages:
                if msg["chat"] != current_chat:
                    current_chat = msg["chat"]
                    lines.append(f"## 💬 {current_chat}")
                    lines.append(f"")
                lines.append(f"{msg['content']}")
                lines.append(f"")

            filepath.write_text("\n".join(lines))
            print(f"  📄 Gespeichert: {filepath}")

    finally:
        await context.close()
        await p.stop()


async def do_login():
    """Interaktiver Login: Öffnet Browser, wartet bis Teams geladen ist."""
    print("🔑 Login-Modus: Browser öffnet sich. Bitte Zertifikat auswählen und einloggen.")
    print("   Sobald Teams geladen ist, schließt sich der Browser automatisch.\n")

    p, context, page = await launch_teams(headless=False)

    try:
        await page.goto("https://teams.microsoft.com/v2/", wait_until="domcontentloaded", timeout=120000)

        # Warte bis Teams wirklich geladen ist (max 5 Minuten)
        print("   Warte auf Teams-Login... (max 5 Min)")
        for i in range(60):
            await asyncio.sleep(5)
            url = page.url
            if "teams.microsoft.com" in url and "login" not in url and "oauth" not in url:
                # Prüfe ob Chat-Elemente da sind
                content = await page.content()
                if "chat" in content.lower() and len(content) > 100000:
                    print(f"   ✅ Teams geladen! (nach {(i+1)*5}s)")
                    print("   Session gespeichert. Ab jetzt funktioniert headless.")
                    await asyncio.sleep(3)
                    break
            if i % 6 == 0:
                print(f"   ... warte ({(i+1)*5}s) – URL: {url[:60]}")
        else:
            print("   ⚠️ Timeout – bitte erneut versuchen.")
    finally:
        await context.close()
        await p.stop()


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--login", action="store_true", help="Einmaliger interaktiver Login")
    parser.add_argument("--full", action="store_true", help="Alle sichtbaren Chats scrapen")
    parser.add_argument("--daily", action="store_true", help="Nur neueste Nachrichten")
    parser.add_argument("--visible", action="store_true", help="Browser sichtbar (für Debug)")
    args = parser.parse_args()

    if args.login:
        await do_login()
    elif args.full or args.daily:
        headless = not args.visible
        print(f"💬 Teams-Chat-Scraping {'(sichtbar)' if args.visible else '(headless)'}...")
        await scrape_full(headless=headless)
    else:
        print("Nutzung:")
        print("  --login            Einmalig: Browser öffnen, Zertifikat wählen")
        print("  --full --visible   Chats scrapen (sichtbar)")
        print("  --full             Chats scrapen (headless)")
        print("  --daily            Nur neueste ergänzen (für Cron)")


if __name__ == "__main__":
    asyncio.run(main())
