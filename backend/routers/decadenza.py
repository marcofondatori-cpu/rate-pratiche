from fastapi import APIRouter, Depends, HTTPException

from lib.auth import require_role, require_staff
from lib.db import db
from lib.decadenza import aggiorna_decadenze, get_regole
from models.schemas import TIPI_ATTO, DecadenzaItem, Pratica, RegolaDecadenza, RegolaDecadenzaIn, SogliaIn

router = APIRouter()


@router.get("/decadenza", response_model=list[DecadenzaItem])
async def list_decadenza(_: dict = Depends(require_staff)):
    return await aggiorna_decadenze()


@router.get("/regole-decadenza", response_model=list[RegolaDecadenza])
async def list_regole(_: dict = Depends(require_staff)):
    return list((await get_regole()).values())


@router.put("/regole-decadenza/{tipo_atto}", response_model=RegolaDecadenza)
async def save_regola(tipo_atto: str, body: RegolaDecadenzaIn, _: dict = Depends(require_role("admin"))):
    if tipo_atto not in TIPI_ATTO:
        raise HTTPException(status_code=404, detail="Tipo atto non valido")
    if body.tipo_regola == "n_rate" and body.soglia_rate < 1:
        raise HTTPException(status_code=422, detail="Indica il numero di rate (almeno 1)")
    await db.regole_decadenza.update_one({"tipo_atto": tipo_atto}, {"$set": {"tipo_atto": tipo_atto, **body.model_dump()}}, upsert=True)
    return RegolaDecadenza(tipo_atto=tipo_atto, **body.model_dump())


@router.patch("/pratiche/{pratica_id}/soglia", response_model=Pratica)
async def set_soglia(pratica_id: str, body: SogliaIn, _: dict = Depends(require_staff)):
    doc = await db.pratiche.find_one_and_update(
        {"id": pratica_id}, {"$set": {"soglia_decadenza": body.soglia_decadenza}}, projection={"_id": 0}, return_document=True
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    return Pratica(**doc)
