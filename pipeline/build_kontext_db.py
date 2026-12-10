"""
Baut eine SQLite-Datenbank aus den Mail-Markdown-Dateien auf.

Tabellen:
- mails: Alle Mails mit Sender, Datum, Betreff, Body
- kalender: Termine mit Datum, Betreff, Organisator, Ort
- kontakte: Häufigste Kontakte mit Anzahl Mails

Nutzung:
    # Initialer Aufbau (aus Markdown-Dateien):
    python3 build_kontext_db.py --init

    # Täglicher Update (aus mail_cache.json ergänzen):
    python3 build_kontext_db.py --update

Output: ~/KIRO/Kontexte/kontext.db
"""
import sqlite3, json, re, argparse
from pathlib import Path
from datetime import datetime
from collections import Counter

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
MAILS_DIR = Path.home() / "Documents" / "TRACE" / "data" / "tageskontext" / "mails"
MAIL_CACHE = Path.home() / "Documents" / "TRACE" / "inbox" / "mail_cache.json"
CALENDAR_CACHE = Path.home() / "Documents" / "TRACE" / "inbox" / "calendar_cache.json"


def create_schema(conn):
    """Erstellt die Datenbank-Tabellen."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS mails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            sender_name TEXT,
            sender_email TEXT,
            subject TEXT,
            body TEXT,
            month TEXT,
            is_read INTEGER DEFAULT 0,
            has_attachments INTEGER DEFAULT 0,
            UNIQUE(date, sender_name, subject)
        );
        
        CREATE TABLE IF NOT EXISTS kalender (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            start_time TEXT,
            end_time TEXT,
            subject TEXT,
            organizer TEXT,
            location TEXT,
            is_all_day INTEGER DEFAULT 0,
            attendees TEXT,
            UNIQUE(start_time, subject)
        );
        
        CREATE TABLE IF NOT EXISTS kontakte (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            email TEXT,
            mail_count INTEGER DEFAULT 0,
            last_contact TEXT,
            relationship TEXT
        );
        
        CREATE TABLE IF NOT EXISTS projekte (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            ordner TEXT,
            beschreibung TEXT,
            status TEXT,
            letzte_aktivitaet TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_mails_date ON mails(date);
        CREATE INDEX IF NOT EXISTS idx_mails_sender ON mails(sender_name);
        CREATE INDEX IF NOT EXISTS idx_mails_month ON mails(month);
        CREATE INDEX IF NOT EXISTS idx_mails_subject ON mails(subject);
        CREATE INDEX IF NOT EXISTS idx_kalender_start ON kalender(start_time);
    """)
    conn.commit()


def parse_markdown_mails(filepath):
    """Parst eine monatliche Mail-Markdown-Datei in strukturierte Daten."""
    text = filepath.read_text()
    mails = []
    
    # Split by mail headers: ### [MM-DD HH:MM] Sender: Subject
    pattern = r'### \[(\d{2}-\d{2} \d{2}:\d{2})\] (.+?): (.+?)(?:\n|$)'
    blocks = re.split(r'(?=### \[)', text)
    
    month = filepath.stem  # z.B. "2026-03"
    
    for block in blocks:
        match = re.match(r'### \[(\d{2}-\d{2}) (\d{2}:\d{2})\] (.+?): (.+?)(?:\n|$)', block)
        if not match:
            continue
        
        date_part = match.group(1)  # MM-DD
        time_part = match.group(2)  # HH:MM
        sender = match.group(3).strip()
        subject = match.group(4).strip()
        
        # Body: alles nach der Header-Zeile bis zum nächsten --- oder Ende
        body_start = block.find('\n') + 1
        body_end = block.rfind('\n---')
        if body_end == -1:
            body_end = len(block)
        body = block[body_start:body_end].strip()
        
        # Datum zusammenbauen
        full_date = f"{month}-{date_part[0:2]}T{time_part}:00"
        
        mails.append({
            "date": full_date,
            "sender_name": sender,
            "subject": subject,
            "body": body[:1000],
            "month": month,
        })
    
    return mails


def import_markdown_mails(conn):
    """Importiert alle Markdown-Mail-Dateien in die DB."""
    if not MAILS_DIR.exists():
        print("  ⚠️ Keine Mail-Markdown-Dateien gefunden")
        return 0
    
    total = 0
    for filepath in sorted(MAILS_DIR.glob("2026-*.md")):
        mails = parse_markdown_mails(filepath)
        inserted = 0
        for mail in mails:
            try:
                conn.execute("""
                    INSERT OR IGNORE INTO mails (date, sender_name, subject, body, month)
                    VALUES (?, ?, ?, ?, ?)
                """, (mail["date"], mail["sender_name"], mail["subject"], mail["body"], mail["month"]))
                inserted += 1
            except Exception:
                pass
        conn.commit()
        total += inserted
        print(f"  📄 {filepath.name}: {inserted} Mails importiert")
    
    return total


