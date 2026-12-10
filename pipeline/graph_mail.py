"""
graph_mail.py – Outlook Mail Backend
Kommuniziert mit OWA service.svc und Outlook REST API v2.
Wird von Electron via child_process.execFile aufgerufen.

Befehle:
    python3 graph_mail.py fetch          # Inbox-Mails laden
    python3 graph_mail.py cache          # Gecachte Mails laden
    python3 graph_mail.py body <id_json> # Mail-Body laden
    python3 graph_mail.py move <id_json> <folder>  # Mail verschieben
    python3 graph_mail.py delete <id_json>         # Mail löschen
    python3 graph_mail.py reply <id_json> <reply_json>  # Mail beantworten
"""

import asyncio
import json
import sys
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

# --- Pfade ---
WORKSPACE_DIR = Path.home() / "Einheiten PO Workspace"
WORKSPACE_DIR.mkdir(exist_ok=True)
MAIL_CACHE_PATH = WORKSPACE_DIR / "mail_cache.json"

# --- Ordner-Aliases (deutsch → englisch) ---
_FOLDER_ALIASES = {
    "archiv": "archive",
    "posteingang": "inbox",
    "papierkorb": "deleteditems",
    "gelöscht": "deleteditems",
    "gesendet": "sentitems",
    "entwürfe": "drafts",
    "junk": "junkemail",
    "spam": "junkemail",
    "informationen": "info",
}

# --- OWA API ---
OWA_BASE = "https://outlook.office.com/owa/service.svc"
REST_BASE = "https://outlook.office.com/api/v2.0/me"

PAGE_SIZE = 200


# ============================================================
# Token-Handling
# ============================================================

async def _get_auth() -> Tuple[str, str]:
    """Hole auth_token und cookie_str vom Token-Manager."""
    from o365_token_manager import get_token
    return await get_token(headless=True)


def _owa_headers(auth_token: str, cookie_str: str, action: str) -> Dict[str, str]:
    """Standard-Headers für OWA service.svc Requests."""
    return {
        "Content-Type": "application/json; charset=utf-8",
        "Action": action,
        "Authorization": auth_token,
        "Cookie": cookie_str,
        "X-Req-Source": "Mail",
    }


def _rest_headers(auth_token: str, cookie_str: str) -> Dict[str, str]:
    """Standard-Headers für REST API v2 Requests."""
    return {
        "Content-Type": "application/json",
        "Authorization": auth_token,
        "Cookie": cookie_str,
    }


# ============================================================
# Cache
# ============================================================

def _load_cache() -> Dict[str, Any]:
    """Lade Mail-Cache von Disk."""
    if MAIL_CACHE_PATH.exists():
        try:
            return json.loads(MAIL_CACHE_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, IOError):
            pass
    return {"mails": [], "count": 0, "last_fetch": None}


def _save_cache(data: Dict[str, Any]) -> None:
    """Speichere Mail-Cache auf Disk."""
    MAIL_CACHE_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _merge_with_cache(new_mails: List[Dict], cache: Dict[str, Any]) -> List[Dict]:
    """
    Merge neue Mails mit Cache.
    Behalte KI-Felder aus dem Cache bei Deduplizierung.
    """
    cached_by_id = {}
    for mail in cache.get("mails", []):
        mail_id = mail.get("id", {}).get("Id", "") if isinstance(mail.get("id"), dict) else ""
        if mail_id:
            cached_by_id[mail_id] = mail

    merged = []
    seen_ids = set()

    for mail in new_mails:
        mail_id = mail.get("id", {}).get("Id", "") if isinstance(mail.get("id"), dict) else ""
        if not mail_id or mail_id in seen_ids:
            continue
        seen_ids.add(mail_id)

        # Felder aus Cache übernehmen
        if mail_id in cached_by_id:
            cached = cached_by_id[mail_id]
            for field in [
                "category", "category_reason", "processed", "todo_id",
                "priority_score", "priority_level", "priority_details",
                "confidence", "deadline", "body",
            ]:
                if cached.get(field) and not mail.get(field):
                    mail[field] = cached[field]
            # to/cc nur übernehmen wenn im neuen Mail leer
            if cached.get("to") and not mail.get("to"):
                mail["to"] = cached["to"]
            if cached.get("cc") and not mail.get("cc"):
                mail["cc"] = cached["cc"]

        merged.append(mail)

    # Mails aus Cache die nicht mehr in Inbox sind, nicht behalten
    return merged


