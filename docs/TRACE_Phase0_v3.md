# TRACE – Phase 0: Validation & Recht (v3.1 – Execution-Ready)

Stand: 15.08.2026
Revision: v3.1 – Einarbeitung Panel-Feedback Runden 2–4 (ICP, Demo-Daten, Deposit-Entkopplung, Sub-Gate AG, Pivot-Optionen, erweiterte Wettbewerbsmatrix, Pricing A/B, Pivot 5 Consulting, Phase-1-Skizze)

---

## ICP (Ideal Customer Profile) – Phase 0

> **"Tech-affine Führungskräfte und Projektleiter im DACH-Raum, die 80+ Mails/Tag bekommen, Self-Hosting können/wollen, und deren Meeting-Prep-Zeit >20 Min/Meeting beträgt."**

**Konkret:**
- Product Owner, Tech Leads, Architekten, Bereichsleiter in IT-Organisationen
- Arbeiten mit Microsoft 365 (Outlook, Teams, OneNote)
- Haben Zugang zu einem Mac/Linux-Server (oder sind bereit, Ollama lokal zu installieren)
- Schmerzpunkt: Informationsflut, Kontextverlust zwischen Meetings, Fadenverlust
- Zahlungsbereitschaft: 29–49€/Monat (< Stundensatz einer verlorenen halben Stunde)

**Warum dieses ICP für Phase 0:**
- Du kannst sie HEUTE bedienen (kein Cloud-Backend nötig)
- Sie verstehen den Wert sofort (haben das Problem jeden Tag)
- Sie können selbst installieren (reduziert Support-Last)
- Sie sind in deinem Netzwerk erreichbar (DB Systel, Ex-Kollegen, LinkedIn)

**Explizit NICHT Phase 0:**
- C-Level Executives ohne Technik-Affinität (→ Phase C)
- Entwickler die es kostenlos wollen (→ Open Source Community, kein Revenue)
- Enterprise-Einkäufer (→ Phase D, braucht SOC2, AVV, etc.)

---

## Gate-Struktur (aktualisiert)

```
Gate 1         Sub-Gate 1b       Gate 2              Gate 3
IP & Recht     AG-Strategie      Demand              Go/No-Go
    │               │                │                   │
    ▼               ▼                ▼                   ▼
┌────────┐    ┌──────────┐    ┌──────────────┐    ┌────────────┐
│ 0.1    │───▶│ 0.1c     │───▶│ 0.2–0.4      │───▶│ 0.5–0.7    │
│ Anwalt │    │ AG-Info- │    │ Discovery +  │    │ Waitlist +  │
│ §69b   │    │ Strategie│    │ Demo-Daten + │    │ Lizenz +    │
│        │    │ festlegen│    │ DSGVO + Marke│    │ Go/No-Go    │
└────────┘    └──────────┘    └──────────────┘    └────────────┘
    │ Fail         │                │ Fail               │ Fail
    ▼              ▼                ▼                    ▼
  Option B/C    (informiert       Pivot                 Open Source
               weitere Gates)    (3 Optionen)           oder Pause
```

---

## Gate 1: IP & Recht (Woche 1–2)

### 0.1a – Arbeitsvertrag prüfen (Tag 1, 1–2h)

**Checkliste:**
- [ ] Arbeitsvertrag + Zusatzvereinbarungen lesen
- [ ] §69b-UrhG-Klausel oder Verweis suchen
- [ ] Nebentätigkeitsklausel identifizieren (Anzeige- vs. Genehmigungspflicht)
- [ ] IP-Abtretungsklausel suchen
- [ ] Wettbewerbsverbot (§60 HGB) prüfen
- [ ] Relevante Passagen markieren, offene Fragen notieren

### 0.1b – Fachanwalt Arbeitsrecht (Woche 1, 30–60 Min)

**Termin-Vorlauf:** Heute anrufen. Fachanwälte haben oft 1–2 Wochen Wartezeit.

**Vorbereitung:**
- Markierte Vertragsklauseln
- 1-Seiter: "Was ist TRACE?" (Privates Tool, private Hardware, Freizeit, berufliche Daten)
- 5 konkrete Fragen (siehe v2)

