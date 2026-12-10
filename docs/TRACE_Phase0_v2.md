# TRACE – Phase 0: Validation & Recht (v2)

Stand: 15.08.2026
Revision: Einarbeitung Panel-Feedback (Gate-Logik, härtere Validierung, Wettbewerbsmatrix)

---

## Grundprinzip: Gates, nicht Parallelität

```
Gate 1 (IP)          Gate 2 (Demand)         Gate 3 (Go/No-Go)
    │                     │                        │
    ▼                     ▼                        ▼
┌────────┐  Pass    ┌──────────────┐  Pass    ┌────────────┐
│ 0.1 IP │─────────▶│ 0.2–0.4     │─────────▶│ 0.5–0.6    │
│ klären │          │ Discovery +  │          │ Waitlist +  │
│        │          │ DSGVO + Marke│          │ Lizenz      │
└────────┘          └──────────────┘          └────────────┘
    │ Fail               │ Fail                   │ Fail
    ▼                    ▼                        ▼
  STOP oder           Pivot oder               STOP oder
  Option B/C          Scope ändern             Open Source only
```

**Regel:** Kein nachfolgender Workstream startet, bevor das vorherige Gate bestanden ist. Spart Energie bei Showstoppern.

**Gesamtdauer:** 5–6 Wochen (statt 3–4 bei Parallelität)

---

## Gate 1: IP & Recht (Woche 1–2)

### 0.1a – Arbeitsvertrag selbst prüfen (Tag 1, 1–2h)

**Zu lesen:**
- Arbeitsvertrag (Hauptvertrag)
- Zusatzvereinbarungen / Ergänzungen
- Tarifvertrag (falls anwendbar)
- Konzernrichtlinie "Nebentätigkeiten" (im Intranet)
- Betriebsvereinbarung IT-Nutzung (falls vorhanden)

**Worauf achten:**
- §69b UrhG-Klausel (oder Verweis darauf): "Computerprogramme die im Rahmen des Arbeitsverhältnisses geschaffen werden..."
- Nebentätigkeitsklausel: Anzeigepflicht? Genehmigungspflicht?
- Wettbewerbsverbot (§60 HGB): Verbot gleichartiger Geschäfte?
- IP-Abtretungsklausel (englische Verträge: "Intellectual Property Assignment")
- Geheimhaltungsklausel (NDA-Bestandteil im Vertrag?)

**Dokumentieren:**
- Relevante Passagen fotografieren/kopieren
- Eigene Ersteinschätzung notieren
- Offene Fragen für Anwalt formulieren

### 0.1b – Fachanwalt Arbeitsrecht konsultieren (Woche 1, 30–60 Min)

**Warum Arbeitsrecht, nicht IT-Recht:**
§69b UrhG ist eine arbeitsrechtliche Norm. Der Fachanwalt für Arbeitsrecht kennt die Rechtsprechung und die Spezifika von Konzern-Arbeitsverträgen.

**Vorbereitung für das Gespräch:**
- Arbeitsvertrag mitbringen (relevante Klauseln markiert)
- 1-Seiter: Was ist TRACE? (privates Tool, private Hardware, Freizeit)
- Ehrliche Darstellung: "Die Daten sind dienstlich, der Code ist privat, der Use Case beruflich"
- Konkrete Fragen:
  1. Greift §69b UrhG in meinem Fall?
  2. Ist das Tool ein "Computerprogramm im Rahmen der Arbeitspflichten"?
  3. Reicht eine Nebentätigkeitsgenehmigung oder brauche ich eine IP-Freigabe?
  4. Was passiert wenn ich den AG erst *nach* Kündigung informiere?
  5. Empfehlen Sie die offene Variante (AG einbinden) oder die stille?

**Kosten:** Erstberatung oft 0–190€ (nach RVG), Folgeberatung ~250–350€/h.

**Mögliche Ergebnisse:**

| Ergebnis | Bedeutung | Nächster Schritt |
|----------|-----------|------------------|
| "§69b greift nicht, klar privat" | ✅ Gate 1 bestanden | Nebentätigkeit anzeigen (Formsache), weiter zu Gate 2 |
| "Grauzone, aber vertretbar" | ⚠️ Risiko akzeptabel | Dokumentation sauber halten, ggf. AG informieren, weiter zu Gate 2 |
| "§69b greift wahrscheinlich" | 🔴 Showstopper Option A | → Option B (AG als Partner) oder Option C (nach Ausscheiden) |
| "Vertrag hat explizite IP-Abtretung" | 🔴 Showstopper | → Nur Option B oder C möglich |

