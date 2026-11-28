import asyncio
import base64

from bson import Binary
import logging
import re
from datetime import datetime, timedelta, timezone

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorGridFSBucket

from lib.attivita import registra_pratica
from lib.auth import require_staff
from lib.db import db, raw_db
from lib.estrazione import estrai_atto
from models.schemas import ApplicaPianoIn, Cliente, ConfrontoOut, Documento, ImportazioneOut, ImportJob, Pratica, PraticaDettaglio, Scadenza
from routers.studio import _rows

router = APIRouter()
P = {"_id": 0}
MAX_BYTES = 15 * 1024 * 1024
MIME_OK = {"application/pdf", "image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
EXT_MIME = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
            ".webp": "image/webp", ".heic": "image/heic", ".heif": "image/heif"}


def _bucket() -> AsyncIOMotorGridFSBucket:
    return AsyncIOMotorGridFSBucket(raw_db, bucket_name="documenti")


async def _read_upload(file: UploadFile) -> tuple[bytes, str, str]:
    name = file.filename or "documento"
    ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
    mime = file.content_type if file.content_type in MIME_OK else EXT_MIME.get(ext, "")
    if mime not in MIME_OK:
        raise HTTPException(status_code=415, detail="Formato non supportato: carica un PDF o un'immagine (JPG, PNG, WEBP, HEIC)")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Il file è vuoto")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File troppo grande (massimo 15 MB)")
    return data, mime, name


async def _store(data: bytes, mime: str, name: str, member: dict, **link) -> Documento:
    doc = Documento(filename=name, mime_type=mime, size=len(data), caricato_da=member.get("email"), **link)
    await _bucket().upload_from_stream(doc.id, data, metadata={"documento_id": doc.id, "mime_type": mime})
    await db.documenti.insert_one(doc.model_dump())
    return doc


@router.post("/documenti/importa", response_model=ImportJob, status_code=202)
async def importa_documento(file: UploadFile = File(...), member: dict = Depends(require_staff)):
    """Avvia la lettura AI in background e restituisce subito un job da interrogare.
    I documenti lunghi (es. accoglimenti ADER con 84 rate) richiedono 1-3 minuti: una richiesta sincrona
    veniva interrotta dal proxy della preview/produzione prima della risposta."""
    data, mime, name = await _read_upload(file)
    job = ImportJob(filename=name)
    # Il file resta nel job finché la lettura non finisce: se il server si riavvia la lettura riparte da sola.
    await db.import_jobs.insert_one({**job.model_dump(), "creato_da": member.get("email"), "created_at": datetime.now(timezone.utc),
                                     "data": Binary(data), "mime": mime, "member": {"email": member.get("email")}, "tentativi": 1})
    _avvia(job.id, data, mime, name, member)
    return job


@router.get("/documenti/importa/{job_id}", response_model=ImportJob)
async def stato_import(job_id: str, member: dict = Depends(require_staff)):
    j = await db.import_jobs.find_one({"id": job_id}, {"_id": 0, "data": 0})
    # il collaboratore limitato vede solo gli esiti dei documenti caricati da lui
    if j and member.get("role") == "collaboratore_limitato" and (j.get("creato_da") or "").lower() != (member.get("email") or "").lower():
        j = None
    if not j:
        raise HTTPException(status_code=404, detail="Importazione non trovata")
    if j["stato"] == "in_corso" and job_id not in _RUNNING:
        # lettura interrotta (riavvio del server): la rilancio dal file salvato, al massimo 3 volte
        full = await db.import_jobs.find_one({"id": job_id}, {"_id": 0, "data": 1, "mime": 1, "member": 1, "tentativi": 1})
        if full and full.get("data") is not None and full.get("tentativi", 1) < 3:
            await db.import_jobs.update_one({"id": job_id}, {"$inc": {"tentativi": 1}})
            _avvia(job_id, bytes(full["data"]), full["mime"], j["filename"], full.get("member") or {})
        else:
            await db.import_jobs.update_one({"id": job_id}, {"$set": {"stato": "errore", "errore": "La lettura si è interrotta. Riprova a caricare il documento."}, "$unset": {"data": ""}})
            j["stato"], j["errore"] = "errore", "La lettura si è interrotta. Riprova a caricare il documento."
    return ImportJob(**j)


