import base64
import re

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorGridFSBucket

from lib.auth import require_staff
from lib.db import db
from lib.estrazione import estrai_atto
from models.schemas import Cliente, Documento, ImportazioneOut

router = APIRouter()
P = {"_id": 0}
MAX_BYTES = 15 * 1024 * 1024
MIME_OK = {"application/pdf", "image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
EXT_MIME = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
            ".webp": "image/webp", ".heic": "image/heic", ".heif": "image/heif"}


def _bucket() -> AsyncIOMotorGridFSBucket:
    return AsyncIOMotorGridFSBucket(db, bucket_name="documenti")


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


@router.post("/documenti/importa", response_model=ImportazioneOut)
async def importa_documento(file: UploadFile = File(...), member: dict = Depends(require_staff)):
    """Salva il file e lo fa leggere all'AI. Nulla viene creato: il frontend mostra i dati per la revisione."""
    data, mime, name = await _read_upload(file)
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
async def allega_documento(pratica_id: str, file: UploadFile = File(...), member: dict = Depends(require_staff)):
    p = await db.pratiche.find_one({"id": pratica_id}, P)
    if not p:
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    data, mime, name = await _read_upload(file)
    return await _store(data, mime, name, member, pratica_id=pratica_id, cliente_id=p["cliente_id"])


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
