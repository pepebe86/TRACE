#!/bin/bash
# Setup-Script für den Outlook Mail Server
# Führe dieses Script einmal aus, um alles einzurichten.

echo "=== Outlook Mail Server Setup ==="

# 1. Python-Abhängigkeiten installieren
echo "→ Installiere Python-Abhängigkeiten..."
pip3 install --user playwright httpx python-dotenv

# 2. Playwright-Browser installieren
echo "→ Installiere Chromium für Playwright..."
python3 -m playwright install chromium

# 3. Workspace-Ordner erstellen
echo "→ Erstelle Workspace-Ordner..."
mkdir -p ~/Einheiten\ PO\ Workspace

# 4. .env erstellen falls nicht vorhanden
if [ ! -f .env ]; then
    echo "→ Erstelle .env Datei..."
    cp .env.example .env
    echo "⚠️  Bitte trage deine E-Mail in .env ein!"
else
    echo "→ .env existiert bereits."
fi

# 5. Symlink für Kiro-Zugriff
echo "→ Erstelle Symlink für mail_cache.json..."
ln -sf ~/Einheiten\ PO\ Workspace/mail_cache.json ~/KIRO/mail_cache.json

echo ""
echo "=== Setup abgeschlossen ==="
echo ""
echo "Nächste Schritte:"
echo "1. Trage deine DB-E-Mail in .env ein:"
echo "   DB_EMAIL=vorname.nachname@deutschebahn.com"
echo ""
echo "2. Teste den Token-Abruf (öffnet Browser für Zertifikat-Login):"
echo "   python3 o365_token_manager.py refresh"
echo ""
echo "3. Teste den Mail-Fetch:"
echo "   python3 graph_mail.py fetch"
