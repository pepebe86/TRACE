"""
Baut eine Wissensbasis aus allen Mails seit 01.01.2026 auf.

Strategie:
- Fetcht ALLE Mails mit Body (paginiert, ~5000+)
- Filtert Spam/Automatik raus (Digitalshop, MIRT, Quarantäne, etc.)
- Extrahiert pro Mail: Datum, Absender, Betreff, Body (Text, max 1000 Zeichen)
- Gruppiert nach Monat → eine Markdown-Datei pro Monat
- Wöchentlicher Cron ergänzt nur die aktuelle Woche (inkrementell)

Nutzung:
    # Initialer Lauf (komplett seit 01.01.2026):
    python3 build_mail_kontext.py --full

    # Wöchentlicher Lauf (nur letzte 7 Tage ergänzen):
    python3 build_mail_kontext.py --weekly

Output: ~/Documents/TRACE/data/tageskontext/mails/YYYY-MM.md
"""
import json, sys, asyncio, argparse, re
from pathlib import Path
from datetime import datetime, timedelta
from html.parser import HTMLParser
import httpx

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token

OUTPUT_DIR = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "mails"
MAX_BODY_LEN = 1000
MAX_PAGES = 200  # Safety limit

# Absender die gefiltert werden (Spam, Automatik, Newsletter)
FILTER_SENDERS = {
    "db digitalshop", "mirt.ems@ems-db.de", "db.systel.leitungsbereitschaft",
    "quarantänebenachrichtigung", "noreply@deutschebahn.com",
    "debi_noreply@deutschebahn.com", "sharepoint online", "planview",
    "workflow-system", "sat-servicedesk", "microsoft outlook",
    "db.systel.infra.mojo", "db.systel.businesscontrolling.tim",
    "pega wolv", "efko", "1password", "linkedin", "xing",
}

# Betreff-Patterns die gefiltert werden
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
    r"^Neuigkeiten, die Sie möglicherweise",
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
        raw = ' '.join(self.text)
        # Collapse whitespace
        return re.sub(r'\s+', ' ', raw).strip()


def strip_html(html_str):
    if not html_str:
        return ""
    s = HTMLStripper()
    try:
        s.feed(html_str)
    except Exception:
        return ""
    return s.get_text()


def should_filter(mail):
    """Prüft ob eine Mail gefiltert werden soll."""
    sender = mail.get("from_name", "").lower()
    email = mail.get("from_email", "").lower()
    subject = mail.get("subject", "")

    # Sender-Filter
    for f in FILTER_SENDERS:
        if f in sender or f in email:
            return True

    # Betreff-Filter
    for rx in FILTER_SUBJECT_RX:
        if rx.search(subject):
            return True

    return False


async def fetch_mails(since_date, until_date=None):
    """Fetcht Mails mit Body in einem Zeitraum."""
    try:
        token, cookies = await get_token(headless=True)
    except Exception as e:
        print(f"❌ Token-Refresh fehlgeschlagen: {e}")
        sys.exit(1)

    headers = {"Authorization": token, "Cookie": cookies}

    filter_str = f"ReceivedDateTime ge {since_date}"
    if until_date:
        filter_str += f" and ReceivedDateTime lt {until_date}"

    url = (
        "https://outlook.office.com/api/v2.0/me/mailfolders/inbox/messages"
        f"?$top=50&$orderby=ReceivedDateTime asc"
        f"&$filter={filter_str}"
        f"&$select=Subject,From,ToRecipients,ReceivedDateTime,Body,BodyPreview,IsRead"
    )

    all_mails = []
    page = 0

    async with httpx.AsyncClient(timeout=60.0) as client:
        next_url = url
        while next_url and page < MAX_PAGES:
            page += 1
            if page % 10 == 1:
                print(f"  Seite {page}... ({len(all_mails)} Mails)")
            resp = await client.get(next_url, headers=headers)
            if resp.status_code != 200:
                print(f"❌ HTTP {resp.status_code}: {resp.text[:200]}")
                break
            data = resp.json()
            items = data.get("value", [])
            if not items:
                break
            for item in items:
                from_data = item.get("From", {}).get("EmailAddress", {})
                body_raw = item.get("Body", {}).get("Content", "")
                body_text = strip_html(body_raw)

                mail = {
                    "subject": item.get("Subject", ""),
                    "from_name": from_data.get("Name", ""),
                    "from_email": from_data.get("Address", ""),
                    "date": item.get("ReceivedDateTime", "")[:19],
                    "month": item.get("ReceivedDateTime", "")[:7],
                    "body": body_text[:MAX_BODY_LEN],
                    "preview": item.get("BodyPreview", "")[:200],
                }
                all_mails.append(mail)

            next_url = data.get("@odata.nextLink", "")

    print(f"✅ {len(all_mails)} Mails gefetcht (Seiten: {page})")
    return all_mails


