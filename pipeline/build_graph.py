#!/usr/bin/env python3
"""
TRACE Phase 10 – Relationship Graph
=====================================
Baut einen Beziehungsgraphen aus Mails, Dokumenten und Kalender.
Speichert Kanten (Person A ↔ Person B) mit Gewicht und Kontext in SQLite.

Quellen:
  - Mails: sender_name → "kommuniziert mit dir"
  - Dokumente: personen-Feld → Co-Occurence
  - Kalender: attendees → gemeinsame Meetings

Usage:
    python build_graph.py              # Graph aufbauen/aktualisieren
    python build_graph.py --rebuild    # Komplett neu berechnen
    python build_graph.py --stats      # Nur Stats zeigen
"""

import sqlite3
import json
import re
import sys
import argparse
from datetime import datetime
from pathlib import Path
from collections import defaultdict
from itertools import combinations

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
MY_NAME = "Peter-Paul Binnewerg"
MY_NAMES = {"peter-paul binnewerg", "binnewerg", "peter-paul"}


def get_db():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_tables(conn):
    """Erstellt die Graph-Tabellen."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS graph_kanten (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person_a TEXT NOT NULL,
            person_b TEXT NOT NULL,
            gewicht INTEGER DEFAULT 1,
            mail_count INTEGER DEFAULT 0,
            doc_count INTEGER DEFAULT 0,
            meeting_count INTEGER DEFAULT 0,
            letzte_interaktion TEXT,
            themen TEXT,
            erstellt_am TEXT,
            UNIQUE(person_a, person_b)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_graph_a ON graph_kanten(person_a)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_graph_b ON graph_kanten(person_b)
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS graph_cluster (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person TEXT UNIQUE,
            cluster_id INTEGER,
            cluster_name TEXT
        )
    """)
    conn.commit()


def normalize_name(name: str) -> str:
    """Normalisiert einen Personennamen."""
    name = name.strip().strip('"').strip("'")
    # "Nachname, Vorname" → "Vorname Nachname"
    if "," in name and len(name.split(",")) == 2:
        parts = name.split(",")
        name = f"{parts[1].strip()} {parts[0].strip()}"
    # Titel entfernen
    name = re.sub(r'\b(Dr\.|Prof\.|Dipl\.\-\w+)\s*', '', name)
    return name.strip()


def is_valid_person(name: str) -> bool:
    """Filtert System-Accounts und ungültige Namen."""
    if not name or len(name) < 3:
        return False
    lower = name.lower()
    if lower in MY_NAMES:
        return False
    # System-Accounts filtern
    skip_patterns = [
        'noreply', 'no-reply', 'newsletter', 'info@', 'support@',
        'notification', 'digest', 'update', 'alert', 'system',
        'postmaster', 'mailer-daemon', 'digitalportal', 'db update',
        'certinia', 'salesforce', 'jira', 'confluence', 'gitlab',
        'mirt', 'mirt.ems', 'elfe'
    ]
    for pattern in skip_patterns:
        if pattern in lower:
            return False
    # Nur Buchstaben, Leerzeichen, Bindestriche
    if not re.match(r'^[A-Za-zÀ-ÿ\s\-\.]+$', name):
        return False
    return True


def extract_persons_from_doc(personen_str: str) -> list[str]:
    """Extrahiert Personennamen aus dem personen-Feld eines Dokuments."""
    if not personen_str:
        return []
    # Verschiedene Trennzeichen: Komma, Semikolon
    persons = re.split(r'[;,]', personen_str)
    result = []
    for p in persons:
        name = normalize_name(p)
        if is_valid_person(name):
            result.append(name)
    return result


