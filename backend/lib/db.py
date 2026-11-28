"""Shared Mongo handle.

`db` è SEPARATO PER STUDIO: ogni query sulle collezioni dei dati riceve automaticamente il filtro
`studio_id` dello studio dell'utente collegato (impostato da lib.auth a ogni richiesta), e per il
"collaboratore limitato" anche il filtro sui soli clienti di cui è referente. Senza studio impostato
la query fallisce (fail-closed). `raw_db` è il database senza filtri: solo per utenti, studi,
abbonamenti, inviti e job di sistema.
"""

import logging
import os
from contextvars import ContextVar
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel

load_dotenv(Path(__file__).parent.parent / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
raw_db = client[os.environ["DB_NAME"]]

logger = logging.getLogger(__name__)

STUDIO_FONDATORE = "atena"

# Collezioni con i dati dello studio (filtro studio_id obbligatorio).
SCOPED = {"clienti", "pratiche", "scadenze", "documenti", "referenti", "regole_decadenza", "impostazioni", "attivita",
          "invii_email", "pdf_link", "import_jobs", "promemoria_log", "report_inviati"}
# Per il collaboratore limitato: campo che collega il documento al cliente / alla pratica.
PER_CLIENTE = {"clienti": "id", "pratiche": "cliente_id", "documenti": "cliente_id", "invii_email": "cliente_id",
               "attivita": "cliente_id", "pdf_link": "cliente_id"}
PER_PRATICA = {"scadenze": "pratica_id"}

_studio: ContextVar[Optional[str]] = ContextVar("studio_id", default=None)
_studio_nome: ContextVar[str] = ContextVar("studio_nome", default="")
_visibili: ContextVar[Optional[dict]] = ContextVar("visibili", default=None)  # None = tutti i clienti dello studio


class StudioNonImpostato(RuntimeError):
    pass


def imposta_studio(studio_id: str, nome: str = "", visibili: Optional[dict] = None) -> None:
    """visibili = {"clienti": set(ids), "pratiche": set(ids)} per il collaboratore limitato."""
    _studio.set(studio_id)
    _studio_nome.set(nome)
    _visibili.set(visibili)


def studio_corrente() -> Optional[str]:
    return _studio.get()


def nome_studio() -> str:
    return _studio_nome.get() or "Studio"


def e_fondatore() -> bool:
    """Le integrazioni Google collegate (Gmail, Calendar, Sheets) sono dello studio fondatore."""
    return _studio.get() == STUDIO_FONDATORE


def senza_limite_referente():
    """Context manager: dentro lo studio, ignora il filtro dei clienti visibili (es. controllo doppioni)."""
    class _Ctx:
        def __enter__(self):
            self.tok = _visibili.set(None)

        def __exit__(self, *a):
            _visibili.reset(self.tok)
    return _Ctx()


class ScopedCollection:
    def __init__(self, coll, name: str):
        self._c = coll
        self._name = name

    def _scope(self) -> dict:
        sid = _studio.get()
        if not sid:
            raise StudioNonImpostato(f"accesso a {self._name} senza studio")
        q: dict = {"studio_id": sid}
        vis = _visibili.get()
        if vis is not None:
            if self._name in PER_CLIENTE:
                q[PER_CLIENTE[self._name]] = {"$in": list(vis["clienti"])}
            elif self._name in PER_PRATICA:
                q[PER_PRATICA[self._name]] = {"$in": list(vis["pratiche"])}
        return q

    def _f(self, filt: Optional[dict]) -> dict:
        scope = self._scope()
        filt = dict(filt or {})
        # Il filtro dello studio prevale su quello della richiesta (in $and, così nessuna chiave lo sovrascrive).
        return {"$and": [scope, filt]} if filt else scope

    def find(self, filter=None, *a, **k):
        return self._c.find(self._f(filter), *a, **k)

    async def find_one(self, filter=None, *a, **k):
        return await self._c.find_one(self._f(filter), *a, **k)

    async def count_documents(self, filter=None, *a, **k):
        return await self._c.count_documents(self._f(filter), *a, **k)

    async def distinct(self, key, filter=None, *a, **k):
        return await self._c.distinct(key, self._f(filter), *a, **k)

    async def update_one(self, filter, update, *a, upsert=False, **k):
        if upsert:  # l'eventuale documento nuovo nasce nello studio corrente
            update = {**update, "$setOnInsert": {**update.get("$setOnInsert", {}), "studio_id": self._scope()["studio_id"]}}
        return await self._c.update_one(self._f(filter), update, *a, upsert=upsert, **k)

    async def update_many(self, filter, update, *a, **k):
        return await self._c.update_many(self._f(filter), update, *a, **k)

    async def find_one_and_update(self, filter, update, *a, upsert=False, **k):
        if upsert:
            update = {**update, "$setOnInsert": {**update.get("$setOnInsert", {}), "studio_id": self._scope()["studio_id"]}}
        return await self._c.find_one_and_update(self._f(filter), update, *a, upsert=upsert, **k)

    async def delete_one(self, filter, *a, **k):
        return await self._c.delete_one(self._f(filter), *a, **k)

    async def delete_many(self, filter, *a, **k):
        return await self._c.delete_many(self._f(filter), *a, **k)

    async def insert_one(self, doc, *a, **k):
        doc["studio_id"] = self._scope()["studio_id"]
        return await self._c.insert_one(doc, *a, **k)

    async def insert_many(self, docs, *a, **k):
        sid = self._scope()["studio_id"]
        for d in docs:
            d["studio_id"] = sid
        return await self._c.insert_many(docs, *a, **k)

    def aggregate(self, pipeline, *a, **k):
        for st in pipeline:
            if any(op in st for op in ("$lookup", "$graphLookup", "$unionWith")):
                raise StudioNonImpostato("join non consentita sulle collezioni dello studio")
        return self._c.aggregate([{"$match": self._scope()}, *pipeline], *a, **k)

    def __getattr__(self, name):  # tutto il resto (es. replace_one, bulk_write) è vietato: fail-closed
        raise AttributeError(f"{self._name}.{name} non disponibile sulle collezioni dello studio")


class ScopedDB:
    def __init__(self, raw):
        self._raw = raw

    def __getitem__(self, name):
        return ScopedCollection(self._raw[name], name) if name in SCOPED else self._raw[name]

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]