def write_monthly_files(mails):
    """Schreibt gefilterte Mails als monatliche Markdown-Dateien."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Gruppiere nach Monat
    by_month = {}
    filtered_count = 0
    for mail in mails:
        if should_filter(mail):
            filtered_count += 1
            continue
        month = mail["month"]
        if month not in by_month:
            by_month[month] = []
        by_month[month].append(mail)

    print(f"📊 {len(mails)} total, {filtered_count} gefiltert, {len(mails) - filtered_count} relevant")

    for month, month_mails in sorted(by_month.items()):
        filepath = OUTPUT_DIR / f"{month}.md"
        lines = [
            f"# Mail-Kontext {month}",
            f"",
            f"> {len(month_mails)} relevante Mails (Spam/Automatik gefiltert)",
            f"",
            f"---",
            f"",
        ]

        for mail in month_mails:
            date_short = mail["date"][5:16].replace("T", " ")
            sender = mail["from_name"] or mail["from_email"]
            subject = mail["subject"]
            body = mail["body"]

            lines.append(f"### [{date_short}] {sender}: {subject}")
            if body and len(body) > 20:
                # Kürze auf sinnvollen Text
                lines.append(f"")
                lines.append(f"{body}")
            lines.append(f"")
            lines.append(f"---")
            lines.append(f"")

        filepath.write_text("\n".join(lines))
        print(f"  📄 {filepath.name}: {len(month_mails)} Mails")

    return by_month


def append_weekly(mails):
    """Ergänzt nur neue Mails zum aktuellen Monats-File."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    added = 0
    for mail in mails:
        if should_filter(mail):
            continue

        month = mail["month"]
        filepath = OUTPUT_DIR / f"{month}.md"

        date_short = mail["date"][5:16].replace("T", " ")
        sender = mail["from_name"] or mail["from_email"]
        subject = mail["subject"]
        body = mail["body"]

        # Prüfe ob Mail schon existiert (einfacher Duplikat-Check über Betreff+Datum)
        existing = filepath.read_text() if filepath.exists() else ""
        check_str = f"[{date_short}] {sender}: {subject}"
        if check_str in existing:
            continue

        entry = f"\n### [{date_short}] {sender}: {subject}\n\n{body}\n\n---\n"

        if not filepath.exists():
            header = f"# Mail-Kontext {month}\n\n> Relevante Mails (Spam/Automatik gefiltert)\n\n---\n"
            filepath.write_text(header + entry)
        else:
            with open(filepath, "a") as f:
                f.write(entry)
        added += 1

    print(f"✅ {added} neue Mails ergänzt")


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="Kompletter Lauf seit 01.01.2026")
    parser.add_argument("--weekly", action="store_true", help="Nur letzte 7 Tage ergänzen")
    args = parser.parse_args()

    if args.full:
        print("📧 Lade ALLE Mails seit 01.01.2026 mit Body...")
        mails = await fetch_mails("2026-01-01T00:00:00Z")
        write_monthly_files(mails)
    elif args.weekly:
        since = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%dT00:00:00Z")
        print(f"📧 Lade Mails der letzten 7 Tage (seit {since[:10]})...")
        mails = await fetch_mails(since)
        append_weekly(mails)
    else:
        print("Bitte --full oder --weekly angeben.")
        print("  --full    Kompletter Lauf seit 01.01.2026")
        print("  --weekly  Nur letzte 7 Tage ergänzen (für Cron)")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
