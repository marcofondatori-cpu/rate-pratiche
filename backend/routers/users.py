import asyncio
import logging
import os
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pymongo import ReturnDocument

from lib.auth import IN_ENV, RANK, ROLES, current_member, effective_role, require_role
from lib.db import STUDIO_FONDATORE, imposta_studio, nome_studio, raw_db
from lib.email import EmailPaused, send_email
from lib.google import ConnectorError, gmail_attivo, gmail_send
from models.schemas import EventoPremio, Invito, InvitoIn, Me, ProcedureIn, RoleIn, SocietaPremio, StudioInfo, UtenteOut, UtentiOut

logger = logging.getLogger(__name__)

router = APIRouter()

ROLE_LABEL = {"admin": "Amministratore", "collaboratore": "Collaboratore", "collaboratore_limitato": "Collaboratore (solo i suoi clienti)",
              "consultazione": "Solo consultazione"}


@router.get("/me", response_model=Me)
async def me(member: dict = Depends(current_member)):
    ref = None
    studio = member.get("studio")
    if member.get("email") and studio:
        r = await raw_db.referenti.find_one({"studio_id": studio["id"], "email": {"$regex": f"^{re.escape(member['email'])}$", "$options": "i"}},
                                            {"_id": 0, "nome": 1})
        ref = (r or {}).get("nome")
    premio = _vede_premio(member)
    return Me(user_id=member["user_id"], email=member.get("email"), name=member.get("name"), role=member.get("role"),
              referente=ref, studio=StudioInfo(**studio) if studio else None, platform_admin=bool(member.get("platform_admin")),
              premio=premio, link_premio=(os.environ.get("PREMIO_URL") or None) if premio else None)


def _vede_premio(m: dict) -> bool:
    """Procedura del Gruppo Valiani: solo nello studio fondatore, per l'admin e per chi l'admin ha abilitato."""
    if (m.get("studio") or {}).get("id") != STUDIO_FONDATORE or m.get("role") not in ("admin", "collaboratore", "collaboratore_limitato", "consultazione"):
        return False
    return m.get("role") == "admin" or bool(m.get("premio"))


PREMIO_DATI = Path(__file__).resolve().parent.parent / "premio_dati"

SOCIETA_PREMIO = [("Bellagio srl", True), ("Pasticciando srl", True), ("Bellagio due srl", True),
                  ("Bellagio tre srl", False), ("Bellagio quattro srl", False)]


@router.get("/premio/societa", response_model=list[SocietaPremio])
async def premio_societa(member: dict = Depends(current_member)):
    """Società del Gruppo Valiani gestite dal premio: riservate a chi è abilitato al premio."""
    if not _vede_premio(member):
        raise HTTPException(status_code=403, detail="Non autorizzato")
    return [SocietaPremio(nome=n, attiva=a) for n, a in SOCIETA_PREMIO]


def _evento(member: dict, tipo: str, file: Optional[str] = None) -> dict:
    return {"at": datetime.now(timezone.utc), "tipo": tipo, "user_id": member["user_id"], "email": member.get("email"),
            "nome": member.get("name"), "file": file}


async def _avvisa_primo_accesso(ev: dict) -> None:
    """Email al titolare (ADMIN_EMAIL) la prima volta che una persona entra nell'area del premio. Mai bloccante."""
    chi = escape(ev.get("nome") or ev.get("email") or "utente")
    quando = ev["at"].astimezone(ZoneInfo("Europe/Rome")).strftime("%d/%m/%Y alle %H:%M")
    html = (f'<div style="font-family:Arial,sans-serif;color:#0F2942;font-size:14px;line-height:1.5">'
            f"<p><b>Primo accesso all'area del premio di produttività</b></p>"
            f"<p>{chi}{(' · ' + escape(ev['email'])) if ev.get('email') else ''} è entrato per la prima volta nell'area del premio "
            f"(Gruppo Valiani) il {quando}.</p>"
            f"<p style='color:#64748B'>Se non l'hai abilitato tu, togli il permesso dalla pagina Utenti.</p></div>")
    for to in [e.strip() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if e.strip()]:
        try:
            await send_email(to=to, subject=f"Premio di produttività · primo accesso di {ev.get('nome') or ev.get('email')}", html=html)
        except Exception:
            logger.exception("avviso primo accesso premio non inviato")