**Kosten:** 0–250€ (Erstberatung)

### 0.1c – Sub-Gate: AG-Informationsstrategie festlegen (Ende Woche 1)

*Bewusste, dokumentierte Entscheidung – nicht implizit.*

**Matrix basierend auf Anwalts-Ergebnis:**

| Anwalt sagt... | AG-Strategie | Discovery-Modus |
|---------------|-------------|-----------------|
| "Klar privat, §69b greift nicht" | Nebentätigkeit anzeigen (Formsache), kein IP-Risiko | Offen: Unter eigenem Namen, mit Produktnamen |
| "Grauzone, vertretbar" | AG erst NACH erfolgreicher Validierung informieren | Halbverdeckt: Demo-Daten, neutrales Framing, kein AG-Bezug |
| "§69b greift wahrscheinlich" | Sofort AG einbinden (Option B) oder verschieben (Option C) | Verdeckt: Nur Problem-Exploration, keine Demo, kein Produkt |

**Dokumentieren:** Welche Strategie gewählt wurde und warum. Dient als Absicherung.

---

## Gate 2: Discovery + Markt + DSGVO (Woche 2–5)

### Demo: Hybrid-Ansatz (Panel-Konsens Runde 4)

**Für Live-Discovery-Gespräche:** Synthetische Daten (50 Mails, 10 Docs, 20 Termine, 5 Personen)
- DSGVO-safe, kein AG-Risiko
- Zeigt Funktionalität, nicht Masse

**Für Landing Page + Hacker News:** Screencast der echten Daten (60 Sek, geblurrte Namen)
- Zeigt die Masse (82k Mails, Beziehungsgraph mit echten Clustern)
- Keine Daten zugänglich (nur Video)
- Freigabe: Anwalt im Erstgespräch kurz mitfragen ("Darf ich einen Screencast mit anonymisierten Daten veröffentlichen?")
- Kein AG-Logo, keine eindeutig zuordenbaren Projektnamen

### 0.2 – Demo-Datensatz erstellen (Woche 2, 2–3 Tage)

**Warum als eigener Schritt:**
- Zeigt keine echten dienstlichen Mails Dritter (DSGVO-clean)
- Kein AG-Risiko (keine DB-Systel-Daten in der Demo)
- Professionellere Präsentation als Live-System mit echten Namen
- Wiederverwendbar für Landing Page, Videos, Screenshots

**Inhalt (synthetisch aber realistisch):**
```
50 Mails (3 Wochen simuliert):
  - 5 Personen (fiktive Namen, realistische Rollen)
  - 3 Projekte ("Cloud-Migration", "App-Modernisierung", "Budget 2027")
  - 2 vergessene Themen (>21 Tage inaktiv)
  - 3 Action Items (1 überfällig)
  
10 Dokumente:
  - Projektplan, Statusbericht, Entscheidungsvorlage
  
20 Kalender-Einträge (2 Wochen)
5 Kontakte mit Beziehungen

→ Ergibt: Funktionierendes Demo-System das alle 16 Tools zeigt
```

**Technisch:**
- Separates `demo_kontext.db` mit Seed-Script
- `trace --demo` Modus (oder separates Config-Profil)
- Screenshots + 60-Sek-Screencast für Landing Page

### 0.3 – Wettbewerbsmatrix (erweitert) (Woche 2, 3h)

