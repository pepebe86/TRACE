"""
O365 Token Manager
Verwaltet Bearer Token für OWA/Outlook REST API.
Nutzt Playwright mit persistentem Browser-Kontext für Silent-Refresh.
"""

import asyncio
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple

from dotenv import load_dotenv

load_dotenv()

# --- Pfade ---
WORKSPACE_DIR = Path.home() / "Einheiten PO Workspace"
WORKSPACE_DIR.mkdir(exist_ok=True)

TOKEN_CACHE_PATH = WORKSPACE_DIR / "mail_token_cache.json"
BROWSER_DATA_DIR = WORKSPACE_DIR / "o365_browser_data"
DAEMON_PID_PATH = WORKSPACE_DIR / "token_daemon.pid"

# --- Konfiguration ---
TOKEN_LIFETIME_MINUTES = 60
REFRESH_THRESHOLD_MINUTES = 50
DB_EMAIL = os.getenv("DB_EMAIL", "")

CERT_ARGS = [
    "--auto-select-certificate-for-urls=*login.microsoftonline.com*",
    "--auto-select-certificate-for-urls=*deutschebahn.com*",
    "--auto-select-certificate-for-urls=*microsoft.com*",
]


def load_cached_token() -> Optional[dict]:
    """Lade Token aus Cache-Datei."""
    if not TOKEN_CACHE_PATH.exists():
        return None
    try:
        data = json.loads(TOKEN_CACHE_PATH.read_text(encoding="utf-8"))
        return data
    except (json.JSONDecodeError, IOError):
        return None


def save_token(auth_token: str, cookie_str: str) -> None:
    """Speichere Token in Cache-Datei."""
    data = {
        "auth_token": auth_token,
        "cookie_str": cookie_str,
        "timestamp": datetime.now().isoformat(),
    }
    TOKEN_CACHE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def token_is_valid(cached: Optional[dict]) -> bool:
    """Prüfe ob Token noch gültig ist (< 60 Min alt)."""
    if not cached or "timestamp" not in cached:
        return False
    try:
        ts = datetime.fromisoformat(cached["timestamp"])
        age = datetime.now() - ts
        return age < timedelta(minutes=TOKEN_LIFETIME_MINUTES)
    except (ValueError, TypeError):
        return False


def token_needs_refresh(cached: Optional[dict]) -> bool:
    """Prüfe ob Token erneuert werden sollte (> 50 Min alt)."""
    if not cached or "timestamp" not in cached:
        return True
    try:
        ts = datetime.fromisoformat(cached["timestamp"])
        age = datetime.now() - ts
        return age >= timedelta(minutes=REFRESH_THRESHOLD_MINUTES)
    except (ValueError, TypeError):
        return True


async def get_token(headless: bool = True) -> Tuple[str, str]:
    """
    Hole gültigen Token. Kaskade:
    1. Cache (< 60 Min)
    2. Silent-Refresh (persistenter Browser-Kontext, headless)
    3. Interaktiver Login (sichtbares Fenster)
    """
    # 1. Versuche Cache
    cached = load_cached_token()
    if token_is_valid(cached) and not token_needs_refresh(cached):
        return cached["auth_token"], cached["cookie_str"]

    # 2. Silent-Refresh oder interaktiver Login
    use_headless = headless and BROWSER_DATA_DIR.exists()
    auth_token, cookie_str = await _browser_login(use_headless)

    # Speichern
    save_token(auth_token, cookie_str)
    return auth_token, cookie_str


