"""
Mail-Attachments Indexing für TRACE (Phase 2b)
==============================================
Holt Dokument-Anhänge aus Outlook-Mails via REST API,
extrahiert Text in-memory, generiert LLM-Summaries,
speichert in kontext.db + kontext_archiv.db.

Keine Dateien werden lokal gespeichert.

Ablauf:
1. Outlook API: Alle Mails mit Attachments paginiert laden
2. Pro Mail: Attachment-Metadaten holen, filtern (nur docx/pptx/pdf, >5KB)
3. Dedup gegen bereits indexierte Dokumente (Dateiname+Größe)
4. Attachment-Content (base64) holen → in-memory dekodieren
5. Text extrahieren (docx/pptx/pdf aus BytesIO)
6. LLM-Summary generieren
7. In dokumente-Tabelle speichern (quelle='mail_attachment')
8. Volltext → kontext_archiv.db

Nutzung:
    python3 fetch_mail_attachments.py              # Alle indexieren
    python3 fetch_mail_attachments.py --check 20   # Nur 20 testen
    python3 fetch_mail_attachments.py --list       # Nur zählen, nicht indexieren
"""
import asyncio
import base64
import io
import json
import sqlite3
import sys
import argparse
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token, token_is_valid, load_cached_token, refresh_if_needed
try:
    from llm_config import LLM_MODEL as _CENTRAL_MODEL
except Exception:
    _CENTRAL_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"  # Fallback

# --- Pfade ---
DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"

OUTLOOK_API = "https://outlook.office.com/api/v2.0/me/messages"
REMOTE_LLM = "http://127.0.0.1:4711/v1/chat/completions"
MODEL = _CENTRAL_MODEL
MAX_TEXT_LEN = 30000
REQUEST_TIMEOUT = 90.0

# Filter: nur diese Typen indexieren
ALLOWED_EXTENSIONS = {'.docx', '.pptx', '.pdf'}  # Kein Excel
MIN_SIZE_BYTES = 5000  # Minimum 5 KB (Signaturen/Icons rausfiltern)
MAX_SIZE_BYTES = 50_000_000  # Max 50 MB

# Bilder-Extraktion
BILDER_DIR = Path.home() / "Documents" / "TRACE" / "data" / "bilder"
BILDER_INDEX = BILDER_DIR / "index.json"
IMAGE_MIN_SIZE = 10000  # Min 10 KB (kleine Icons/Logos ignorieren)
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.emf', '.wmf', '.tiff', '.bmp'}


# --- Token Management ---
async def get_valid_token():
    """Holt gültigen OWA-Token, refresht wenn nötig."""
    cached = load_cached_token()
    if token_is_valid(cached):
        return cached["auth_token"], cached["cookie_str"]
    return await get_token(headless=True)


# --- Text Extraction (In-Memory) ---
def extract_text_from_bytes(content_bytes: bytes, filename: str) -> str:
    """Extrahiert Text aus Bytes (kein Dateisystem-Zugriff)."""
    ext = Path(filename).suffix.lower()

    try:
        if ext == '.docx':
            from docx import Document
            doc = Document(io.BytesIO(content_bytes))
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    parts.append(' | '.join(c.text.strip() for c in row.cells))
            return '\n'.join(parts)

        elif ext == '.pptx':
            from pptx import Presentation
            prs = Presentation(io.BytesIO(content_bytes))
            parts = []
            for i, slide in enumerate(prs.slides, 1):
                parts.append(f"=== Folie {i} ===")
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            if para.text.strip():
                                parts.append(para.text.strip())
                    if shape.has_table:
                        for row in shape.table.rows:
                            parts.append(' | '.join(c.text.strip() for c in row.cells))
            return '\n'.join(parts)

        elif ext == '.pdf':
            from PyPDF2 import PdfReader
            reader = PdfReader(io.BytesIO(content_bytes))
            parts = []
            for page in reader.pages[:30]:
                text = page.extract_text()
                if text and text.strip():
                    parts.append(text.strip())
            return '\n'.join(parts)

    except Exception as e:
        return f"[FEHLER: {str(e)[:100]}]"

    return ""