_TASKS: set = set()
_RUNNING: set[str] = set()


def _avvia(job_id: str, data: bytes, mime: str, name: str, member: dict) -> None:
    _RUNNING.add(job_id)
    task = asyncio.create_task(_esegui_import(job_id, data, mime, name, member))
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)


async def _esegui_import(job_id: str, data: bytes, mime: str, name: str, member: dict) -> None:
    try:
        out = await asyncio.wait_for(_importa(data, mime, name, member), timeout=360)
        await db.import_jobs.update_one({"id": job_id}, {"$set": {"stato": "completato", "risultato": out.model_dump(mode="json")}, "$unset": {"data": ""}})
    except HTTPException as e:
        await db.import_jobs.update_one({"id": job_id}, {"$set": {"stato": "errore", "errore": e.detail}, "$unset": {"data": ""}})
    except asyncio.TimeoutError:
        await db.import_jobs.update_one({"id": job_id}, {"$set": {"stato": "errore", "errore": "La lettura ha impiegato troppo tempo. Riprova."}, "$unset": {"data": ""}})
    except Exception:
        logging.getLogger(__name__).exception("importazione %s fallita", job_id)
        await db.import_jobs.update_one({"id": job_id}, {"$set": {"stato": "errore", "errore": "Errore imprevisto nella lettura del documento. Riprova."}, "$unset": {"data": ""}})
    finally:
        _RUNNING.discard(job_id)


async def _importa(data: bytes, mime: str, name: str, member: dict) -> ImportazioneOut:
    try:
        estrazione = await estrai_atto(mime, base64.b64encode(data).decode())
    except RuntimeError:
        raise HTTPException(status_code=502, detail="Non sono riuscito a leggere il documento. Riprova o inserisci i dati a mano.")
    doc = await _store(data, mime, name, member)
    esistente = None
    cf = estrazione.cliente.codice_fiscale_piva
    if cf:
        c = await db.clienti.find_one({"codice_fiscale_piva": {"$regex": f"^{re.escape(cf)}$", "$options": "i"}}, P)
        esistente = Cliente(**c) if c else None
    duplicata = None
    if estrazione.pratica.numero_atto:
        d = await db.pratiche.find_one({"numero_atto": estrazione.pratica.numero_atto}, {"id": 1})
        duplicata = d["id"] if d else None
    return ImportazioneOut(documento=doc, estrazione=estrazione, cliente_esistente=esistente, pratica_duplicata_id=duplicata)


@router.get("/pratiche/{pratica_id}/documenti", response_model=list[Documento])
async def list_documenti(pratica_id: str, _: dict = Depends(require_staff)):
    return [Documento(**d) for d in await db.documenti.find({"pratica_id": pratica_id}, P).sort("uploaded_at", -1).to_list(200)]


@router.post("/pratiche/{pratica_id}/documenti", response_model=Documento, status_code=201)
async def allega_documento(pratica_id: str, file: UploadFile = File(...), cartella_numero: Optional[str] = Form(None),
                           scadenza_id: Optional[str] = Form(None), member: dict = Depends(require_staff)):
    """Allegato generico, PDF di una cartella del piano (cartella_numero) o ricevuta di una rata (scadenza_id)."""
    p = await db.pratiche.find_one({"id": pratica_id}, P)
    if not p:
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    if cartella_numero and cartella_numero not in {c["numero"] for c in p.get("cartelle", [])}:
        raise HTTPException(status_code=422, detail="Cartella non presente nell'elenco della pratica")
    if scadenza_id and not await db.scadenze.find_one({"id": scadenza_id, "pratica_id": pratica_id}, {"_id": 1}):
        raise HTTPException(status_code=422, detail="Rata non appartenente alla pratica")
    data, mime, name = await _read_upload(file)
    link = {"cartella_numero": cartella_numero, "scadenza_id": scadenza_id}
    if scadenza_id:
        r = await db.scadenze.find_one({"id": scadenza_id}, {"_id": 0, "numero_rata": 1})
        await registra_pratica(member, "ricevuta", f"Ricevuta allegata alla rata {r['numero_rata']} ({name})", pratica_id)
    elif cartella_numero:
        await registra_pratica(member, "documento", f"PDF della cartella {cartella_numero} allegato", pratica_id)
    return await _store(data, mime, name, member, pratica_id=pratica_id, cliente_id=p["cliente_id"], **{k: v for k, v in link.items() if v})


