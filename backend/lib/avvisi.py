"""Email automatiche della piattaforma: avviso di fine prova agli studi e avvisi al titolare (ADMIN_EMAIL)."""

import logging
import os
from datetime import date, datetime, timedelta, timezone
from html import escape

from lib.db import raw_db
from lib.email import send_email

logger = logging.getLogger(__name__)

PREZZO_TESTO = "29 € al mese, IVA inclusa"
GIORNI_PRIMA = 3
_BTN = 'background:#0F2942;color:#ffffff;padding:10px 18px;border-radius:6px;text-decoration:none'


def _d(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}"


def _link(studio: dict) -> str:
    return (studio.get("app_url") or os.environ.get("APP_URL", "")).rstrip("/")


async def notifica_titolare(evento: str, studio: dict, dettaglio: str = "") -> None:
    """evento: registrato | abbonato | disdetto | sospeso. Mai bloccante."""
    titoli = {"registrato": "Nuovo studio registrato (prova gratuita)", "abbonato": "Nuovo abbonamento attivato",
              "disdetto": "Abbonamento disdetto", "sospeso": "Abbonamento sospeso (pagamento non riuscito)"}
    destinatari = [e.strip() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if e.strip()]
    if not destinatari:
        return
    attivi = await raw_db.studi.count_documents({"gratuito": {"$ne": True}, "stato": "attivo", "in_prova": {"$ne": True}})
    in_prova = await raw_db.studi.count_documents({"in_prova": True, "stato": "attivo"})
    html = (f'<div style="font-family:Arial,sans-serif;color:#0F2942;font-size:14px;line-height:1.5">'
            f"<p><b>{escape(titoli[evento])}</b></p>"
            f"<p>Studio: <b>{escape(studio.get('nome', '—'))}</b>{'<br>' + escape(dettaglio) if dettaglio else ''}</p>"
            f"<p style='color:#64748B'>Abbonamenti attivi: {attivi} · studi in prova: {in_prova}</p>"
            f'<p style="margin:20px 0"><a href="{escape(_link(studio))}/piattaforma" style="{_BTN}">Apri Studi abbonati</a></p></div>')
    for to in destinatari:
        try:
            await send_email(to=to, subject=f"Scadenziario · {titoli[evento]}: {studio.get('nome', '')}", html=html)
        except Exception:
            logger.exception("avviso titolare %s non inviato", evento)


async def avvisi_fine_prova(oggi: str) -> int:
    """Ogni mattina: email agli admin degli studi la cui prova finisce tra 3 giorni (una sola volta per studio)."""
    giorno = (date.fromisoformat(oggi) + timedelta(days=GIORNI_PRIMA)).isoformat()
    n = 0
    async for st in raw_db.studi.find({"in_prova": True, "stato": "attivo", "prova_fino": {"$lte": giorno, "$gte": oggi},
                                       "avviso_fine_prova_at": {"$exists": False}}, {"_id": 0}):
        # prenota l'invio prima di mandarlo: niente doppioni se il giro parte due volte
        r = await raw_db.studi.update_one({"id": st["id"], "avviso_fine_prova_at": {"$exists": False}},
                                          {"$set": {"avviso_fine_prova_at": datetime.now(timezone.utc)}})
        if not r.modified_count:
            continue
        html = (f'<div style="font-family:Arial,sans-serif;color:#0F2942;font-size:14px;line-height:1.5">'
                f"<p>Buongiorno,</p><p>la prova gratuita dello scadenziario per <b>{escape(st['nome'])}</b> termina il "
                f"<b>{_d(st['prova_fino'])}</b>. Per continuare a usarlo senza interruzioni attiva l'abbonamento ({PREZZO_TESTO}): "
                f"il primo addebito parte solo alla fine della prova.</p>"
                f"<p>Se non lo attivi, lo studio si blocca ma clienti, pratiche e documenti restano conservati e tornano disponibili appena ti abboni.</p>"
                f'<p style="margin:20px 0"><a href="{escape(_link(st))}/abbonamento" style="{_BTN}">Attiva l\'abbonamento</a></p>'
                f'<p style="font-size:12px;color:#64748B">Puoi disdire in qualsiasi momento dalla pagina Abbonamento.</p></div>')
        async for u in raw_db.users.find({"studio_id": st["id"], "role": "admin", "email": {"$nin": [None, ""]}}, {"_id": 0, "email": 1}):
            try:
                await send_email(to=u["email"], subject=f"La prova gratuita di {st['nome']} termina il {_d(st['prova_fino'])}", html=html)
                n += 1
            except Exception:
                logger.exception("avviso fine prova %s non inviato", st["id"])
    return n