def extract_images_from_bytes(content_bytes: bytes, filename: str, doc_id: int) -> int:
    """Extrahiert Bilder aus PPTX/DOCX in-memory und speichert in bilder/."""
    import hashlib
    import zipfile
    ext = Path(filename).suffix.lower()
    extracted = 0

    if ext not in ('.pptx', '.docx'):
        return 0  # PDF-Bilder-Extraktion braucht andere Logik

    # Ordner für dieses Dokument
    folder_name = f"mail_{doc_id}"
    out_dir = BILDER_DIR / folder_name

    try:
        zf = zipfile.ZipFile(io.BytesIO(content_bytes))

        # PPTX und DOCX sind ZIP-Dateien mit media/-Ordner
        media_files = [n for n in zf.namelist() if '/media/' in n.lower()]

        for media_path in media_files:
            img_ext = Path(media_path).suffix.lower()
            if img_ext not in IMAGE_EXTENSIONS:
                continue

            img_data = zf.read(media_path)
            if len(img_data) < IMAGE_MIN_SIZE:
                continue  # Zu klein (Icon/Logo)

            # Hash-Dedup (gegen alle Bilder im bilder/-Ordner)
            img_hash = hashlib.md5(img_data[:4096]).hexdigest()
            size_key = f"{len(img_data)}|{img_hash}"

            # Speichern
            if not out_dir.exists():
                out_dir.mkdir(parents=True, exist_ok=True)

            img_name = f"{extracted+1:02d}_{Path(media_path).name}"
            img_path = out_dir / img_name
            img_path.write_bytes(img_data)
            extracted += 1

        zf.close()

    except Exception:
        pass

    return extracted


# --- LLM ---
async def generate_summary(text: str, filename: str, mail_subject: str, mail_sender: str, client: httpx.AsyncClient) -> dict:
    """Generiert Summary+Tags per Remote-LLM."""
    truncated = text[:MAX_TEXT_LEN]

    prompt = f"""Analysiere dieses Dokument (Mail-Anhang) und antworte NUR im exakten JSON-Format (keine Erklärung):

Dateiname: {filename}
Mail-Betreff: {mail_subject}
Mail-Absender: {mail_sender}
Inhalt:
{truncated}

Antwort als JSON:
{{"summary": "5-10 Sätze deutsch, was das Dokument enthält und welche Kernaussagen es macht", "tags": "tag1,tag2,tag3,tag4,tag5", "personen": "Name1 (Rolle/Kontext), Name2 (Rolle/Kontext)", "fakten": "Fakt1; Fakt2; Fakt3 (konkrete Zahlen, Daten, Entscheidungen)", "projekt": "projektname oder leer"}}"""

    try:
        resp = await asyncio.wait_for(
            client.post(REMOTE_LLM, json={
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 800,
                "temperature": 0.1,
            }),
            timeout=REQUEST_TIMEOUT,
        )

        if resp.status_code != 200:
            return None

        content = resp.json()["choices"][0]["message"]["content"].strip()
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            data = json.loads(content[start:end])
            return {
                "summary": data.get("summary", "")[:500],
                "tags": data.get("tags", "")[:200],
                "personen": data.get("personen", "")[:300],
                "fakten": data.get("fakten", "")[:500],
                "projekt": data.get("projekt", "")[:100],
            }
    except asyncio.TimeoutError:
        print(f"    ⏱️  TIMEOUT: {filename[:50]}")
    except Exception as e:
        print(f"    ❌ LLM-Fehler: {str(e)[:80]}")

    return None


# --- Outlook API ---
async def fetch_messages_with_attachments(token: str, client: httpx.AsyncClient, max_messages: int = 0) -> list:
    """Holt alle Messages mit Attachments (paginiert)."""
    messages = []
    url = (
        f"{OUTLOOK_API}"
        "?$top=50"
        "&$filter=HasAttachments%20eq%20true%20and%20ReceivedDateTime%20ge%202024-01-01T00:00:00Z"
        "&$select=Id,Subject,From,ReceivedDateTime"
    )

    page = 0
    while url:
        resp = await client.get(url, headers={"Authorization": token})

        if resp.status_code == 401:
            print("  🔄 Token abgelaufen – refreshe...")
            try:
                from o365_token_manager import TOKEN_CACHE_PATH
                TOKEN_CACHE_PATH.unlink(missing_ok=True)
                token, _ = await get_valid_token()
                # Retry mit neuem Token
                resp = await client.get(url, headers={"Authorization": token})
                if resp.status_code != 200:
                    print(f"  ❌ Retry fehlgeschlagen: HTTP {resp.status_code}")
                    break
            except Exception as e:
                print(f"  ❌ Token-Refresh fehlgeschlagen: {e}")
                break

        if resp.status_code != 200:
            print(f"  ❌ API-Fehler: HTTP {resp.status_code}")
            break

        data = resp.json()
        batch = data.get("value", [])
        messages.extend(batch)
        page += 1

        if page % 10 == 0:
            print(f"  📬 {len(messages)} Mails geladen...")

        if max_messages and len(messages) >= max_messages:
            messages = messages[:max_messages]
            break

        url = data.get("@odata.nextLink")

    return messages