### 0.1c – Entscheidung treffen (Ende Woche 1 / Anfang Woche 2)

**Strategie basierend auf Anwalts-Einschätzung:**

**Wenn "klar privat":**
- Nebentätigkeitsanzeige einreichen (nicht Genehmigung – je nach Vertrag reicht Anzeige)
- Weiter mit voller Geschwindigkeit
- Dokumentation sauber halten (Git-Commits, private Hardware, Zeiterfassung)

**Wenn "Grauzone":**
- Abwägen: Risiko einschätzen vs. offene Klärung
- Evtl. erst Produkt validieren (Gate 2), dann bei positivem Signal AG ansprechen
- Nichts Unumkehrbares tun (kein öffentlicher Launch)

**Wenn "§69b greift":**
- Option B evaluieren: AG als Partner/Lizenzgeber
  - Innovation-Team / CTO ansprechen
  - Proposal: "TRACE als internes Tool pilotieren, Peter-Paul als Intrapreneur"
  - Verhandlungsmasse: Nicht-exklusive Lizenz für Peter-Paul zur externen Vermarktung
- Option C evaluieren: Vermarktung erst nach Arbeitgeberwechsel
  - Open-Source-Release (MIT) jetzt → Community aufbauen
  - Kommerzialisierung nach Ausscheiden (1 Jahr Wettbewerbsverbot beachten!)

**Deliverable Gate 1:**
- [ ] Rechtliche Einschätzung dokumentiert (1 Seite)
- [ ] Go/No-Go für selbständige Vermarktung
- [ ] Falls No-Go: Alternativstrategie gewählt

---

## Gate 2: Customer Discovery + Markt + DSGVO (Woche 2–4)

*Startet NUR wenn Gate 1 bestanden oder Alternativstrategie definiert.*

### 0.2 – Wettbewerbsmatrix (Woche 2, 2–3h, VOR den Gesprächen)

**Warum zuerst:** Du brauchst klare Antworten wenn jemand fragt "Macht Copilot das nicht auch?"

| Kriterium | TRACE | Microsoft Copilot | Microsoft Recall | Glean | Notion AI | Obsidian |
|-----------|-------|------------------|-----------------|-------|-----------|----------|
| **Daten lokal** | ✅ 100% | ❌ Cloud | ⚠️ Lokal aber MS-kontrolliert | ❌ Cloud | ❌ Cloud | ✅ Lokal (manuell) |
| **LLM lokal** | ✅ Eigenes LLM | ❌ Azure OpenAI | ❌ Azure | ❌ Cloud | ❌ Cloud | ❌ / Plugin |
| **Automatisches Capture** | ✅ Zero-Friction | ⚠️ Teilweise | ✅ Screenshots | ⚠️ API-basiert | ❌ Manuell | ❌ Manuell |
| **Multi-Source** | ✅ Mail+Teams+OneNote+Docs+Kalender | ⚠️ M365 only | ⚠️ Nur lokale Apps | ✅ Viele Integrationen | ❌ Eigene Daten | ❌ Eigene Notizen |
| **Proaktive Intelligenz** | ✅ Briefings, Forgotten, Trends | ❌ Nur on-demand | ❌ Nur Suche | ⚠️ Teilweise | ❌ | ❌ |
| **Beziehungsgraph** | ✅ Gewichtetes Netzwerk | ❌ | ❌ | ⚠️ Org-Chart | ❌ | ❌ |
| **Preis** | 29€/Monat (geplant) | 30€/User/Monat | Inkl. Windows | Ab 10$/User/Monat | 10$/Monat | 50$ einmalig |
| **Setup-Aufwand** | ⚠️ Hoch (aktuell) | ✅ Null (Admin deployed) | ✅ Null | ✅ Niedrig (Admin) | ✅ Null | ✅ Niedrig |
| **Zielgruppe** | Wissensarbeiter die Privacy wollen | Enterprise (M365-Kunden) | Consumer (Windows 11) | Enterprise (>500 MA) | Individuals/Teams | Tech-affine Individuals |

**Differenzierungsstory (für Gespräche):**
> "Copilot liest deine Mails in der Microsoft-Cloud. TRACE läuft komplett auf deinem Rechner – kein Byte verlässt dein Netzwerk. Und anders als Recall versteht TRACE nicht nur *was* du gesehen hast, sondern *wer mit wem über was kommuniziert* und *was du vergessen hast*."

