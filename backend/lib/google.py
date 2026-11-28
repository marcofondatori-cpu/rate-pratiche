"""Account Google dello studio collegati via Emergent connectors: Gmail (invio ai clienti) e Google Calendar (rate).

Il token resta in memoria nel backend; mai nel browser, nei file o nei log."""

import base64
import hashlib
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from typing import Optional

import httpx

from lib.db import db

logger = logging.getLogger(__name__)
CONNECTORS_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
_tokens: dict[str, tuple[str, float]] = {}
_profile: dict[str, str] = {}


class ConnectorError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _expiry(expires_at: Optional[str]) -> float:
    try:
        return datetime.fromisoformat(expires_at.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return time.time() + 300


async def provider_token(connection_id: str, fresh: bool = False) -> str:
    token, expires = _tokens.get(connection_id, ("", 0.0))
    if token and not fresh and time.time() < expires - 60:
        return token
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(CONNECTORS_BASE.rstrip("/") + "/connectors/v2/access-token",
                              headers={"Authorization": f"Bearer {os.environ['EMERGENT_LLM_KEY']}"},
                              json={"connection_id": connection_id})
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200:
        raise ConnectorError(body.get("code", "provider_error"), body.get("message", r.text[:200]))
    _tokens[connection_id] = (body["access_token"], _expiry(body.get("expires_at")))
    return body["access_token"]


async def call_provider(connection_id: str, method: str, url: str, **kwargs) -> httpx.Response:
    r = None
    for fresh in (False, True):
        token = await provider_token(connection_id, fresh=fresh)
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.request(method, url, headers={"Authorization": f"Bearer {token}"}, **kwargs)
        if r.status_code != 401:
            return r
    return r


# ---------- Gmail ----------
def gmail_attivo() -> bool:
    return bool(os.environ.get("GMAIL_CONNECTION_ID"))


async def gmail_indirizzo() -> str:
    cid = os.environ["GMAIL_CONNECTION_ID"]
    if cid not in _profile:
        r = await call_provider(cid, "GET", "https://gmail.googleapis.com/gmail/v1/users/me/profile")
        if r.status_code != 200:
            raise ConnectorError("provider_error", f"Gmail profile {r.status_code}")
        _profile[cid] = r.json()["emailAddress"]
    return _profile[cid]


async def gmail_send(*, to: str, subject: str, html: str, reply_to: Optional[str] = None,
                     attachments: Optional[list[tuple[str, bytes, str]]] = None) -> str:
    """Invia dal Gmail dello studio. attachments: [(nome, bytes, mime)]. Ritorna l'id del messaggio."""
    cid = os.environ["GMAIL_CONNECTION_ID"]
    msg = EmailMessage()
    msg["From"] = formataddr((os.environ.get("EMAIL_FROM_NAME", ""), await gmail_indirizzo()))
    msg["To"] = to
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content("Questo messaggio è in formato HTML.")
    msg.add_alternative(html, subtype="html")
    for name, data, mime in attachments or []:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode().rstrip("=")
    r = await call_provider(cid, "POST", "https://gmail.googleapis.com/gmail/v1/users/me/messages/send", json={"raw": raw})
    if r.status_code >= 300:
        logger.warning("gmail send %s: %s", r.status_code, r.text[:300])
        raise ConnectorError("provider_error", f"Gmail ha rifiutato l'invio ({r.status_code})")
    return r.json().get("id", "")


# ---------- Google Calendar ----------
CAL_API = "https://www.googleapis.com/calendar/v3"
CAL_NOME = "Rate clienti · Atena Consulting"


def calendar_attivo() -> bool:
    return bool(os.environ.get("GCAL_CONNECTION_ID"))


async def _calendar_id(cid: str) -> str:
    """Calendario dedicato (creato una volta): l'utente può nasconderlo o cambiarne il colore in Google."""
    cfg = await db.impostazioni.find_one({"key": "gcal", "connection_id": cid})
    if cfg:
        r = await call_provider(cid, "GET", f"{CAL_API}/calendars/{cfg['calendar_id']}")
        if r.status_code == 200:
            return cfg["calendar_id"]
    r = await call_provider(cid, "POST", f"{CAL_API}/calendars", json={"summary": CAL_NOME, "timeZone": os.environ.get("APP_TZ", "Europe/Rome")})
    if r.status_code >= 300:
        raise ConnectorError("provider_error", f"Creazione calendario non riuscita ({r.status_code})")
    cal_id = r.json()["id"]
    await db.impostazioni.update_one({"key": "gcal"}, {"$set": {"connection_id": cid, "calendar_id": cal_id}}, upsert=True)
    await db.scadenze.update_many({}, {"$set": {"gcal_event_id": None, "gcal_hash": None}})  # nuovo calendario: ricrea gli eventi
    return cal_id


def _eur(v: float) -> str:
    return "€ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


async def sincronizza_calendario() -> dict:
    """Crea/aggiorna un evento di un giorno per ogni rata (pratiche non chiuse). Rate pagate → titolo "✓ PAGATA"."""
    cid = os.environ["GCAL_CONNECTION_ID"]
    cal = await _calendar_id(cid)
    app_url = os.environ.get("APP_URL", "").rstrip("/")
    pratiche = {p["id"]: p async for p in db.pratiche.find({}, {"_id": 0})}
    clienti = {c["id"]: c async for c in db.clienti.find({}, {"_id": 0})}
    creati = aggiornati = errori = 0
    async for s in db.scadenze.find({}, {"_id": 0}):
        p = pratiche.get(s["pratica_id"])
        c = clienti.get(p["cliente_id"]) if p else None
        if not p or not c:
            continue
        pagata = s["stato"] == "Pagata"
        if not s.get("gcal_event_id") and (pagata or p["stato_pratica"] in ("Completata", "Annullata")):
            continue  # niente eventi nuovi per rate già chiuse
        titolo = f"{'✓ PAGATA · ' if pagata else ''}{c['ragione_sociale']} · rata {s['numero_rata']}/{p['numero_rate']} · {_eur(s['importo_rata'])}"
        desc = (f"{p['tipo_atto']} n. {p['numero_atto']} ({p['ente']})\nCliente: {c['ragione_sociale']}\n"
                f"Importo rata: {_eur(s['importo_rata'])}\nReferente: {c.get('referente_studio') or '—'}\n"
                + (f"Pagata il {s.get('data_pagamento')}\n" if pagata else "") + (f"\n{app_url}/clienti/{c['id']}" if app_url else ""))
        giorno = s["data_scadenza_effettiva"]
        body = {"summary": titolo, "description": desc, "start": {"date": giorno},
                "end": {"date": (date.fromisoformat(giorno) + timedelta(days=1)).isoformat()},
                "colorId": "10" if pagata else "11", "transparency": "transparent"}
        h = hashlib.sha1(repr(sorted(body.items())).encode()).hexdigest()
        if s.get("gcal_hash") == h and s.get("gcal_event_id"):
            continue
        if s.get("gcal_event_id"):
            r = await call_provider(cid, "PATCH", f"{CAL_API}/calendars/{cal}/events/{s['gcal_event_id']}", json=body)
            if r.status_code in (404, 410):
                r = await call_provider(cid, "POST", f"{CAL_API}/calendars/{cal}/events", json=body)
                creati += r.status_code < 300
            else:
                aggiornati += r.status_code < 300
        else:
            r = await call_provider(cid, "POST", f"{CAL_API}/calendars/{cal}/events", json=body)
            creati += r.status_code < 300
        if r.status_code >= 300:
            errori += 1
            logger.warning("calendar %s: %s", r.status_code, r.text[:200])
            continue
        await db.scadenze.update_one({"id": s["id"]}, {"$set": {"gcal_event_id": r.json()["id"], "gcal_hash": h}})
    esito = {"at": datetime.now(timezone.utc), "creati": creati, "aggiornati": aggiornati, "errori": errori, "calendario": CAL_NOME}
    await db.impostazioni.update_one({"key": "gcal"}, {"$set": {"ultima_sync": esito}})
    return esito
