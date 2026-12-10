#!/usr/bin/env python3
"""
TRACE Phase 6 – Embedding-Vektoren
====================================
Erzeugt Embedding-Vektoren für alle Summaries, Fakten und Bildbeschreibungen.
Speichert in kontext.db mit sqlite-vss für schnelle Vektorsuche.

Embedding-Modell: bge-m3 (1024 Dim)
Server: 127.0.0.1:4711 (LM Studio, OpenAI-kompatibler Endpoint)

Usage:
    python build_embeddings.py              # Nur neue Einträge embedden
    python build_embeddings.py --rebuild    # Alles neu embedden
    python build_embeddings.py --stats      # Nur Stats zeigen

Dauer: ~45-90 Min für 45.000 Chunks (einmalig), danach inkrementell.
"""

import sqlite3
import json
import time
import sys
import argparse
from pathlib import Path
from datetime import datetime

import httpx
import sqlite_vss

# --- Konfiguration ---
DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
EMBEDDING_ENDPOINT = "http://127.0.0.1:4711/v1/embeddings"
EMBEDDING_MODEL = "bge-m3"
EMBEDDING_DIM = 1024
BATCH_SIZE = 32  # Texte pro API-Call
MAX_TEXT_LEN = 2000  # Zeichen pro Chunk (bge-m3 hat 8192 Tokens, ~2000 Chars ist safe)


def get_db():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.enable_load_extension(True)
    sqlite_vss.load(conn)
    return conn


def init_tables(conn):
    """Erstellt die Embedding-Tabellen und VSS-Index falls nötig."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS embeddings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quelle TEXT NOT NULL,        -- 'mail', 'dokument', 'bild'
            quell_id INTEGER NOT NULL,   -- ID in der Quelltabelle
            chunk_nr INTEGER DEFAULT 0,  -- Falls ein Eintrag mehrere Chunks hat
            text_preview TEXT,           -- Erste 200 Zeichen des Textes
            embedding BLOB NOT NULL,     -- 1024 Floats als Bytes
            erstellt_am TEXT,
            UNIQUE(quelle, quell_id, chunk_nr)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_embeddings_quelle
        ON embeddings(quelle, quell_id)
    """)

    # VSS-Index (Virtual Table für Vektorsuche)
    # Prüfen ob schon existiert
    existing = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='vss_embeddings'"
    ).fetchone()
    if not existing:
        conn.execute(f"""
            CREATE VIRTUAL TABLE vss_embeddings USING vss0(
                embedding({EMBEDDING_DIM})
            )
        """)
        print("  ✅ VSS-Index erstellt")

    conn.commit()


def embed_batch(texts: list[str], client: httpx.Client) -> list[list[float]]:
    """Embeddet eine Batch von Texten über den LM Studio Endpoint."""
    # Texte kürzen
    texts = [t[:MAX_TEXT_LEN] for t in texts]

    resp = client.post(
        EMBEDDING_ENDPOINT,
        json={"model": EMBEDDING_MODEL, "input": texts},
        timeout=120
    )
    resp.raise_for_status()
    data = resp.json()
    return [item["embedding"] for item in data["data"]]


def float_list_to_blob(embedding: list[float]) -> bytes:
    """Konvertiert Float-Liste zu Bytes für SQLite-Speicherung."""
    import struct
    return struct.pack(f"{len(embedding)}f", *embedding)


def blob_to_float_list(blob: bytes) -> list[float]:
    """Konvertiert Bytes zurück zu Float-Liste."""
    import struct
    n = len(blob) // 4
    return list(struct.unpack(f"{n}f", blob))