@router.post("/pratiche/{pratica_id}/confronta", response_model=ConfrontoOut)
async def confronta_piano(pratica_id: str, file: UploadFile = File(...), member: dict = Depends(require_staff)):
    """Allega il piano dell'Agenzia alla pratica e ne estrae le rate per il confronto con quelle generate."""
    p = await db.pratiche.find_one({"id": pratica_id}, P)
    if not p:
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    data, mime, name = await _read_upload(file)
    try:
        est = await estrai_atto(mime, base64.b64encode(data).decode())
    except RuntimeError:
        raise HTTPException(status_code=502, detail="Non sono riuscito a leggere il piano. Riprova.")
    doc = await _store(data, mime, name, member, pratica_id=pratica_id, cliente_id=p["cliente_id"])
    avvisi = list(est.avvisi)
    if not est.piano_documento:
        avvisi.insert(0, "Nel documento non ho trovato una tabella di rate con date e importi.")
    return ConfrontoOut(documento=doc, piano_documento=est.piano_documento, avvisi=avvisi)


@router.put("/pratiche/{pratica_id}/piano", response_model=PraticaDettaglio)
async def applica_piano(pratica_id: str, body: ApplicaPianoIn, _: dict = Depends(require_staff)):
    """Sostituisce le rate NON pagate con quelle del piano dell'Agenzia (azione esplicita dell'utente)."""
    p = await db.pratiche.find_one({"id": pratica_id}, P)
    if not p:
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    rate = sorted(body.rate, key=lambda r: r.numero_rata)
    if any(not r.data_scadenza or r.importo is None for r in rate):
        raise HTTPException(status_code=422, detail="Ogni rata deve avere data e importo")
    pagate = {s["numero_rata"] async for s in db.scadenze.find({"pratica_id": pratica_id, "stato": "Pagata"}, {"numero_rata": 1})}
    for r in rate:
        if r.numero_rata in pagate:
            continue
        fields = {"data_scadenza_effettiva": r.data_scadenza, "importo_rata": r.importo,
                  "quota_capitale": r.quota_capitale, "interessi": r.interessi or 0}
        res = await db.scadenze.update_one({"pratica_id": pratica_id, "numero_rata": r.numero_rata}, {"$set": fields})
        if res.matched_count == 0:
            await db.scadenze.insert_one(Scadenza(pratica_id=pratica_id, numero_rata=r.numero_rata, **fields).model_dump())
    ultimo = rate[-1].numero_rata
    # rate non pagate oltre il piano dell'Agenzia: rimosse (filtro stretto, solo su richiesta dell'utente)
    await db.scadenze.delete_many({"pratica_id": pratica_id, "numero_rata": {"$gt": ultimo}, "stato": {"$ne": "Pagata"}})
    tutte = await db.scadenze.find({"pratica_id": pratica_id}, P).sort("numero_rata", 1).to_list(1000)
    await db.pratiche.update_one({"id": pratica_id}, {"$set": {
        "numero_rate": len(tutte), "totale_interessi": round(sum(s.get("interessi") or 0 for s in tutte), 2),
        "piano_da_agenzia": True}})
    p = await db.pratiche.find_one({"id": pratica_id}, P)
    return PraticaDettaglio(pratica=Pratica(**p), scadenze=await _rows(tutte))


@router.get("/documenti/{documento_id}/file")
async def scarica_documento(documento_id: str, _: dict = Depends(require_staff)):
    doc = await db.documenti.find_one({"id": documento_id}, P)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento non trovato")
    stream = await _bucket().open_download_stream_by_name(documento_id)
    data = await stream.read()
    safe = re.sub(r'[^\w.\- ]', "_", doc["filename"])
    return Response(content=data, media_type=doc["mime_type"],
                    headers={"Content-Disposition": f'inline; filename="{safe}"'})
