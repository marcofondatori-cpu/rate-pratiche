from typing import Optional

from fastapi import APIRouter, Depends, Query

from lib.auth import require_staff
from lib.db import db
from models.schemas import Attivita

router = APIRouter(dependencies=[Depends(require_staff)])


@router.get("/attivita", response_model=list[Attivita])
async def list_attivita(cliente_id: Optional[str] = None, utente: Optional[str] = None, limit: int = Query(200, ge=1, le=1000)):
    q: dict = {}
    if cliente_id:
        q["cliente_id"] = cliente_id
    if utente:
        q["utente"] = utente
    righe = await db.attivita.find(q, {"_id": 0}).sort("at", -1).to_list(limit)
    nomi = {c["id"]: c["ragione_sociale"] async for c in db.clienti.find(
        {"id": {"$in": list({r["cliente_id"] for r in righe if r.get("cliente_id")})}}, {"_id": 0, "id": 1, "ragione_sociale": 1})}
    return [Attivita(**r, ragione_sociale=nomi.get(r.get("cliente_id"))) for r in righe]


@router.get("/attivita/utenti", response_model=list[str])
async def utenti_attivita():
    return sorted(u for u in await db.attivita.distinct("utente") if u)
