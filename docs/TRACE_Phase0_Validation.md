# TRACE – Phase 0: Validation & Rechtliche Grundlagen

Stand: 15.08.2026
Zeitrahmen: 3–4 Wochen (parallel zum laufenden Tagging)

---

## Ziel

Bevor eine Zeile Produkt-Code geschrieben wird, drei Fragen beantworten:
1. **Darf ich das?** (Recht & IP)
2. **Will jemand dafür zahlen?** (Customer Discovery)
3. **Kann ich es legal verkaufen?** (DSGVO, Marke, Lizenz)

---

## 0.1 – IP-Ownership & Nebentätigkeit (Woche 1)

### Problem
TRACE wurde auf privatem Equipment gebaut (Mac Mini M4, privater Rechner), aber:
- Die *Daten* stammen aus dem dienstlichen Outlook/Teams/OneNote
- Die *Arbeitszeit* für Entwicklung war teilweise privat, teilweise in Grauzone
- Der *Use Case* hat direkten Bezug zur beruflichen Tätigkeit bei DB Systel

### Zu klären

| Frage | Wie klären | Ergebnis |
|-------|-----------|----------|
| Wem gehört der Quellcode? | Arbeitsvertrag prüfen (§69b UrhG: Arbeitnehmer-Software → Arbeitgeber, WENN im Rahmen der Arbeitspflichten) | Dokumentieren |
| Nebentätigkeitsgenehmigung nötig? | DB-Konzernrichtlinie prüfen + HR/Compliance fragen | Ja/Nein + schriftliche Genehmigung |
| Kann ich TRACE als eigenes Produkt verkaufen? | Nur wenn IP klar bei mir liegt ODER Arbeitgeber schriftlich freigibt | Go/No-Go |
| Gibt es Wettbewerbsverbot? | Arbeitsvertrag + Tarifvertrag (EVG/GDL?) prüfen | Dokumentieren |

### Handlungsoptionen

**Option A – Saubere Trennung:**
- TRACE komplett privat und außerhalb der Arbeitszeit entwickelt (dokumentierbar via Git-History: Commits nur abends/Wochenende)
- Keine DB-Systel-spezifischen Daten im Produkt (nur die Engine, nicht die Daten)
- Nebentätigkeitsgenehmigung beantragen (Formular bei HR)

**Option B – Arbeitgeber einbinden:**
- DB Systel als Early Adopter / Interner Sponsor
- Innovation-Budget / Intrapreneurship-Programm nutzen
- Vorteil: Kein IP-Konflikt. Nachteil: Möglicherweise geteiltes IP.

**Option C – Nach Ausscheiden:**
- TRACE erst nach Beendigung des Arbeitsverhältnisses vermarkten
- Vorher: Open-Source-Release ohne kommerzielle Komponente (Community aufbauen)

### Deliverables Woche 1
- [ ] Arbeitsvertrag + Zusatzvereinbarungen auf IP-Klauseln prüfen
- [ ] Konzernrichtlinie "Nebentätigkeiten" beschaffen und lesen
- [ ] Git-History prüfen: Gibt es Commits während der Arbeitszeit?
- [ ] Falls nötig: Nebentätigkeitsanzeige/-genehmigung einreichen
- [ ] Ergebnis dokumentieren in `Kontexte/TRACE_IP_Status.md`

### Worst Case
§69b UrhG greift → DB Systel könnte Rechte am Code beanspruchen. Dann: Verhandlung über Freigabe oder Lizenz-Rückkauf.

### Risiko-Minderung
- **Jetzt:** Gesamten Code auf privates GitHub (private Repo) unter eigenem Account pushen
- **Jetzt:** README mit Copyright-Vermerk "© 2025–2026 Peter-Paul Binnewerg, privates Projekt"
- **Jetzt:** Dokumentation, dass Entwicklung ausschließlich in Freizeit auf privater Hardware stattfand

---

## 0.2 – Customer Discovery (Woche 1–3)

### Ziel
5–8 Gespräche mit potenziellen Zahlern. Keine Pitch-Gespräche, sondern *Problem*-Gespräche.

### Gesprächsleitfaden (30 Min, informell)

**Eröffnung (2 Min):**
"Ich baue gerade ein Tool das automatisch alle deine Mails, Dokumente und Termine verknüpft und dir auf Fragen antwortet. Bevor ich weiter investiere, will ich verstehen ob das ein echtes Problem löst."

