import asyncio
import hmac
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

from lib.auth import require_role, require_staff
from lib.dates import today_iso
from lib.db import db
from lib.promemoria import esegui_promemoria
from lib.google import CAL_NOME, calendar_attivo, sincronizza_calendario
from models.schemas import EsitoPromemoria, Referente, ReferenteIn, StatoCalendario

router = APIRouter()
logger = logging.getLogger(__name__)
_tasks: set[asyncio.Task] = set()


def _bg(coro) -> None:
    t = asyncio.create_task(coro)
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)


# ---------- Referenti ----------
@router.get("/referenti", response_model=list[Referente])
async def list_referenti_email(_: dict = Depends(require_staff)):
    saved = {r["nome"]: r for r in await db.referenti.find({}, {"_id": 0}).to_list(500)}
    nomi = {n for n in await db.clienti.distinct("referente_studio") if n} | set(saved)
    out = []
    for n in sorted(nomi, key=str.lower):
        r = saved.get(n, {})
        out.append(Referente(nome=n, email=r.get("email"), clienti=await db.clienti.count_documents({"referente_studio": n})))
    return out


@router.put("/referenti", response_model=Referente)
async def save_referente(body: ReferenteIn, _: dict = Depends(require_role("admin"))):
    nome = body.nome.strip()
    if not nome:
        raise HTTPException(status_code=422, detail="Nome obbligatorio")
    email = (str(body.email).strip().lower() if body.email else None)
    await db.referenti.update_one({"nome": nome}, {"$set": {"nome": nome, "email": email},
                                                   "$setOnInsert": {"id": str(uuid.uuid4())}}, upsert=True)
    return Referente(nome=nome, email=email, clienti=await db.clienti.count_documents({"referente_studio": nome}))


# ---------- Promemoria ----------
@router.post("/promemoria/prova", response_model=EsitoPromemoria)
async def promemoria_prova(admin: dict = Depends(require_role("admin"))):
    """Invia SOLO all'admin che clicca il riepilogo di oggi, per vedere come arriva l'email."""
    if not admin.get("email"):
        raise HTTPException(status_code=400, detail="Il tuo account non ha un'email")
    return EsitoPromemoria(**await esegui_promemoria(solo_a=admin["email"]))


@router.get("/promemoria/ultimo", response_model=Optional[EsitoPromemoria])
async def promemoria_ultimo(_: dict = Depends(require_role("admin"))):
    doc = await db.promemoria_log.find_one({"prova": False}, {"_id": 0}, sort=[("at", -1)])
    return EsitoPromemoria(**doc) if doc else None


class _Envelope(BaseModel):
    run_id: Optional[str] = None


async def _run_daily(day: str) -> None:
    try:
        await esegui_promemoria()
    except Exception:
        logger.exception("promemoria %s fallito", day)
        # libera la chiave del giorno (senza cancellare nulla) per permettere un nuovo tentativo
        await db.cron_runs.update_one({"key": f"promemoria-{day}"}, {"$set": {"key": f"promemoria-{day}-fallito-{uuid.uuid4()}"}})


@router.post("/cron/promemoria", status_code=202)
async def cron_promemoria(request: Request):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
    auth = request.headers.get("authorization", "")
    token = auth[7:] if auth.lower().startswith("bearer ") else ""
    if not secret or not token or not hmac.compare_digest(token.encode(), secret.encode()):
        return JSONResponse(status_code=401, content={"detail": "unauthorized"})
    try:
        env = _Envelope(**(await request.json()))
    except Exception:
        return JSONResponse(status_code=400, content={"detail": "invalid body"})
    run_id = request.headers.get("x-webhook-id") or env.run_id or str(uuid.uuid4())
    day = today_iso()
    try:  # idempotenza: un solo invio al giorno, qualunque sia il numero di consegne
        await db.cron_runs.insert_one({"key": f"promemoria-{day}", "run_id": run_id, "at": datetime.now(timezone.utc)})
    except DuplicateKeyError:
        return {"status": "duplicate"}
    _bg(_run_daily(day))
    return {"status": "accepted"}


# ---------- Google Calendar ----------
@router.get("/calendario/google", response_model=StatoCalendario)
async def stato_calendario(_: dict = Depends(require_staff)):
    cfg = await db.impostazioni.find_one({"key": "gcal"}, {"_id": 0}) or {}
    u = cfg.get("ultima_sync") or {}
    return StatoCalendario(collegato=calendar_attivo(), calendario=CAL_NOME, in_corso=bool(_sync_in_corso),
                           ultima_sync=u.get("at"), creati=u.get("creati", 0), aggiornati=u.get("aggiornati", 0), errori=u.get("errori", 0))


_sync_in_corso: set = set()


async def _sync_bg() -> None:
    _sync_in_corso.add(1)
    try:
        await sincronizza_calendario()
    except Exception:
        logger.exception("sincronizzazione Google Calendar fallita")
    finally:
        _sync_in_corso.clear()


@router.post("/calendario/google/sincronizza", response_model=StatoCalendario, status_code=202)
async def avvia_sync_calendario(member: dict = Depends(require_staff)):
    if not calendar_attivo():
        raise HTTPException(status_code=409, detail="Google Calendar non collegato")
    if not _sync_in_corso:
        _bg(_sync_bg())
    _sync_in_corso.add(1)
    return await stato_calendario(member)