**Gegen "Copilot macht das doch bald auch":**
> "Copilot braucht eine E5-Lizenz (36€/User/Monat), läuft in der Cloud, und zeigt dir Suchergebnisse. TRACE versteht Zusammenhänge – es sagt dir proaktiv, welches Thema du vergessen hast, wer dein wichtigster Kontakt zu einem Thema ist, und wie sich eine Diskussion über Monate entwickelt hat. Das ist ein anderes Produkt."

### 0.3 – Customer Discovery (Woche 2–4)

**Ziel:** 5–8 Gespräche. Hypothesen validieren mit harten Signalen.

**Gesprächsleitfaden (30 Min):**

**Phase 1 – Problem erkunden (12 Min, KEIN Produkt zeigen):**
1. "Wie sieht dein typischer Montag aus? Wie viele Meetings, wie viel Mail?"
2. "Wie bereitest du dich auf ein Meeting mit jemandem vor, den du 3 Monate nicht gesehen hast?"
3. "Passiert es dir, dass du in Meetings sitzt und denkst: Was hatten wir eigentlich letztes Mal besprochen?"
4. "Hast du schon ein System? (Notion, OneNote, Notizen?) Wie gut funktioniert das?"
5. "Was wäre anders, wenn du einen Assistenten hättest, der *alles* aus deinen Mails und Dokumenten weiß?"

**Phase 2 – Demo zeigen (8 Min):**
- Live am eigenen Rechner: `trace_briefing(typ="meeting_prep", meeting_betreff="...")`
- Oder: Screenshot-Video vorbereiten (30 Sek, kein Ton)
- NICHT erklären – nur zeigen und Reaktion beobachten
- Eine Frage: "Was denkst du?"

**Phase 3 – Differenzierung (5 Min):**
- "Kennst du Microsoft Copilot? Benutzt du es?"
- Falls ja: "Was fehlt dir daran?" / "Was stört dich?"
- Differenzierungsstory platzieren (Privacy, Proaktivität, Beziehungen)

**Phase 4 – Härtetest Zahlungsbereitschaft (5 Min):**
- "Wenn das 30 Minuten pro Tag spart – was wäre dir das wert?"
- "Ich überlege das für 29€/Monat anzubieten. Wärst du bereit das zu zahlen?"
- **Skin-in-the-Game-Test:** "Ich plane einen Early Access für die ersten 20 Tester. Wärst du bereit, 29€ als Deposit zu überweisen? Voll erstattbar wenn es nicht liefert."
- Alternativ (softer): "Würdest du den Link an jemanden weiterleiten von dem du weißt, dass er das braucht?"

**Gesprächs-Dokumentation (pro Gespräch):**

```markdown
## Gespräch [#] – [Name], [Rolle]
Datum: 
Dauer: 

### Problem bestätigt?
- Meeting-Prep Pain: ja/nein/teilweise
- Vergesslichkeit: ja/nein
- Tool-Frust: ja/nein

### Reaktion auf Demo:
- [Originalzitat]
- Begeisterung: 1–5

### Zahlungsbereitschaft:
- Genannter Wert: ___€/Monat
- Deposit akzeptiert: ja/nein
- Link weiterleiten: ja/nein

### Hardware-Situation:
- Hat Server/Mac Mini: ja/nein
- Würde Server betreiben: ja/nein
- Braucht Cloud: ja/nein

### Copilot-Status:
- Nutzt Copilot: ja/nein
- Zufrieden: ja/nein
- Privacy-Concern: ja/nein

### Killer-Feature (was war das AHA?):
- [Feature]

### Blocker (was würde sie abhalten?):
- [Blocker]
```

**Zielpersonen identifizieren:**

| # | Wer | Kanal | Status |
|---|-----|-------|--------|
| 1 | [Name] – Bereichsleiter | Direkter Kontakt | |
| 2 | [Name] – Projektleiter | Direkter Kontakt | |
| 3 | [Name] – Berater/Consultant | LinkedIn | |
| 4 | [Name] – Freelancer | LinkedIn/X | |
| 5 | [Name] – Tech Lead / Dev | MCP-Community | |
| 6 | [Name] – Manager | Ex-Kollege | |
| 7 | [Name] – C-Level | Netzwerk | |
| 8 | [Name] – PO/SM | Aktuelles Team | |

**Validierungs-Matrix (nach allen Gesprächen ausfüllen):**