**Problem-Validierung (10 Min):**
1. Wie viele Mails bekommst du pro Tag?
2. Wie bereitest du dich auf Meetings vor? Wie lange dauert das?
3. Passiert es dir, dass du Themen/Zusagen vergisst?
4. Hast du schon Tools probiert (Notion, Obsidian, Copilot)? Was war das Problem?
5. Was nervt dich am meisten an deinem aktuellen Informationsfluss?

**Lösung zeigen (10 Min):**
- Live-Demo: "Bereite mich auf den Termin mit X vor" → TRACE antwortet
- Reaktion beobachten (nicht erklären, beobachten)
- "Was denkst du?"

**Zahlungsbereitschaft (5 Min):**
- "Wenn das Tool dir 30 Minuten pro Tag spart – was wäre es dir wert?"
- "Würdest du 29€/Monat dafür zahlen?"
- "Was müsste es können, damit du zahlst?"

**Abschluss (3 Min):**
- "Darf ich dich auf eine Waitlist setzen?"
- "Kennst du noch jemanden der das Problem hat?"

### Zielgruppen für Gespräche

| # | Typ | Wo finden | Anzahl |
|---|-----|----------|--------|
| 1 | Bereichsleiter / Director | Eigenes Netzwerk (DB, ehemalige Kollegen) | 2 |
| 2 | Projektleiter / Product Owner | LinkedIn, eigenes Team | 2 |
| 3 | Berater (Unternehmensberatung) | LinkedIn, persönliche Kontakte | 2 |
| 4 | Freelancer / Solo-Consultant | Twitter/X, Indie-Hacker-Community | 1–2 |
| 5 | Tech-Power-User / Dev | Hacker News, Reddit, MCP-Community | 1 |

### Was wir lernen wollen

| Hypothese | Validiert wenn... |
|-----------|------------------|
| Meeting-Prep ist der Killer-Use-Case | ≥3/5 sagen "da verbringe ich zu viel Zeit" |
| 29€/Monat ist akzeptabel | ≥3/5 sagen "ja" oder "sogar mehr" |
| Privacy ist Differenzierer | ≥2/5 nennen Datenschutz als Grund gegen Copilot |
| Passive Capture > manuelle Tools | ≥4/5 sagen "ich habe keine Zeit Notizen zu pflegen" |
| Hardware-Hürde ist Dealbreaker | Wenn ≥3/5 sagen "ich habe keinen Server" → Cloud-Option nötig |

### Deliverables
- [ ] Gesprächsleitfaden (oben) ausdrucken
- [ ] 8 Personen identifizieren + anschreiben
- [ ] 5–8 Gespräche führen (Notizen pro Gespräch)
- [ ] Ergebnis-Matrix: Hypothese × Validierungsstatus
- [ ] Go/No-Go-Entscheidung: Welche Zielgruppe, welcher Preis, welches Feature zuerst?

---

## 0.3 – DSGVO-Grundkonzept (Woche 2)

### Problem
TRACE verarbeitet personenbezogene Daten (E-Mail-Adressen, Namen, Kommunikationsinhalte). Für B2B-Verkauf braucht es mindestens ein Grundkonzept.

### Dokumente erstellen

**1. Verarbeitungsverzeichnis (Art. 30 DSGVO):**

| Zweck | Datenart | Betroffene | Rechtsgrundlage | Speicherdauer | Löschung |
|-------|----------|-----------|-----------------|---------------|----------|
| Wissensmanagement | E-Mail-Metadaten, Bodies | Kommunikationspartner des Users | Art. 6(1)(f) Berechtigtes Interesse | Bis User löscht | `trace delete` Befehl |
| Meeting-Vorbereitung | Kalender, Teilnehmernamen | Kollegen, externe Partner | Art. 6(1)(f) | Bis User löscht | Selektive Löschung |
| Embedding/KI-Analyse | Abgeleitete Vektoren | Indirekt (keine Personendaten in Vektoren) | Art. 6(1)(f) | Wie Quelldaten | Mit Quelldaten |

**2. Technisch-Organisatorische Maßnahmen (TOMs):**
- Verschlüsselung at-rest (SQLCipher, geplant Phase C)
- Keine Datenübertragung an Dritte (lokales LLM)
- Zugriffskontrolle (nur der User selbst)
- Backup-Verschlüsselung
- Löschkonzept (Retention-Policies konfigurierbar)

**3. Datenschutz-Hinweis für Endnutzer:**
- Was speichert TRACE?
- Wo liegen die Daten?
- Wie lösche ich Daten?
- Wer hat Zugriff?

