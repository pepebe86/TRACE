"""
Fetcht Mails aus 2024+2025, speichert Body in Archiv-DB, Metadaten in Haupt-DB.
Taggt danach per Remote-LLM (Summary+Tags in Haupt-DB).

Ablauf:
1. Fetch alle Mails 2024-01-01 bis 2025-12-31 mit Body (paginiert)
2. Metadaten → kontext.db (mails), Body → kontext_archiv.db (mails_volltext + FTS5)
3. Tagging per Remote-LLM → kontext.db (summary, tags, projekt)

Token wird alle 50 Min refreshed.

Nutzung:
    python3 -u fetch_and_tag_history.py
"""
import asyncio, json, sys, re, sqlite3, time
from pathlib import Path
from datetime import datetime, timedelta
from html.parser import HTMLParser
import httpx

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
REMOTE_LLM = "http://127.0.0.1:4711/v1/chat/completions"
MODEL = _CENTRAL_MODEL

# API-URL (richtige Audience!)
API_BASE = "https://outlook.office.com/api/v2.0/me/mailfolders/inbox/messages"

# Filter: Spam/Automatik
FILTER_SENDERS = {
    "db digitalshop", "mirt.ems@ems-db.de", "db.systel.leitungsbereitschaft",
    "quarantänebenachrichtigung", "noreply@deutschebahn.com",
    "debi_noreply@deutschebahn.com", "sharepoint online", "planview",
    "workflow-system", "sat-servicedesk", "microsoft outlook",
    "db.systel.infra.mojo", "db.systel.businesscontrolling.tim",
    "pega wolv", "efko", "1password", "linkedin", "xing",
}

FILTER_SUBJECTS = [
    r"^Bestellposition wartet auf Genehmigung",
    r"^Requested Item awaits approval",
    r"^IT-Störungsstatus",
    r"^IT-Notfallstatus",
    r"^Quarantäne",
    r"^Microsoft 365-Sicherheit",
    r"^Untermonatige Benachrichtigung",
    r"^\[InPro\] Ihre Rechnungen",
    r"^DeBI: Offene Rezertifizierung",
    r"^PAN - ungenutzer Workspace",
    r"^Probealarm zur Bereitschaftswoche",
    r"^Beginn der Leitungsbereitschaft",
    r"^DB Welt",
]
FILTER_SUBJECT_RX = [re.compile(p, re.IGNORECASE) for p in FILTER_SUBJECTS]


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
    except:
        return ""
    return s.get_text()


def should_filter(sender_name, subject):
    for f in FILTER_SENDERS:
        if f in sender_name.lower():
            return True
    for rx in FILTER_SUBJECT_RX:
        if rx.search(subject):
            return True
    return False