| Hypothese | Validiert (≥4/6) | Teilvalidiert (2–3/6) | Falsifiziert (<2/6) |
|-----------|-----------------|---------------------|-------------------|
| Meeting-Prep ist Killer-Feature | | | |
| 29€/Monat ist akzeptabel | | | |
| Privacy ist kaufentscheidend | | | |
| Passive Capture > manuelle Tools | | | |
| Hardware-Hürde ist Dealbreaker | | | |
| Copilot löst das Problem bereits | | | |

**Harte Exit-Kriterien Gate 2:**

| Signal | Go | No-Go |
|--------|-----|-------|
| Deposit bezahlt | ≥2 Personen | 0 Personen |
| "Würde zahlen" (verbal) | ≥4/6 | <2/6 |
| Link unaufgefordert geteilt | ≥1 Person | - |
| Hardware-Bereitschaft | ≥3/6 lokal möglich | ≥5/6 brauchen Cloud → Scope-Change |
| Copilot-Sättigung | <2/6 zufrieden mit Copilot | ≥4/6 sagen "Copilot reicht" → STOP |

### 0.4a – DSGVO-Grundkonzept (Woche 3, parallel zu Discovery)

**Minimaler Scope für Phase 0 (nicht das vollständige Konzept):**

1. **Rechtsgutachten-Entwurf Art. 6(1)(f):**
   - Berechtigtes Interesse: "Effiziente Arbeitsorganisation des Nutzers"
   - Betroffene: E-Mail-Kommunikationspartner
   - Abwägung: Interesse des Nutzers (hoch) vs. Erwartung der Betroffenen (niedrig – geschäftliche E-Mails)
   - Mitigierung: Lokal, keine Weitergabe, Löschfunktion
   
2. **1-Seiter: Datenschutz bei TRACE** (für Waitlist/Website):
   - Was wird gespeichert?
   - Wo? (Lokal, nie Cloud)
   - Wer hat Zugriff? (Nur du)
   - Wie lösche ich?
   - Rechtsgrundlage?

3. **Anwalts-Checkliste** (für das Gespräch in 0.4b):
   - Ist Art. 6(1)(f) für Mail-Inhalte Dritter tragfähig?
   - Brauche ich eine DSFA (Datenschutz-Folgenabschätzung)?
   - Wenn ich TRACE verkaufe – bin ich dann Verantwortlicher oder Auftragsverarbeiter?
   - Brauche ich einen AVV für B2B-Kunden?

### 0.4b – Fachanwalt IT-Recht (Woche 3, 60 Min)

**Agenda:**
- DSGVO-Einschätzung (Art. 6(1)(f) für Drittdaten)
- Lizenzmodell-Empfehlung (BSL vs. Open Core vs. Closed)
- Haftungsfragen bei Self-Hosted Software

**Kosten:** 300–500€ (1 Stunde mit Vorbereitung)

### 0.4c – Markencheck (Woche 2–3, 2h, parallel)

