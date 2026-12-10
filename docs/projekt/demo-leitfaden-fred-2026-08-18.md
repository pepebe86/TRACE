# Demo-Leitfaden: TRACE Pitch bei Fred Weber-Liel

**Termin:** Montag 18.08.2026, 11:00 Uhr (Teams)
**Dauer:** 30 Minuten
**Format:** Reine Live-Demo, keine Slides
**Ziel:** Beeindrucken + Zahlungsbereitschaft klären

---

## Vorbereitung (am Morgen)

- [ ] LLM-Server läuft (Mac Mini online, `qwen3-coder-30b` geladen)
- [ ] TRACE UI offen auf `localhost:8080`, Dashboard-Tab aktiv
- [ ] Kiro offen mit TRACE MCP verbunden (Testquery: `trace_stats`)
- [ ] `trace_person("Fred Weber-Liel")` getestet – liefert Ergebnisse
- [ ] Heatmap gefüllt (Auswertungen → Themen)
- [ ] Schriftgröße für Screensharing prüfen (ggf. Cmd+)
- [ ] Backup-Queries notiert falls was leer kommt:
  - `trace_person("Lars Winkler")` (sicher viele Treffer)
  - `trace_timeline("Schenker")` (reichhaltig)
  - `trace_semantic("Kostensenkung Cloud")` (gutes Beispiel)

---

## Ablauf

### Akt 1 – Cold Open (0:00–2:00)

Kein Smalltalk. Bildschirm teilen, UI sichtbar.

> "Fred, pass auf – ich zeig dir was."

**→ Dashboard:** Zahlen wirken lassen (82.000 Mails, 17.000 Docs, 6.200 Bilder)

> "Das ist mein komplettes Arbeitsgedächtnis seit 2019. Alles durchsuchbar in Millisekunden."

**→ Suche: "Fred Weber-Liel"** → sein Profil erscheint, letzte Mails, Netzwerk-Kontext

> "So sehe ich jeden meiner 4.700 Kontakte – mit vollem Kontext. Ohne eine einzige Minute Pflege."

*Framing falls er irritiert ist: "Das ist mein Postfach, mein OneDrive – nur intelligent gemacht."*

---

### Akt 2 – UI-Tour (2:00–12:00)

Schnell, visuell. Nicht erklären, zeigen. Max 2 Sätze pro Feature.

| Was | Zeigen | Sagen |
|-----|--------|-------|
| **Attention Heatmap** | Auswertungen → Themen, auf Zahl klicken | "Wo war mein Fokus diese Woche? Klick – und ich sehe die Mails dazu." |
| **Netzwerk-Graph** | Auswertungen → Netzwerk, eigenen Namen eingeben | "Mein berufliches Netzwerk, automatisch aus Mails und Meetings gebaut." |
| **Semantische Suche** | Suche: "Argumente gegen Outsourcing" | "Findet auch Mails die 'Vendor-Lock-in' oder 'Risiko' sagen – ohne dass ich das tippe." |
| **RAG + LLM** | Checkbox "LLM nutzen" → Suche: "Was war der Stand beim Shoring?" | "Das LLM fasst mir die Ergebnisse zusammen, mit Quellen." |
| **Pipeline** | Pipeline-Tab kurz zeigen | "Alles automatisiert. Montag bis Freitag holt das System neue Mails, taggt sie, baut Vektoren. Self-Healing." |

*Wenn Fred zwischendurch Fragen stellt → beantworten, nicht auf "kommt gleich" verweisen.*

---

### Akt 3 – Kiro-Integration (12:00–22:00)

> "Das UI ist für den Überblick. Im Alltag nutze ich es aus der IDE heraus – so:"

**→ Kiro öffnen, live tippen:**

| Aktion | Eingabe | Wow-Effekt |
|--------|---------|-----------|
| **Meeting-Prep** | "Bereite mich auf meinen Termin mit Lars Winkler vor" | Kontext in 5 Sek statt 20 Min Suchen |
| **Vergessenes** | "Was habe ich in den letzten 3 Wochen vergessen?" | Projekte die Aufmerksamkeit brauchen |
| **Dokument finden** | "Finde das Dokument zur Kostenstruktur Cloud Cluster" | Ohne Dateinamen, ohne Pfad |
| **Sparring** (falls Zeit) | "Sollen wir KI-Tools zentral oder dezentral einführen?" | Panel-Diskussion in 60 Sek |

> "Jede KI-IDE die MCP unterstützt kann darauf zugreifen. Das Wissen gehört mir – die Schnittstelle ist offen."

---

### Akt 4 – Die Frage (22:00–30:00)

**Übergang – nicht abrupt:**

> "Das war's erstmal. Fragen?"

*Kurz Fragen beantworten, dann:*

> "Mal ehrlich: Was wäre das für dich wert – wenn du das für deinen Bereich hättest?"

**→ Schweigen. Fred reden lassen.**

---

## Antworten auf erwartbare Fragen

| Frage | Antwort |
|-------|---------|
| "Wo liegen die Daten?" | "Komplett lokal. Eine SQLite-Datei auf meinem Mac. Kein Cloud-Dienst, keine API, kein Tracking." |
| "Datenschutz?" | "Nichts verlässt meinen Rechner. LLM läuft lokal auf einem Mac Mini im Heimnetz. Löschbar auf Knopfdruck." |
| "Was kostet das?" | "Aktuell mein Side-Project, kostenlos. Als SaaS wären es 20-30€/User/Monat. Die Frage ist: Spart dir das mehr als 30 Minuten im Monat?" |
| "Was braucht man technisch?" | "Mac oder Linux, Python, ein lokales LLM (Ollama oder LM Studio reicht). Setup in 2 Stunden." |
| "Ist das DSGVO-konform?" | "Ja – weil keine Daten an Dritte gehen. Es verarbeitet nur Daten die du ohnehin hast (dein Postfach, dein OneDrive)." |
| "Kann ich das auch haben?" | "Ich arbeite an der Open-Source-Version. Du wärst der erste Pilot-User wenn du willst." |
| "Was unterscheidet das von Copilot/M365?" | "Copilot sucht in deinen Dateien. TRACE versteht sie – Summary, Tags, Fakten, Beziehungen, Zeitverläufe. Und es funktioniert offline, ohne Microsoft-Cloud." |

---

## Goldene Regeln

1. **Nie erklären, immer zeigen** – Kein "ich zeig dir jetzt...", einfach machen
2. **Fred's Reaktion lesen** – Wenn er begeistert ist, aufhören und in den Dialog gehen
3. **Max 5 Features am Stück** – Dann Pause, Fragen erlauben
4. **Wenn was nicht funktioniert** – Nicht entschuldigen, kurz sagen "Das LLM ist gerade belegt" und zum nächsten Feature
5. **Die Zahlungsfrage nie direkt stellen** – "Was wäre das wert?" statt "Würdest du zahlen?"

---

## Abschluss / Call-to-Action

> "Ich arbeite gerade an der Open-Source-Paketierung. Wenn du Lust hast, setze ich dir in 2 Stunden ein Setup auf – mit deinen Mails und deinem OneDrive. Du wärst der erste Pilot."

Das schafft:
- Exklusivität ("erster Pilot")
- Niedrige Hürde ("2 Stunden, ich mach das")
- Kein Kaufdruck (noch kein Preis, erstmal testen)