**4. Auftragsverarbeitungsvertrag (AVV) – Template:**
- Für B2B-Kunden: Falls TRACE als Service betrieben wird
- Für Self-Hosted: Kein AVV nötig (Kunde ist selbst Verantwortlicher)

### Spezial-Thema: E-Mail-Inhalte Dritter
- TRACE speichert Mails von *anderen Personen* (die nie eingewilligt haben)
- Rechtsgrundlage: Art. 6(1)(f) – berechtigtes Interesse des Users an eigener Arbeitsorganisation
- Abwägung dokumentieren: Interesse des Users (Produktivität) vs. Interesse der Betroffenen (Kontrolle über eigene Daten)
- **Mitigierung:** Löschfunktion, keine Weitergabe an Dritte, kein Cloud-Upload

### Deliverables
- [ ] Verarbeitungsverzeichnis (1 Seite)
- [ ] TOMs-Dokument (1 Seite)
- [ ] Datenschutz-Hinweis für User (Website/README)
- [ ] Rechtsgutachten: Art. 6(1)(f) Argumentation für Mail-Inhalte Dritter
- [ ] Optional: Anwalt für 1h Kurzberatung (Budget: ~200–400€)

---

## 0.4 – Markencheck & Domain (Woche 2, parallel)

### Zu prüfen

| Asset | Prüfung | Status |
|-------|---------|--------|
| **Name "TRACE"** | DPMA-Markenregister (Klasse 9: Software, Klasse 42: SaaS) | Prüfen |
| **Domain** | trace-engine.dev, trace-app.dev, usetrace.com, gettrace.ai | Prüfen + ggf. registrieren |
| **PyPI** | `pip install trace` oder `trace-engine` | Prüfen ob frei |
| **GitHub** | github.com/trace-engine oder ähnlich | Prüfen |
| **Social** | @trace_engine auf X/Twitter | Prüfen |

### Alternative Namen (falls "TRACE" belegt)
- Recall (wahrscheinlich von Microsoft belegt)
- Memex (historisch belastet, aber cool)
- Synapse
- Cortex (wahrscheinlich belegt)
- **Vorschlag:** Bei TRACE bleiben, aber als "TRACE Engine" oder "TRACE PKM" differenzieren

### Deliverables
- [ ] DPMA-Recherche durchgeführt
- [ ] Domain gesichert (1–2 Varianten, ~20€/Jahr)
- [ ] PyPI-Name reserviert (leeres Paket hochladen)
- [ ] GitHub-Org erstellt

---

## 0.5 – Landing Page & Waitlist (Woche 3)

### Warum jetzt?
- Misst echtes Interesse (E-Mail = Commitment)
- Gibt Gesprächspartnern aus 0.2 einen Link zum Teilen
- Erzeugt Zeitdruck ("X Leute auf der Waitlist")
- Kostet fast nichts (1 Abend Arbeit)

### Inhalt der Landing Page

```
Hero:        "Dein berufliches Gedächtnis. Automatisch."
Subline:     "TRACE verbindet deine Mails, Dokumente und Termine –
              und antwortet auf jede Frage. Lokal. Privat. KI-gestützt."

Problem:     3 Pain Points (mit Icons):
             - "Stunden mit Meeting-Vorbereitung verbringen"
             - "Vergessen, was letzte Woche besprochen wurde"
             - "In 5 Tools gleichzeitig suchen"

Lösung:      Screenshot/GIF der Chat-Interaktion
             "Bereite mich auf den Termin mit Rene vor" → Antwort

USPs:        Privacy-First | Vollautomatisch | KI-nativ

Social Proof: "82.000 Mails verarbeitet. 16.000 Dokumente indexiert.
               In Benutzung seit 18 Monaten."

CTA:         E-Mail-Feld + "Auf Waitlist setzen"
             Darunter: "Kostenloser Early Access für die ersten 50"
```

### Technik
- **Simple:** Cloudflare Pages + HTML (du hast Cloudflare schon)
- **Waitlist-Backend:** Cloudflare Worker + D1 (oder simpel: Google Form / Tally.so)
- **Domain:** trace-engine.dev oder ähnlich (aus 0.4)
- **Analytics:** Cloudflare Web Analytics (Privacy-konform, kein Cookie-Banner nötig)