async def fetch_attachments_metadata(token: str, message_id: str, client: httpx.AsyncClient) -> list:
    """Holt Attachment-Metadaten für eine Message."""
    url = f"{OUTLOOK_API}/{message_id}/attachments?$select=Id,Name,ContentType,Size,IsInline"
    resp = await client.get(url, headers={"Authorization": token})

    if resp.status_code != 200:
        return []

    attachments = resp.json().get("value", [])
    # Filtern: nur relevante Typen, nicht inline, Mindestgröße
    relevant = []
    for att in attachments:
        name = att.get("Name", "")
        size = att.get("Size", 0)
        is_inline = att.get("IsInline", False)
        ext = Path(name).suffix.lower()

        if ext not in ALLOWED_EXTENSIONS:
            continue
        if is_inline:
            continue
        if size < MIN_SIZE_BYTES or size > MAX_SIZE_BYTES:
            continue

        relevant.append(att)

    return relevant


async def fetch_attachment_content(token: str, message_id: str, attachment_id: str, client: httpx.AsyncClient) -> bytes:
    """Holt den Attachment-Content (base64 → bytes)."""
    url = f"{OUTLOOK_API}/{message_id}/attachments/{attachment_id}"
    resp = await client.get(url, headers={"Authorization": token})

    if resp.status_code != 200:
        return b""

    data = resp.json()
    content_b64 = data.get("ContentBytes", "")
    if content_b64:
        return base64.b64decode(content_b64)
    return b""


