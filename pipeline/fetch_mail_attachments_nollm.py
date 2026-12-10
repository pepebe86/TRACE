"""
Mail-Attachments fetchen OHNE LLM (für täglichen Cron)
======================================================
Holt Attachments der letzten 3 Tage, extrahiert Text + Bilder.
Summary/Tags werden NICHT generiert (braucht LLM) – das macht tag_untagged_docs.py separat.

Schnell (~2 Min), braucht nur OWA-Token, kein LLM.
"""
import asyncio
import base64
import io
import json
import sqlite3
import zipfile
import hashlib
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import sys

sys.path.insert(0, str(Path(__file__).parent))
from o365_token_manager import get_token, load_cached_token, token_is_valid

DB_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext.db"
ARCHIV_PATH = Path.home() / "Documents" / "TRACE" / "data" / "kontext_archiv.db"
BILDER_DIR = Path.home() / "Documents" / "TRACE" / "data" / "bilder"
OUTLOOK_API = "https://outlook.office.com/api/v2.0/me/messages"

ALLOWED_EXTENSIONS = {'.docx', '.pptx', '.pdf'}
MIN_SIZE_BYTES = 5000
IMAGE_MIN_SIZE = 10000
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.emf', '.wmf', '.tiff', '.bmp'}


def extract_text_from_bytes(content_bytes: bytes, filename: str) -> str:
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
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            if para.text.strip():
                                parts.append(para.text.strip())
            return '\n'.join(parts)
        elif ext == '.pdf':
            from PyPDF2 import PdfReader
            reader = PdfReader(io.BytesIO(content_bytes))
            parts = [page.extract_text() or "" for page in reader.pages[:30]]
            return '\n'.join(p for p in parts if p.strip())
    except Exception:
        pass
    return ""


def extract_images(content_bytes: bytes, filename: str, doc_id: int) -> int:
    ext = Path(filename).suffix.lower()
    if ext not in ('.pptx', '.docx'):
        return 0
    extracted = 0
    out_dir = BILDER_DIR / f"mail_{doc_id}"
    try:
        zf = zipfile.ZipFile(io.BytesIO(content_bytes))
        for media_path in zf.namelist():
            if '/media/' not in media_path.lower():
                continue
            img_ext = Path(media_path).suffix.lower()
            if img_ext not in IMAGE_EXTENSIONS:
                continue
            img_data = zf.read(media_path)
            if len(img_data) < IMAGE_MIN_SIZE:
                continue
            if not out_dir.exists():
                out_dir.mkdir(parents=True, exist_ok=True)
            img_name = f"{extracted+1:02d}_{Path(media_path).name}"
            (out_dir / img_name).write_bytes(img_data)
            extracted += 1
        zf.close()
    except Exception:
        pass
    return extracted


async def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--since", default=None, help="ISO datetime, z.B. 2026-08-10T00:00:00Z")
    args = parser.parse_args()

    # Token
    cached = load_cached_token()
    if not token_is_valid(cached):
        token, _ = await get_token(headless=True)
    else:
        token = cached["auth_token"]

    # Zeitraum
    if args.since:
        since = args.since
    else:
        since = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%dT00:00:00Z")
    
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn_arch = sqlite3.connect(str(ARCHIV_PATH), timeout=10)

    # Dedup
    existing = set(f"{r[0]}|{r[1]}" for r in conn.execute("SELECT dateiname, groesse_kb FROM dokumente WHERE dateiname IS NOT NULL").fetchall())

    async with httpx.AsyncClient(timeout=60.0) as client:
        # Mails mit Attachments der letzten 3 Tage
        url = (
            f"{OUTLOOK_API}"
            f"?$top=50"
            f"&$filter=HasAttachments%20eq%20true%20and%20ReceivedDateTime%20ge%20{since}"
            f"&$select=Id,Subject,From,ReceivedDateTime"
        )

        messages = []
        while url:
            resp = await client.get(url, headers={"Authorization": token})
            if resp.status_code != 200:
                break
            data = resp.json()
            messages.extend(data.get("value", []))
            url = data.get("@odata.nextLink")

        print(f"  {len(messages)} Mails mit Anhängen (letzte 3 Tage)")

        indexed = 0
        for msg in messages:
            msg_id = msg["Id"]
            subject = msg.get("Subject", "")
            received = msg.get("ReceivedDateTime", "")

            # Attachments Metadata
            att_resp = await client.get(
                f"{OUTLOOK_API}/{msg_id}/attachments?$select=Id,Name,ContentType,Size,IsInline",
                headers={"Authorization": token})
            if att_resp.status_code != 200:
                continue

            for att in att_resp.json().get("value", []):
                att_name = att.get("Name", "")
                att_size = att.get("Size", 0)
                ext = Path(att_name).suffix.lower()
                
                if ext not in ALLOWED_EXTENSIONS:
                    continue
                if att.get("IsInline", False) or att_size < MIN_SIZE_BYTES:
                    continue

                # Dedup
                size_kb = att_size // 1024
                if f"{att_name}|{size_kb}" in existing:
                    continue

                # Content holen
                content_resp = await client.get(
                    f"{OUTLOOK_API}/{msg_id}/attachments/{att['Id']}",
                    headers={"Authorization": token})
                if content_resp.status_code != 200:
                    continue

                content_b64 = content_resp.json().get("ContentBytes", "")
                if not content_b64:
                    continue
                content_bytes = base64.b64decode(content_b64)

                # Text extrahieren
                text = extract_text_from_bytes(content_bytes, att_name)

                # In DB speichern (OHNE Summary – wird später per LLM ergänzt)
                pfad = f"mail_attachment://{msg_id}/{att['Id']}"
                conn.execute("""INSERT OR IGNORE INTO dokumente
                    (pfad, dateiname, ordner, typ, groesse_kb, geaendert, rohtext, indexiert_am)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (pfad, att_name, f"Mail: {subject[:80]}", ext, size_kb, received,
                     text[:5000], datetime.now().isoformat()))
                conn.commit()

                # Volltext in Archiv
                doc_id = conn.execute("SELECT id FROM dokumente WHERE pfad=?", (pfad,)).fetchone()
                if doc_id and text:
                    conn_arch.execute("INSERT OR IGNORE INTO dokumente_volltext (dokument_id, volltext) VALUES (?,?)",
                                    (doc_id[0], text))
                    conn_arch.commit()

                    # Bilder extrahieren
                    extract_images(content_bytes, att_name, doc_id[0])

                existing.add(f"{att_name}|{size_kb}")
                indexed += 1

    print(f"  {indexed} neue Attachments extrahiert (ohne LLM-Tagging)")
    conn.close()
    conn_arch.close()


if __name__ == "__main__":
    asyncio.run(main())
