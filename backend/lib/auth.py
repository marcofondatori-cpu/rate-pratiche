"""Accessi per studio.

Ogni utente appartiene a UNO studio (studio_id sull'utente) con un ruolo dentro quello studio:
  admin                  tutto, compresi utenti, inviti, logo e regole
  collaboratore          vede e modifica tutti i clienti dello studio
  collaboratore_limitato vede e modifica solo i clienti di cui è referente (referente con la sua email)
  consultazione          vede tutto, non modifica nulla (solo richieste di lettura)
  in_attesa              nessun accesso ai dati
Chi si registra senza invito non ha studio: può creare il proprio studio (abbonamento) dall'app.
Il titolare della piattaforma (ADMIN_EMAIL verificata) vede l'elenco degli studi abbonati.
"""

import os

import requests
from fastapi import Depends, HTTPException, Request
from pymongo import ReturnDocument
from starlette.concurrency import run_in_threadpool

from clerk_auth import require_user
from lib.dates import today_iso
from lib.db import imposta_studio, raw_db

# Highest first.
ROLES = ["admin", "collaboratore", "collaboratore_limitato", "consultazione", "in_attesa"]
DEFAULT_ROLE = "in_attesa"
RETIRED_ROLES: dict[str, str] = {}
RANK = {r: len(ROLES) - i for i, r in enumerate(ROLES)}
STAFF = ("admin", "collaboratore", "collaboratore_limitato", "consultazione")
LETTURA = {"GET", "HEAD", "OPTIONS"}

ENV = "live" if os.environ.get("CLERK_PUBLISHABLE_KEY", "").startswith("pk_live_") else "preview"
IN_ENV = {"env": {"$in": [ENV, None]}}


def effective_role(role) -> str:
    role = RETIRED_ROLES.get(role, role)
    return role if role in ROLES else DEFAULT_ROLE


async def move_retired_roles() -> None:
    for old, new in RETIRED_ROLES.items():
        await raw_db.users.update_many({"role": old}, {"$set": {"role": new}})


