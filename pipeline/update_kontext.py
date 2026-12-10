"""
Konvertiert mail_cache.json und calendar_cache.json in lesbaren Markdown-Kontext.
Wird täglich automatisch ausgeführt (Launchd) oder manuell per:
    python3 update_kontext.py

Output: ~/Documents/TRACE/data/tageskontext/aktuell.md
"""
import json
from pathlib import Path
from datetime import datetime, timedelta
from html.parser import HTMLParser


class HTMLStripper(HTMLParser):
    """Entfernt HTML-Tags und liefert nur Text."""
    def __init__(self):
        super().__init__()
        self.text = []
    def handle_data(self, data):
        self.text.append(data)
    def get_text(self):
        return ' '.join(' '.join(self.text).split())


def strip_html(html_str):
    if not html_str:
        return ""
    s = HTMLStripper()
    s.feed(html_str)
    return s.get_text()[:300]


def format_calendar(events):
    """Formatiert Kalender-Events als Markdown."""
    if not events:
        return "Keine Termine gefunden.\n"

    now = datetime.now()
    lines = []
    current_date = None

    for event in events:
        try:
            start_str = event["start"].replace("Z", "").split("+")[0]
            # Truncate sub-seconds to max 6 digits (Python limit)
            if "." in start_str:
                base, frac = start_str.split(".")
                start_str = f"{base}.{frac[:6]}"
            start = datetime.fromisoformat(start_str)
        except (ValueError, KeyError):
            continue

        # Nur Zukunft + heute (ab heute 00:00)
        if start.date() < now.date():
            continue

        date_str = start.strftime("%a %d.%m.")
        if date_str != current_date:
            current_date = date_str
            lines.append(f"\n### {date_str}")

        time_str = "ganztägig" if event.get("is_all_day") else start.strftime("%H:%M")
        subject = event.get("subject", "(kein Betreff)")
        location = event.get("location", "")
        organizer = event.get("organizer", "")

        line = f"- **{time_str}** {subject}"
        if location:
            line += f" ({location})"
        if organizer and organizer != "Binnewerg, Peter-Paul":
            line += f" – von {organizer}"
        lines.append(line)

    return "\n".join(lines) + "\n" if lines else "Keine kommenden Termine.\n"


def format_mails(mails):
    """Formatiert Mails als Markdown mit Action-Required-Priorisierung."""
    if not mails:
        return "Keine neuen Mails.\n"

    # Sortiere nach Datum (neueste zuerst)
    sorted_mails = sorted(mails, key=lambda m: m.get("date", ""), reverse=True)

    lines = []
    unread = [m for m in sorted_mails if not m.get("is_read")]
    read_recent = [m for m in sorted_mails if m.get("is_read")][:10]

    # Action-Required Detection
    action_keywords = ['bitte', 'freigabe', 'rückmeldung', 'dringend', 'eilt',
                       'urgent', 'asap', 'bis heute', 'bis morgen', 'kurzfristig',
                       'approval', 'action required', 'please confirm', 'noch offen',
                       'warten auf', 'reminder', 'erinnerung', 'frist']
    
    action_mails = []
    info_mails = []
    
    for mail in unread:
        preview_lower = (mail.get("preview", "") + " " + mail.get("subject", "")).lower()
        is_action = any(kw in preview_lower for kw in action_keywords)
        if is_action:
            action_mails.append(mail)
        else:
            info_mails.append(mail)

    if action_mails:
        lines.append(f"### 🔴 Action Required ({len(action_mails)})")
        lines.append("")
        for mail in action_mails[:15]:
            sender = mail.get("from", {}).get("name", "?")
            subject = mail.get("subject", "(kein Betreff)")
            date = mail.get("date", "")[:16].replace("T", " ")
            preview = mail.get("preview", "")[:120]
            lines.append(f"- **{sender}**: {subject}")
            lines.append(f"  _{date}_ – {preview}")
        lines.append("")

    if info_mails:
        lines.append(f"### 📬 Ungelesen – Info ({len(info_mails)})")
        lines.append("")
        for mail in info_mails[:15]:
            sender = mail.get("from", {}).get("name", "?")
            subject = mail.get("subject", "(kein Betreff)")
            date = mail.get("date", "")[:16].replace("T", " ")
            lines.append(f"- {sender}: {subject} ({date})")
        if len(info_mails) > 15:
            lines.append(f"- ... und {len(info_mails) - 15} weitere")

    if read_recent:
        lines.append(f"\n### ✓ Kürzlich gelesen (Top 10)")
        for mail in read_recent:
            sender = mail.get("from", {}).get("name", "?")
            subject = mail.get("subject", "(kein Betreff)")
            date = mail.get("date", "")[:16].replace("T", " ")
            lines.append(f"- {sender}: {subject} ({date})")

    return "\n".join(lines) + "\n"


def main():
    kiro = Path.home() / "KIRO"
    kontexte = kiro / "Kontexte" / "tageskontext"
    kontexte.mkdir(parents=True, exist_ok=True)

    # Mail-Cache lesen
    mail_cache = kiro / "mail_cache.json"
    mails = []
    mail_ts = "nie"
    if mail_cache.exists():
        data = json.loads(mail_cache.read_text())
        mails = data.get("mails", [])
        mail_ts = data.get("last_fetch", "unbekannt")[:16]

    # Kalender-Cache lesen
    cal_cache = kiro / "calendar_cache.json"
    events = []
    cal_ts = "nie"
    if cal_cache.exists():
        data = json.loads(cal_cache.read_text())
        events = data.get("events", [])
        cal_ts = data.get("last_fetch", "unbekannt")[:16]

    # Markdown erzeugen
    now = datetime.now().strftime("%d.%m.%Y %H:%M")
    weekday = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"][datetime.now().weekday()]
    
    md = f"""# ☀️ Morningbriefing – {weekday}, {now}

> Automatisch generiert. Mail-Stand: {mail_ts} | Kalender-Stand: {cal_ts}

---

## 📅 Dein Tag heute

{format_calendar(events)}

---

## 📧 Mails – Was braucht deine Aufmerksamkeit?

{format_mails(mails)}

---

## 💡 Tipp

Sag mir einfach:
- "Bereite mich auf den Termin um X vor" → Ich lese relevante Mails/Kontexte
- "Was hat [Person] geschrieben?" → Ich suche in der Mail-Historie
- "Fasse die Schenker-Mails zusammen" → Überblick ohne jede Mail zu lesen
"""

    # Schreiben
    output = kontexte / "aktuell.md"
    output.write_text(md)
    print(f"✅ Tageskontext geschrieben: {output}")
    print(f"   {len(events)} Termine, {len(mails)} Mails")


if __name__ == "__main__":
    main()