def build_graph(rebuild=False):
    """Baut den Relationship Graph."""
    conn = get_db()
    init_tables(conn)

    if rebuild:
        conn.execute("DELETE FROM graph_kanten")
        conn.execute("DELETE FROM graph_cluster")
        conn.commit()
        print("  ♻️  Alte Graph-Daten gelöscht")

    # Kanten-Zähler: (person_a, person_b) → {mail: N, doc: N, meeting: N, themen: set, letzte: date}
    edges = defaultdict(lambda: {"mail": 0, "doc": 0, "meeting": 0, "themen": set(), "letzte": ""})

    # === 1. Mails: Wer kommuniziert mit mir? ===
    print("  📧 Mails analysieren...")
    mails = conn.execute(
        "SELECT sender_name, date, tags FROM mails WHERE sender_name IS NOT NULL AND sender_name != ''"
    ).fetchall()

    now = datetime.now()
    for m in mails:
        name = normalize_name(m["sender_name"])
        if not is_valid_person(name):
            continue
        key = tuple(sorted([MY_NAME, name]))

        # Zeitgewichtung: neuere Mails zählen mehr
        # Volle Stärke (1.0) für heute, 0.5 nach 6 Monaten, 0.25 nach 1 Jahr
        try:
            mail_date = datetime.fromisoformat(m["date"].replace("Z", "")[:19])
            days_ago = (now - mail_date).days
            decay = max(0.1, 1.0 / (1 + days_ago / 180))  # Halbwertszeit ~6 Monate
        except:
            decay = 0.2

        edges[key]["mail"] += decay
        if m["date"] and m["date"] > edges[key]["letzte"]:
            edges[key]["letzte"] = m["date"]
        if m["tags"]:
            for tag in m["tags"].split(",")[:3]:
                tag = tag.strip().lower()
                if tag and len(tag) > 2:
                    edges[key]["themen"].add(tag)

    print(f"    → {len(set(k for k in edges.keys()))} Kontakte aus Mails")

    # === 2. Dokumente: Co-Occurence ===
    print("  📄 Dokumente analysieren (Co-Occurence)...")
    docs = conn.execute(
        "SELECT personen, tags FROM dokumente WHERE personen IS NOT NULL AND personen != ''"
    ).fetchall()

    doc_pairs = 0
    for d in docs:
        persons = extract_persons_from_doc(d["personen"])
        if len(persons) < 2:
            continue
        # Alle Paare bilden
        for a, b in combinations(persons[:10], 2):  # Max 10 Personen pro Doc
            key = tuple(sorted([a, b]))
            edges[key]["doc"] += 1  # Docs haben kein sinnvolles Datum für Decay
            doc_pairs += 1
            if d["tags"]:
                for tag in d["tags"].split(",")[:2]:
                    tag = tag.strip().lower()
                    if tag and len(tag) > 2:
                        edges[key]["themen"].add(tag)

    print(f"    → {doc_pairs} Paare aus Dokumenten")

    # === 3. Kalender: Gemeinsame Meetings ===
    print("  📅 Kalender analysieren...")
    termine = conn.execute(
        "SELECT attendees, start_time, subject FROM kalender WHERE attendees IS NOT NULL AND attendees != '' AND attendees != '[]'"
    ).fetchall()

    meeting_pairs = 0
    for t in termine:
        try:
            attendees = json.loads(t["attendees"])
        except:
            continue
        names = [normalize_name(a.get("name", "")) for a in attendees if a.get("name")]
        names = [n for n in names if is_valid_person(n)]
        if len(names) < 2:
            continue

        # Zeitgewichtung für Meetings
        try:
            meeting_date = datetime.fromisoformat(t["start_time"].replace("Z", "")[:19])
            days_ago = (now - meeting_date).days
            decay = max(0.1, 1.0 / (1 + days_ago / 180))
        except:
            decay = 0.3

        for a, b in combinations(names[:15], 2):
            key = tuple(sorted([a, b]))
            edges[key]["meeting"] += decay
            meeting_pairs += 1
            if t["start_time"] and t["start_time"] > edges[key]["letzte"]:
                edges[key]["letzte"] = t["start_time"]

    print(f"    → {meeting_pairs} Paare aus Meetings")

    # === 4. In DB speichern ===
    print("  💾 Speichere Kanten...")
    saved = 0
    for (person_a, person_b), data in edges.items():
        gewicht = round(data["mail"] + data["doc"] * 2 + data["meeting"] * 3)
        if gewicht < 2:  # Nur relevante Beziehungen speichern
            continue
        themen_str = ", ".join(sorted(data["themen"])[:10])
        conn.execute("""
            INSERT OR REPLACE INTO graph_kanten
            (person_a, person_b, gewicht, mail_count, doc_count, meeting_count, letzte_interaktion, themen, erstellt_am)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (person_a, person_b, gewicht, round(data["mail"]), data["doc"], round(data["meeting"]),
              data["letzte"][:10] if data["letzte"] else None, themen_str,
              datetime.now().isoformat()))
        saved += 1

    conn.commit()
    print(f"  ✅ {saved} Kanten gespeichert")

    # === 5. Cluster-Erkennung ===
    print("  🔗 Cluster berechnen...")
    try:
        import networkx as nx
        from networkx.algorithms.community import greedy_modularity_communities

        G = nx.Graph()
        kanten = conn.execute("SELECT person_a, person_b, gewicht FROM graph_kanten WHERE gewicht >= 5").fetchall()
        for k in kanten:
            G.add_edge(k["person_a"], k["person_b"], weight=k["gewicht"])

        if G.number_of_nodes() > 5:
            communities = greedy_modularity_communities(G, weight="weight")
            conn.execute("DELETE FROM graph_cluster")
            for cluster_id, community in enumerate(communities):
                # Cluster-Name = häufigstes Thema der Mitglieder
                for person in community:
                    conn.execute(
                        "INSERT OR REPLACE INTO graph_cluster (person, cluster_id, cluster_name) VALUES (?, ?, ?)",
                        (person, cluster_id, f"Cluster {cluster_id}"))
            conn.commit()
            print(f"    → {len(communities)} Cluster gefunden ({G.number_of_nodes()} Personen)")
        else:
            print("    → Zu wenige Knoten für Clustering")

    except ImportError:
        print("    ⚠️ networkx nicht installiert – Clustering übersprungen")

    show_stats(conn)
    conn.close()


def show_stats(conn=None):
    """Zeigt Graph-Statistiken."""
    close = False
    if conn is None:
        conn = get_db()
        close = True

    try:
        total = conn.execute("SELECT COUNT(*) as c FROM graph_kanten").fetchone()["c"]
        top = conn.execute("""
            SELECT person_a, person_b, gewicht, mail_count, doc_count, meeting_count
            FROM graph_kanten ORDER BY gewicht DESC LIMIT 10
        """).fetchall()

        print(f"\n📈 Graph-Stats:")
        print(f"   Kanten gesamt: {total}")
        print(f"   Top-10 stärkste Beziehungen:")
        for r in top:
            print(f"     {r['person_a']:25} ↔ {r['person_b']:25} | Gewicht: {r['gewicht']:4} (M:{r['mail_count']} D:{r['doc_count']} K:{r['meeting_count']})")
    finally:
        if close:
            conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TRACE Relationship Graph Builder")
    parser.add_argument("--rebuild", action="store_true", help="Graph komplett neu berechnen")
    parser.add_argument("--stats", action="store_true", help="Nur Stats anzeigen")
    args = parser.parse_args()

    if args.stats:
        show_stats()
    else:
        print("🔗 TRACE Relationship Graph – Phase 10")
        print("=" * 50)
        build_graph(rebuild=args.rebuild)