async def _browser_login(use_headless: bool = True) -> Tuple[str, str]:
    """Login via Playwright Browser mit Zertifikat."""
    from playwright.async_api import async_playwright

    auth_token = [None]
    cookie_str_result = [None]

    async with async_playwright() as p:
        # Persistenter Kontext für Session-Wiederverwendung
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DATA_DIR),
            headless=use_headless,
            args=CERT_ARGS,
        )

        page = context.pages[0] if context.pages else await context.new_page()

        # Request-Interceptor für Token-Extraktion
        async def handle_request(request):
            if "service.svc" in request.url and not auth_token[0]:
                auth = request.headers.get("authorization", "")
                if auth.startswith("Bearer "):
                    auth_token[0] = auth

        page.on("request", handle_request)

        # Navigiere zu Outlook
        try:
            await page.goto(
                "https://outlook.office.com/mail/inbox",
                wait_until="networkidle",
                timeout=60000,
            )
        except Exception:
            # Timeout ist okay, Token könnte trotzdem abgefangen sein
            pass

        # Falls Login-Seite: E-Mail eingeben
        try:
            email_input = page.locator('input[type="email"]')
            if await email_input.is_visible(timeout=3000):
                await email_input.fill(DB_EMAIL)
                await page.locator('input[type="submit"]').click()
                # Warte auf Redirect nach Login
                await page.wait_for_url("**/mail/**", timeout=60000)
        except Exception:
            pass

        # Warte kurz auf Token-Extraktion
        for _ in range(30):
            if auth_token[0]:
                break
            await asyncio.sleep(1)

        # Falls immer noch kein Token: Seite neu laden
        if not auth_token[0]:
            try:
                await page.reload(wait_until="networkidle", timeout=30000)
                for _ in range(10):
                    if auth_token[0]:
                        break
                    await asyncio.sleep(1)
            except Exception:
                pass

        # Cookies extrahieren
        cookies = await context.cookies()
        cookie_str_result[0] = "; ".join(
            [f"{c['name']}={c['value']}" for c in cookies]
        )

        await context.close()

    if not auth_token[0]:
        # Fallback: Nicht-headless Versuch
        if use_headless:
            return await _browser_login(use_headless=False)
        raise RuntimeError(
            "Token-Extraktion fehlgeschlagen. Bitte manuell in Outlook einloggen."
        )

    return auth_token[0], cookie_str_result[0] or ""


async def refresh_if_needed() -> Tuple[str, str]:
    """Prüfe und erneuere Token falls nötig."""
    cached = load_cached_token()
    if token_is_valid(cached) and not token_needs_refresh(cached):
        return cached["auth_token"], cached["cookie_str"]
    return await get_token(headless=True)


# --- Daemon-Modus ---

def start_daemon():
    """Starte Token-Refresh-Daemon im Hintergrund."""
    pid = os.getpid()
    DAEMON_PID_PATH.write_text(str(pid))
    print(f"Token-Daemon gestartet (PID: {pid})")

    async def _daemon_loop():
        while True:
            try:
                await refresh_if_needed()
            except Exception as e:
                print(f"Token-Refresh fehlgeschlagen: {e}", file=sys.stderr)
            await asyncio.sleep(120)  # Alle 2 Minuten prüfen

    asyncio.run(_daemon_loop())


def stop_daemon():
    """Stoppe laufenden Daemon."""
    if DAEMON_PID_PATH.exists():
        pid = int(DAEMON_PID_PATH.read_text().strip())
        try:
            os.kill(pid, 9)
            print(f"Daemon (PID: {pid}) gestoppt.")
        except ProcessLookupError:
            print("Daemon war nicht mehr aktiv.")
        DAEMON_PID_PATH.unlink(missing_ok=True)


# --- CLI ---

if __name__ == "__main__":
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        if cmd == "daemon":
            start_daemon()
        elif cmd == "stop":
            stop_daemon()
        elif cmd == "refresh":
            token, cookies = asyncio.run(get_token(headless=True))
            print(json.dumps({"status": "ok", "token_length": len(token)}))
        elif cmd == "status":
            cached = load_cached_token()
            if token_is_valid(cached):
                print(json.dumps({"status": "valid", "timestamp": cached["timestamp"]}))
            else:
                print(json.dumps({"status": "expired_or_missing"}))
        else:
            print(f"Unbekannter Befehl: {cmd}", file=sys.stderr)
            sys.exit(1)
    else:
        # Default: Token holen und Status ausgeben
        token, cookies = asyncio.run(get_token(headless=True))
        print(json.dumps({"status": "ok", "token_length": len(token)}))
