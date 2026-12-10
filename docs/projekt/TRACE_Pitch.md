# TRACE
## Dein zweites Gedächtnis. Vollautomatisch. 100% privat.

**T**otal **R**ecall **A**nd **C**ontext **E**ngine

---

## 1 · Das Problem

Manager und Führungskräfte ertrinken in ihrer eigenen Informationsflut:

- **Hunderte Mails, Benachrichtigungen und Richtlinien** ergeben eine hohe Informationsdichte in kurzer Zeit.
- **Context Switching** zwischen 6+ Tools kostet Stunden pro Woche.
- **Dinge gehen verloren:** Themen rutschen aus dem Blick, Zusagen werden vergessen, Meeting-Prep beginnt bei null.
- **Die Cloud-Alternativen** (Copilot, Glean) zwingen zur Datenabgabe – für viele ein Compliance-Dealbreaker.

> Die Information ist da. Sie ist nur nicht auffindbar, nicht verknüpft und nicht proaktiv.

---

## 2 · Die Lösung

**TRACE ist ein Gedächtnis, das alles erfasst, was das Unternehmen für Mitarbeitende individuell oder Gruppen projektbezogen freigibt (Mandanten- und Privilegeprinzip)** – und auf jede Frage in Sekunden eine fundierte, quellenbelegte Antwort liefert.

- Kann Mails, Termineinladungen, Dokumente und andere freigegebene Quellen erfassen.
- Versteht Inhalte per **ausgewähltem lokalen / self-hosted KI-Modell** (auch Tagging, Embeddings, Vision).
- Verknüpft Themen und Zeitverläufe zu **kontextueller Intelligenz**.
- Bedienung über **natürliche Sprache** – kein Suchen, kein Pflegen.

> TRACE ist ein Management-Assistent, der bei Bedarf aktuelles Wissen abrufen kann.

---

## 3 · Wie es sich anfühlt

| Du fragst … | TRACE liefert … |
|---|---|
| „Bereite mich auf den Termin zu Thema X vor." | Alle früheren Mails, Dokumente, offenen Themen, letzten Entscheidungen |
| „Was war der Stand beim Thema Entflechtung?" | Chronologische Timeline mit RAG-Zusammenfassung + Quellen |
| „Was habe ich vergessen?" | Themen, die seit > 21 Tagen stillliegen |
| „Zeig mir das Organigramm von IT-Finanzen." | Das Bild – gefunden über seine KI-Beschreibung |
| „Prüfe diese Rechnung gegen den Vertrag." | Abgleich mit dem eingelesenen Wissen: Positionen, Konditionen, Abweichungen |
| „Analysiere diesen Prozess." | Prozessschritte, Brüche und Abhängigkeiten aus dem erfassten Wissensbestand |
| „Ist dieser Sachverhalt compliant?" | Compliance-Check gegen hinterlegte Regeln, Richtlinien und Präzedenzfälle |

---

## 4 · Was TRACE einzigartig macht (USPs)

1. **Self-Hosted First durch Unternehmens-Guardrails** – läuft vollständig in der eigenen Infrastruktur; Regeln, Richtlinien und Zugriffsgrenzen des Unternehmens sind fest eingebaut, nicht nachträglich aufgesetzt.
2. **Zero-Friction Passive Capture** – keine manuelle Eingabe, läuft von selbst.
3. **100% Privacy-First** – kein Byte verlässt das Netz, kein Cloud-LLM.
4. **Native MCP-First-Architektur** – andockbar an jeden KI-Assistenten (Kiro, Claude, Cursor).
5. **Proaktive Intelligenz** – Briefings, Risiko-Alerts, Vergesslichkeits-Radar.
6. **Hybrid-Suche & Multimodalität** – FTS5 (< 5 ms) + Vektoren (< 500 ms) + Vision.

---

## 5 · Unter der Haube (Kurzfassung)

- **Zwei-DB-Architektur:** kompakte Haupt-DB (Speed) + Volltext-Archiv (FTS5).
- **16 MCP-Tools** über JSON-RPC, von Suche über Personenprofil bis RAG.
- **Lokaler LLM-Server:** Qwen3 für Text/Vision, Nomic für Embeddings.
- **Self-Healing Cron:** täglicher Import mit 60-Tage-Nachholregel.
- **Topic-Clustering** (HDBSCAN) für Themen-Intelligenz und Zeitverläufe.

→ Details im Architekturdiagramm (`TRACE_Architekturdiagramm.md`).

---

## 6 · Die eine Botschaft

> **TRACE verwandelt die verstreute Informationsflut des Unternehmens in ein durchsuchbares, per MCP-Server anbindbares Gedächtnis – ohne dass ein einziges Byte die eigene Infrastruktur verlässt.**

Mit anderen Worten: ein Datalake mit Embeddings und MCP-Server für Unternehmenswissen – und dazu eine projekt- oder personenbezogene Wissensbasis, bei der Mitarbeitende die Grenzen des zu Erfassenden selbst justieren können.