async def fetch_mails_period(start_date, end_date):
    """Fetcht alle Mails eines Zeitraums mit Body."""
    token, cookies = await get_token(headless=False)
    headers = {'Authorization': token, 'Cookie': cookies}
    token_time = time.time()

    url = (
        f'{API_BASE}?$top=50&$orderby=ReceivedDateTime asc'
        f'&$filter=ReceivedDateTime ge {start_date}T00:00:00Z and ReceivedDateTime lt {end_date}T00:00:00Z'
        f'&$select=Subject,From,ReceivedDateTime,Body,BodyPreview,IsRead,HasAttachments'
    )

    conn_main = sqlite3.connect(str(DB_PATH), timeout=60)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=60)

    fetched = 0
    saved = 0
    filtered = 0
    page = 0

    async with httpx.AsyncClient(headers={"Authorization": "Bearer 5201"}, timeout=30.0) as client:
        while url:
            page += 1

            # Token-Refresh alle 50 Minuten
            if time.time() - token_time > 3000:
                print(f"  🔄 Token-Refresh...")
                token, cookies = await get_token(headless=False)
                headers = {'Authorization': token, 'Cookie': cookies}
                token_time = time.time()

            resp = await client.get(url, headers=headers)
            if resp.status_code == 401:
                print(f"  ⚠️ 401 – Token-Refresh...")
                token, cookies = await get_token(headless=False)
                headers = {'Authorization': token, 'Cookie': cookies}
                token_time = time.time()
                resp = await client.get(url, headers=headers)
            
            if resp.status_code != 200:
                print(f"  ❌ HTTP {resp.status_code}, stoppe.")
                break

            data = resp.json()
            items = data.get('value', [])
            if not items:
                break

            for item in items:
                fetched += 1
                from_data = item.get('From', {}).get('EmailAddress', {})
                sender_name = from_data.get('Name', '')
                sender_email = from_data.get('Address', '')
                subject = item.get('Subject', '')
                date = item.get('ReceivedDateTime', '')[:19]
                month = date[:7]
                is_read = 1 if item.get('IsRead') else 0
                has_attachments = 1 if item.get('HasAttachments') else 0
                preview = item.get('BodyPreview', '')[:200]
                body_html = item.get('Body', {}).get('Content', '')
                body_text = strip_html(body_html)

                # Filter
                if should_filter(sender_name, subject):
                    filtered += 1
                    continue

                # Haupt-DB: Metadaten + Preview
                try:
                    conn_main.execute("""
                        INSERT OR IGNORE INTO mails (date, sender_name, sender_email, subject, body, month, is_read, has_attachments)
                        VALUES (?,?,?,?,?,?,?,?)
                    """, (date, sender_name, sender_email, subject, preview, month, is_read, has_attachments))
                except:
                    pass

                # Archiv-DB: Voller Body
                if body_text and len(body_text) > 20:
                    mail_id = conn_main.execute("SELECT id FROM mails WHERE date=? AND sender_name=? AND subject=?",
                                               (date, sender_name, subject)).fetchone()
                    if mail_id:
                        try:
                            conn_arch.execute("INSERT OR IGNORE INTO mails_volltext (mail_id, body_full) VALUES (?,?)",
                                           (mail_id[0], body_text[:5000]))
                        except:
                            pass

                saved += 1

            conn_main.commit()
            conn_arch.commit()
            url = data.get('@odata.nextLink', '')

            if page % 20 == 0:
                print(f"  Seite {page}: {fetched} gefetcht, {saved} gespeichert, {filtered} gefiltert")

    # FTS5 aktualisieren
    conn_arch.execute("INSERT INTO fts_mails(fts_mails) VALUES('rebuild')")
    conn_arch.commit()

    conn_main.close()
    conn_arch.close()

    return fetched, saved, filtered


async def main():
    print("📧 Fetch & Tag History (2024 + 2025)")
    print("=" * 50)
    
    # Phase 1: Fetch
    for year, start, end in [('2024', '2024-01-01', '2025-01-01'), ('2025', '2025-01-01', '2026-01-01')]:
        print(f"\n📅 {year}:")
        fetched, saved, filtered = await fetch_mails_period(start, end)
        print(f"  ✅ {year}: {fetched} gefetcht, {saved} gespeichert, {filtered} gefiltert")

    # Phase 2: Tagging (nur ungetaggte)
    print(f"\n🏷️ Tagging ungetaggter Mails...")
    conn = sqlite3.connect(str(DB_PATH), timeout=60)
    remaining = conn.execute("SELECT COUNT(*) FROM mails WHERE summary IS NULL OR summary = ''").fetchone()[0]
    print(f"  {remaining} Mails zu taggen")
    conn.close()

    if remaining > 0:
        # Starte Tagging als separaten Prozess
        import subprocess
        subprocess.Popen(
            [sys.executable, '-u', str(Path(__file__).parent / 'tag_mails_llm.py')],
            stdout=open(str(Path.home() / 'Documents/TRACE/data/tageskontext/tag_mails.log'), 'w'),
            stderr=subprocess.STDOUT,
        )
        print(f"  🔄 Tagging-Job gestartet (Hintergrund)")

    print(f"\n✅ Fetch abgeschlossen. Tagging läuft im Hintergrund.")


if __name__ == "__main__":
    asyncio.run(main())
