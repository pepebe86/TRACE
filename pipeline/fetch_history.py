"""
Fetcht alle Mails seit 01.01.2026 und erstellt eine kompakte Zusammenfassung
als Kontext-Datei (Themen, häufige Kontakte, Projekte).

Nutzung:
    python3 fetch_history.py

Output: ~/Documents/TRACE/data/tageskontext/mail_historie.md
"""
import json, sys, asyncio
from pathlib import Path
from datetime import datetime
from collections import Counter, defaultdict
import httpx

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token

SINCE = "2026-01-01T00:00:00Z"
MAX_PAGES = 100  # Safety limit (50 mails/page = max 5000 mails)


async def fetch_all_mails():
    """Fetcht alle Mails seit 01.01.2026 (paginiert)."""
    try:
        token, cookies = await get_token(headless=True)
    except Exception as e:
        print(f"❌ Token-Refresh fehlgeschlagen: {e}")
        sys.exit(1)

    headers = {"Authorization": token, "Cookie": cookies}
    url = (
        "https://outlook.office.com/api/v2.0/me/mailfolders/inbox/messages"
        f"?$top=50&$orderby=ReceivedDateTime desc"
        f"&$filter=ReceivedDateTime ge {SINCE}"
        f"&$select=Subject,From,ReceivedDateTime,IsRead,HasAttachments,ConversationId"
    )

    all_mails = []
    page = 0

    async with httpx.AsyncClient(timeout=60.0) as client:
        next_url = url
        while next_url and page < MAX_PAGES:
            page += 1
            print(f"  Seite {page}... ({len(all_mails)} Mails bisher)")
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
                all_mails.append({
                    "subject": item.get("Subject", ""),
                    "from_name": from_data.get("Name", ""),
                    "from_email": from_data.get("Address", ""),
                    "date": item.get("ReceivedDateTime", "")[:10],
                    "month": item.get("ReceivedDateTime", "")[:7],
                    "is_read": item.get("IsRead", False),
                    "has_attachments": item.get("HasAttachments", False),
                })
            next_url = data.get("@odata.nextLink", "")

    print(f"✅ {len(all_mails)} Mails gefetcht (Seiten: {page})")
    return all_mails


def analyze_mails(mails):
    """Erstellt eine Zusammenfassung der Mail-Historie."""
    # Top-Absender
    sender_counter = Counter(m["from_name"] for m in mails if m["from_name"])
    
    # Mails pro Monat
    monthly = Counter(m["month"] for m in mails)
    
    # Häufige Betreff-Keywords (Projekte erkennen)
    keywords = Counter()
    ignore_words = {"re:", "aw:", "fw:", "wg:", "angenommen:", "abgelehnt:", 
                    "automatische", "antwort:", "mit", "und", "der", "die", 
                    "das", "für", "von", "den", "des", "ein", "eine", "ist",
                    "im", "am", "zu", "auf", "an", "in", "bei", "aus", "vom",
                    "als", "zur", "zum", "ab", "bis", "new", "your", "the",
                    "update", "updated", "info", "information", "fwd:", "einladung:",
                    "reminder:", "erinnerung:", "-", "–", "|"}
    for m in mails:
        words = m["subject"].lower().split()
        for w in words:
            clean = w.strip("[]():#.,!?\"'")
            if len(clean) > 2 and clean not in ignore_words:
                keywords[clean] += 1

    # Top-Themen (Betreff-Anfänge, dedupliziert nach ConversationId-Proxy)
    subject_themes = Counter()
    for m in mails:
        subj = m["subject"]
        # Entferne Re:/AW:/Fw: Prefix
        for prefix in ["Re: ", "AW: ", "Fw: ", "WG: ", "Angenommen: ", "Abgelehnt: "]:
            while subj.startswith(prefix):
                subj = subj[len(prefix):]
        if subj and len(subj) > 5:
            subject_themes[subj[:80]] += 1

    return {
        "total": len(mails),
        "top_senders": sender_counter.most_common(30),
        "monthly": sorted(monthly.items()),
        "top_keywords": keywords.most_common(50),
        "top_threads": subject_themes.most_common(40),
        "unread": sum(1 for m in mails if not m["is_read"]),
        "with_attachments": sum(1 for m in mails if m["has_attachments"]),
    }


def generate_markdown(analysis):
    """Erzeugt lesbares Markdown aus der Analyse."""
    lines = [
        f"# Mail-Historie seit 01.01.2026",
        f"",
        f"> Erstellt: {datetime.now().strftime('%d.%m.%026 %H:%M')}",
        f"> Gesamt: **{analysis['total']} Mails** | Ungelesen: {analysis['unread']} | Mit Anhang: {analysis['with_attachments']}",
        f"",
        f"---",
        f"",
        f"## 📊 Volumen pro Monat",
        f"",
    ]
    for month, count in analysis["monthly"]:
        bar = "█" * (count // 20) + "░" * max(0, 10 - count // 20)
        lines.append(f"| {month} | {bar} | {count} |")
    
    lines.extend([
        f"",
        f"---",
        f"",
        f"## 👤 Häufigste Absender (Top 30)",
        f"",
        f"| # | Name | Mails |",
        f"|---|------|-------|",
    ])
    for i, (name, count) in enumerate(analysis["top_senders"], 1):
        lines.append(f"| {i} | {name} | {count} |")

    lines.extend([
        f"",
        f"---",
        f"",
        f"## 🔑 Häufigste Betreff-Keywords (Projekte/Themen)",
        f"",
    ])
    for word, count in analysis["top_keywords"][:40]:
        if count >= 5:
            lines.append(f"- **{word}** ({count}x)")

    lines.extend([
        f"",
        f"---",
        f"",
        f"## 📧 Häufigste Konversationen (Top 30)",
        f"",
    ])
    for subj, count in analysis["top_threads"][:30]:
        if count >= 3:
            lines.append(f"- [{count}x] {subj}")

    return "\n".join(lines)


async def main():
    print("📧 Fetche Mail-Historie seit 01.01.2026...")
    mails = await fetch_all_mails()
    
    if not mails:
        print("❌ Keine Mails gefunden.")
        return

    print("📊 Analysiere...")
    analysis = analyze_mails(mails)
    
    md = generate_markdown(analysis)
    
    output = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "mail_historie.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(md)
    print(f"✅ Mail-Historie geschrieben: {output}")
    print(f"   {analysis['total']} Mails, {len(analysis['top_senders'])} Absender, {len(analysis['top_keywords'])} Keywords")


if __name__ == "__main__":
    asyncio.run(main())
