"""Sendet die vorbereitete Mail an Luisa Speitel."""
import json, sys
from pathlib import Path
import httpx

WORKSPACE_DIR = Path.home() / "Einheiten PO Workspace"
TOKEN_CACHE_PATH = WORKSPACE_DIR / "mail_token_cache.json"
REST_BASE = "https://outlook.office.com/api/v2.0/me"

d = json.loads(TOKEN_CACHE_PATH.read_text())
token = d["auth_token"]
cookies = d.get("cookie_str", "")

headers = {
    "Authorization": token,
    "Cookie": cookies,
    "Content-Type": "application/json",
}

body_html = """<p>Hallo Luisa,</p>

<p>kurzer Impuls: Ich nutze seit Kurzem Kiro (eine KI-gest&uuml;tzte Entwicklungsumgebung) als pers&ouml;nlichen Arbeitsassistenten und bin positiv &uuml;berrascht, wie gut das im Alltag funktioniert.</p>

<p>Was es bei mir konkret macht:</p>
<ul>
<li>Morgens automatisch meine Mails scannen, kategorisieren und priorisieren</li>
<li>Dokumente aus unserem OneDrive-Ordner auswerten und zusammenfassen</li>
<li>Entw&uuml;rfe f&uuml;r Mails und Pr&auml;sentationen vorbereiten</li>
<li>&Uuml;bersicht &uuml;ber offene Tasks und Termine halten</li>
</ul>

<p>Das Ganze l&auml;uft lokal auf dem Mac, greift auf unsere bestehenden Tools zu (Outlook, OneDrive) und braucht keine zus&auml;tzliche Infrastruktur.</p>

<p>Falls du Lust hast, es dir mal anzuschauen &ndash; ich zeige es dir gerne kurz. Gerade bei der Menge an Abstimmungen und Dokumenten, die wir im Transformationsprojekt haben, spart es sp&uuml;rbar Zeit.</p>

<p>Viele Gr&uuml;&szlig;e<br>Paul</p>"""

payload = {
    "Message": {
        "Subject": "Tipp: Kiro als Arbeitsassistent",
        "Body": {
            "ContentType": "HTML",
            "Content": body_html,
        },
        "ToRecipients": [
            {"EmailAddress": {"Name": "Luisa Speitel", "Address": "Luisa.Speitel@deutschebahn.com"}}
        ],
    },
    "SaveToSentItems": "true",
}

with httpx.Client(timeout=30.0) as client:
    resp = client.post(f"{REST_BASE}/sendmail", headers=headers, json=payload)
    if resp.status_code == 202:
        print(json.dumps({"status": "sent", "to": "Luisa.Speitel@deutschebahn.com"}))
    else:
        print(json.dumps({"error": f"HTTP {resp.status_code}", "body": resp.text[:500]}))
        sys.exit(1)