# ============================================================
# Mail normalisieren
# ============================================================

def _normalize_mail(item: Dict[str, Any]) -> Dict[str, Any]:
    """Normalisiere OWA Mail-Item in einheitliches Format."""
    # Absender
    sender = item.get("From", {}).get("Mailbox", {})
    from_info = {
        "name": sender.get("Name", ""),
        "email": sender.get("EmailAddress", ""),
    }

    # Empfänger
    to_list = []
    for r in item.get("ToRecipients", []):
        mb = r.get("Mailbox", r)
        to_list.append({"name": mb.get("Name", ""), "email": mb.get("EmailAddress", "")})

    cc_list = []
    for r in item.get("CcRecipients", []):
        mb = r.get("Mailbox", r)
        cc_list.append({"name": mb.get("Name", ""), "email": mb.get("EmailAddress", "")})

    # Datum
    date_str = item.get("DateTimeReceived", item.get("DateTimeSent", ""))

    # Preview
    preview = item.get("Preview", item.get("BodyPreview", ""))
    if len(preview) > 300:
        preview = preview[:300]

    return {
        "id": item.get("ItemId", {}),
        "subject": item.get("Subject", "(kein Betreff)"),
        "from": from_info,
        "to": to_list,
        "cc": cc_list,
        "bcc": [],
        "date": date_str,
        "preview": preview,
        "body": "",
        "has_attachments": item.get("HasAttachments", False),
        "is_read": item.get("IsRead", False),
        "conversation_id": item.get("ConversationId", {}).get("Id", ""),
        "category": None,
        "category_reason": None,
        "processed": False,
        "todo_id": None,
        "priority_score": None,
        "priority_level": None,
        "priority_details": None,
        "deadline": None,
    }


def _normalize_mail_rest(item: Dict[str, Any]) -> Dict[str, Any]:
    """Normalisiere REST API v2 Mail-Item in einheitliches Format."""
    # Absender
    from_data = item.get("From", {}).get("EmailAddress", {})
    from_info = {
        "name": from_data.get("Name", ""),
        "email": from_data.get("Address", ""),
    }

    # Empfänger
    to_list = []
    for r in item.get("ToRecipients", []):
        ea = r.get("EmailAddress", {})
        to_list.append({"name": ea.get("Name", ""), "email": ea.get("Address", "")})

    cc_list = []
    for r in item.get("CcRecipients", []):
        ea = r.get("EmailAddress", {})
        cc_list.append({"name": ea.get("Name", ""), "email": ea.get("Address", "")})

    # Datum
    date_str = item.get("ReceivedDateTime", "")

    # Preview
    preview = item.get("BodyPreview", "")
    if len(preview) > 300:
        preview = preview[:300]

    # ID als OWA-kompatibles Objekt
    item_id = {
        "__type": "ItemId:#Exchange",
        "Id": item.get("Id", ""),
        "ChangeKey": item.get("ChangeKey", ""),
    }

    return {
        "id": item_id,
        "subject": item.get("Subject", "(kein Betreff)"),
        "from": from_info,
        "to": to_list,
        "cc": cc_list,
        "bcc": [],
        "date": date_str,
        "preview": preview,
        "body": "",
        "has_attachments": item.get("HasAttachments", False),
        "is_read": item.get("IsRead", False),
        "conversation_id": item.get("ConversationId", ""),
        "category": None,
        "category_reason": None,
        "processed": False,
        "todo_id": None,
        "priority_score": None,
        "priority_level": None,
        "priority_details": None,
        "deadline": None,
    }


# ============================================================
# Befehle
# ============================================================

