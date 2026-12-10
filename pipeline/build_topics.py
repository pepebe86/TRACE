#!/usr/bin/env python3
"""
TRACE Phase 13 – Topic Modeling
=================================
Clustert Embedding-Vektoren mit HDBSCAN und generiert Themen-Labels.
Speichert Cluster-Zuordnungen in der DB für schnelle Abfrage via MCP.

Usage:
    python build_topics.py              # Clustering + Labels
    python build_topics.py --no-llm     # Nur Keywords als Labels (kein LLM nötig)
    python build_topics.py --stats      # Nur Stats zeigen
"""

import sqlite3
import json
import struct
import sys
import argparse
import time
from datetime import datetime, timedelta
from pathlib import Path
from collections import Counter, defaultdict

import numpy as np
import hdbscan
import httpx
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
LLM_ENDPOINT = "http://127.0.0.1:4711/v1/chat/completions"
LLM_MODEL = _CENTRAL_MODEL


def get_db():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def blob_to_array(blob: bytes) -> np.ndarray:
    n = len(blob) // 4
    return np.array(struct.unpack(f"{n}f", blob))


def init_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cluster_id INTEGER UNIQUE,
            label TEXT,
            keywords TEXT,
            size INTEGER,
            trend TEXT,
            erstellt_am TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS embedding_topics (
            embedding_id INTEGER PRIMARY KEY,
            cluster_id INTEGER,
            FOREIGN KEY(embedding_id) REFERENCES embeddings(id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_emb_topics ON embedding_topics(cluster_id)")
    conn.commit()


def run_clustering(conn):
    """Lädt Embeddings und clustert mit HDBSCAN."""
    print("  📊 Lade Embeddings...")
    rows = conn.execute("SELECT id, embedding, text_preview FROM embeddings").fetchall()
    
    ids = []
    vectors = []
    previews = []
    for r in rows:
        ids.append(r["id"])
        vectors.append(blob_to_array(r["embedding"]))
        previews.append(r["text_preview"] or "")
    
    X = np.array(vectors)
    print(f"     {X.shape[0]} Vektoren geladen ({X.shape[1]} Dim)")
    
    # Dimensionsreduktion für schnelleres Clustering
    print("  📉 PCA: 768 → 50 Dimensionen...")
    from sklearn.decomposition import PCA
    pca = PCA(n_components=50, random_state=42)
    X_reduced = pca.fit_transform(X)
    
    print("  🔗 Clustering mit HDBSCAN...")
    t0 = time.time()
    clusterer = hdbscan.HDBSCAN(
        min_cluster_size=20,
        min_samples=8,
        metric='euclidean',
        cluster_selection_method='eom',
        core_dist_n_jobs=1
    )
    labels = clusterer.fit_predict(X_reduced)
    elapsed = time.time() - t0
    
    n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
    noise = (labels == -1).sum()
    print(f"     {n_clusters} Cluster gefunden, {noise} Noise-Punkte ({elapsed:.1f}s)")
    
    return ids, labels, previews


def extract_keywords(conn, cluster_ids: list[int], top_n: int = 8) -> str:
    """Extrahiert die häufigsten Tags/Wörter für einen Cluster."""
    if not cluster_ids:
        return ""
    
    # Tags der zugehörigen Mails/Dokumente laden
    ph = ",".join("?" * len(cluster_ids))
    rows = conn.execute(f"""
        SELECT e.quelle, e.quell_id FROM embeddings e
        JOIN embedding_topics et ON et.embedding_id = e.id
        WHERE et.cluster_id IN ({ph})
    """, cluster_ids).fetchall()
    
    tag_counter = Counter()
    STOP = {'besprechung', 'meeting', 'termin', 'einladung', 'abgelehnt', 'angenommen',
            'db systel', 'db', 'teams', 'workshop', 'rückmeldung', 'erinnerung', 'update',
            'db intern', 'intern', 'extern', 'e-mail', 'kommunikation', 'zusammenarbeit'}
    
    mail_ids = [r["quell_id"] for r in rows if r["quelle"] == "mail"]
    doc_ids = [r["quell_id"] for r in rows if r["quelle"] == "dokument"]
    
    if mail_ids:
        ph2 = ",".join("?" * len(mail_ids[:200]))
        tags_rows = conn.execute(f"SELECT tags FROM mails WHERE id IN ({ph2}) AND tags IS NOT NULL", mail_ids[:200]).fetchall()
        for tr in tags_rows:
            for tag in tr["tags"].split(","):
                tag = tag.strip().lower()
                if tag and len(tag) > 2 and tag not in STOP:
                    tag_counter[tag] += 1
    
    if doc_ids:
        ph2 = ",".join("?" * len(doc_ids[:100]))
        tags_rows = conn.execute(f"SELECT tags FROM dokumente WHERE id IN ({ph2}) AND tags IS NOT NULL", doc_ids[:100]).fetchall()
        for tr in tags_rows:
            for tag in tr["tags"].split(","):
                tag = tag.strip().lower()
                if tag and len(tag) > 2 and tag not in STOP:
                    tag_counter[tag] += 1
    
    return ", ".join([t for t, _ in tag_counter.most_common(top_n)])


def generate_llm_labels(clusters_keywords: dict, use_llm: bool = True) -> dict:
    """Generiert Labels per LLM oder nutzt Keywords als Fallback."""
    labels = {}
    
    if not use_llm:
        for cid, kw in clusters_keywords.items():
            labels[cid] = kw.split(",")[0].strip().title() if kw else f"Cluster {cid}"
        return labels
    
    # LLM-basierte Label-Generierung
    try:
        client = httpx.Client(headers={"Authorization": "Bearer 5201"}, timeout=60)
        # Alle Cluster auf einmal labeln (effizienter)
        cluster_list = "\n".join([f"- Cluster {cid}: {kw}" for cid, kw in clusters_keywords.items() if kw])
        
        prompt = f"""Gib jedem Cluster einen kurzen, prägnanten deutschen Namen (2-4 Wörter) basierend auf den Keywords.
Antworte NUR als JSON-Objekt: {{"cluster_id": "label", ...}}
Keine Erklärungen.

{cluster_list}"""

        resp = client.post(LLM_ENDPOINT, json={
            "model": LLM_MODEL,
            "messages": [
                {"role": "system", "content": "Du benennst Themen-Cluster mit kurzen deutschen Labels. Antworte nur als JSON."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2,
            "max_tokens": 2000
        }, timeout=90)
        resp.raise_for_status()
        
        content = resp.json()["choices"][0]["message"]["content"]
        # JSON extrahieren (auch wenn in ```json ... ``` gewrappt)
        if "```" in content:
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        
        llm_labels = json.loads(content.strip())
        for cid_str, label in llm_labels.items():
            try:
                labels[int(cid_str)] = label
            except:
                pass
        
        client.close()
        print(f"  ✅ LLM hat {len(labels)} Labels generiert")
        
    except Exception as e:
        print(f"  ⚠️ LLM-Labels fehlgeschlagen ({e}), nutze Keywords")
        for cid, kw in clusters_keywords.items():
            labels[cid] = kw.split(",")[0].strip().title() if kw else f"Cluster {cid}"
    
    # Fallback für fehlende
    for cid in clusters_keywords:
        if cid not in labels:
            kw = clusters_keywords[cid]
            labels[cid] = kw.split(",")[0].strip().title() if kw else f"Cluster {cid}"
    
    return labels


def compute_trends(conn, n_weeks: int = 4) -> dict:
    """Berechnet Trend pro Cluster (basierend auf Mail-Daten der letzten Wochen)."""
    now = datetime.now()
    trends = {}
    
    for week_offset in range(n_weeks):
        week_start = (now - timedelta(weeks=week_offset + 1)).isoformat()
        week_end = (now - timedelta(weeks=week_offset)).isoformat()
        
        rows = conn.execute("""
            SELECT et.cluster_id, COUNT(*) as cnt
            FROM embedding_topics et
            JOIN embeddings e ON e.id = et.embedding_id
            JOIN mails m ON m.id = e.quell_id AND e.quelle = 'mail'
            WHERE m.date >= ? AND m.date < ?
            GROUP BY et.cluster_id
        """, (week_start, week_end)).fetchall()
        
        for r in rows:
            if r["cluster_id"] not in trends:
                trends[r["cluster_id"]] = []
            trends[r["cluster_id"]].append(r["cnt"])
    
    # Trend-Richtung bestimmen
    result = {}
    for cid, counts in trends.items():
        if len(counts) < 2:
            result[cid] = "stabil"
        elif counts[0] > counts[-1] * 1.5:
            result[cid] = "steigend"
        elif counts[0] < counts[-1] * 0.5:
            result[cid] = "fallend"
        else:
            result[cid] = "stabil"
    
    return result


def build_topics(use_llm: bool = True):
    """Hauptfunktion: Clustering → Keywords → Labels → Persistierung."""
    conn = get_db()
    init_tables(conn)
    
    # 1. Clustering
    ids, labels_arr, previews = run_clustering(conn)
    
    # 2. Cluster-Zuordnungen speichern
    print("  💾 Speichere Zuordnungen...")
    conn.execute("DELETE FROM embedding_topics")
    for emb_id, cluster_id in zip(ids, labels_arr):
        if cluster_id >= 0:  # Noise (-1) ignorieren
            conn.execute("INSERT OR REPLACE INTO embedding_topics (embedding_id, cluster_id) VALUES (?, ?)",
                        (emb_id, int(cluster_id)))
    conn.commit()
    
    # 3. Cluster-Größen
    cluster_ids_unique = sorted(set(labels_arr[labels_arr >= 0]))
    cluster_sizes = Counter(labels_arr[labels_arr >= 0])
    
    # 4. Keywords pro Cluster
    print("  🏷️ Extrahiere Keywords...")
    clusters_keywords = {}
    for cid in cluster_ids_unique:
        clusters_keywords[int(cid)] = extract_keywords(conn, [int(cid)])
    
    # 5. Labels generieren
    print(f"  🤖 Generiere Labels (LLM={'ja' if use_llm else 'nein'})...")
    label_map = generate_llm_labels(clusters_keywords, use_llm=use_llm)
    
    # 6. Trends berechnen
    print("  📈 Berechne Trends...")
    trend_map = compute_trends(conn)
    
    # 7. In topics-Tabelle speichern
    conn.execute("DELETE FROM topics")
    for cid in cluster_ids_unique:
        cid_int = int(cid)
        conn.execute("""
            INSERT INTO topics (cluster_id, label, keywords, size, trend, erstellt_am)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (cid_int, label_map.get(cid_int, f"Cluster {cid_int}"),
              clusters_keywords.get(cid_int, ""), int(cluster_sizes[cid]),
              trend_map.get(cid_int, "stabil"), datetime.now().isoformat()))
    conn.commit()
    
    print(f"\n  ✅ {len(cluster_ids_unique)} Topics gespeichert")
    show_stats(conn)
    conn.close()


def show_stats(conn=None):
    close = False
    if conn is None:
        conn = get_db()
        close = True
    try:
        topics = conn.execute("SELECT cluster_id, label, keywords, size, trend FROM topics ORDER BY size DESC LIMIT 15").fetchall()
        print(f"\n📈 Topic-Stats ({len(topics)} Cluster):")
        for t in topics:
            trend_icon = {"steigend": "↑", "fallend": "↓", "stabil": "→"}.get(t["trend"], "?")
            print(f"   [{t['cluster_id']:3}] {t['label']:30} | {t['size']:4} Einträge | {trend_icon} | {t['keywords'][:40]}")
    finally:
        if close:
            conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TRACE Topic Modeling")
    parser.add_argument("--no-llm", action="store_true", help="Keywords statt LLM-Labels")
    parser.add_argument("--stats", action="store_true", help="Nur Stats anzeigen")
    args = parser.parse_args()
    
    if args.stats:
        show_stats()
    else:
        print("🧠 TRACE Topic Modeling – Phase 13")
        print("=" * 50)
        build_topics(use_llm=not args.no_llm)
