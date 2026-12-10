"""Antwortet auf eine Kalendereinladung (Accept/Decline/Tentative).
Aufruf: python3 respond_invite.py <payload_file.json>

Versucht zuerst den Event-Endpoint, dann den Message-Endpoint.
"""
import json, sys
from pathlib import Path
from datetime import datetime
import httpx

WORKSPACE_DIR = Path.home() / "Einheiten PO Workspace"
TOKEN_CACHE_PATH = WORKSPACE_DIR / "mail_token_cache.json"


def get_auth():
    if not TOKEN_CACHE_PATH.exists():
        print(json.dumps({"error": "Kein Token-Cache vorhanden"}))
        sys.exit(1)
    d = json.loads(TOKEN_CACHE_PATH.read_text())
    ts = datetime.fromisoformat(d.get("timestamp", ""))
    age = datetime.now() - ts
    if age.total_seconds() > 3300:
        print(json.dumps({"error": "Token abgelaufen. Bitte Mails neu laden."}))
        sys.exit(1)
    return d["auth_token"], d.get("cookie_str", "")


if len(sys.argv) < 2:
    print(json.dumps({"error": "Usage: respond_invite.py <payload_file.json>"}))
    sys.exit(1)

payload_file = Path(sys.argv[1])
if not payload_file.exists():
    print(json.dumps({"error": f"Payload-Datei nicht gefunden: {payload_file}"}))
    sys.exit(1)

payload = json.loads(payload_file.read_text(encoding="utf-8"))
item_id = payload.get("item_id", {})
response = payload.get("response", "accept")
comment = payload.get("comment", "")
msg_id = item_id.get("Id", "")

if not msg_id:
    print(json.dumps({"error": "Keine gueltige item_id im Payload"}))
    sys.exit(1)

token, cookies = get_auth()
headers = {
    "Authorization": token,
    "Cookie": cookies,
    "Content-Type": "application/json",
}

action_map = {
    "accept": "accept",
    "decline": "decline",
    "tentative": "tentativelyaccept",
}
action = action_map.get(response, "accept")

body = {}
if comment:
    body["Comment"] = comment

try:
    with httpx.Client(timeout=30.0) as client:
        # Strategie 1: Versuche die Mail als EventMessage zu behandeln
        # Dazu muessen wir erst den zugehoerigen Event finden
        # Schritt 1: Mail lesen um MeetingMessageType zu pruefen
        msg_url = f"https://outlook.office.com/api/v2.0/me/messages/{msg_id}"
        msg_resp = client.get(msg_url, headers=headers)
        
        if msg_resp.status_code == 200:
            msg_data = msg_resp.json()
            odata_type = msg_data.get("@odata.type", "")
            
            # Wenn es ein EventMessage ist, hat es ein Event
            if "EventMessage" in odata_type:
                # Event-ID aus der Nachricht extrahieren
                event_url = f"https://outlook.office.com/api/v2.0/me/messages/{msg_id}?$expand=Event"
                ev_resp = client.get(event_url, headers=headers)
                
                if ev_resp.status_code == 200:
                    ev_data = ev_resp.json()
                    event = ev_data.get("Event", {})
                    event_id = event.get("Id", "")
                    
                    if event_id:
                        # Event direkt annehmen/ablehnen
                        event_action_url = f"https://outlook.office.com/api/v2.0/me/events/{event_id}/{action}"
                        resp = client.post(event_action_url, headers=headers, json=body)
                        
                        if resp.status_code in (200, 202):
                            print(json.dumps({"status": "ok", "action": response, "method": "event"}))
                            sys.exit(0)
        
        # Strategie 2: Reply mit Annahme-Text (Fallback fuer normale Mails)
        # Sende eine Antwort die signalisiert ob angenommen/abgelehnt
        reply_texts = {
            "accept": "Danke, Termin ist angenommen.",
            "decline": "Leider kann ich zu dem Zeitpunkt nicht teilnehmen.",
            "tentative": "Ich habe den Termin vorläufig angenommen und melde mich noch.",
        }
        
        reply_url = f"https://outlook.office.com/api/v2.0/me/messages/{msg_id}/reply"
        reply_body = {"Comment": reply_texts.get(response, "")}
        resp = client.post(reply_url, headers=headers, json=reply_body)
        
        if resp.status_code in (200, 202):
            print(json.dumps({"status": "ok", "action": response, "method": "reply"}))
        else:
            print(json.dumps({
                "error": f"HTTP {resp.status_code}",
                "detail": resp.text[:300]
            }))
            sys.exit(1)

except Exception as e:
    print(json.dumps({"error": str(e)}))
    sys.exit(1)
