import asyncio
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, APIRouter
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import logging
from pathlib import Path


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
from lib.db import client, ensure_indexes  # noqa: E402

try:  # launched as `backend.server` (the default)
    from backend.clerk_auth import clerk_router
except ModuleNotFoundError:  # launched from inside backend/ as `server`
    from clerk_auth import clerk_router  # noqa: E402

from lib.auth import move_retired_roles  # noqa: E402
from routers import attivita, decadenza, documenti, esporta, studi, promemoria, stampa, studio, users  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.index_task = asyncio.create_task(ensure_indexes())  # background: a big index build must not block boot
    await move_retired_roles()
    yield
    app.state.index_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()


app = FastAPI(lifespan=lifespan)

api_router = APIRouter(prefix="/api")


@api_router.get("/")
async def root():
    return {"message": "Scadenziario Studio API"}


api_router.include_router(users.router)
api_router.include_router(studio.router)
api_router.include_router(documenti.router)
api_router.include_router(promemoria.router)
api_router.include_router(decadenza.router)
api_router.include_router(stampa.router)
api_router.include_router(attivita.router)
api_router.include_router(studi.router)
api_router.include_router(esporta.router)

app.include_router(clerk_router)  # /api/clerk/config and /api/__clerk/*
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    # L'accesso usa il token Bearer, non i cookie: nessuna credenziale cross-origin.
    allow_credentials=False,
    allow_origins=[o.strip() for o in os.environ.get('CORS_ORIGINS', '').split(',') if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)
