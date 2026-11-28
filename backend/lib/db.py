"""Shared Mongo handle — import `client`/`db` from here (server.py, routers, seed.py)."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel

load_dotenv(Path(__file__).parent.parent / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

logger = logging.getLogger(__name__)

# One entry per collection: every field a route filters, sorts, or dedupes on. Applied by ensure_indexes() at startup.
INDEXES: dict[str, list[IndexModel]] = {
    "status_checks": [IndexModel([("timestamp", DESCENDING)], name="timestamp_desc")],
    "users": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True)],
    "clienti": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("ragione_sociale", ASCENDING)], name="ragione_sociale"),
        IndexModel([("referente_studio", ASCENDING)], name="referente"),
    ],
    "pratiche": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("cliente_id", ASCENDING), ("created_at", DESCENDING)], name="cliente_created"),
        IndexModel([("numero_atto", ASCENDING)], name="numero_atto"),
    ],
    "referenti": [IndexModel([("nome", ASCENDING)], name="nome", unique=True)],
    "regole_decadenza": [IndexModel([("tipo_atto", ASCENDING)], name="tipo_atto", unique=True)],
    "cron_runs": [IndexModel([("key", ASCENDING)], name="key", unique=True)],
    "promemoria_log": [IndexModel([("prova", ASCENDING), ("at", DESCENDING)], name="prova_at")],
    "documenti": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("pratica_id", ASCENDING), ("uploaded_at", DESCENDING)], name="pratica_uploaded"),
    ],
    "scadenze": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("pratica_id", ASCENDING), ("data_scadenza_effettiva", ASCENDING)], name="pratica_data"),
        IndexModel([("stato", ASCENDING), ("data_scadenza_effettiva", ASCENDING)], name="stato_data"),
    ],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:  # one at a time so a bad spec skips only itself
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:  # never block boot on an index; the log line names what to fix
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)