async def cmd_fetch() -> Dict[str, Any]:
    """Alle Inbox-Mails laden (mit Paging)."""
    auth_token, cookie_str = await _get_auth()
    headers = _owa_headers(auth_token, cookie_str, "FindItem")

    all_mails = []
    offset = 0

    # Verwende REST API v2 statt OWA FindItem (zuverlässiger)
    rest_headers = _rest_headers(auth_token, cookie_str)

    async with httpx.AsyncClient(timeout=60.0) as client:
        while True:
            url = (
                f"{REST_BASE}/mailfolders/inbox/messages"
                f"?$top={PAGE_SIZE}&$skip={offset}"
                f"&$orderby=ReceivedDateTime desc"
                f"&$select=Id,Subject,From,ToRecipients,CcRecipients,"
                f"ReceivedDateTime,HasAttachments,IsRead,BodyPreview,ConversationId"
            )

            resp = await client.get(url, headers=rest_headers)

            if resp.status_code != 200:
                # Fallback: versuche OWA FindItem
                raise RuntimeError(
                    f"REST API Inbox-Abruf fehlgeschlagen: HTTP {resp.status_code} – {resp.text[:300]}"
                )

            data = resp.json()
            items = data.get("value", [])

            for item in items:
                all_mails.append(_normalize_mail_rest(item))

            # Paging: wenn weniger als PAGE_SIZE zurückkommen, sind wir fertig
            if len(items) < PAGE_SIZE:
                break

            offset += PAGE_SIZE

    # Merge mit Cache
    cache = _load_cache()
    merged = _merge_with_cache(all_mails, cache)

    # Cache speichern
    result = {
        "mails": merged,
        "count": len(merged),
        "last_fetch": datetime.now().isoformat(),
    }
    _save_cache(result)

    return result


async def cmd_cache() -> Dict[str, Any]:
    """Gecachte Mails laden (kein API-Call)."""
    return _load_cache()


async def cmd_body(item_id_json: str) -> Dict[str, Any]:
    """Mail-Body laden via OWA GetItem, mit REST-Fallback."""
    auth_token, cookie_str = await _get_auth()
    item_id = json.loads(item_id_json)

    # Primär: OWA GetItem
    headers = _owa_headers(auth_token, cookie_str, "GetItem")
    payload = {
        "__type": "GetItemJsonRequest:#Exchange",
        "Header": {
            "__type": "JsonRequestHeaders:#Exchange",
            "RequestServerVersion": "Exchange2013",
        },
        "Body": {
            "__type": "GetItemRequest:#Exchange",
            "ItemShape": {
                "__type": "ItemResponseShape:#Exchange",
                "BaseShape": "IdOnly",
                "AdditionalProperties": [
                    {"__type": "PropertyUri:#Exchange", "FieldURI": "ItemBody"},
                    {"__type": "PropertyUri:#Exchange", "FieldURI": "ItemUniqueBody"},
                ],
                "UniqueBodyType": "HTML",
                "BodyType": "HTML",
            },
            "ItemIds": [item_id],
        },
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{OWA_BASE}?action=GetItem&app=Mail&n=1",
            headers=headers,
            json=payload,
        )

        body_html = ""
        if resp.status_code == 200:
            data = resp.json()
            try:
                # WICHTIG: Verschachtelte Struktur!
                msg_items = (
                    data.get("Body", {})
                    .get("ResponseMessages", {})
                    .get("Items", [{}])[0]
                    .get("Items", [{}])[0]
                )
                # UniqueBody bevorzugen
                unique_body = msg_items.get("UniqueBody", {}).get("Value", "")
                full_body = msg_items.get("Body", {}).get("Value", "")
                body_html = unique_body or full_body
            except (IndexError, KeyError, TypeError):
                pass

        # Fallback: REST API v2
        if not body_html:
            encoded_id = urllib.parse.quote(item_id.get("Id", ""), safe="")
            rest_headers = _rest_headers(auth_token, cookie_str)
            rest_headers["Prefer"] = 'outlook.body-content-type="html"'

            resp2 = await client.get(
                f"{REST_BASE}/messages('{encoded_id}')?$select=Body,UniqueBody",
                headers=rest_headers,
            )
            if resp2.status_code == 200:
                rdata = resp2.json()
                body_html = (
                    rdata.get("UniqueBody", {}).get("Content", "")
                    or rdata.get("Body", {}).get("Content", "")
                )

        # Letzter Fallback: Preview aus Cache
        if not body_html:
            cache = _load_cache()
            for mail in cache.get("mails", []):
                if isinstance(mail.get("id"), dict) and mail["id"].get("Id") == item_id.get("Id"):
                    body_html = f"<p>{mail.get('preview', '')}</p>"
                    break

    # Body im Cache aktualisieren
    if body_html:
        cache = _load_cache()
        for mail in cache.get("mails", []):
            if isinstance(mail.get("id"), dict) and mail["id"].get("Id") == item_id.get("Id"):
                mail["body"] = body_html
                break
        _save_cache(cache)

    return {"body": body_html, "id": item_id}