| Kriterium | TRACE | Copilot | Recall | Glean | Limitless (ex-Rewind) | Granola | Mem.ai | Obsidian |
|-----------|-------|---------|--------|-------|--------------------|---------|--------|----------|
| **Lokal/Privacy** | ✅ 100% | ❌ Cloud | ⚠️ Lokal, MS-ctrl | ❌ Cloud | ⚠️ Lokal+Cloud hybrid | ❌ Cloud | ❌ Cloud | ✅ Lokal |
| **Auto-Capture** | ✅ Mails+Teams+Docs+Cal | ⚠️ M365 only | ✅ Screen-Capture | ✅ APIs | ✅ Screen+Audio | ⚠️ Meetings only | ❌ Manuell | ❌ Manuell |
| **Proaktiv** | ✅ Briefings, Forgotten | ❌ On-demand | ❌ Nur Suche | ⚠️ Alerts | ❌ Nur Suche | ❌ | ❌ | ❌ |
| **Beziehungsgraph** | ✅ Gewichtet + Cluster | ❌ | ❌ | ⚠️ Org-Chart | ❌ | ❌ | ❌ | ❌ |
| **MCP-native** | ✅ 16 Tools | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ⚠️ Plugins |
| **Preis** | 29€/Mo | 30€/User/Mo | Inkl. Win11 | Ab 10$/User/Mo | 20$/Mo | 18$/Mo (Teams) | 15$/Mo | 50$ einmalig |
| **Setup** | ⚠️ Self-Host | ✅ Admin | ✅ Auto | ✅ Admin | ✅ App install | ✅ App | ✅ App | ✅ App |
| **Multi-Source** | ✅ 6+ Quellen | ⚠️ M365 | ⚠️ Screen only | ✅ Viele | ⚠️ Screen+Audio | ⚠️ Meetings | ⚠️ Manuell | ❌ Eigene |
| **Semantische Suche** | ✅ Embedding+FTS5 | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ⚠️ Plugin |
| **Open/Extensible** | ✅ MCP+API | ❌ Closed | ❌ Closed | ❌ Closed | ❌ Closed | ❌ Closed | ❌ Closed | ✅ Plugins |

**Positionierung in einem Satz:**
> "TRACE ist Limitless/Rewind für deinen gesamten Arbeitskontext – aber 100% lokal, mit Beziehungsintelligenz, und erweiterbar durch MCP."

**Kernaussagen gegen Wettbewerber:**
- vs. Copilot: "Kein Cloud-Zwang, kein E5 nötig, versteht Beziehungen."
- vs. Limitless: "Nicht nur was du gesehen hast, sondern wer mit wem worüber kommuniziert."
- vs. Granola: "Nicht nur Meetings, sondern alles – Mails, Docs, Teams, OneNote."
- vs. Obsidian: "Null manuelle Pflege. Funktioniert passiv im Hintergrund."
- vs. Glean: "Kein Enterprise-Overhead, keine Cloud, ein Bruchteil der Kosten."

### 0.4 – Customer Discovery (Woche 3–5)

**Vorlauf:** Kandidaten-Liste in Woche 2 erstellen und anschreiben. Gespräche ab Woche 3.

**Gesprächsleitfaden (30 Min):**

| Phase | Dauer | Inhalt | Ziel |
|-------|-------|--------|------|
| 1. Problem | 12 Min | Offene Fragen zu Arbeitsalltag, Meeting-Prep, Tool-Frust | Echtes Problem validieren |
| 2. Demo | 8 Min | Demo-Datensatz zeigen (nicht echte Daten!) | "Wow"-Reaktion beobachten |
| 3. Differenzierung | 5 Min | "Kennst du Copilot? Was fehlt?" + Positionierung | Competitive Moat testen |
| 4. Commitment | 5 Min | "Waitlist?" + "Darf ich dir in 2 Wochen den Early Access Link schicken?" | Signal sammeln |

**Deposit-Prozess (ENTKOPPELT vom Gespräch):**
1. Gespräch führen (Tag X)
2. Danke-Mail mit 1-Pager senden (Tag X+1)
3. Landing Page live mit Early Access (Tag X+7 bis X+14)
4. Follow-up: "Hey, der Early Access ist live. Hier der Link." (Tag X+14)
5. Wer kauft → hartes Signal. Wer nicht → auch ein Signal.

**Zielpersonen (8 Kandidaten, mindestens 5 Gespräche):**