def _clerk_profile(user_id: str) -> dict:
    """One Clerk lookup on first sign-in: email, name and whether it is a verified platform-owner email."""
    admins = {e.strip().lower() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if e.strip()}
    r = requests.get(
        f"https://api.clerk.com/v1/users/{user_id}", timeout=10,
        headers={"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "emergent-app"},
    )
    r.raise_for_status()
    data = r.json()
    emails = data.get("email_addresses") or []
    primary = next((e for e in emails if e.get("id") == data.get("primary_email_address_id")), emails[0] if emails else {})
    verified = (primary.get("verification") or {}).get("status") == "verified"
    is_admin = any(
        e["email_address"].lower() in admins and (e.get("verification") or {}).get("status") == "verified"
        for e in emails
    )
    name = " ".join(p for p in [data.get("first_name"), data.get("last_name")] if p) or None
    return {"email": primary.get("email_address", ""), "verified": verified, "name": name, "is_admin": is_admin}


async def _accetta_invito(uid: str, email: str) -> None:
    """Invito valido per l'email verificata: l'utente entra nello studio che lo ha invitato, con il ruolo deciso dall'admin."""
    inv = await raw_db.inviti.find_one_and_update(
        {"email": email.lower(), "stato": "inviato"}, {"$set": {"stato": "accettato", "user_id": uid}}, sort=[("creato_at", -1)])
    if inv:
        await raw_db.users.update_one({"user_id": uid}, {"$set": {"studio_id": inv["studio_id"], "role": inv["role"]}})


async def current_member(user: dict = Depends(require_user)) -> dict:
    uid = user["user_id"]
    member = await raw_db.users.find_one({"user_id": uid}, {"_id": 0})
    if member is None or not member.get("email"):
        profile = await run_in_threadpool(_clerk_profile, uid)
        fondatore = profile["is_admin"]
        member = await raw_db.users.find_one_and_update(
            {"user_id": uid},
            {"$setOnInsert": {"user_id": uid, "role": "admin" if fondatore else None,
                              "studio_id": "atena" if fondatore else None},
             "$set": {"email": profile["email"], "name": profile["name"], "platform_admin": fondatore}},
            upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER,
        )
        if not member.get("studio_id") and profile["verified"] and profile["email"]:
            await _accetta_invito(uid, profile["email"])
            member = await raw_db.users.find_one({"user_id": uid}, {"_id": 0})
    elif not member.get("studio_id") and member.get("email"):
        await _accetta_invito(uid, member["email"])  # invito arrivato dopo la registrazione
        member = await raw_db.users.find_one({"user_id": uid}, {"_id": 0})
    if member.get("env") != ENV:
        await raw_db.users.update_one({"user_id": uid}, {"$set": {"env": ENV}})
    studio = await raw_db.studi.find_one({"id": member["studio_id"]}, {"_id": 0}) if member.get("studio_id") else None
    if studio and studio.get("in_prova") and studio.get("stato") == "attivo" and str(studio.get("prova_fino") or "9999") < today_iso():
        # prova gratuita finita senza abbonamento: lo studio si blocca (i dati restano) finché l'admin non paga
        await raw_db.studi.update_one({"id": studio["id"], "in_prova": True}, {"$set": {"stato": "prova_scaduta"}})
        studio["stato"] = "prova_scaduta"
    return {**member, "env": ENV, "role": effective_role(member.get("role")) if studio else None, "studio": studio}


async def _visibili_limitato(member: dict) -> dict:
    """Clienti (e loro pratiche) di cui il collaboratore limitato è referente: referente con la sua stessa email."""
    import re
    sid = member["studio_id"]
    ref = await raw_db.referenti.find_one(
        {"studio_id": sid, "email": {"$regex": f"^{re.escape(member.get('email') or '')}$", "$options": "i"}}, {"_id": 0, "nome": 1})
    if not ref or not member.get("email"):
        return {"clienti": set(), "pratiche": set(), "referente": None}
    clienti = {c["id"] async for c in raw_db.clienti.find({"studio_id": sid, "referente_studio": ref["nome"]}, {"id": 1})}
    pratiche = {p["id"] async for p in raw_db.pratiche.find({"studio_id": sid, "cliente_id": {"$in": list(clienti)}}, {"id": 1})}
    return {"clienti": clienti, "pratiche": pratiche, "referente": ref["nome"]}


async def tenant_member(request: Request, member: dict = Depends(current_member)) -> dict:
    """Utente abilitato di uno studio attivo: imposta lo studio per tutte le query della richiesta."""
    studio = member.get("studio")
    if not studio or member["role"] not in STAFF:
        raise HTTPException(status_code=403, detail="Non autorizzato")
    if studio.get("stato") != "attivo":
        raise HTTPException(status_code=402, detail="Abbonamento dello studio non attivo")
    if member["role"] == "consultazione" and request.method not in LETTURA:
        raise HTTPException(status_code=403, detail="Accesso in sola consultazione: non puoi modificare i dati")
    vis = await _visibili_limitato(member) if member["role"] == "collaboratore_limitato" else None
    imposta_studio(studio["id"], studio.get("nome", ""), vis)
    return {**member, "referente_limitato": vis["referente"] if vis else None}


def require_role(*roles: str):
    async def check(member: dict = Depends(tenant_member)) -> dict:
        if member["role"] not in roles:
            raise HTTPException(status_code=403, detail="Non autorizzato")
        return member
    return check


# Dati dello studio: tutti i ruoli abilitati (la consultazione solo in lettura, il limitato sui suoi clienti).
require_staff = require_role(*STAFF)
# Operazioni sull'intero studio (sincronizzazioni, invii a tutti): esclusi limitato e consultazione.
require_studio_completo = require_role("admin", "collaboratore")


async def require_platform(member: dict = Depends(current_member)) -> dict:
    if not member.get("platform_admin"):
        raise HTTPException(status_code=403, detail="Non autorizzato")
    return member