@router.get("/premio/file", response_model=list[str])
async def premio_file(member: dict = Depends(current_member)):
    """Elaborazioni per il futuro programma del premio (es. dipendenti e costo dai cedolini): solo chi vede il premio."""
    if not _vede_premio(member):
        raise HTTPException(status_code=403, detail="Non autorizzato")
    # primo ingresso nell'area: registrato una sola volta per persona (upsert atomico), poi email al titolare
    r = await raw_db.premio_accessi.update_one({"user_id": member["user_id"]},
                                              {"$setOnInsert": {"user_id": member["user_id"], "email": member.get("email"), "at": datetime.now(timezone.utc)}},
                                              upsert=True)
    if r.upserted_id is not None:
        ev = _evento(member, "primo_accesso")
        await raw_db.premio_registro.insert_one(dict(ev))
        asyncio.create_task(_avvisa_primo_accesso(ev))
    return sorted(p.name for p in PREMIO_DATI.iterdir() if p.suffix in (".xlsx", ".pdf", ".zip"))


PREMIO_MIME = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".pdf": "application/pdf", ".zip": "application/zip"}


@router.get("/premio/file/{nome}")
async def premio_file_scarica(nome: str, member: dict = Depends(current_member)):
    if not _vede_premio(member):
        raise HTTPException(status_code=403, detail="Non autorizzato")
    path = PREMIO_DATI / nome
    if "/" in nome or ".." in nome or path.suffix not in PREMIO_MIME or not path.is_file():
        raise HTTPException(status_code=404, detail="File non trovato")
    await raw_db.premio_registro.insert_one(_evento(member, "download", nome))
    return FileResponse(path, filename=nome, media_type=PREMIO_MIME[path.suffix])


@router.get("/premio/registro", response_model=list[EventoPremio])
async def premio_registro(member: dict = Depends(current_member)):
    """Chi è entrato nell'area del premio e chi ha scaricato i file riservati: solo l'admin dello studio fondatore."""
    if (member.get("studio") or {}).get("id") != STUDIO_FONDATORE or member.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Non autorizzato")
    out = []
    async for e in raw_db.premio_registro.find({}, {"_id": 0}).sort("at", -1).limit(500):
        if e["at"].tzinfo is None:  # Mongo restituisce date senza fuso: sono UTC
            e["at"] = e["at"].replace(tzinfo=timezone.utc)
        out.append(EventoPremio(**e))
    return out


def _mine(admin: dict) -> dict:
    return {"studio_id": admin["studio_id"], **IN_ENV}


@router.get("/users", response_model=UtentiOut)
async def list_users(admin: dict = Depends(require_role("admin"))):
    people = await raw_db.users.find(_mine(admin), {"_id": 0}).sort("email", 1).to_list(1000)
    return UtentiOut(
        roles=[r for r in ROLES if RANK[r] <= RANK[admin["role"]]],
        users=[UtenteOut(user_id=p["user_id"], email=p.get("email"), name=p.get("name"),
                         role=effective_role(p.get("role")), premio=bool(p.get("premio"))) for p in people],
    )


@router.patch("/users/{user_id}/role", response_model=UtenteOut)
async def set_role(user_id: str, body: RoleIn, admin: dict = Depends(require_role("admin"))):
    if body.role not in ROLES or RANK[body.role] > RANK[admin["role"]]:
        raise HTTPException(status_code=403, detail="Non autorizzato")
    target = await raw_db.users.find_one({"user_id": user_id, **_mine(admin)}, {"_id": 0})
    if target is None:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    if (effective_role(target.get("role")) == "admin" and body.role != "admin"
            and await raw_db.users.count_documents({"role": "admin", **_mine(admin)}) <= 1):
        raise HTTPException(status_code=409, detail="Deve restare almeno un amministratore")
    await raw_db.users.update_one({"user_id": user_id, "studio_id": admin["studio_id"]}, {"$set": {"role": body.role}})
    return UtenteOut(user_id=user_id, email=target.get("email"), name=target.get("name"), role=body.role)