| # | Typ | Warum relevant | Wo finden |
|---|-----|---------------|-----------|
| 1 | PO/Tech Lead (IT-Organisation) | Kernzielgruppe ICP | Eigenes Netzwerk |
| 2 | Bereichsleiter (50+ Mails/Tag) | Premium-Segment | Ex-Kollegen |
| 3 | Unternehmensberater | Extremer Meeting-Prep-Pain | LinkedIn |
| 4 | Freelance IT-Consultant | Self-Hoster, zahlt selbst | LinkedIn/X |
| 5 | Engineering Manager | Tech-affin + viele Reports | MCP-Community |
| 6 | Projektleiter (Non-IT) | Testet ob ICP zu eng ist | Netzwerk |
| 7 | Anwalt/Steuerberater | Alternative Branche mit gleichem Pain | Persönlich |
| 8 | Startup-Gründer (Solo/Klein) | Zahlungsbereit + meinungsstark | Indie Hacker |

**Harte Validierungssignale (nach allen Gesprächen):**

| Signal | Stark ✅ | Mittel ⚠️ | Schwach ❌ |
|--------|---------|----------|-----------|
| Zahlt Deposit (29€) | Echtes Commitment | – | – |
| Leitet Link unaufgefordert weiter | Organischer Pull | – | – |
| Fragt aktiv nach Release-Datum | Dringlichkeit | – | – |
| Sagt "würde zahlen" | – | Social Desirability möglich | – |
| "Klingt interessant" ohne Follow-up | – | – | Kein echtes Interesse |
| Ghostet nach Gespräch | – | – | Definitiv kein Kunde |

### 0.4b – DSGVO-Grundkonzept (Woche 3, parallel)

Wie in v2 – Verarbeitungsverzeichnis, TOMs, Art. 6(1)(f)-Argumentation, Anwalt IT-Recht.

### 0.4c – Markencheck (Woche 2–3, parallel)

Wie in v2 – DPMA, Domain, PyPI, GitHub. Name-Alternativen: "TRACE Engine", "Engram", "Total Recall".

---

## Gate 3: Waitlist + Lizenz + Go/No-Go (Woche 5–6)

### 0.5 – Landing Page (Woche 5)

**Ziel:** Demand messen + Deposit-Plattform für Discovery-Followup.

**Technik:** Cloudflare Pages + Stripe (Refundable Deposit) + Tally.so (Waitlist ohne Payment)

**Zwei CTAs:**
1. "Auf Waitlist setzen" (E-Mail only, kostenlos) → niedrige Hürde
2. "Early Access sichern (29€, erstattbar)" → harte Validierung

**Pricing A/B-Test (Null Mehraufwand, maximaler Erkenntnisgewinn):**
- 50% der Besucher sehen: "Early Access – 29€/Monat (erstattbar)"
- 50% der Besucher sehen: "Early Access – 49€/Monat (erstattbar)"
- Technisch: Einfaches JS-Snippet das `?v=a` / `?v=b` setzt oder Cookie-basiert randomisiert
- Messung: Conversion-Rate pro Variante nach 2 Wochen
- Wenn 49€ gleich gut convertiert → Preis = 49€ (70% mehr Revenue bei gleicher Basis)

**Traffic-Strategie (Woche 5–6, organisch):**

| Kanal | Aktion | Erwartung |
|-------|--------|-----------|
| LinkedIn | "18 Monate an einem Privacy-First KI-Gedächtnis gebaut" Story-Post | 500–2000 Views, 5–20 Signups |
| Hacker News | "Show HN: Local-first personal knowledge engine" | Hit-or-Miss: 0 oder 50+ |
| Reddit r/selfhosted | "I built a local-first AI tool that indexes my entire work context" | 10–30 Signups |
| MCP Discord/Community | "16 MCP tools for personal knowledge management" | 5–15 Signups (hochqualifiziert) |
| Discovery-Gesprächspartner | Follow-up-Mail mit Link | 3–8 |

**Messung nach 2 Wochen:**

| Metrik | Go 🟢 | Unsicher 🟡 | Stop 🔴 |
|--------|-------|------------|--------|
| Waitlist Signups (gesamt) | >50 | 20–50 | <20 |
| Paid Deposits (29€) | >5 | 2–5 | 0–1 |
| Organische Signups (nicht angeschrieben) | >20 | 5–20 | <5 |
| Referal (weitergeleitete Links) | >3 | 1–3 | 0 |