async def cmd_move(item_id_json: str, folder: str) -> Dict[str, Any]:
    """Mail verschieben via REST API v2."""
    auth_token, cookie_str = await _get_auth()
    item_id = json.loads(item_id_json)
    encoded_id = urllib.parse.quote(item_id.get("Id", ""), safe="")

    # Ordner-Alias auflösen
    destination = _FOLDER_ALIASES.get(folder.lower(), folder.lower())

    # Prüfe ob es ein Well-known Folder ist
    well_known = {"inbox", "archive", "deleteditems", "sentitems", "drafts", "junkemail"}
    if destination not in well_known:
        # Benutzerdefinierter Ordner: ID suchen
        destination = await _resolve_folder_id(auth_token, cookie_str, folder)

    headers = _rest_headers(auth_token, cookie_str)

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{REST_BASE}/messages('{encoded_id}')/move",
            headers=headers,
            json={"DestinationId": destination},
        )

        if resp.status_code not in (200, 201):
            raise RuntimeError(
                f"Move fehlgeschlagen: HTTP {resp.status_code} – {resp.text[:200]}"
            )

    # Aus Cache entfernen
    cache = _load_cache()
    cache["mails"] = [
        m for m in cache.get("mails", [])
        if not (isinstance(m.get("id"), dict) and m["id"].get("Id") == item_id.get("Id"))
    ]
    cache["count"] = len(cache["mails"])
    _save_cache(cache)

    return {"status": "moved", "folder": destination, "id": item_id}


async def cmd_delete(item_id_json: str) -> Dict[str, Any]:
    """Mail löschen (= in Papierkorb verschieben via REST API v2)."""
    return await cmd_move(item_id_json, "deleteditems")


async def cmd_reply(item_id_json: str, reply_json: str) -> Dict[str, Any]:
    """Mail beantworten (3-Schritt: CreateReply → UpdateItem → SendItem)."""
    auth_token, cookie_str = await _get_auth()
    item_id = json.loads(item_id_json)
    reply_data = json.loads(reply_json)

    reply_body = reply_data.get("body", "")
    reply_all = reply_data.get("reply_all", False)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Schritt 1: CreateReply / CreateReplyAll
        action = "CreateReplyAll" if reply_all else "CreateReply"
        headers = _owa_headers(auth_token, cookie_str, action)

        create_payload = {
            "__type": f"{action}JsonRequest:#Exchange",
            "Header": {
                "__type": "JsonRequestHeaders:#Exchange",
                "RequestServerVersion": "Exchange2013",
            },
            "Body": {
                "__type": f"{action}Request:#Exchange",
                "ItemId": item_id,
            },
        }

        resp = await client.post(
            f"{OWA_BASE}?action={action}&app=Mail&n=1",
            headers=headers,
            json=create_payload,
        )

        if resp.status_code != 200:
            raise RuntimeError(f"{action} fehlgeschlagen: HTTP {resp.status_code}")

        data = resp.json()
        draft_id = (
            data.get("Body", {})
            .get("ResponseMessages", {})
            .get("Items", [{}])[0]
            .get("Items", [{}])[0]
            .get("ItemId", {})
        )

        if not draft_id.get("Id"):
            raise RuntimeError("Draft-ID konnte nicht extrahiert werden.")

        # Schritt 2: UpdateItem (Body setzen)
        headers2 = _owa_headers(auth_token, cookie_str, "UpdateItem")
        update_payload = {
            "__type": "UpdateItemJsonRequest:#Exchange",
            "Header": {
                "__type": "JsonRequestHeaders:#Exchange",
                "RequestServerVersion": "Exchange2013",
            },
            "Body": {
                "__type": "UpdateItemRequest:#Exchange",
                "ItemChanges": [
                    {
                        "__type": "ItemChange:#Exchange",
                        "ItemId": draft_id,
                        "Updates": [
                            {
                                "__type": "SetItemField:#Exchange",
                                "Path": {
                                    "__type": "PropertyUri:#Exchange",
                                    "FieldURI": "ItemBody",
                                },
                                "Item": {
                                    "__type": "Message:#Exchange",
                                    "NewBodyContent": {
                                        "__type": "BodyContentType:#Exchange",
                                        "BodyType": "HTML",
                                        "Value": reply_body,
                                    },
                                },
                            }
                        ],
                    }
                ],
                "MessageDisposition": "SaveOnly",
            },
        }

        resp2 = await client.post(
            f"{OWA_BASE}?action=UpdateItem&app=Mail&n=1",
            headers=headers2,
            json=update_payload,
        )

        if resp2.status_code != 200:
            raise RuntimeError(f"UpdateItem fehlgeschlagen: HTTP {resp2.status_code}")

        # Schritt 3: SendItem
        headers3 = _owa_headers(auth_token, cookie_str, "SendItem")
        send_payload = {
            "__type": "SendItemJsonRequest:#Exchange",
            "Header": {
                "__type": "JsonRequestHeaders:#Exchange",
                "RequestServerVersion": "Exchange2013",
            },
            "Body": {
                "__type": "SendItemRequest:#Exchange",
                "ItemIds": [draft_id],
                "SavedItemFolderId": {
                    "__type": "DistinguishedFolderId:#Exchange",
                    "Id": "sentitems",
                },
            },
        }

        resp3 = await client.post(
            f"{OWA_BASE}?action=SendItem&app=Mail&n=1",
            headers=headers3,
            json=send_payload,
        )

        if resp3.status_code != 200:
            raise RuntimeError(f"SendItem fehlgeschlagen: HTTP {resp3.status_code}")

    return {"status": "sent", "reply_all": reply_all}