@router.patch("/users/{user_id}/procedure", response_model=UtenteOut)
async def set_procedure(user_id: str, body: ProcedureIn, admin: dict = Depends(require_role("admin"))):
    if admin["studio_id"] != STUDIO_FONDATORE:
        raise HTTPException(status_code=403, detail="Non autorizzato")
    target = await raw_db.users.find_one_and_update({"user_id": user_id, **_mine(admin)}, {"$set": {"premio": body.premio}},
                                                   projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    if target is None:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    return UtenteOut(user_id=user_id, email=target.get("email"), name=target.get("name"), role=effective_role(target.get("role")), premio=body.premio)


# ---------- Inviti ----------
@router.get("/inviti", response_model=list[Invito])
async def list_inviti(admin: dict = Depends(require_role("admin"))):
    return [Invito(**i) async for i in raw_db.inviti.find({"studio_id": admin["studio_id"]}, {"_id": 0}).sort("creato_at", -1).limit(200)]


@router.post("/inviti", response_model=Invito, status_code=201)
async def crea_invito(body: InvitoIn, admin: dict = Depends(require_role("admin"))):
    email = body.email.lower()
    if RANK[body.role] > RANK[admin["role"]]:
        raise HTTPException(status_code=403, detail="Non autorizzato")
    esistente = await raw_db.users.find_one({"email": {"$regex": f"^{re.escape(email)}$", "$options": "i"}}, {"_id": 0})
    if esistente and esistente.get("studio_id"):
        raise HTTPException(status_code=409, detail="Questa email ha già un accesso a uno studio")
    link = f"{body.origin_url.rstrip('/')}/sign-up"
    studio = nome_studio()
    subject = f"{studio} ti invita allo scadenziario rate fiscali"
    html = (f'<div style="font-family:Arial,sans-serif;color:#0F2942;font-size:14px">'
            f"<p>Ciao,</p><p>{escape(admin.get('name') or admin.get('email') or 'Lo studio')} ti ha invitato a usare lo scadenziario delle rate fiscali di "
            f"<b>{escape(studio)}</b> come <b>{escape(ROLE_LABEL[body.role])}</b>.</p>"
            f"<p>Registrati con questo indirizzo email ({escape(email)}): l'accesso si attiva da solo appena confermi l'email.</p>"
            f'<p style="margin:20px 0"><a href="{escape(link)}" style="background:#0F2942;color:#ffffff;padding:10px 18px;border-radius:6px;text-decoration:none">Registrati</a></p>'
            f'<p style="font-size:12px;color:#64748B">Se non aspettavi questo invito puoi ignorare l\'email.</p></div>')
    try:
        if gmail_attivo():
            await gmail_send(to=email, subject=subject, html=html, reply_to=admin.get("email"))
            con = "gmail"
        else:
            await send_email(to=email, subject=subject, html=html, reply_to=admin.get("email"))
            con = "email"
    except (ConnectorError, EmailPaused):
        raise HTTPException(status_code=503, detail="Invio dell'invito non riuscito: riprova più tardi")
    doc = await raw_db.inviti.find_one_and_update(
        {"email": email, "studio_id": admin["studio_id"]},
        {"$set": {"email": email, "studio_id": admin["studio_id"], "role": body.role, "stato": "inviato",
                  "creato_at": datetime.now(timezone.utc), "creato_da": admin.get("email"), "inviato_con": con}},
        upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    if esistente and not esistente.get("studio_id"):  # già registrato senza studio: entra subito
        await raw_db.inviti.update_one({"email": email, "studio_id": admin["studio_id"]}, {"$set": {"stato": "accettato", "user_id": esistente["user_id"]}})
        await raw_db.users.update_one({"user_id": esistente["user_id"]}, {"$set": {"studio_id": admin["studio_id"], "role": body.role}})
        doc["stato"] = "accettato"
    return Invito(**doc)


@router.delete("/inviti/{email}", response_model=Invito)
async def annulla_invito(email: str, admin: dict = Depends(require_role("admin"))):
    doc = await raw_db.inviti.find_one_and_update({"email": email.lower(), "studio_id": admin["studio_id"], "stato": "inviato"},
                                                  {"$set": {"stato": "annullato"}}, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    if not doc:
        raise HTTPException(status_code=404, detail="Invito non trovato")
    return Invito(**doc)


__all__ = ["router", "imposta_studio"]
