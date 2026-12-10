"""
Farmt Personen und Gruppen/Verteiler aus den To/CC-Feldern aller Mails seit Jan 2026.
Schreibt in kontext.db (Tabellen: kontakte, gruppen).

Output:
- Neue Kontakte mit Email in DB
- Gruppen/Verteiler mit Häufigkeit in DB
"""
import asyncio, json, sys, httpx, sqlite3
from pathlib import Path
from collections import Counter
sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"


async def main():
    token, cookies = await get_token(headless=True)
    headers = {"Authorization": token}

    since = "2026-01-01T00:00:00Z"
    url = (
        "https://outlook.office.com/api/v2.0/me/mailfolders/inbox/messages"
        "?$top=50&$orderby=ReceivedDateTime desc"
        f"&$filter=ReceivedDateTime ge {since}"
        "&$select=From,ToRecipients,CcRecipients"
    )

    all_contacts = {}
    all_groups = Counter()

    page = 0
    total_mails = 0
    async with httpx.AsyncClient(timeout=30.0) as client:
        next_url = url
        while next_url and page < 200:
            page += 1
            resp = await client.get(next_url, headers=headers)
            if resp.status_code != 200:
                print(f"  Stop: HTTP {resp.status_code}")
                break
            data = resp.json()
            items = data.get("value", [])
            if not items:
                break

            for mail in items:
                total_mails += 1
                for r in mail.get("ToRecipients", []) + mail.get("CcRecipients", []):
                    ea = r.get("EmailAddress", {})
                    name = ea.get("Name", "")
                    email = ea.get("Address", "")
                    if not name or not email:
                        continue
                    # Heuristik: Gruppe vs. Person
                    # Gruppen haben oft keine Leerzeichen oder sind lowercase
                    is_group = (
                        "." in name and " " not in name  # db.systel.xyz
                        or name.startswith("DBS.")
                        or name.startswith("DB.")
                        or "@" in name
                        or (name == name.lower() and "." in name)
                    )
                    if is_group:
                        all_groups[f"{name}|||{email}"] += 1
                    else:
                        all_contacts[name] = email

                # From
                from_data = mail.get("From", {}).get("EmailAddress", {})
                if from_data.get("Name") and from_data.get("Address"):
                    all_contacts[from_data["Name"]] = from_data["Address"]

            next_url = data.get("@odata.nextLink", "")
            if page % 20 == 0:
                print(f"  Seite {page}: {total_mails} Mails, {len(all_contacts)} Personen, {len(all_groups)} Gruppen")

    print(f"\n✅ {total_mails} Mails gescannt")
    print(f"   {len(all_contacts)} unique Personen")
    print(f"   {len(all_groups)} Gruppen/Verteiler")

    # In DB schreiben
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""CREATE TABLE IF NOT EXISTS gruppen (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        frequency INTEGER DEFAULT 0,
        members TEXT
    )""")
    conn.commit()

    for group_str, count in all_groups.items():
        name, email = group_str.split("|||")
        conn.execute("INSERT OR REPLACE INTO gruppen (name, email, frequency) VALUES (?,?,?)", (name, email, count))

    new_contacts = 0
    for name, email in all_contacts.items():
        existing = conn.execute("SELECT 1 FROM kontakte WHERE name=?", (name,)).fetchone()
        if not existing:
            conn.execute("INSERT INTO kontakte (name, email, sources) VALUES (?,?,?)", (name, email, "mail_recipient"))
            new_contacts += 1

    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM kontakte").fetchone()[0]
    groups_total = conn.execute("SELECT COUNT(*) FROM gruppen").fetchone()[0]

    print(f"\n📊 DB: {total} Kontakte (+{new_contacts} neu), {groups_total} Gruppen")
    print(f"\n📋 Top 30 Gruppen/Verteiler:")
    for name, email, freq in conn.execute("SELECT name, email, frequency FROM gruppen ORDER BY frequency DESC LIMIT 30").fetchall():
        print(f"  [{freq:3d}x] {name} ({email})")

    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