### 0.6 – Lizenz-Entscheidung (Woche 5–6)

**Empfehlung nach Panel-Konsens:** BSL 1.1 (Business Source License)
- Code öffentlich → Vertrauen
- Kostenlos für Einzelnutzer → Community-Aufbau
- Lizenz für kommerziell → Revenue
- 36-Monate-Sunset → Apache 2.0

### 0.7 – Go/No-Go/Pivot (Ende Woche 6)

**Go-Kriterien (ALLE müssen erfüllt sein):**
- [ ] IP: Klar privat ODER AG-Kooperation vereinbart
- [ ] Demand: ≥3 Paid Deposits ODER ≥50 Waitlist + ≥3 starke Signale
- [ ] DSGVO: Anwalt bestätigt Art. 6(1)(f) tragfähig
- [ ] Marke: Name + Domain gesichert
- [ ] ICP validiert: Hardware-Bereitschaft bei ≥3/5 Gesprächspartnern

**Pivot-Optionen (vorformuliert):**

| Pivot | Wann | Was bedeutet das |
|-------|------|-----------------|
| **(a) MCP-Plugin-Only** | IP unklar + Demand vorhanden | TRACE als Open-Source MCP-Tool-Suite ohne eigene Marke. Kein Revenue, aber Community + Reputation. |
| **(b) B2B-Pilot bei DB Systel** | §69b greift + AG kooperationswillig | TRACE als internes Innovation-Projekt. Peter-Paul als Intrapreneur. Langsamerer Weg, aber sicher. |
| **(c) Open-Core Community-First** | Demand nur bei Devs, nicht bei Managern | Engine komplett MIT-lizenziert. Premium-UI/Features als Closed-Source-Add-on. Revenue über Pro-Tier. |
| **(d) Pause bis Jobwechsel** | §69b greift + AG nicht kooperativ | Community aufbauen (Blog, OSS), kommerzialisieren nach Ausscheiden. |
| **(e) Setup-as-a-Service (Consulting)** | Demand vorhanden aber Self-Hosting zu nischig für SaaS | Kein Produkt verkaufen, sondern Dienstleistung: "Ich baue dir dein persönliches TRACE in 2 Tagen auf" für 2.000–5.000€. Funktioniert auch in der §69b-Grauzone (Dienstleistung ≠ Produktverkauf). Validiert Zahlungsbereitschaft auf anderem Vektor. Skaliert nicht, aber liefert sofort Revenue + Testimonials. |

**Stop-Kriterien (einer reicht):**
- AG beansprucht IP UND verweigert Kooperation → Pause (Option d)
- 0 Paid Deposits + <10 Waitlist → Markt existiert nicht für Self-Hosted
- Anwalt sagt Art. 6(1)(f) nicht tragfähig + kein Alternativkonzept → Fundamental-Problem

---

## Gesamte Timeline

```
HEUTE     Woche 1        Woche 2        Woche 3        Woche 4        Woche 5        Woche 6
  │          │              │              │              │              │              │
  ▼          ▼              ▼              ▼              ▼              ▼              ▼
Anwalt    Gate 1:        Sub-Gate 1b:   Discovery     Discovery      Landing Page   Go/No-Go
anrufen   Erstberatung   AG-Strategie   Gespräche     Gespräche      + Waitlist     Entscheidung
  +       + Vertrag      festlegen      1–3           4–6+           + Deposits
Liste     prüfen            +              +              +           + Traffic
erstellen                Demo-Daten     Anwalt IT     Markencheck
  +                      bauen          DSGVO
Wettbe-                     +
werber                   Wettbewerbs-
recherche               matrix final
```

**Parallel die ganze Zeit:**
- ✅ Mail-Tagging läuft (automatisch)
- ✅ Bug-Fixing Bestandssystem
- ❌ Kein Produkt-Code
- ❌ Kein öffentlicher Push

---

## Budget (final)

