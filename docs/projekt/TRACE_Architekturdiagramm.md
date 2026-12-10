# TRACE – Architekturdiagramm

> **T**otal **R**ecall **A**nd **C**ontext **E**ngine
> Unternehmensinternes Wissens-Gedächtnis · self-hosted · Mandanten- und Privilegeprinzip

---

## Systemarchitektur (Mermaid)

```mermaid
flowchart TB
    subgraph SRC["Datenquellen"]
        S["Mails · Dokumente · Richtlinien"]
    end

    subgraph PIPE["Data Pipeline inkl. LLM-Server"]
        P["Erfassen · Verstehen · Einbetten<br/>(lokaler / self-hosted LLM-Server)"]
    end

    subgraph DB["Datenbanken"]
        DBU["Unternehmens-Wissensbasis<br/>(freigegebene Unternehmensinfos)"]
        DBP["Projekt- / Mitarbeitenden-Wissensbasis<br/>(individuell, nach Freigabe)"]
    end

    subgraph MCP["MCP-Server"]
        M["Stellt Wissen als Tools bereit<br/>(Mandanten- und Privilegeprinzip)"]
    end

    subgraph USER["Nutzerebene"]
        K["Kiro<br/>(natuerliche Sprache)"]
    end

    SRC --> PIPE
    PIPE --> DBU
    PIPE --> DBP
    DBU --> MCP
    DBP --> MCP
    MCP <--> K
```

---

## Komponenten & Beziehungen

| Baustein | Aufgabe |
|----------|---------|
| **Datenquellen** | Mails, Dokumente und Richtlinien als Eingang des Systems. |
| **Data Pipeline inkl. LLM-Server** | Erfasst die Quellen, versteht und bettet Inhalte ein; Inferenz über einen lokalen / self-hosted LLM-Server. |
| **Datenbanken (Unternehmensinfos)** | Zentrale Wissensbasis mit den unternehmensweit freigegebenen Informationen. |
| **Datenbank (Mitarbeitender / Projekt)** | Individuelle bzw. projektbezogene Wissensbasis, befüllt nach Freigabe. |
| **MCP-Server** | Stellt das Wissen beider Datenbanken als Tools bereit; setzt das Mandanten- und Privilegeprinzip durch. |
| **Nutzerebene (Kiro)** | Nutzer fragt in natürlicher Sprache; Kiro ruft über den MCP-Server das passende Wissen ab. |

---

## Datenfluss (End-to-End)

```
Datenquellen (Mails · Dokumente · Richtlinien)
        │
        ▼
Data Pipeline inkl. LLM-Server  (Erfassen · Verstehen · Einbetten)
        │
        ├──────────────► Unternehmens-Wissensbasis
        └──────────────► Projekt- / Mitarbeitenden-Wissensbasis
                                │
                                ▼
                           MCP-Server  (Zugriff nach Freigabe)
                                │
                                ▼
                           Nutzerebene (Kiro)
```
