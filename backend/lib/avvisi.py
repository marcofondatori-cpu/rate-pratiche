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


async def riepilogo_mensile(oggi: str) -> dict:
    """Il primo del mese: al titolare il riepilogo degli studi (abbonati, in prova, nuovi, disdetti) e gli incassi del mese precedente."""
    import stripe
    d = date.fromisoformat(oggi)
    fine = d.replace(day=1)
    inizio = (fine - timedelta(days=1)).replace(day=1)
    t0 = int(datetime(inizio.year, inizio.month, 1, tzinfo=timezone.utc).timestamp())
    t1 = int(datetime(fine.year, fine.month, 1, tzinfo=timezone.utc).timestamp())
    studi = await raw_db.studi.find({"gratuito": {"$ne": True}}, {"_id": 0}).to_list(5000)
    abbonati = [s for s in studi if s.get("stato") == "attivo" and not s.get("in_prova")]
    prova = [s for s in studi if s.get("stato") == "attivo" and s.get("in_prova")]
    bloccati = [s for s in studi if s.get("stato") in ("sospeso", "prova_scaduta")]
    nuovi = [s for s in studi if s.get("created_at") and inizio <= s["created_at"].date() < fine]
    incassi, n_fatture, errore = 0.0, 0, None
    try:
        for inv in stripe.Invoice.list(status="paid", created={"gte": t0, "lt": t1}, limit=100).auto_paging_iter():
            incassi += (inv.get("amount_paid") or 0) / 100
            n_fatture += 1
    except Exception as e:  # il riepilogo parte comunque, con l'avviso
        errore = str(e)[:120]
    mese = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"][inizio.month - 1]
    eur = f"{incassi:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
    righe = "".join(f"<tr><td style='padding:4px 12px 4px 0'>{escape(s['nome'])}</td><td style='padding:4px 0;color:#64748B'>{escape(s.get('stato', ''))}"
                    f"{' · prova fino al ' + _d(s['prova_fino']) if s.get('in_prova') and s.get('prova_fino') else ''}</td></tr>" for s in abbonati + prova + bloccati)
    html = (f'<div style="font-family:Arial,sans-serif;color:#0F2942;font-size:14px;line-height:1.5">'
            f"<p><b>Riepilogo di {mese} {inizio.year}</b></p>"
            f"<p>Abbonamenti attivi: <b>{len(abbonati)}</b> · in prova: <b>{len(prova)}</b> · bloccati: <b>{len(bloccati)}</b> · nuovi studi nel mese: <b>{len(nuovi)}</b></p>"
            f"<p>Incassi del mese: <b>{eur}</b> ({n_fatture} pagamenti){'<br><span style=color:#B91C1C>Incassi non disponibili: ' + escape(errore) + '</span>' if errore else ''}</p>"
            f"<table style='font-size:13px;border-collapse:collapse'>{righe}</table>"
            f'<p style="margin:20px 0"><a href="{escape(os.environ.get("APP_URL", "").rstrip("/"))}/piattaforma" style="{_BTN}">Apri Studi abbonati</a></p></div>')
    inviati = 0
    for to in [e.strip() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if e.strip()]:
        await send_email(to=to, subject=f"Scadenziario · riepilogo abbonati di {mese} {inizio.year}", html=html)
        inviati += 1
    return {"abbonati": len(abbonati), "prova": len(prova), "incassi": round(incassi, 2), "inviati": inviati}
