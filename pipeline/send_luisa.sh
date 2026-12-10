#!/bin/bash
# Sendet Mail an Luisa Speitel via Outlook REST API

TOKEN=$(python3 -c "import json; from pathlib import Path; d=json.loads((Path.home()/'Einheiten PO Workspace'/'mail_token_cache.json').read_text()); print(d['auth_token'])")

curl -s -w "\nHTTP_STATUS:%{http_code}\n" \
  --max-time 15 \
  -X POST "https://outlook.office365.com/api/v2.0/me/sendmail" \
  -H "Authorization: $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "Message": {
      "Subject": "Tipp: Kiro als Arbeitsassistent",
      "Body": {
        "ContentType": "HTML",
        "Content": "<p>Hallo Luisa,</p><p>kurzer Impuls: Ich nutze seit Kurzem Kiro (eine KI-gest\u00fctzte Entwicklungsumgebung) als pers\u00f6nlichen Arbeitsassistenten und bin positiv \u00fcberrascht, wie gut das im Alltag funktioniert.</p><p>Was es bei mir konkret macht:</p><ul><li>Morgens automatisch meine Mails scannen, kategorisieren und priorisieren</li><li>Dokumente aus unserem OneDrive-Ordner auswerten und zusammenfassen</li><li>Entw\u00fcrfe f\u00fcr Mails und Pr\u00e4sentationen vorbereiten</li><li>\u00dcbersicht \u00fcber offene Tasks und Termine halten</li></ul><p>Das Ganze l\u00e4uft lokal auf dem Mac, greift auf unsere bestehenden Tools zu (Outlook, OneDrive) und braucht keine zus\u00e4tzliche Infrastruktur.</p><p>Falls du Lust hast, es dir mal anzuschauen \u2013 ich zeige es dir gerne kurz. Gerade bei der Menge an Abstimmungen und Dokumenten, die wir im Transformationsprojekt haben, spart es sp\u00fcrbar Zeit.</p><p>Viele Gr\u00fc\u00dfe<br>Paul</p>"
      },
      "ToRecipients": [
        {"EmailAddress": {"Name": "Luisa Speitel", "Address": "Luisa.Speitel@deutschebahn.com"}}
      ]
    },
    "SaveToSentItems": "true"
  }'