db = ScopedDB(raw_db)

# One entry per collection: every field a route filters, sorts, or dedupes on. Applied by ensure_indexes() at startup.
INDEXES: dict[str, list[IndexModel]] = {
    "status_checks": [IndexModel([("timestamp", DESCENDING)], name="timestamp_desc")],
    "users": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True),
              IndexModel([("studio_id", ASCENDING)], name="studio")],
    "studi": [IndexModel([("id", ASCENDING)], name="id", unique=True)],
    "inviti": [IndexModel([("email", ASCENDING), ("studio_id", ASCENDING)], name="email_studio", unique=True)],
    "payment_transactions": [IndexModel([("session_id", ASCENDING)], name="session_id", unique=True)],
    "clienti": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("studio_id", ASCENDING), ("ragione_sociale", ASCENDING)], name="studio_ragione"),
        IndexModel([("studio_id", ASCENDING), ("referente_studio", ASCENDING)], name="studio_referente"),
    ],
    "pratiche": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("studio_id", ASCENDING), ("cliente_id", ASCENDING), ("created_at", DESCENDING)], name="studio_cliente_created"),
        IndexModel([("numero_atto", ASCENDING)], name="numero_atto"),
    ],
    "referenti": [IndexModel([("studio_id", ASCENDING), ("nome", ASCENDING)], name="studio_nome", unique=True)],
    "regole_decadenza": [IndexModel([("studio_id", ASCENDING), ("tipo_atto", ASCENDING)], name="studio_tipo_atto", unique=True)],
    "impostazioni": [IndexModel([("studio_id", ASCENDING), ("key", ASCENDING)], name="studio_key")],
    "cron_runs": [IndexModel([("key", ASCENDING)], name="key", unique=True)],
    "promemoria_log": [IndexModel([("studio_id", ASCENDING), ("prova", ASCENDING), ("at", DESCENDING)], name="studio_prova_at")],
    "documenti": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("pratica_id", ASCENDING), ("uploaded_at", DESCENDING)], name="pratica_uploaded"),
    ],
    "scadenze": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("pratica_id", ASCENDING), ("data_scadenza_effettiva", ASCENDING)], name="pratica_data"),
        IndexModel([("studio_id", ASCENDING), ("stato", ASCENDING), ("data_scadenza_effettiva", ASCENDING)], name="studio_stato_data"),
    ],
    "attivita": [IndexModel([("studio_id", ASCENDING), ("at", DESCENDING)], name="studio_at")],
}
VECCHI_INDICI = {"referenti": ["nome"], "regole_decadenza": ["tipo_atto"]}  # unici globali: ora unici per studio


async def migra_studio_fondatore() -> None:
    """Una tantum: i dati esistenti appartengono allo studio fondatore (Atena Consulting srl)."""
    from datetime import datetime, timezone
    await raw_db.studi.update_one({"id": STUDIO_FONDATORE}, {"$setOnInsert": {
        "id": STUDIO_FONDATORE, "nome": "Atena Consulting srl", "stato": "attivo", "gratuito": True,
        "created_at": datetime.now(timezone.utc)}}, upsert=True)
    for name in SCOPED:
        await raw_db[name].update_many({"studio_id": {"$exists": False}}, {"$set": {"studio_id": STUDIO_FONDATORE}})
    await raw_db.users.update_many({"studio_id": {"$exists": False}}, {"$set": {"studio_id": STUDIO_FONDATORE}})
    admins = [e.strip().lower() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if e.strip()]
    if admins:  # titolare della piattaforma: l'admin indicato in ADMIN_EMAIL (già verificato alla prima registrazione)
        await raw_db.users.update_many({"email": {"$in": admins}, "studio_id": STUDIO_FONDATORE, "role": "admin"}, {"$set": {"platform_admin": True}})
    for coll, names in VECCHI_INDICI.items():
        for n in names:
            try:
                await raw_db[coll].drop_index(n)
            except Exception:
                pass


async def ensure_indexes() -> None:
    await migra_studio_fondatore()
    for collection, models in INDEXES.items():
        for model in models:  # one at a time so a bad spec skips only itself
            try:
                await raw_db[collection].create_indexes([model])
            except Exception as exc:  # never block boot on an index; the log line names what to fix
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)
