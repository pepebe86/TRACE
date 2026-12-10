"""
Graph API Token Extraktion (SICHTBAR)
=====================================
Öffnet ein Chromium-Fenster, navigiert zu OneNote Web,
und fängt den Graph-API Bearer Token ab.

Nutzung:
    python3 get_graph_token.py          # Token holen (sichtbar)
    python3 get_graph_token.py --test   # Token holen + OneNote-API testen

Nach erfolgreicher Extraktion wird der Token gespeichert in:
    ~/Einheiten PO Workspace/graph_token_cache.json

Der Token kann dann für OneNote-API-Calls verwendet werden.
"""
import asyncio
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

WORKSPACE_DIR = Path.home() / "Einheiten PO Workspace"
BROWSER_DATA_DIR = WORKSPACE_DIR / "o365_browser_data"
GRAPH_TOKEN_CACHE = WORKSPACE_DIR / "graph_token_cache.json"

CERT_ARGS = [
    "--auto-select-certificate-for-urls=*login.microsoftonline.com*",
    "--auto-select-certificate-for-urls=*deutschebahn.com*",
    "--auto-select-certificate-for-urls=*microsoft.com*",
]

TOKEN_LIFETIME_MINUTES = 55


def load_cached_graph_token():
    """Lade Graph-Token aus Cache."""
    if not GRAPH_TOKEN_CACHE.exists():
        return None
    try:
        data = json.loads(GRAPH_TOKEN_CACHE.read_text(encoding="utf-8"))
        ts = datetime.fromisoformat(data["timestamp"])
        age = datetime.now() - ts
        if age < timedelta(minutes=TOKEN_LIFETIME_MINUTES):
            return data
        return None  # Abgelaufen
    except Exception:
        return None


def save_graph_token(token: str, scopes: list = None):
    """Speichere Graph-Token."""
    data = {
        "token": token,
        "scopes": scopes or [],
        "timestamp": datetime.now().isoformat(),
    }
    GRAPH_TOKEN_CACHE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"✅ Token gespeichert: {GRAPH_TOKEN_CACHE}")


async def extract_graph_token(headless: bool = False):
    """
    Öffnet Browser, navigiert zu OneNote, fängt Graph-Token ab.
    headless=False → sichtbares Fenster (für initiale Extraktion)
    """
    from playwright.async_api import async_playwright

    graph_token = [None]
    all_tokens = {}

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DATA_DIR),
            headless=headless,
            args=CERT_ARGS,
        )

        page = context.pages[0] if context.pages else await context.new_page()

        async def handle_request(request):
            auth = request.headers.get("authorization", "")
            if auth.startswith("Bearer ") and len(auth) > 200:
                url = request.url
                if "graph.microsoft.com" in url:
                    graph_token[0] = auth
                    all_tokens["graph"] = auth
                    print(f"  🎯 Graph-Token gefunden! (URL: {url[:80]})")
                elif "onenote.officeapps" in url or "onenote.com" in url:
                    all_tokens["onenote"] = auth
                    print(f"  📝 OneNote-Token gefunden! (URL: {url[:80]})")

        page.on("request", handle_request)

        print("🌐 Öffne OneNote Web...")
        print("   (Falls Login nötig: Bitte im Fenster einloggen)")
        print()

        # Strategie 1: OneNote über Office.com
        try:
            await page.goto(
                "https://www.office.com/launch/onenote",
                wait_until="domcontentloaded",
                timeout=45000,
            )
        except Exception as e:
            print(f"   ⚠️  Timeout bei office.com/launch/onenote: {str(e)[:60]}")

        # Warte auf Token (max 30 Sek)
        print("   ⏳ Warte auf Graph-API-Requests...")
        for i in range(30):
            if graph_token[0]:
                break
            await asyncio.sleep(1)
            if i % 10 == 9:
                print(f"   ... {i+1}s gewartet")

        # Strategie 2: Falls kein Graph-Token, direkt OneNote öffnen
        if not graph_token[0]:
            print("   🔄 Versuche direkten OneNote-Zugang...")
            try:
                await page.goto(
                    "https://onedrive.live.com/onenote",
                    wait_until="domcontentloaded",
                    timeout=30000,
                )
            except:
                pass
            for _ in range(15):
                if graph_token[0]:
                    break
                await asyncio.sleep(1)

        # Strategie 3: SharePoint OneNote (Enterprise)
        if not graph_token[0]:
            print("   🔄 Versuche SharePoint OneNote...")
            try:
                # Lade eine beliebige Graph-Seite
                await page.goto(
                    "https://myapplications.microsoft.com/",
                    wait_until="domcontentloaded",
                    timeout=30000,
                )
            except:
                pass
            for _ in range(15):
                if graph_token[0]:
                    break
                await asyncio.sleep(1)

        # Zeige alle gefundenen Tokens
        print()
        if all_tokens:
            print(f"📋 Tokens gefunden: {list(all_tokens.keys())}")
        else:
            print("❌ Keine Tokens gefunden.")
            print("   Tipp: Stelle sicher dass du in O365 eingeloggt bist.")
            print("   Das Fenster bleibt 30s offen – bitte manuell OneNote öffnen.")
            # Letzte Chance: 30 Sek manuell
            for i in range(30):
                if graph_token[0]:
                    break
                await asyncio.sleep(1)
                if i % 10 == 9:
                    print(f"   ... {i+1}s gewartet")

        await context.close()

    # Ergebnis
    token = graph_token[0] or all_tokens.get("onenote")
    if token:
        save_graph_token(token)
        return token
    else:
        print("\n❌ Token-Extraktion fehlgeschlagen.")
        print("   Bitte starte das Script erneut und logge dich manuell ein.")
        return None


async def test_onenote_access(token: str):
    """Teste OneNote-Zugriff mit dem Token."""
    import httpx

    print("\n🧪 Teste OneNote-API-Zugriff...")

    resp = httpx.get(
        "https://graph.microsoft.com/v1.0/me/onenote/notebooks",
        headers={"Authorization": token},
        timeout=15,
    )

    if resp.status_code == 200:
        data = resp.json()
        notebooks = data.get("value", [])
        print(f"✅ Zugriff erfolgreich! {len(notebooks)} Notebooks gefunden:")
        for nb in notebooks:
            sections = nb.get("sectionCount", "?")
            print(f"   📓 {nb['displayName']} ({sections} Sections)")
        return True
    else:
        print(f"❌ Fehler: HTTP {resp.status_code}")
        print(f"   {resp.text[:200]}")
        return False


async def main():
    do_test = "--test" in sys.argv

    # Erst Cache prüfen
    cached = load_cached_graph_token()
    if cached and not do_test:
        print(f"✅ Gültiger Token im Cache (von {cached['timestamp'][:16]})")
        return cached["token"]

    # Token extrahieren (sichtbar)
    token = await extract_graph_token(headless=False)

    if token and do_test:
        await test_onenote_access(token)

    return token


if __name__ == "__main__":
    asyncio.run(main())