### Deliverables
- [ ] Landing Page live (1 Seite)
- [ ] Waitlist-Formular funktioniert
- [ ] Link teilbar für Customer Discovery Gespräche
- [ ] Analytics aktiv

---

## 0.6 – Lizenzmodell-Entscheidung (Woche 3–4, nach Customer Discovery)

### Optionen

| Modell | Pro | Contra |
|--------|-----|--------|
| **Open Source (MIT/Apache)** | Community, Contributions, Vertrauen | Kein Monetarisierungs-Lock, Forks möglich |
| **Source Available (BSL/SSPL)** | Code sichtbar (Vertrauen), aber kommerziell geschützt | Community kleiner, "nicht echt Open Source"-Kritik |
| **Open Core** | Engine open (Community), Premium closed (Revenue) | Feature-Split schwierig, Community will immer mehr |
| **Closed Source + Free Tier** | Volle Kontrolle, klarer Revenue-Pfad | Kein Community-Effekt, weniger Vertrauen |

### Empfehlung (nach Panel-Diskussion)
**Source Available (Business Source License 1.1)**
- Code auf GitHub öffentlich einsehbar → Vertrauen, Transparenz
- Kostenlos für Einzelnutzer / non-commercial
- Kommerziell nur mit Lizenz (verhindert: AWS klont es als Service)
- Nach 3 Jahren: Wird automatisch Apache 2.0 (Sunset-Clause)
- Vorbild: MariaDB, CockroachDB, Sentry

### Entscheidung fällt nach Customer Discovery
- Wenn Devs die primäre Zielgruppe → eher Open Core
- Wenn B2B-Executives → Source Available oder Closed reicht
- Wenn Hybrid → BSL mit Free-Tier für Einzelnutzer

### Deliverables
- [ ] Lizenzmodell gewählt + dokumentiert
- [ ] LICENSE-Datei erstellt
- [ ] Pricing-Seite konzipiert (Free vs. Pro)

---

## Phase 0 – Gesamtübersicht

```
Woche 1:    ├── 0.1 IP/Recht klären ──────────────────────┤
            ├── 0.2 Customer Discovery starten ───────────────────────────┤
Woche 2:    ├── 0.3 DSGVO-Konzept ─────────┤
            ├── 0.4 Markencheck ──┤
Woche 3:    ├── 0.5 Landing Page ───────┤
            ├── 0.2 Gespräche weiterführen ────┤
Woche 4:              ├── 0.6 Lizenz-Entscheidung ─┤
                      ├── Go/No-Go Meeting mit dir selbst ─┤
```

### Exit-Kriterien Phase 0

| # | Kriterium | Go wenn... | No-Go wenn... |
|---|-----------|-----------|--------------|
| 1 | IP-Ownership | Schriftliche Freigabe oder klare Privat-Zuordnung | AG beansprucht Rechte ohne Verhandlungsoption |
| 2 | Customer Demand | ≥3/5 Gespräche zeigen Zahlungsbereitschaft | 0/5 würden zahlen |
| 3 | DSGVO | Machbares Konzept, Art. 6(1)(f) tragfähig | Fundamentales rechtliches Hindernis |
| 4 | Marke/Name | Name + Domain verfügbar | Trademark-Konflikt mit großem Player |
| 5 | Waitlist | ≥20 Sign-ups in 2 Wochen | <5 Sign-ups trotz aktiver Bewerbung |

### Budget Phase 0

| Posten | Kosten |
|--------|--------|
| Domain (1 Jahr) | ~15–30 € |
| Anwalts-Kurzberatung (DSGVO + IP, 1–2h) | 200–500 € |
| Landing Page Hosting | 0 € (Cloudflare Free) |
| DPMA-Markenrecherche (Selbstrecherche) | 0 € |
| Evtl. Markenanmeldung (wenn Go) | ~300 € |
| **Gesamt** | **~250–850 €** |

---

## Parallel: Was in Phase 0 weiterlaufen kann

Während Phase 0 parallel zur laufenden Arbeit:
- ✅ Mail-Tagging 2019–2023 finalisieren (läuft automatisch)
- ✅ OneNote-Seiten taggen
- ✅ Bilder beschreiben (12.000 neue)
- ✅ Embeddings + Graph + Topics rebuild
- ✅ Bug-Fixing + technische Optimierung des Bestandssystems
- ❌ KEINE Produkt-Code-Entwicklung (kein Installer, kein Docker, keine neue Features)

→ Phase 0 blockiert nicht die technische Finalisierung, aber sie blockiert den Produkt-Code.