| Posten | Kosten | Status |
|--------|--------|--------|
| Fachanwalt Arbeitsrecht | 0–250€ | Pflicht |
| Fachanwalt IT-Recht | 300–500€ | Pflicht |
| Domain (1 Jahr) | 15–30€ | Pflicht |
| Stripe-Gebühren (Deposits, ~5 × 29€) | ~7€ | Marginal |
| Cloudflare Pages | 0€ | Free Tier |
| Markenanmeldung DPMA | 290€ | Optional (erst bei Go) |
| **Gesamt (Minimum)** | **~350€** | |
| **Gesamt (Maximum)** | **~1.100€** | |
| **Opportunitätskosten** | ~8.000€ (65h × 120€/h) | Implizit |

---

## Risikomatrix (aktualisiert nach Panel-Feedback)

| Risiko | P | Impact | Mitigierung |
|--------|---|--------|-------------|
| §69b greift | 30% | Kritisch | Anwalt first. Pivot-Optionen B/C/D vorbereitet. |
| "TRACE" markenrechtlich belegt | 70% | Niedrig | 3 Alternativen ready. Kein Blocker. |
| Niemand zahlt (Self-Hosted zu nischig) | **35–40%** | Mittel | Pivot zu Open Core oder B2B-Pilot. |
| Copilot/Recall löst das Problem | 15% | Hoch | Diff-Story: Privacy + Proaktiv + Beziehungen |
| Hardware-Hürde Dealbreaker für ICP | 40% | Mittel | Discovery klärt. Wenn ja → Cloud-Option in Phase B. |
| AG erfährt vor Offenlegung davon | 20% | Hoch | Demo-Daten, neutrales Framing, kein AG-Bezug in Discovery |
| Zeitbudget reicht nicht (Job+Familie) | 35% | Mittel | Gate-Logik erlaubt Pause ohne Verlust |
| Limitless/Granola wird Mainstream | 10% | Mittel | Diff: Multi-Source, MCP-native, Beziehungsgraph, Proaktiv |

---

## Geschwindigkeit & Marktgang – Spannungsfeld

### Warum Geschwindigkeit zählt
- Microsoft Recall kommt. Limitless wächst. Granola fundraist.
- First-Mover-Advantage in "Privacy-First MCP-native PKM" ist real aber flüchtig.
- Jede Woche ohne Waitlist = verpasste Signale.

### Warum Sorgfalt zählt
- §69b falsch einschätzen = Rechtsstreit mit Konzern
- DSGVO ignorieren = Abmahnung beim ersten B2B-Kunden
- Ohne Demand-Validierung = Monate Arbeit für 0 Kunden

### Balance-Empfehlung
- **Woche 1–2:** MUSS sorgfältig sein (Recht ist irreversibel)
- **Woche 3–5:** KANN schnell sein (Discovery + Landing Page sind revidierbar)
- **Woche 6:** Ehrliche Entscheidung, nicht emotional

### Schnellster realistischer Pfad zum ersten Euro

```
Wenn Gate 1 = "klar privat" (best case):

Woche 1: Anwalt bestätigt → SOFORT Landing Page bauen (parallel zu Discovery)
Woche 2: Erste Discovery-Gespräche + LinkedIn-Post → Waitlist live
Woche 3: HN-Post + Deposits öffnen
Woche 4: Erste Deposits → ERSTER EURO 💰
Woche 5: Go-Entscheidung mit harten Daten

→ Erster Revenue nach 4 Wochen (best case)
```

```
Wenn Gate 1 = "Grauzone" (wahrscheinlicher):

Woche 1–2: Anwalt + Strategie
Woche 3: Demo-Daten + anonyme Discovery
Woche 4–5: Discovery + Landing Page (neutrales Branding)
Woche 6: Go/Pivot-Entscheidung
Woche 7–8: Entweder AG-Gespräch oder Soft-Launch

→ Erster Revenue nach 8 Wochen (realistisch)
```

---

## Checkliste: Die ersten 48 Stunden

