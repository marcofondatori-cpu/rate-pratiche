"""Registro attività: chi ha fatto cosa e quando (pratiche create, rate pagate, ricevute, cambi di stato)."""

from datetime import datetime, timezone
from typing import Optional

from lib.db import db


async def registra(member: dict, azione: str, descrizione: str, cliente_id: Optional[str] = None, pratica_id: Optional[str] = None) -> None:
    await db.attivita.insert_one({
        "at": datetime.now(timezone.utc), "utente": member.get("email"), "nome": member.get("name"),
        "azione": azione, "descrizione": descrizione, "cliente_id": cliente_id, "pratica_id": pratica_id,
    })


async def registra_pratica(member: dict, azione: str, descrizione: str, pratica_id: str) -> None:
    """Come registra(), ricavando il cliente dalla pratica e aggiungendo tipo e numero dell'atto alla descrizione."""
    p = await db.pratiche.find_one({"id": pratica_id}, {"_id": 0, "cliente_id": 1, "tipo_atto": 1, "numero_atto": 1}) or {}
    atto = f"{p.get('tipo_atto', 'Pratica')} n. {p.get('numero_atto', '?')}"
    await registra(member, azione, f"{descrizione} · {atto}", p.get("cliente_id"), pratica_id)
