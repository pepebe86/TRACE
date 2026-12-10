#!/usr/bin/env python3
"""
Erzeugt frische SQLite-Datenbanken (kontext.db & kontext_archiv.db) mit fiktiven Dummy-Daten
für die Trace v1 Beta-Version.
"""

import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
TAGESKONTEXT_DIR = DATA_DIR / "tageskontext"

KONTEXT_DB = DATA_DIR / "kontext.db"
ARCHIV_DB = DATA_DIR / "kontext_archiv.db"


def create_kontext_db(db_path: Path) -> None:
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
            projekt TEXT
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
            bild_pfad TEXT UNIQUE,
            quelle TEXT,
            quelle_id INTEGER,
            beschreibung TEXT,
            tags TEXT,
            erstellt TEXT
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
            quelle TEXT,
            letzte_interaktion TEXT,
            UNIQUE(person_a, person_b, quelle)
        );

        CREATE TABLE graph_cluster (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person TEXT UNIQUE,
            cluster_id INTEGER,
            zentralitaet REAL
        );

        CREATE TABLE topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cluster_id INTEGER UNIQUE,
            label TEXT,
            keywords TEXT,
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

    # Dummy-Kontakte
    kontakte = [
        ("Anna Weber", "anna.weber@acme-tech.example", 42, "2026-10-08", "Kollegin", "IT-Architektur", "Lead Architect", "Acme Tech GmbH", 1, "internal", "mails,kalender"),
        ("Max Mustermann", "max.mustermann@acme-tech.example", 31, "2026-10-07", "Projektleiter", "PMO", "Senior Project Manager", "Acme Tech GmbH", 2, "internal", "mails,kalender"),
        ("Dr. Lukas Meyer", "lukas.meyer@partner-cloud.example", 18, "2026-10-05", "Externer Partner", "Cloud Solutions", "Principal Consultant", "Partner Cloud AG", 3, "external", "mails"),
        ("Sarah Lindner", "sarah.lindner@acme-tech.example", 25, "2026-10-09", "Controlling", "Finanzen", "Head of Controlling", "Acme Tech GmbH", 4, "internal", "mails,kalender"),
    ]
    cur.executemany("""
        INSERT INTO kontakte (name, email, mail_count, last_contact, relationship, oe, title, company, relevance_rank, person_type, sources)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, kontakte)

    # Dummy-Projekte
    projekte = [
        ("Projekt Aurora", "/Projekte/Aurora", "Ablösung der Legacy-Schnittstellen durch eine modulare API-Plattform.", "aktiv", "2026-10-09"),
        ("Cloud Migration 2026", "/Projekte/Cloud_Migration", "Schrittweise Migration der internen Workloads in die EU-Cloud.", "aktiv", "2026-10-08"),
        ("Q4 Budgetplanung", "/Finanzen/Q4_2026", "Abstimmung der IT- und Infrastruktur-Budgets für Q4.", "in_review", "2026-10-07"),
    ]
    cur.executemany("""
        INSERT INTO projekte (name, ordner, beschreibung, status, letzte_aktivitaet)
        VALUES (?, ?, ?, ?, ?)
    """, projekte)

    # Dummy-Gruppen
    gruppen = [
        ("Architektur-Board", "architektur-board@acme-tech.example", 15, "Anna Weber, Max Mustermann"),
        ("Cloud-Taskforce", "cloud-taskforce@acme-tech.example", 22, "Anna Weber, Dr. Lukas Meyer, Max Mustermann"),
    ]
    cur.executemany("""
        INSERT INTO gruppen (name, email, frequency, members)
        VALUES (?, ?, ?, ?)
    """, gruppen)

    # Dummy-Mails
    mails = [
        (
            "2026-10-09 09:15:00",
            "Anna Weber",
            "anna.weber@acme-tech.example",
            "API-Gateway Spezifikation für Projekt Aurora",
            "Hallo zusammen,\n\nich habe die finale OpenAPI-Spezifikation für Projekt Aurora im Ordner abgelegt. Bitte prüft bis Freitag insbesondere die Rate-Limiting-Regeln.\n\nViele Grüße\nAnna",
            "2026-10",
            1,
            1,
            "Finale OpenAPI-Spezifikation für Projekt Aurora bereit zur Prüfung bis Freitag.",
            "api,architektur,aurora",
            "Projekt Aurora",
            1,
        ),
        (
            "2026-10-08 14:30:00",
            "Max Mustermann",
            "max.mustermann@acme-tech.example",
            "Status-Update: Cloud Migration 2026 - Meilenstein 2",
            "Hi,\n\ndie Test-Cluster in Frankfurt laufen stabil. Nächste Woche starten wir mit der Lasttest-Phase gemeinsam mit Dr. Lukas Meyer.\n\nBeste Grüße\nMax",
            "2026-10",
            1,
            0,
            "Test-Cluster laufen stabil; Lasttests starten nächste Woche.",
            "cloud,migration,meilenstein",
            "Cloud Migration 2026",
            2,
        ),
        (
            "2026-10-07 11:05:00",
            "Sarah Lindner",
            "sarah.lindner@acme-tech.example",
            "Freigabe Q4 Budgetentwurf",
            "Hallo,\n\nbitte sendet mir bis Mittwoch eure aktualisierten Schätzungen für die Cloud-Lizenzen im Q4.\n\nDanke und Gruß\nSarah",
            "2026-10",
            0,
            0,
            "Anforderung der aktualisierten Cloud-Lizenzschätzungen für Q4 bis Mittwoch.",
            "budget,q4,finanzen",
            "Q4 Budgetplanung",
            3,
        ),
    ]
    cur.executemany("""
        INSERT INTO mails (date, sender_name, sender_email, subject, body, month, is_read, has_attachments, summary, tags, projekt, archiv_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, mails)

    # Dummy-Kalender
    kalender = [
        ("2026-10-12 10:00:00", "2026-10-12 11:00:00", "Aurora Architecture Review", "Anna Weber", "Raum Berlin / Teams", 0, "Anna Weber, Max Mustermann"),
        ("2026-10-13 14:00:00", "2026-10-13 15:00:00", "Cloud Migration Sync", "Max Mustermann", "Microsoft Teams", 0, "Max Mustermann, Dr. Lukas Meyer, Anna Weber"),
        ("2026-10-15 09:30:00", "2026-10-15 10:30:00", "Q4 Budget Abstimmung", "Sarah Lindner", "Raum München", 0, "Sarah Lindner, Max Mustermann"),
    ]
    cur.executemany("""
        INSERT INTO kalender (start_time, end_time, subject, organizer, location, is_all_day, attendees)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, kalender)

    # Dummy-Dokumente
    dokumente = [
        (
            "/Projekte/Aurora/Aurora_API_Spec_v1.md",
            "Aurora_API_Spec_v1.md",
            "/Projekte/Aurora",
            "md",
            48,
            "2026-10-09",
            "# Projekt Aurora API Spezifikation\n\nModulares REST/MCP Gateway mit OAuth2 und Rate-Limiting.",
            "Technische Spezifikation des Projekt Aurora API-Gateways.",
            "api,spec,aurora",
            "Anna Weber",
            "Projekt Aurora",
        ),
        (
            "/Projekte/Cloud_Migration/Migrationsplan_2026.pdf",
            "Migrationsplan_2026.pdf",
            "/Projekte/Cloud_Migration",
            "pdf",
            312,
            "2026-10-06",
            "Migrationsplan Phase 1-3: Datenbanken, Worker-Nodes, Monitoring.",
            "Dreiphasiger Migrationsplan für die Cloud-Infrastruktur 2026.",
            "cloud,migration,plan",
            "Max Mustermann, Dr. Lukas Meyer",
            "Cloud Migration 2026",
        ),
    ]
    cur.executemany("""
        INSERT INTO dokumente (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, summary, tags, personen, projekt)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, dokumente)

    # Dummy-OneNote
    onenote = [
        ("Architektur", "Aurora", "Entscheidungslog", "ADR-001: Einsatz von SQLite + FTS5 für lokalen Kontext-Index.", "2026-10-08", "Architekturentscheidung für lokalen Index.", "adr,sqlite,aurora", "Projekt Aurora"),
    ]
    cur.executemany("""
        INSERT INTO onenote (notizbuch, abschnitt, seite, inhalt, geaendert, summary, tags, projekt)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, onenote)

    # Dummy-Graph & Topics
    cur.executemany("""
        INSERT INTO graph_kanten (person_a, person_b, gewicht, quelle, letzte_interaktion)
        VALUES (?, ?, ?, ?, ?)
    """, [
        ("Anna Weber", "Max Mustermann", 14, "mails", "2026-10-09"),
        ("Max Mustermann", "Dr. Lukas Meyer", 9, "mails", "2026-10-08"),
        ("Sarah Lindner", "Max Mustermann", 6, "kalender", "2026-10-07"),
    ])

    cur.executemany("""
        INSERT INTO graph_cluster (person, cluster_id, zentralitaet)
        VALUES (?, ?, ?)
    """, [
        ("Anna Weber", 1, 0.85),
        ("Max Mustermann", 1, 0.92),
        ("Dr. Lukas Meyer", 2, 0.61),
        ("Sarah Lindner", 3, 0.54),
    ])

    cur.executemany("""
        INSERT INTO topics (cluster_id, label, keywords, doc_count)
        VALUES (?, ?, ?, ?)
    """, [
        (1, "API & Plattform-Architektur", "api,gateway,aurora,spec", 12),
        (2, "Cloud Migration & Infrastruktur", "cloud,migration,cluster,lasttest", 9),
        (3, "Budget & Controlling", "budget,q4,lizenzen,freigabe", 5),
    ])

    conn.commit()
    conn.close()


def create_archiv_db(db_path: Path) -> None:
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE mails_volltext (
            id INTEGER PRIMARY KEY,
            subject TEXT,
            body TEXT,
            sender_name TEXT,
            date TEXT
        );

        CREATE TABLE dokumente_volltext (
            id INTEGER PRIMARY KEY,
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

    cur.executemany("""
        INSERT INTO mails_volltext (id, subject, body, sender_name, date)
        VALUES (?, ?, ?, ?, ?)
    """, [
        (1, "API-Gateway Spezifikation für Projekt Aurora", "Hallo zusammen, ich habe die finale OpenAPI-Spezifikation für Projekt Aurora im Ordner abgelegt.", "Anna Weber", "2026-10-09 09:15:00"),
        (2, "Status-Update: Cloud Migration 2026 - Meilenstein 2", "Die Test-Cluster in Frankfurt laufen stabil. Nächste Woche starten wir mit der Lasttest-Phase.", "Max Mustermann", "2026-10-08 14:30:00"),
        (3, "Freigabe Q4 Budgetentwurf", "Bitte sendet mir bis Mittwoch eure aktualisierten Schätzungen für die Cloud-Lizenzen im Q4.", "Sarah Lindner", "2026-10-07 11:05:00"),
    ])

    cur.execute("INSERT INTO fts_mails(fts_mails) VALUES('rebuild')")
    conn.commit()
    conn.close()


def create_tageskontext() -> None:
    TAGESKONTEXT_DIR.mkdir(parents=True, exist_ok=True)
    (TAGESKONTEXT_DIR / "aktuell.md").write_text(
        "# Tageskontext (Demo)\n\n"
        "- **Fokus:** Projekt Aurora API-Review & Cloud Migration Lasttests\n"
        "- **Nächste Termine:** Aurora Architecture Review (12.10.), Cloud Migration Sync (13.10.)\n",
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
    create_kontext_db(KONTEXT_DB)
    create_archiv_db(ARCHIV_DB)
    create_tageskontext()
    print("Dummy-Datenbanken und Tageskontext erfolgreich erstellt.")