- [ ] Fachanwalt Arbeitsrecht googeln + Termin anfragen (3 Optionen in der Region)
- [ ] Arbeitsvertrag + Zusatzvereinbarungen aus der Schublade holen
- [ ] Discovery-Kandidaten-Liste erstellen (8 Namen + Kontaktweg)
- [ ] Limitless.ai, Granola.so, Mem.ai ausprobieren/Screenshots (Wettbewerb kennen)
- [ ] Demo-Datensatz-Konzept skizzieren (welche Daten, welches Volumen)
- [ ] Domain-Verfügbarkeit checken: trace-engine.dev, engram.dev, totalrecall.dev

---

## Phase 1 Skizze: "Woche 7–12 nach Go" (nur bei Go-Entscheidung)

**Ziel:** Erste 5–20 zahlende Kunden onboarden. Produkt bleibt Self-Hosted.

| Woche | Fokus | Deliverable |
|-------|-------|-------------|
| 7–8 | **Installer + Quick-Start** | `pip install trace-engine && trace init` funktioniert. 10-Minuten-Setup-Guide. |
| 8–9 | **Onboarding der Deposit-Kunden** | Persönliches Onboarding (1:1 Call, 30 Min). Feedback dokumentieren. |
| 9–10 | **Critical Bug Fixes** | Was im Onboarding bricht → fixen. Priority-1-Issues. |
| 10–11 | **Getting Started Docs + FAQ** | Basierend auf Onboarding-Fragen. Self-Service-fähig. |
| 11–12 | **Payment live** | Stripe Subscription (kein Deposit mehr, echtes Abo). Waitlist → Paid. |

**Erfolgsmetrik Phase 1:**
- ≥5 zahlende Kunden (Stripe-Abo aktiv)
- NPS-Score ≥40 (aus Onboarding-Feedback)
- Setup-Time für neuen User <30 Min

**Erst nach Phase 1:** Phase A (Developer Preview) aus der großen Roadmap starten.

---

## Optimierter kritischer Pfad (Panel-Konsens Runde 4)

```
Tag 1–3:    Anwalt anrufen (3 Optionen!) + Vertrag lesen + Kandidaten-Liste
            → Blocker: Keiner. Sofort machbar.

Tag 4–14:   WARTEZEIT ANWALT – produktiv nutzen:
            ├── Demo-Seed-Script bauen (50 Mails, 5 Personen)
            ├── Landing Page vorproduzieren (Domain, Stripe, Copy, A/B-Pricing)
            ├── Screencast aufnehmen (echte Daten, geblurrt – Freigabe später)
            ├── Wettbewerbsmatrix finalisieren (Limitless, Granola testen)
            └── Discovery-Kandidaten anschreiben (Termine ab Tag 15+)

Tag ~14:    GATE 1 ERGEBNIS
            ├── "Klar privat" → Sofort: LP live, LinkedIn-Post, Screencast freigeben
            ├── "Grauzone"   → LP live (neutral), Discovery mit Demo-Daten only
            └── "§69b greift" → STOP öffentlich, Option B/C/D/E evaluieren

Tag 15–28:  Discovery-Gespräche (5–8) + Deposits via Landing Page
Tag 28–35:  Go/No-Go-Entscheidung mit harten Daten

→ Best Case: Erster Deposit nach 3–4 Wochen
→ Realistisch: Go/No-Go nach 5 Wochen
→ Grauzone: Go/No-Go nach 7–8 Wochen
```

---

## Zusammenfassung: Warum dieser Plan funktioniert

1. **Gate-Logik schützt vor Fehlinvestition** – max. 250€ verloren wenn Gate 1 scheitert
2. **Vorproduktion in Wartezeit** – keine tote Zeit, aber keine öffentlichen Schritte vor Freigabe
3. **Harte Validierung (Deposits)** – kein "alle finden's toll" Bias
4. **A/B-Pricing** – maximiert Revenue pro Kunde ohne Mehraufwand
5. **5 Pivot-Optionen** – kein Totalverlust bei No-Go
6. **Phase 1 definiert** – nach Go nicht orientierungslos
7. **ICP scharf genug** für Validation, breit genug für ein echtes Segment