def import_mail_cache(conn):
    """Importiert aktuelle Mails aus mail_cache.json."""
    if not MAIL_CACHE.exists():
        print("  ⚠️ mail_cache.json nicht gefunden")
        return 0
    
    data = json.loads(MAIL_CACHE.read_text())
    mails = data.get("mails", [])
    inserted = 0
    
    for mail in mails:
        date = mail.get("date", "")[:19]
        sender_name = mail.get("from", {}).get("name", "")
        sender_email = mail.get("from", {}).get("email", "")
        subject = mail.get("subject", "")
        body = mail.get("preview", "")[:1000]
        month = date[:7]
        is_read = 1 if mail.get("is_read") else 0
        has_attachments = 1 if mail.get("has_attachments") else 0
        
        try:
            conn.execute("""
                INSERT OR IGNORE INTO mails (date, sender_name, sender_email, subject, body, month, is_read, has_attachments)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (date, sender_name, sender_email, subject, body, month, is_read, has_attachments))
            inserted += 1
        except Exception:
            pass
    
    conn.commit()
    return inserted


def import_calendar(conn):
    """Importiert Kalender-Daten aus calendar_cache.json."""
    if not CALENDAR_CACHE.exists():
        print("  ⚠️ calendar_cache.json nicht gefunden")
        return 0
    
    data = json.loads(CALENDAR_CACHE.read_text())
    events = data.get("events", [])
    inserted = 0
    
    for event in events:
        start = event.get("start", "")[:19]
        end = event.get("end", "")[:19]
        subject = event.get("subject", "")
        organizer = event.get("organizer", "")
        location = event.get("location", "")
        is_all_day = 1 if event.get("is_all_day") else 0
        attendees = json.dumps(event.get("attendees", [])[:10])
        
        try:
            conn.execute("""
                INSERT OR IGNORE INTO kalender (start_time, end_time, subject, organizer, location, is_all_day, attendees)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (start, end, subject, organizer, location, is_all_day, attendees))
            inserted += 1
        except Exception:
            pass
    
    conn.commit()
    return inserted


def build_kontakte(conn):
    """Baut die Kontakte-Tabelle aus den Mail-Daten auf."""
    cursor = conn.execute("""
        SELECT sender_name, sender_email, COUNT(*) as cnt, MAX(date) as last_date
        FROM mails
        WHERE sender_name != ''
        GROUP BY sender_name
        ORDER BY cnt DESC
        LIMIT 100
    """)
    
    inserted = 0
    for row in cursor.fetchall():
        name, email, count, last_date = row
        try:
            conn.execute("""
                INSERT OR REPLACE INTO kontakte (name, email, mail_count, last_contact)
                VALUES (?, ?, ?, ?)
            """, (name, email or "", count, last_date or ""))
            inserted += 1
        except Exception:
            pass
    
    conn.commit()
    return inserted


def print_stats(conn):
    """Gibt Statistiken zur DB aus."""
    print("\n📊 Datenbank-Statistiken:")
    
    mail_count = conn.execute("SELECT COUNT(*) FROM mails").fetchone()[0]
    print(f"  Mails: {mail_count}")
    
    months = conn.execute("SELECT month, COUNT(*) FROM mails GROUP BY month ORDER BY month").fetchall()
    for month, count in months:
        print(f"    {month}: {count}")
    
    cal_count = conn.execute("SELECT COUNT(*) FROM kalender").fetchone()[0]
    print(f"  Termine: {cal_count}")
    
    contact_count = conn.execute("SELECT COUNT(*) FROM kontakte").fetchone()[0]
    print(f"  Kontakte: {contact_count}")
    
    top5 = conn.execute("SELECT name, mail_count FROM kontakte ORDER BY mail_count DESC LIMIT 5").fetchall()
    print(f"  Top-5 Kontakte: {', '.join(f'{n} ({c})' for n, c in top5)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true", help="Initialer Aufbau aus Markdown + Cache")
    parser.add_argument("--update", action="store_true", help="Nur mail_cache + calendar ergänzen")
    args = parser.parse_args()
    
    if not args.init and not args.update:
        print("Bitte --init oder --update angeben.")
        return
    
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    create_schema(conn)
    
    if args.init:
        print("🗄️ Initialer DB-Aufbau...")
        print("\n1️⃣ Markdown-Mails importieren...")
        mail_count = import_markdown_mails(conn)
        print(f"   → {mail_count} Mails")
        
        print("\n2️⃣ Mail-Cache importieren...")
        cache_count = import_mail_cache(conn)
        print(f"   → {cache_count} aktuelle Mails")
        
        print("\n3️⃣ Kalender importieren...")
        cal_count = import_calendar(conn)
        print(f"   → {cal_count} Termine")
        
        print("\n4️⃣ Kontakte aufbauen...")
        contact_count = build_kontakte(conn)
        print(f"   → {contact_count} Kontakte")
    
    elif args.update:
        print("🔄 Täglicher Update...")
        cache_count = import_mail_cache(conn)
        cal_count = import_calendar(conn)
        build_kontakte(conn)
        print(f"   → {cache_count} neue Mails, {cal_count} Termine aktualisiert")
    
    print_stats(conn)
    conn.close()
    print(f"\n✅ Datenbank: {DB_PATH} ({DB_PATH.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