def collect_texts(conn, rebuild=False):
    """Sammelt alle zu embeddenden Texte."""
    texts = []  # [(quelle, quell_id, chunk_nr, text)]

    # Bereits embedded IDs (für inkrementelles Update)
    if not rebuild:
        existing = set()
        for row in conn.execute("SELECT quelle, quell_id, chunk_nr FROM embeddings"):
            existing.add((row["quelle"], row["quell_id"], row["chunk_nr"]))
    else:
        existing = set()

    # 1. Mail-Summaries (angereichert mit Tags + Subject für bessere Vektorqualität)
    rows = conn.execute(
        "SELECT id, subject, summary, tags FROM mails WHERE summary IS NOT NULL AND summary != ''"
    ).fetchall()
    for r in rows:
        key = ("mail", r["id"], 0)
        if key not in existing and len(r["summary"].strip()) > 20:
            # Reicherer Text: Subject + Summary + Tags
            parts = []
            if r["subject"]:
                parts.append(r["subject"])
            parts.append(r["summary"])
            if r["tags"]:
                parts.append(r["tags"])
            texts.append(("mail", r["id"], 0, " ".join(parts)))

    # 2. Dokument-Summaries (angereichert mit Tags + Fakten + Personen)
    rows = conn.execute(
        "SELECT id, dateiname, summary, tags, fakten, personen FROM dokumente WHERE summary IS NOT NULL AND summary != '' AND summary != '[leer/unlesbar]'"
    ).fetchall()
    for r in rows:
        key = ("dokument", r["id"], 0)
        if key not in existing:
            parts = []
            if r["dateiname"]:
                parts.append(r["dateiname"])
            parts.append(r["summary"])
            if r["fakten"]:
                parts.append(r["fakten"])
            if r["personen"]:
                parts.append(r["personen"])
            if r["tags"]:
                parts.append(r["tags"])
            text = " ".join(parts)
            if len(text.strip()) > 20:
                texts.append(("dokument", r["id"], 0, text))

    # 3. Bilder-Beschreibungen
    rows = conn.execute(
        "SELECT id, beschreibung FROM bilder_beschreibungen WHERE beschreibung IS NOT NULL AND beschreibung != ''"
    ).fetchall()
    for r in rows:
        key = ("bild", r["id"], 0)
        if key not in existing and len(r["beschreibung"].strip()) > 20:
            texts.append(("bild", r["id"], 0, r["beschreibung"]))

    return texts


