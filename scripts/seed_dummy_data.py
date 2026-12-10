#!/usr/bin/env python3
"""
Erzeugt frische SQLite-Datenbanken (kontext.db & kontext_archiv.db) mit umfangreichen,
fiktiven Dummy-Daten (ca. 350 Mails, 50 Dokumente, Kontakte, Kalender, OneNote, Graph)
für die Trace v1 Beta-Version.
"""

import json
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
TAGESKONTEXT_DIR = DATA_DIR / "tageskontext"

KONTEXT_DB = DATA_DIR / "kontext.db"
ARCHIV_DB = DATA_DIR / "kontext_archiv.db"

random.seed(42)


CONTACTS = [
    ("Anna Weber", "anna.weber@acme-tech.example", "Kollegin", "IT-Architektur", "Lead Architect", "Acme Tech GmbH", 1, "internal"),
    ("Max Mustermann", "max.mustermann@acme-tech.example", "Projektleiter", "PMO", "Senior Project Manager", "Acme Tech GmbH", 2, "internal"),
    ("Dr. Lukas Meyer", "lukas.meyer@partner-cloud.example", "Externer Partner", "Cloud Solutions", "Principal Consultant", "Partner Cloud AG", 3, "external"),
    ("Sarah Lindner", "sarah.lindner@acme-tech.example", "Controlling", "Finanzen", "Head of Controlling", "Acme Tech GmbH", 4, "internal"),
    ("Tobias Richter", "tobias.richter@acme-tech.example", "DevOps", "Plattform", "Staff SRE", "Acme Tech GmbH", 5, "internal"),
    ("Elena Becker", "elena.becker@acme-tech.example", "Security", "InfoSec", "CISO", "Acme Tech GmbH", 6, "internal"),
    ("Jonas Hofmann", "jonas.hofmann@acme-tech.example", "Data", "BI & Analytics", "Data Engineer", "Acme Tech GmbH", 7, "internal"),
    ("Miriam Schäfer", "miriam.schaefer@legal-consult.example", "Rechtsberatung", "Legal", "Fachanwältin IT-Recht", "Legal Consult", 8, "external"),
    ("Stefan Braun", "stefan.braun@acme-tech.example", "Produkt", "Product Management", "VP Product", "Acme Tech GmbH", 9, "internal"),
    ("Katrin Wolf", "katrin.wolf@acme-tech.example", "HR", "People & Culture", "HR Business Partner", "Acme Tech GmbH", 10, "internal"),
]

PROJECTS = [
    ("Projekt Aurora", "/Projekte/Aurora", "Ablösung der Legacy-Schnittstellen durch eine modulare API-Plattform.", "aktiv"),
    ("Cloud Migration 2026", "/Projekte/Cloud_Migration", "Schrittweise Migration der internen Workloads in die EU-Cloud.", "aktiv"),
    ("Q4 Budgetplanung", "/Finanzen/Q4_2026", "Abstimmung der IT- und Infrastruktur-Budgets für Q4.", "in_review"),
    ("Zero Trust Rollout", "/Security/Zero_Trust", "Einführung von mTLS, SSO und Hardware-Keys im gesamten Unternehmen.", "aktiv"),
    ("Data Lakehouse", "/Data/Lakehouse", "Konsolidierung der Reporting-Pipelines auf ein modernes Lakehouse.", "aktiv"),
    ("KI-Assistenz Pilot", "/Innovation/KI_Pilot", "Evaluation lokaler LLM-Workflows und MCP-Server für Wissensarbeit.", "aktiv"),
]

MAIL_TOPICS = [
    ("API-Gateway Spezifikation", "api,architektur,aurora", "Projekt Aurora"),
    ("Rate-Limiting & OAuth2 Review", "security,api,oauth", "Projekt Aurora"),
    ("Lasttest-Ergebnisse Cluster Frankfurt", "cloud,performance,migration", "Cloud Migration 2026"),
    ("DNS-Umstellung & Cutover-Planung", "cloud,netzwerk,cutover", "Cloud Migration 2026"),
    ("Freigabe Q4 Budgetentwurf", "budget,q4,finanzen", "Q4 Budgetplanung"),
    ("Lizenzkosten-Prognose 2027", "lizenzen,finanzen,planung", "Q4 Budgetplanung"),
    ("mTLS Zertifikatsrotation", "security,mtls,zerotrust", "Zero Trust Rollout"),
    ("Pentest-Bericht & Maßnahmenplan", "security,pentest,audit", "Zero Trust Rollout"),
    ("ETL-Pipeline Latenzoptimierung", "data,etl,lakehouse", "Data Lakehouse"),
    ("Schema-Governance für Event-Streams", "data,kafka,governance", "Data Lakehouse"),
    ("MCP-Server Prototyp & Tooling", "ki,mcp,llm", "KI-Assistenz Pilot"),
    ("Datenschutz-Folgenabschätzung KI", "ki,dsgvo,legal", "KI-Assistenz Pilot"),
]

