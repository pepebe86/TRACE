"""
Teams-Chat-Scraper: Login + Scrape in einem Durchgang.

Strategie:
- Öffnet Chromium sichtbar
- Du loggst dich ein (Zertifikat)
- Sobald Teams geladen: scrapt automatisch alle sichtbaren Chats
- Speichert Session persistent für spätere headless-Versuche

Nutzung:
    python3 teams_login_and_scrape.py

Output: ~/Documents/TRACE/data/tageskontext/teams/YYYY-MM_scraped.md
"""
import asyncio, json, re
from pathlib import Path
from datetime import datetime
from playwright.async_api import async_playwright

OUTPUT_DIR = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "teams"
BROWSER_DATA_DIR = Path.home() / "Documents" / "TRACE" / "pipeline" / "teams_browser_data"

CERT_ARGS = [
    "--auto-select-certificate-for-urls=*login.microsoftonline.com*",
    "--auto-select-certificate-for-urls=*deutschebahn.com*",
    "--auto-select-certificate-for-urls=*microsoft.com*",
]


async def wait_for_teams_loaded(page, timeout=300):
    """Wartet bis Teams Chat-Bereich geladen ist."""
    print("   ⏳ Warte auf Teams-Login und Chat-Bereich...")
    for i in range(timeout // 5):
        await asyncio.sleep(5)
        url = page.url
        
        # Noch auf Login-Seite?
        if "login.microsoftonline" in url:
            if i % 6 == 0:
                print(f"   ... Login-Seite ({(i+1)*5}s) – bitte Zertifikat wählen")
            continue
        
        # Teams geladen? Prüfe auf Chat-Elemente
        try:
            # Teams v2 nutzt React – warte auf substantiellen Content
            body_len = await page.evaluate("document.body.innerHTML.length")
            if body_len > 50000:
                # Versuche Chat-Liste zu finden
                chat_items = await page.evaluate("""
                    () => {
                        // Teams v2: Chat-Liste ist eine scrollbare Liste
                        const items = document.querySelectorAll('[data-tid*="chat"], [class*="chatList"] li, [role="listitem"], [class*="ChatListItem"]');
                        return items.length;
                    }
                """)
                if chat_items > 0:
                    print(f"   ✅ Teams geladen! {chat_items} Chat-Elemente gefunden (nach {(i+1)*5}s)")
                    return True
                
                # Alternative: Prüfe ob die Seite "Chat" im Titel/Nav hat
                has_chat_nav = await page.evaluate("""
                    () => {
                        const text = document.body.innerText;
                        return text.includes('Chat') && text.length > 1000;
                    }
                """)
                if has_chat_nav and body_len > 200000:
                    print(f"   ✅ Teams geladen! (Content-Größe: {body_len}) (nach {(i+1)*5}s)")
                    return True
                    
                if i % 6 == 0:
                    print(f"   ... Teams lädt ({(i+1)*5}s, body={body_len})")
        except Exception:
            pass
    
    print("   ⚠️ Timeout nach 5 Minuten")
    return False


async def navigate_to_chats(page):
    """Navigiert zum Chat-Bereich."""
    # Klicke auf Chat in der linken Navigation
    try:
        # Verschiedene Selektoren für den Chat-Button
        chat_selectors = [
            'button[data-tid="app-bar-chat-button"]',
            '[aria-label="Chat"]',
            'button:has-text("Chat")',
            '#app-bar-chat-button',
        ]
        for sel in chat_selectors:
            btn = page.locator(sel).first
            if await btn.is_visible(timeout=3000):
                await btn.click()
                await asyncio.sleep(3)
                print("   📍 Chat-Bereich aktiv")
                return True
    except Exception:
        pass
    
    # Fallback: Direkte URL
    try:
        await page.goto("https://teams.microsoft.com/v2/chats", wait_until="domcontentloaded", timeout=15000)
        await asyncio.sleep(5)
        print("   📍 Chat-URL direkt geladen")
        return True
    except Exception:
        pass
    
    return False


async def extract_chat_list(page):
    """Extrahiert alle Chat-Einträge aus der linken Spalte."""
    chats = await page.evaluate("""
        () => {
            const results = [];
            
            // Strategie 1: Alle Elemente mit erkennbarem Chat-Pattern
            const allElements = document.querySelectorAll('[role="listitem"], [data-tid*="chat"], [class*="chat-list"] > *, [class*="ChatList"] > *');
            
            for (const el of allElements) {
                const text = el.innerText?.trim();
                if (text && text.length > 3 && text.length < 500) {
                    const lines = text.split('\\n').filter(l => l.trim());
                    if (lines.length >= 1) {
                        results.push({
                            name: lines[0]?.trim()?.substring(0, 100),
                            preview: lines.slice(1).join(' ').trim().substring(0, 200),
                            selector: el.getAttribute('data-tid') || el.getAttribute('id') || ''
                        });
                    }
                }
            }
            
            // Strategie 2: Falls leer, versuche über innerText-Splitting
            if (results.length === 0) {
                const chatArea = document.querySelector('[class*="chatList"], [class*="chat-list"], [data-tid="chat-list"], [role="tree"]');
                if (chatArea) {
                    const items = chatArea.querySelectorAll(':scope > *');
                    for (const item of items) {
                        const text = item.innerText?.trim();
                        if (text && text.length > 3) {
                            const lines = text.split('\\n').filter(l => l.trim());
                            results.push({
                                name: lines[0]?.trim()?.substring(0, 100),
                                preview: lines.slice(1).join(' ').trim().substring(0, 200),
                            });
                        }
                    }
                }
            }
            
            return results;
        }
    """)
    return chats


async def extract_current_chat_messages(page):
    """Extrahiert alle sichtbaren Nachrichten aus dem aktuell offenen Chat."""
    messages = await page.evaluate("""
        () => {
            const results = [];
            
            // Nachrichten finden - verschiedene Strategien
            const selectors = [
                '[data-tid*="message"]',
                '[class*="message-body"]', 
                '[class*="MessageBody"]',
                '[role="listitem"][class*="message"]',
                '[class*="chat-message"]',
                '[class*="ChatMessage"]',
            ];
            
            let messageEls = [];
            for (const sel of selectors) {
                messageEls = document.querySelectorAll(sel);
                if (messageEls.length > 0) break;
            }
            
            // Fallback: Alle Elemente im Nachrichtenbereich
            if (messageEls.length === 0) {
                const msgArea = document.querySelector('[class*="message-list"], [class*="MessageList"], [data-tid="message-pane"], [role="log"]');
                if (msgArea) {
                    messageEls = msgArea.querySelectorAll(':scope > *');
                }
            }
            
            for (const el of messageEls) {
                const text = el.innerText?.trim();
                if (text && text.length > 2 && text.length < 2000) {
                    results.push(text);
                }
            }
            
            return results;
        }
    """)
    return messages


async def scroll_up_to_load_history(page, scrolls=10):
    """Scrollt im Chat nach oben um ältere Nachrichten zu laden."""
    for i in range(scrolls):
        try:
            await page.evaluate("""
                () => {
                    const msgArea = document.querySelector('[class*="message-list"], [class*="MessageList"], [data-tid="message-pane"], [role="log"], [class*="scroll"]');
                    if (msgArea) {
                        msgArea.scrollTop = 0;
                    }
                }
            """)
            await asyncio.sleep(1)
        except Exception:
            break


async def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    BROWSER_DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    print("💬 Teams Chat-Scraper (Login + Scrape)")
    print("=" * 50)
    print("   Browser öffnet sich. Bitte Zertifikat auswählen.")
    print("   Danach scrapt das Script automatisch deine Chats.")
    print()
    
    p = await async_playwright().start()
    context = await p.chromium.launch_persistent_context(
        user_data_dir=str(BROWSER_DATA_DIR),
        headless=False,
        args=CERT_ARGS,
        viewport={"width": 1400, "height": 900},
        locale="de-DE",
    )
    
    page = context.pages[0] if context.pages else await context.new_page()
    
    try:
        # 1. Teams öffnen
        await page.goto("https://teams.microsoft.com/v2/", wait_until="domcontentloaded", timeout=60000)
        
        # 2. Warten auf Login
        loaded = await wait_for_teams_loaded(page)
        if not loaded:
            # Screenshot für Debug
            await page.screenshot(path=str(OUTPUT_DIR / "teams_debug.png"))
            print("   ❌ Teams nicht geladen. Screenshot gespeichert.")
            return
        
        await asyncio.sleep(3)
        
        # 3. Zum Chat navigieren
        await navigate_to_chats(page)
        await asyncio.sleep(3)
        
        # 4. Chat-Liste extrahieren
        print("\n📋 Extrahiere Chat-Liste...")
        chats = await extract_chat_list(page)
        print(f"   {len(chats)} Chats gefunden")
        
        if not chats:
            # Debug: Speichere was wir sehen
            content = await page.content()
            (OUTPUT_DIR / "debug_teams_loaded.html").write_text(content[:200000])
            await page.screenshot(path=str(OUTPUT_DIR / "teams_loaded_screenshot.png"))
            print("   ⚠️ Keine Chats per Selektor gefunden.")
            print("   📄 Debug-Dateien gespeichert. Versuche Fallback...")
            
            # Fallback: Gesamten sichtbaren Text der Seite extrahieren
            all_text = await page.evaluate("() => document.body.innerText")
            if len(all_text) > 500:
                filepath = OUTPUT_DIR / f"teams_raw_text_{datetime.now().strftime('%Y%m%d')}.md"
                filepath.write_text(f"# Teams – Raw Text Export ({datetime.now().strftime('%d.%m.%Y %H:%M')})\n\n{all_text}")
                print(f"   ✅ Fallback: Gesamter sichtbarer Text gespeichert ({len(all_text)} Zeichen)")
                print(f"   📄 {filepath}")
            return
        
        # 5. Durch Chats navigieren und Nachrichten extrahieren
        print(f"\n📨 Scrape Nachrichten aus {min(len(chats), 20)} Chats...")
        all_messages = []
        
        for i, chat in enumerate(chats[:20]):
            chat_name = chat.get("name", f"Chat {i+1}")
            print(f"   [{i+1}/{min(len(chats), 20)}] {chat_name[:40]}...")
            
            # Chat anklicken über Index in der Liste (robuster als Text-Match)
            try:
                # Klicke das i-te listitem Element
                clicked = await page.evaluate(f"""
                    (index) => {{
                        const items = document.querySelectorAll('[role="listitem"], [data-tid*="chat"], [class*="ChatListItem"], [class*="chatList"] > *');
                        if (items[index]) {{
                            items[index].click();
                            return true;
                        }}
                        return false;
                    }}
                """, i)
                
                if not clicked:
                    print(f"      ⚠️ Nicht klickbar, überspringe")
                    continue
                
                await asyncio.sleep(3)
                
                # Nach oben scrollen für mehr History
                await scroll_up_to_load_history(page, scrolls=3)
                await asyncio.sleep(1)
                
                # Nachrichten extrahieren
                messages = await extract_current_chat_messages(page)
                for msg in messages:
                    all_messages.append({
                        "chat": chat_name,
                        "content": msg[:500],
                    })
                print(f"      → {len(messages)} Nachrichten")
                
            except Exception as e:
                print(f"      ⚠️ Fehler: {str(e)[:60]}, überspringe")
                continue
        
        # 6. Speichern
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
            print(f"\n✅ {len(all_messages)} Nachrichten gespeichert: {filepath}")
        else:
            print("\n⚠️ Keine Nachrichten extrahiert.")
    
    except Exception as e:
        print(f"\n❌ Fehler: {e}")
        await page.screenshot(path=str(OUTPUT_DIR / "teams_error.png"))
    
    finally:
        print("\n🔒 Browser wird geschlossen...")
        await context.close()
        await p.stop()


if __name__ == "__main__":
    asyncio.run(main())