**Selbstrecherche:**
- [DPMA Register](https://register.dpma.de/DPMAregister/marke/einsteiger): "TRACE" in Klasse 9 + 42
- [EUIPO eSearch](https://euipo.europa.eu/eSearch/): EU-weite Marken
- PyPI: `pip install trace` → prüfen ob belegt
- GitHub: github.com/trace-engine, /usetrace, etc.
- Domains: trace-engine.dev, gettrace.ai, trace.software

**Wahrscheinliches Ergebnis:** "TRACE" allein ist belegt. Braucht Zusatz.

**Alternativen vorbereiten:**
| Name | Vibe | Domain-Check |
|------|------|-------------|
| TRACE Engine | Technisch, klar | trace-engine.dev |
| Synapse | Gehirn/Verknüpfung | synapse.ai (wahrsch. belegt) |
| Memex | Historisch (Vannevar Bush 1945) | memex.dev |
| Cortex | Gehirn | cortex.dev (belegt) |
| Recall | Erinnerung | recall.ai (belegt, MS Recall) |
| Engram | Gedächtnisspur | engram.dev |
| Total Recall | Film-Referenz, einprägsam | totalrecall.dev |

**Deliverable:** Top-3 Name-Kandidaten mit verfügbarer Domain.

---

## Gate 3: Waitlist & Lizenz-Entscheidung (Woche 4–6)

*Startet NUR wenn Gate 2 positives Signal zeigt.*

### 0.5 – Landing Page & Waitlist (Woche 4–5)

**Technik:**
- Cloudflare Pages (kostenlos, du hast Account)
- HTML + CSS (kein Framework nötig für 1 Seite)
- Waitlist: Cloudflare Worker + D1, oder Tally.so (kostenlos, DSGVO-ok)
- Analytics: Cloudflare Web Analytics (cookieless)

**Page-Struktur:**

```
┌─────────────────────────────────────────────────┐
│  [Logo]                                          │
│                                                  │
│  Dein berufliches Gedächtnis.                   │
│  Automatisch. Privat. KI-gestützt.             │
│                                                  │
│  [Hero-Screenshot: Chat-Interaktion]            │
├─────────────────────────────────────────────────┤
│  Das Problem:                                    │
│  ┌───┐ ┌───┐ ┌───┐                             │
│  │ 📋│ │ 🧠│ │ 🔍│                             │
│  │Stun│ │Ver│ │In │                             │
│  │den │ │ges│ │5  │                             │
│  │Prep│ │sen│ │Tools│                            │
│  └───┘ └───┘ └───┘                             │
├─────────────────────────────────────────────────┤
│  So funktioniert's:                             │
│  "Bereite mich auf den Termin vor" → [Antwort] │
│                                                  │
│  ✓ 100% lokal – kein Byte in die Cloud         │
│  ✓ Vollautomatisch – keine manuelle Pflege     │
│  ✓ Proaktiv – warnt vor vergessenen Themen     │
├─────────────────────────────────────────────────┤
│  In Produktion seit 18 Monaten.                 │
│  82.000 Mails. 17.000 Dokumente. 16 KI-Tools.  │
├─────────────────────────────────────────────────┤
│  [E-Mail eingeben] [→ Early Access sichern]     │
│                                                  │
│  "Die ersten 50 bekommen kostenlosen Zugang."   │
├─────────────────────────────────────────────────┤
│  FAQ: Was kostet es? | Welche Datenquellen? |   │
│       Brauche ich einen Server?                 │
└─────────────────────────────────────────────────┘
```

**Traffic-Quellen (organisch, kein Budget):**
- LinkedIn-Post: "Ich habe 18 Monate an einem Privacy-First KI-Gedächtnis gebaut. Hier ist was ich gelernt habe." (Storytelling, kein Sales-Pitch)
- Hacker News: "Show HN: TRACE – local-first personal knowledge engine with 16 MCP tools"
- r/selfhosted, r/productivity, r/ObsidianMD
- MCP-Community (Claude Discord, Kiro Community)
- Customer-Discovery-Gesprächspartner → "Hier ist der Link, den du teilen kannst"

**Messung (nach 2 Wochen):**

| Metrik | Gut | Mittel | Schlecht |
|--------|-----|--------|----------|
| Signups gesamt | >50 | 20–50 | <20 |
| Signups organisch (nicht direkt angeschrieben) | >20 | 5–20 | <5 |
| Conversion (Besucher → Signup) | >15% | 5–15% | <5% |
| Weiterleitung (Referral) | >5 | 1–5 | 0 |

### 0.6 – Lizenz-Entscheidung (Woche 5–6)

**Entscheidungslogik basierend auf Discovery-Ergebnis:**

| Customer Discovery zeigt... | → Lizenzmodell |
|-----------------------------|---------------|
| Devs dominieren, wollen Fork/Extend | Open Core (Engine MIT, Premium closed) |
| Manager/Execs dominieren, Privacy-Fokus | Source Available (BSL 1.1) |
| B2B-Enterprise-Interesse | Closed Source + Free Tier |
| Gemischt / unklar | BSL 1.1 (sicherstes Modell) |

**BSL 1.1 im Detail (Empfehlung wenn unklar):**
- Quellcode öffentlich auf GitHub (Vertrauen, Transparenz)
- Kostenlose Nutzung für: Einzelpersonen, non-commercial, Evaluation
- Lizenz nötig für: Kommerzielle Nutzung, >1 User, Unternehmen
- Change Date: Nach 36 Monaten wird Code automatisch Apache 2.0
- Vorbild: MariaDB, Sentry, CockroachDB

### 0.7 – Go/No-Go-Entscheidung (Ende Woche 5–6)

**Entscheidungsmeeting mit dir selbst. Ehrliche Bewertung:**

| Dimension | Go ✅ | Pivot 🔄 | Stop 🛑 |
|-----------|------|---------|------|
| **IP** | Klar privat oder AG-Kooperation vereinbart | Grauzone, aber Risiko akzeptabel | AG beansprucht, keine Einigung |
| **Demand** | ≥2 Deposits ODER ≥50 Waitlist | Interesse da, aber kein hartes Signal | Kein Deposit, <10 Waitlist, "Copilot reicht" |
| **DSGVO** | Art. 6(1)(f) tragfähig laut Anwalt | Machbar mit Einschränkungen | Fundamentales Hindernis |
| **Marke** | Name + Domain gesichert | Alternativer Name nötig | Trademark-Klage droht |
| **Markt** | Klare Differenzierung zu Copilot | Nische (nur Privacy-Segment) | Copilot/Recall löst Problem ausreichend |

**Bei "Go":** → Phase A (Developer Preview) starten
**Bei "Pivot":** → Scope anpassen (z.B. nur MCP-Plugin, kein eigenes Produkt; oder nur B2B-Pilotierung bei DB Systel)
**Bei "Stop":** → Open-Source-Release (MIT), kein kommerzielles Produkt. Community-Projekt.

---

## Gesamtübersicht Timeline

```
Woche 1:  ████████ Gate 1: IP & Recht
          └── Vertrag lesen, Anwalt Arbeitsrecht

Woche 2:  ████████ Gate 1 Entscheidung + Start Gate 2
          └── Wettbewerbsmatrix erstellen
          └── DPMA-Check / Domain
          └── Discovery-Kandidaten anschreiben
          
Woche 3:  ████████████████ Gate 2: Customer Discovery
          └── Gespräche 1–4 führen
          └── Anwalt IT-Recht (DSGVO)
          └── DSGVO 1-Seiter schreiben

Woche 4:  ████████████████ Gate 2 abschließen
          └── Gespräche 5–8 führen
          └── Validierungs-Matrix ausfüllen
          └── Gate 2 Entscheidung

Woche 5:  ████████ Gate 3: Waitlist (nur bei Go)
          └── Landing Page bauen + live
          └── LinkedIn/HN Post
          └── Lizenz-Entscheidung

Woche 6:  ████ Go/No-Go
          └── Waitlist-Metriken auswerten
          └── Finales Go/No-Go/Pivot
```

---

## Budget (aktualisiert)

| Posten | Kosten | Optional? |
|--------|--------|-----------|
| Fachanwalt Arbeitsrecht (§69b-Prüfung) | 0–250€ | **Pflicht** |
| Fachanwalt IT-Recht (DSGVO + Lizenz) | 300–500€ | **Pflicht** |
| Domain (1 Jahr) | 15–30€ | Pflicht |
| Markenanmeldung DPMA (falls Go) | 290€ | Optional Phase A |
| Landing Page Hosting | 0€ (Cloudflare Free) | - |
| **Gesamt Phase 0** | **350–800€** | |
| **+ Opportunitätskosten** (60–80h Freizeit × 120€/h) | **7.200–9.600€** | Implizit |

---

## Was parallel laufen darf (unabhängig von Gates)

- ✅ Mail-Tagging 2019–2023 finalisieren
- ✅ OneNote-Seiten taggen
- ✅ Bilder beschreiben (12.000)
- ✅ Embeddings + Graph + Topics rebuild
- ✅ Bug-Fixing & technische Optimierung
- ✅ Wettbewerbsmatrix recherchieren
- ❌ KEINE neue Produkt-Features
- ❌ KEIN öffentlicher Code-Push
- ❌ KEINE Waitlist/Landing Page vor Gate 2

---

## Risiken & Mitigierung

| Risiko | Wahrscheinlichkeit | Impact | Mitigierung |
|--------|-------------------|--------|-------------|
| §69b greift, AG beansprucht IP | Mittel (30%) | Kritisch | Anwalt ERST, dann handeln. Option B/C als Fallback. |
| "TRACE" als Marke nicht verfügbar | Hoch (70%) | Niedrig | 3 Alternativen vorbereitet. Kein Blocker. |
| Niemand will zahlen | Niedrig (20%) | Mittel | Open-Source-Release als ehrenhafter Exit. |
| Copilot löst das Problem ausreichend | Niedrig (15%) | Hoch | Differenzierung durch Privacy + Proaktivität + Lokal |
| Hardware-Hürde zu hoch für Zielgruppe | Mittel (40%) | Mittel | Cloud-Option als Scope-Erweiterung wenn validiert |
| Zeitbudget reicht nicht (Vollzeitjob + Familie) | Mittel (35%) | Mittel | Gates erlauben Stopp ohne Verlust. Wochenplan realistisch halten. |
