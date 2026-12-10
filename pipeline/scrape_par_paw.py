"""
Versucht PAR/PAW Dashboard über Playwright zu scrapen.
Nutzt das gleiche Browser-Profil wie der Teams-Scraper (persistente Session).

Nutzung:
    python3 scrape_par_paw.py --visible   (erster Lauf, ggf. Login nötig)
    python3 scrape_par_paw.py             (headless, wenn Session steht)
"""
import asyncio, argparse, json
from pathlib import Path
from playwright.async_api import async_playwright

OUTPUT_DIR = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext"
BROWSER_DATA_DIR = Path.home() / "Documents" / "TRACE" / "pipeline" / "par_paw_browser_data"

PAR_PAW_URL = "https://par-paw.padbs.dbmc.comp.db.de/?perspective=dashboard&id=4f179c63-92e9-407c-83e7-a89c65d35117"

CERT_ARGS = [
    "--auto-select-certificate-for-urls=*login.microsoftonline.com*",
    "--auto-select-certificate-for-urls=*deutschebahn.com*",
    "--auto-select-certificate-for-urls=*microsoft.com*",
    "--auto-select-certificate-for-urls=*db.de*",
    "--auto-select-certificate-for-urls=*dbmc.comp.db.de*",
]


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--visible", action="store_true", help="Browser sichtbar")
    args = parser.parse_args()
    
    headless = not args.visible
    BROWSER_DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    print(f"🔄 PAR/PAW Dashboard scrapen {'(sichtbar)' if args.visible else '(headless)'}...")
    print(f"   URL: {PAR_PAW_URL[:60]}...")
    
    p = await async_playwright().start()
    context = await p.chromium.launch_persistent_context(
        user_data_dir=str(BROWSER_DATA_DIR),
        headless=headless,
        args=CERT_ARGS,
        viewport={"width": 1920, "height": 1080},
        locale="de-DE",
        ignore_https_errors=True,
    )
    
    page = context.pages[0] if context.pages else await context.new_page()
    
    try:
        print("   → Navigiere zu PAR/PAW...")
        try:
            resp = await page.goto(PAR_PAW_URL, wait_until="domcontentloaded", timeout=60000)
            print(f"   HTTP Status: {resp.status if resp else 'keine Antwort'}")
        except Exception as e:
            print(f"   ⚠️ Navigation: {e}")
        
        # Warte auf Seiteninhalt
        print("   ⏳ Warte auf Login (max 3 Min) – bitte im Browser einloggen...")
        for i in range(36):  # 3 Minuten
            await asyncio.sleep(5)
            current_url = page.url
            body_text = await page.evaluate("() => document.body?.innerText?.length || 0")
            if "login" not in current_url.lower() and body_text > 1000:
                print(f"   ✅ Dashboard geladen! (nach {(i+1)*5}s)")
                break
            if i % 6 == 0:
                print(f"   ... warte ({(i+1)*5}s) – URL: {current_url[:60]}")
        
        await asyncio.sleep(3)
        
        # Screenshot
        screenshot_path = OUTPUT_DIR / "par_paw_screenshot.png"
        await page.screenshot(path=str(screenshot_path))
        print(f"   📸 Screenshot: {screenshot_path}")
        
        # URL prüfen (wurde umgeleitet?)
        current_url = page.url
        print(f"   Aktuelle URL: {current_url[:80]}")
        
        # Seiteninhalt prüfen
        content = await page.content()
        body_text = await page.evaluate("() => document.body?.innerText || ''")
        
        print(f"   HTML: {len(content)} Zeichen")
        print(f"   Body-Text: {len(body_text)} Zeichen")
        
        if len(body_text) > 100:
            # Speichere den sichtbaren Text
            text_path = OUTPUT_DIR / "par_paw_content.txt"
            text_path.write_text(body_text[:50000])
            print(f"   📄 Text gespeichert: {text_path}")
            print(f"\n   Erste 500 Zeichen:")
            print(f"   {body_text[:500]}")
        else:
            # Debug HTML speichern
            debug_path = OUTPUT_DIR / "par_paw_debug.html"
            debug_path.write_text(content[:100000])
            print(f"   📄 Debug-HTML: {debug_path}")
            
            if "login" in current_url.lower() or "auth" in current_url.lower():
                print("\n   ❌ Login-Seite – bitte mit --visible starten und einloggen")
            elif "error" in body_text.lower() or "not found" in body_text.lower():
                print("\n   ❌ Fehlerseite")
            else:
                print("\n   ⚠️ Seite scheint leer/nicht geladen. Mögliche Ursachen:")
                print("      - VPN nicht aktiv")
                print("      - Zertifikat nicht ausgewählt")
                print("      - Netzwerk nicht erreichbar (*.db.de)")
    
    finally:
        await context.close()
        await p.stop()


if __name__ == "__main__":
    asyncio.run(main())