def run_embedding(rebuild=False):
    """Hauptfunktion: Sammelt Texte, embeddet in Batches, speichert."""
    conn = get_db()
    init_tables(conn)

    print(f"📊 Sammle Texte...")
    texts = collect_texts(conn, rebuild=rebuild)
    total = len(texts)

    if total == 0:
        print("✅ Alles bereits embedded – nichts zu tun.")
        show_stats(conn)
        conn.close()
        return

    print(f"   {total} Texte zu embedden ({BATCH_SIZE}er Batches → {(total + BATCH_SIZE - 1) // BATCH_SIZE} API-Calls)")
    print(f"   Modell: {EMBEDDING_MODEL} ({EMBEDDING_DIM} Dim)")
    print(f"   Server: {EMBEDDING_ENDPOINT}")
    print()

    client = httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=120)
    embedded = 0
    errors = 0
    start_time = time.time()

    try:
        for i in range(0, total, BATCH_SIZE):
            batch = texts[i:i + BATCH_SIZE]
            batch_texts = [t[3] for t in batch]

            try:
                embeddings = embed_batch(batch_texts, client)
            except Exception as e:
                print(f"  ❌ Batch {i//BATCH_SIZE + 1} fehlgeschlagen: {e}")
                errors += len(batch)
                time.sleep(2)
                continue

            # In DB speichern
            for (quelle, quell_id, chunk_nr, text), emb in zip(batch, embeddings):
                blob = float_list_to_blob(emb)
                conn.execute("""
                    INSERT OR REPLACE INTO embeddings (quelle, quell_id, chunk_nr, text_preview, embedding, erstellt_am)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (quelle, quell_id, chunk_nr, text[:200], blob, datetime.now().isoformat()))

                # VSS-Index aktualisieren
                rowid = conn.execute(
                    "SELECT id FROM embeddings WHERE quelle=? AND quell_id=? AND chunk_nr=?",
                    (quelle, quell_id, chunk_nr)
                ).fetchone()["id"]
                conn.execute(
                    "INSERT OR REPLACE INTO vss_embeddings(rowid, embedding) VALUES (?, ?)",
                    (rowid, json.dumps(emb))
                )

            conn.commit()
            embedded += len(batch)

            # Progress
            elapsed = time.time() - start_time
            speed = embedded / elapsed if elapsed > 0 else 0
            eta = (total - embedded) / speed if speed > 0 else 0
            print(f"  [{embedded:5d}/{total}] {embedded*100//total}% | {speed:.0f} Texte/Min | ETA: {eta/60:.1f} Min", end="\r")

    except KeyboardInterrupt:
        print(f"\n\n⚠️  Abgebrochen bei {embedded}/{total}. Fortschritt gespeichert.")
        conn.commit()
    finally:
        client.close()

    elapsed = time.time() - start_time
    print(f"\n\n✅ Fertig: {embedded} embedded, {errors} Fehler, {elapsed/60:.1f} Min")
    show_stats(conn)
    conn.close()


def show_stats(conn=None):
    """Zeigt Embedding-Statistiken."""
    close = False
    if conn is None:
        conn = get_db()
        close = True

    try:
        total = conn.execute("SELECT COUNT(*) as c FROM embeddings").fetchone()["c"]
        by_source = conn.execute(
            "SELECT quelle, COUNT(*) as c FROM embeddings GROUP BY quelle ORDER BY c DESC"
        ).fetchall()

        print(f"\n📈 Embedding-Stats:")
        print(f"   Gesamt: {total}")
        for r in by_source:
            print(f"   - {r['quelle']}: {r['c']}")

        # DB-Größe
        db_size = DB_PATH.stat().st_size / 1024 / 1024
        print(f"   DB-Größe: {db_size:.1f} MB")
    finally:
        if close:
            conn.close()


def test_search(query: str, limit: int = 5):
    """Testet die Vektorsuche mit einer Beispiel-Query."""
    import struct

    client = httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=30)
    resp = client.post(
        EMBEDDING_ENDPOINT,
        json={"model": EMBEDDING_MODEL, "input": [query]}
    )
    resp.raise_for_status()
    query_emb = resp.json()["data"][0]["embedding"]
    client.close()

    conn = get_db()
    results = conn.execute(f"""
        SELECT e.quelle, e.quell_id, e.text_preview, vss.distance
        FROM vss_embeddings vss
        JOIN embeddings e ON e.id = vss.rowid
        WHERE vss_search(vss.embedding, ?)
        LIMIT ?
    """, (json.dumps(query_emb), limit)).fetchall()

    print(f"\n🔍 Semantische Suche: \"{query}\"")
    print(f"   Top-{limit} Ergebnisse:")
    for r in results:
        print(f"   [{r['quelle']:8}] (dist: {r['distance']:.3f}) {r['text_preview'][:80]}")

    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TRACE Embedding Builder")
    parser.add_argument("--rebuild", action="store_true", help="Alle Embeddings neu berechnen")
    parser.add_argument("--stats", action="store_true", help="Nur Stats anzeigen")
    parser.add_argument("--test", type=str, help="Semantische Suche testen (Query)")
    args = parser.parse_args()

    if args.stats:
        conn = get_db()
        init_tables(conn)
        show_stats(conn)
        conn.close()
    elif args.test:
        test_search(args.test)
    else:
        print("🚀 TRACE Embedding Builder – Phase 6")
        print("=" * 50)
        if args.rebuild:
            print("⚠️  REBUILD-Modus: Alle Embeddings werden neu berechnet!")
        run_embedding(rebuild=args.rebuild)