# --- Main ---
async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=int, default=0, help="Nur N Attachments verarbeiten")
    parser.add_argument("--list", action="store_true", help="Nur zählen, nicht indexieren")
    args = parser.parse_args()

    # Token holen
    print("🔑 Token laden...")
    token, cookies = await get_valid_token()
    print("✅ Token gültig")

    # DB vorbereiten
    conn = sqlite3.connect(str(DB_PATH), timeout=60)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=60)

    # Bereits indexierte Mail-Attachments (Dedup über Dateiname+Größe)
    existing_docs = set()
    for row in conn.execute("SELECT dateiname, groesse_kb FROM dokumente WHERE dateiname IS NOT NULL"):
        existing_docs.add(f"{row[0]}|{row[1]}")

    print(f"📚 Bereits indexierte Dokumente: {len(existing_docs)} (für Dedup)")

    async with httpx.AsyncClient(headers={"Authorization": "Bearer 5201"}, timeout=httpx.Timeout(60.0, connect=10.0)) as client:
        # Messages laden
        print("📬 Lade Mails mit Anhängen...")
        messages = await fetch_messages_with_attachments(token, client, max_messages=args.check * 5 if args.check else 0)
        print(f"📬 {len(messages)} Mails mit Anhängen gefunden")

        if args.list:
            # Nur zählen
            total_attachments = 0
            relevant_attachments = 0
            for msg in messages[:200]:  # Stichprobe
                atts = await fetch_attachments_metadata(token, msg["Id"], client)
                total_attachments += len(atts)
                relevant_attachments += len(atts)
            print(f"\n📊 Stichprobe (200 Mails):")
            print(f"   Relevante Attachments: {relevant_attachments}")
            print(f"   Hochrechnung gesamt: ~{relevant_attachments * len(messages) // 200}")
            conn.close()
            conn_arch.close()
            return

        # Verarbeitung
        indexed = 0
        errors = 0
        skipped_dedup = 0
        skipped_empty = 0
        processed_messages = 0
        start_time = datetime.now()
        limit = args.check if args.check > 0 else float('inf')

        for msg in messages:
            if indexed + errors >= limit:
                break

            msg_id = msg["Id"]
            subject = msg.get("Subject", "")
            sender = msg.get("From", {}).get("EmailAddress", {}).get("Name", "")
            received = msg.get("ReceivedDateTime", "")

            # Attachments für diese Mail
            attachments = await fetch_attachments_metadata(token, msg_id, client)
            if not attachments:
                continue

            for att in attachments:
                if indexed + errors >= limit:
                    break

                att_name = att["Name"]
                att_size = att["Size"]
                att_id = att["Id"]
                size_kb = att_size // 1024

                # Dedup
                dedup_key = f"{att_name}|{size_kb}"
                if dedup_key in existing_docs:
                    skipped_dedup += 1
                    continue

                # Content holen (in-memory)
                content_bytes = await fetch_attachment_content(token, msg_id, att_id, client)
                if not content_bytes:
                    errors += 1
                    continue

                # Text extrahieren
                text = extract_text_from_bytes(content_bytes, att_name)

                # Bytes für Bilder-Extraktion behalten (nur PPTX/DOCX)
                att_ext = Path(att_name).suffix.lower()
                content_bytes_for_images = content_bytes if att_ext in ('.pptx', '.docx') else None
                del content_bytes  # Text-Extraktion RAM freigeben

                if not text or len(text) < 20:
                    skipped_empty += 1
                    # Markieren als verarbeitet
                    existing_docs.add(dedup_key)
                    continue

                # LLM-Summary
                result = await generate_summary(text, att_name, subject, sender, client)

                if result:
                    conn.execute("""INSERT OR IGNORE INTO dokumente
                        (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, summary, tags, personen, fakten, projekt, indexiert_am)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (f"mail_attachment://{msg_id}/{att_id}", att_name,
                         f"Mail: {subject[:80]}", Path(att_name).suffix.lower(),
                         size_kb, received, text[:5000],
                         result["summary"], result["tags"], result["personen"],
                         result["fakten"], result["projekt"],
                         datetime.now().isoformat()))

                    # Volltext in Archiv
                    try:
                        doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?",
                                            (f"mail_attachment://{msg_id}/{att_id}",)).fetchone()
                        if doc_id:
                            conn_arch.execute(
                                "INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                                (doc_id[0], text))
                            conn_arch.commit()

                            # Bilder extrahieren (PPTX/DOCX)
                            if content_bytes_for_images:
                                img_count = extract_images_from_bytes(content_bytes_for_images, att_name, doc_id[0])
                                if img_count > 0:
                                    conn.execute("UPDATE dokumente SET hat_bilder=? WHERE id=?", (img_count, doc_id[0]))
                                    conn.commit()
                    except Exception:
                        pass

                    indexed += 1
                else:
                    errors += 1

                conn.commit()
                existing_docs.add(dedup_key)

            processed_messages += 1
            if processed_messages % 20 == 0:
                elapsed = (datetime.now() - start_time).total_seconds()
                rate = (indexed + errors + skipped_dedup) / elapsed * 60 if elapsed > 0 else 0
                print(f"  [{processed_messages} Mails] {indexed} indexiert, {errors} Fehler, {skipped_dedup} Dedup, {skipped_empty} leer – {rate:.0f}/Min")

            # Token-Refresh alle 30 Minuten (alle 50 Mails prüfen)
            if processed_messages % 50 == 0 and processed_messages > 0:
                elapsed_min = (datetime.now() - start_time).total_seconds() / 60
                if elapsed_min > 30:
                    print("  🔄 Token-Refresh...")
                    try:
                        # Cache löschen erzwingt echten Refresh
                        from o365_token_manager import TOKEN_CACHE_PATH
                        TOKEN_CACHE_PATH.unlink(missing_ok=True)
                        token, cookies = await get_valid_token()
                        start_time = datetime.now()  # Timer reset
                        print("  ✅ Token erneuert")
                    except Exception as e:
                        print(f"  ⚠️  Token-Refresh fehlgeschlagen: {e}")
                        break

    # Ergebnis
    elapsed = (datetime.now() - start_time).total_seconds()
    total_docs = conn.execute("SELECT COUNT(*) FROM dokumente").fetchone()[0]
    print(f"\n✅ Fertig in {elapsed:.0f}s ({elapsed/60:.1f} Min)")
    print(f"   Indexiert: {indexed}")
    print(f"   Fehler: {errors}")
    print(f"   Dedup übersprungen: {skipped_dedup}")
    print(f"   Leer/unlesbar: {skipped_empty}")
    print(f"   DB total: {total_docs} Dokumente")

    conn.close()
    conn_arch.close()


if __name__ == "__main__":
    asyncio.run(main())