# ============================================================
# Hilfsfunktionen
# ============================================================

async def _resolve_folder_id(auth_token: str, cookie_str: str, folder_name: str) -> str:
    """Finde Folder-ID für benutzerdefinierten Ordner via REST API."""
    headers = _rest_headers(auth_token, cookie_str)

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{REST_BASE}/mailfolders?$top=200",
            headers=headers,
        )

        if resp.status_code != 200:
            raise RuntimeError(f"Ordner-Suche fehlgeschlagen: HTTP {resp.status_code}")

        folders = resp.json().get("value", [])
        folder_lower = folder_name.lower()

        for f in folders:
            if f.get("DisplayName", "").lower() == folder_lower:
                return f["Id"]

    raise RuntimeError(f"Ordner '{folder_name}' nicht gefunden.")


# ============================================================
# CLI Entry Point
# ============================================================

def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Kein Befehl angegeben. Verfügbar: fetch, cache, body, move, delete, reply"}))
        sys.exit(1)

    cmd = sys.argv[1]

    try:
        if cmd == "fetch":
            result = asyncio.run(cmd_fetch())
        elif cmd == "cache":
            result = asyncio.run(cmd_cache())
        elif cmd == "body":
            if len(sys.argv) < 3:
                raise ValueError("body benötigt <item_id_json>")
            result = asyncio.run(cmd_body(sys.argv[2]))
        elif cmd == "move":
            if len(sys.argv) < 4:
                raise ValueError("move benötigt <item_id_json> <folder>")
            result = asyncio.run(cmd_move(sys.argv[2], sys.argv[3]))
        elif cmd == "delete":
            if len(sys.argv) < 3:
                raise ValueError("delete benötigt <item_id_json>")
            result = asyncio.run(cmd_delete(sys.argv[2]))
        elif cmd == "reply":
            if len(sys.argv) < 4:
                raise ValueError("reply benötigt <item_id_json> <reply_json>")
            result = asyncio.run(cmd_reply(sys.argv[2], sys.argv[3]))
        else:
            result = {"error": f"Unbekannter Befehl: {cmd}"}
            print(json.dumps(result))
            sys.exit(1)

        print(json.dumps(result, ensure_ascii=False))

    except Exception as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