DOC_TEMPLATES = [
    ("Architektur_Konzept", "md", "Architekturentscheidungen, Komponentenübersicht und Schnittstellenbeschreibung."),
    ("Migrationsplan", "pdf", "Phasenplan, Risiken, Rollback-Strategie und Meilensteine."),
    ("Budget_Kalkulation", "xlsx", "Kostenaufstellung, Lizenzvergleich und Forecast nach Quartalen."),
    ("Security_Audit", "pdf", "Schwachstellenanalyse, CVSS-Bewertung und Maßnahmen-Tracking."),
    ("Meeting_Protokoll", "docx", "Zusammenfassung der Beschlüsse, Action Items und Verantwortlichkeiten."),
    ("API_Referenz", "md", "Endpunkte, Authentifizierung, Fehlercodes und Beispiel-Payloads."),
    ("Betriebshandbuch", "md", "Runbooks, Monitoring-Alerts, Eskalationspfade und Backup-Prozeduren."),
    ("Vertragsentwurf", "docx", "Leistungsbeschreibung, SLA-Definitionen und Datenschutzvereinbarung."),
]


def create_kontext_db(db_path: Path) -> list[tuple]:
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE mails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            sender_name TEXT,
            sender_email TEXT,
            subject TEXT,
            body TEXT,
            month TEXT,
            is_read INTEGER DEFAULT 0,
            has_attachments INTEGER DEFAULT 0,
            summary TEXT,
            tags TEXT,
            projekt TEXT,
            archiv_id INTEGER,
            UNIQUE(date, sender_name, subject)
        );

        CREATE TABLE kalender (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            start_time TEXT,
            end_time TEXT,
            subject TEXT,
            organizer TEXT,
            location TEXT,
            is_all_day INTEGER DEFAULT 0,
            attendees TEXT,
            UNIQUE(start_time, subject)
        );

        CREATE TABLE kontakte (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            email TEXT,
            mail_count INTEGER DEFAULT 0,
            last_contact TEXT,
            relationship TEXT,
            oe TEXT,
            title TEXT,
            company TEXT,
            relevance_rank INTEGER,
            person_type TEXT,
            sources TEXT
        );

        CREATE TABLE projekte (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            ordner TEXT,
            beschreibung TEXT,
            status TEXT,
            letzte_aktivitaet TEXT
        );

        CREATE TABLE gruppen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            frequency INTEGER DEFAULT 0,
            members TEXT
        );

        CREATE TABLE dokumente (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pfad TEXT UNIQUE,
            dateiname TEXT,
            ordner TEXT,
            typ TEXT,
            groesse_kb INTEGER,
            geaendert TEXT,
            rohtext TEXT,
            summary TEXT,
            tags TEXT,
            personen TEXT,
            projekt TEXT,
            fakten TEXT,
            indexiert_am TEXT
        );

        CREATE TABLE onenote (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            notizbuch TEXT,
            abschnitt TEXT,
            seite TEXT,
            inhalt TEXT,
            geaendert TEXT,
            summary TEXT,
            tags TEXT,
            projekt TEXT
        );

        CREATE TABLE bilder_beschreibungen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dateiname TEXT,
            ordner TEXT,
            pfad TEXT UNIQUE,
            quelle TEXT,
            quelle_id INTEGER,
            beschreibung TEXT,
            tags TEXT,
            groesse_kb INTEGER DEFAULT 0,
            erstellt_am TEXT
        );

        CREATE TABLE embeddings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quelle TEXT,
            quelle_id INTEGER,
            chunk_index INTEGER DEFAULT 0,
            text_chunk TEXT,
            embedding BLOB,
            erstellt TEXT
        );

        CREATE TABLE graph_kanten (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person_a TEXT,
            person_b TEXT,
            gewicht INTEGER DEFAULT 1,
            mail_count INTEGER DEFAULT 0,
            doc_count INTEGER DEFAULT 0,
            meeting_count INTEGER DEFAULT 0,
            themen TEXT,
            quelle TEXT,
            letzte_interaktion TEXT,
            UNIQUE(person_a, person_b, quelle)
        );

        CREATE TABLE graph_cluster (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person TEXT UNIQUE,
            cluster_id INTEGER,
            cluster_name TEXT,
            zentralitaet REAL
        );

        CREATE TABLE topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cluster_id INTEGER UNIQUE,
            label TEXT,
            keywords TEXT,
            size INTEGER DEFAULT 0,
            trend TEXT DEFAULT 'stabil',
            doc_count INTEGER DEFAULT 0
        );

        CREATE TABLE embedding_topics (
            embedding_id INTEGER,
            cluster_id INTEGER
        );

        CREATE INDEX idx_mails_date ON mails(date);
        CREATE INDEX idx_mails_sender ON mails(sender_name);
        CREATE INDEX idx_mails_month ON mails(month);
        CREATE INDEX idx_mails_subject ON mails(subject);
        CREATE INDEX idx_kalender_start ON kalender(start_time);
        CREATE INDEX idx_embeddings_quelle ON embeddings(quelle, quelle_id);
        CREATE INDEX idx_graph_a ON graph_kanten(person_a);
        CREATE INDEX idx_graph_b ON graph_kanten(person_b);
        CREATE INDEX idx_emb_topics ON embedding_topics(cluster_id);
    """)

    # Kontakte
    cur.executemany("""
        INSERT INTO kontakte (name, email, mail_count, last_contact, relationship, oe, title, company, relevance_rank, person_type, sources)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, [
        (name, email, random.randint(15, 65), "2026-10-09", rel, oe, title, comp, rank, ptype, "mails,kalender")
        for name, email, rel, oe, title, comp, rank, ptype in CONTACTS
    ])

    # Projekte
    cur.executemany("""
        INSERT INTO projekte (name, ordner, beschreibung, status, letzte_aktivitaet)
        VALUES (?, ?, ?, ?, ?)
    """, [
        (name, ordner, desc, status, "2026-10-09")
        for name, ordner, desc, status in PROJECTS
    ])

    # Gruppen
    cur.executemany("""
        INSERT INTO gruppen (name, email, frequency, members)
        VALUES (?, ?, ?, ?)
    """, [
        ("Architektur-Board", "architektur-board@acme-tech.example", 24, "Anna Weber, Max Mustermann, Tobias Richter"),
        ("Cloud-Taskforce", "cloud-taskforce@acme-tech.example", 31, "Anna Weber, Dr. Lukas Meyer, Max Mustermann, Tobias Richter"),
        ("Security-Circle", "security@acme-tech.example", 18, "Elena Becker, Tobias Richter, Miriam Schäfer"),
        ("Product-Leadership", "product@acme-tech.example", 14, "Stefan Braun, Max Mustermann, Sarah Lindner"),
    ])

    # 350 Mails über die letzten ~180 Tage
    base_date = datetime(2026, 10, 10, 17, 0, 0)
    mails_data = []
    archiv_mails = []

    for i in range(1, 351):
        sender = random.choice(CONTACTS)
        topic_title, tags, projekt = random.choice(MAIL_TOPICS)
        dt = base_date - timedelta(hours=random.randint(1, 180 * 24), minutes=random.randint(0, 59))
        date_str = dt.strftime("%Y-%m-%d %H:%M:%S")
        month_str = dt.strftime("%Y-%m")
        subject = f"{topic_title} (#{i:03d})"
        body = (
            f"Hallo zusammen,\n\n"
            f"hier ist das aktuelle Update zum Thema '{topic_title}' im Rahmen von {projekt}.\n"
            f"Bitte prüft die offenen Punkte bis Ende der Woche und gebt kurzes Feedback.\n\n"
            f"Viele Grüße\n{sender[0].split()[0]}"
        )
        summary = f"Update zu {topic_title} ({projekt}) von {sender[0]}."
        is_read = 1 if i > 25 else 0
        has_att = 1 if i % 4 == 0 else 0

        mails_data.append((
            date_str, sender[0], sender[1], subject, body, month_str,
            is_read, has_att, summary, tags, projekt, i
        ))
        archiv_mails.append((i, i, subject, body, sender[0], date_str))

    cur.executemany("""
        INSERT INTO mails (date, sender_name, sender_email, subject, body, month, is_read, has_attachments, summary, tags, projekt, archiv_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, mails_data)

    # 50 Dokumente
    docs_data = []
    archiv_docs = []
    for i in range(1, 51):
        proj_name, proj_ordner, _, _ = PROJECTS[i % len(PROJECTS)]
        tmpl_name, typ, desc = DOC_TEMPLATES[i % len(DOC_TEMPLATES)]
        author = CONTACTS[i % len(CONTACTS)][0]
        dt = (base_date - timedelta(days=random.randint(1, 120))).strftime("%Y-%m-%d")
        filename = f"{tmpl_name}_{i:02d}.{typ}"
        pfad = f"{proj_ordner}/{filename}"
        rohtext = f"# {tmpl_name.replace('_', ' ')} ({proj_name})\n\nAutor: {author}\nDatum: {dt}\n\n{desc}\n\nInhaltlicher Entwurf #{i:02d} für {proj_name}."
        summary = f"{desc} (Projekt: {proj_name})"
        tags = f"{typ},{proj_name.lower().replace(' ', '_')},{tmpl_name.lower()}"
        groesse = random.randint(18, 1450)

        docs_data.append((pfad, filename, proj_ordner, typ, groesse, dt, rohtext, summary, tags, author, proj_name, f"Projekt: {proj_name}, Autor: {author}", dt))
        archiv_docs.append((i, i, filename, pfad, rohtext))

    cur.executemany("""
        INSERT INTO dokumente (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, summary, tags, personen, projekt, fakten, indexiert_am)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, docs_data)

    # 24 Kalendertermine
    kalender_data = []
    for i in range(24):
        start_dt = datetime(2026, 10, 5, 9, 0) + timedelta(days=i, hours=random.choice([0, 1, 3, 5]))
        end_dt = start_dt + timedelta(hours=1)
        org = random.choice(CONTACTS)[0]
        proj_name = random.choice(PROJECTS)[0]
        attendees = ", ".join(c[0] for c in random.sample(CONTACTS, 3))
        kalender_data.append((
            start_dt.strftime("%Y-%m-%d %H:%M:%S"),
            end_dt.strftime("%Y-%m-%d %H:%M:%S"),
            f"{proj_name} Sync #{i+1}",
            org,
            random.choice(["Microsoft Teams", "Raum Berlin", "Raum München", "Hybrid"]),
            0,
            attendees,
        ))
    cur.executemany("""
        INSERT INTO kalender (start_time, end_time, subject, organizer, location, is_all_day, attendees)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, kalender_data)

    # OneNote-Notizen
    cur.executemany("""
        INSERT INTO onenote (notizbuch, abschnitt, seite, inhalt, geaendert, summary, tags, projekt)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, [
        ("Architektur", "Aurora", "ADR-001 SQLite & FTS5", "Einsatz von SQLite + FTS5 für lokalen Kontext-Index.", "2026-10-08", "Architekturentscheidung für lokalen Index.", "adr,sqlite,aurora", "Projekt Aurora"),
        ("Cloud", "Frankfurt", "Cutover Checkliste", "1. DNS TTL senken\n2. Read-Replica promoten\n3. Smoke-Tests", "2026-10-07", "Checkliste für Cloud Cutover.", "cloud,cutover,checkliste", "Cloud Migration 2026"),
        ("Security", "Zero Trust", "mTLS Rollout Phasen", "Phase 1: Staging, Phase 2: Interne APIs, Phase 3: Edge.", "2026-10-06", "Stufenplan für mTLS-Einführung.", "mtls,security,zerotrust", "Zero Trust Rollout"),
    ])

    # Graph-Kanten & Cluster
    kanten = []
    themen_pool = ["Projekt Aurora", "Cloud Migration", "Q4 Budget", "Zero Trust", "Data Lakehouse", "KI-Pilot"]
    for idx_a in range(len(CONTACTS)):
        for idx_b in range(idx_a + 1, len(CONTACTS)):
            if random.random() < 0.55:
                m_cnt = random.randint(2, 20)
                d_cnt = random.randint(0, 6)
                mtg_cnt = random.randint(1, 8)
                gewicht = m_cnt + d_cnt * 2 + mtg_cnt * 3
                themen = ", ".join(random.sample(themen_pool, 2))
                kanten.append((
                    CONTACTS[idx_a][0],
                    CONTACTS[idx_b][0],
                    gewicht,
                    m_cnt,
                    d_cnt,
                    mtg_cnt,
                    themen,
                    random.choice(["mails", "kalender"]),
                    "2026-10-09",
                ))
    cur.executemany("""
        INSERT INTO graph_kanten (person_a, person_b, gewicht, mail_count, doc_count, meeting_count, themen, quelle, letzte_interaktion)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, kanten)

    cluster_names = {1: "Architektur & API", 2: "Cloud & Infrastruktur", 3: "Security & Governance"}
    cur.executemany("""
        INSERT INTO graph_cluster (person, cluster_id, cluster_name, zentralitaet)
        VALUES (?, ?, ?, ?)
    """, [
        (c[0], (i % 3) + 1, cluster_names[(i % 3) + 1], round(random.uniform(0.45, 0.95), 2))
        for i, c in enumerate(CONTACTS)
    ])

    cur.executemany("""
        INSERT INTO topics (cluster_id, label, keywords, size, trend, doc_count)
        VALUES (?, ?, ?, ?, ?, ?)
    """, [
        (1, "API & Plattform-Architektur", "api,gateway,aurora,spec,mcp", 18, "steigend", 18),
        (2, "Cloud Migration & Infrastruktur", "cloud,migration,cluster,lasttest,dns", 16, "stabil", 16),
        (3, "Security, Budget & Governance", "security,mtls,budget,q4,dsgvo", 16, "steigend", 16),
    ])

    conn.commit()
    conn.close()
    return archiv_mails, archiv_docs


def create_archiv_db(db_path: Path, archiv_mails: list[tuple], archiv_docs: list[tuple]) -> None:
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE mails_volltext (
            id INTEGER PRIMARY KEY,
            mail_id INTEGER,
            subject TEXT,
            body TEXT,
            sender_name TEXT,
            date TEXT
        );

        CREATE TABLE dokumente_volltext (
            id INTEGER PRIMARY KEY,
            dokument_id INTEGER,
            dateiname TEXT,
            pfad TEXT,
            rohtext TEXT
        );

        CREATE TABLE onenote_volltext (
            id INTEGER PRIMARY KEY,
            notizbuch TEXT,
            seite TEXT,
            inhalt TEXT
        );

        CREATE VIRTUAL TABLE fts_mails USING fts5(subject, body, sender_name, content='mails_volltext', content_rowid='id');
        CREATE VIRTUAL TABLE fts_dokumente USING fts5(dateiname, rohtext, content='dokumente_volltext', content_rowid='id');
        CREATE VIRTUAL TABLE fts_onenote USING fts5(notizbuch, seite, inhalt, content='onenote_volltext', content_rowid='id');
    """)

    cur.executemany("INSERT INTO mails_volltext (id, mail_id, subject, body, sender_name, date) VALUES (?, ?, ?, ?, ?, ?)", archiv_mails)
    cur.executemany("INSERT INTO dokumente_volltext (id, dokument_id, dateiname, pfad, rohtext) VALUES (?, ?, ?, ?, ?)", archiv_docs)

    cur.execute("INSERT INTO fts_mails(fts_mails) VALUES('rebuild')")
    cur.execute("INSERT INTO fts_dokumente(fts_dokumente) VALUES('rebuild')")
    conn.commit()
    conn.close()


def create_tageskontext() -> None:
    TAGESKONTEXT_DIR.mkdir(parents=True, exist_ok=True)
    (TAGESKONTEXT_DIR / "aktuell.md").write_text(
        "# Tageskontext (Demo)\n\n"
        "- **Fokus:** Projekt Aurora API-Review & Cloud Migration Lasttests\n"
        "- **Aktive Projekte:** 6 (inkl. Zero Trust Rollout, Data Lakehouse, KI-Assistenz Pilot)\n"
        "- **Datenbestand:** 350 Demo-Mails, 50 Demo-Dokumente, 24 Termine\n",
        encoding="utf-8",
    )
    (TAGESKONTEXT_DIR / "llm_config.json").write_text(
        json.dumps(
            {
                "provider": "local",
                "base_url": "http://localhost:11434/v1",
                "model": "qwen2.5:14b",
                "embedding_model": "bge-m3",
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    archiv_mails, archiv_docs = create_kontext_db(KONTEXT_DB)
    create_archiv_db(ARCHIV_DB, archiv_mails, archiv_docs)
    create_tageskontext()
    print("Dummy-Datenbanken (350 Mails, 50 Dokumente) erfolgreich erstellt.")
