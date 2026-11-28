"""Nuovi studi: creazione dello spazio vuoto, abbonamento mensile con Stripe, elenco per il titolare della piattaforma."""

import logging
import os
import uuid
from datetime import datetime, timezone

import stripe
from datetime import date, timedelta
from html import escape

from lib.dates import today_iso
from lib.avvisi import notifica_titolare
from lib.email import send_email
from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from lib.auth import current_member, require_platform, require_role
from lib.db import raw_db
from models.schemas import AndamentoOut, MeseAndamento, CodiceSconto, CodiceScontoIn, CheckoutIn, CheckoutOut, StatoPagamento, StudioIn, StudioInfo, StudioPiattaforma

router = APIRouter()
logger = logging.getLogger(__name__)

stripe.api_key = os.environ.get("STRIPE_SECRET_KEY") or "sk_test_emergent"
PREZZO = "studio_mensile"  # 29 € al mese IVA inclusa (catalogo Stripe, lookup_key)
PREZZO_TESTO = "29 € al mese, IVA inclusa"
GIORNI_PROVA = 14
P = {"_id": 0}


@router.post("/studi", response_model=StudioInfo, status_code=201)
async def crea_studio(body: StudioIn, request: Request, member: dict = Depends(current_member)):
    """Chi si è registrato senza invito crea il proprio studio vuoto; resta da attivare con l'abbonamento."""
    if member.get("studio_id"):
        raise HTTPException(status_code=409, detail="Il tuo utente appartiene già a uno studio")
    fino = (date.fromisoformat(today_iso()) + timedelta(days=GIORNI_PROVA)).isoformat()
    studio = {"id": str(uuid.uuid4()), "nome": body.nome.strip(), "stato": "attivo", "gratuito": False, "in_prova": True,
              "prova_fino": fino, "titolare_user_id": member["user_id"], "created_at": datetime.now(timezone.utc),
              "app_url": origin_url(request)}
    await raw_db.studi.insert_one(dict(studio))
    await raw_db.users.update_one({"user_id": member["user_id"], "studio_id": None}, {"$set": {"studio_id": studio["id"], "role": "admin"}})
    if member.get("email"):
        try:
            await send_email(to=member["email"], subject=f"Benvenuto nello Scadenziario rate fiscali · {studio['nome']}",
                             html=_benvenuto(studio["nome"], member.get("name"), fino, origin_url(request)))
            await raw_db.studi.update_one({"id": studio["id"]}, {"$set": {"benvenuto_inviato_at": datetime.now(timezone.utc)}})
        except Exception:  # l'email non blocca l'attivazione dello studio
            logger.exception("benvenuto studio %s non inviato", studio["id"])
    await notifica_titolare("registrato", studio, f"Admin: {member.get('email') or '—'} · prova fino al {fino[8:10]}/{fino[5:7]}/{fino[:4]}")
    return StudioInfo(**studio)


def origin_url(request: Request) -> str:
    o = (request.headers.get("origin") or "").rstrip("/")
    return o if o.startswith("http") else os.environ.get("APP_URL", "").rstrip("/")


def _benvenuto(nome: str, persona, fino: str, link: str) -> str:
    gg = f"{fino[8:10]}/{fino[5:7]}/{fino[:4]}"
    passi = [
        ("Importa i primi atti", "Da <b>Importa atti</b> carichi avvisi bonari, cartelle e accoglimenti ADER in PDF: l'app legge i dati, tu controlli e confermi."),
        ("Controlla lo scadenziario", "In <b>Scadenziario</b> e <b>Calendario</b> trovi tutte le rate, con il rischio decadenza evidenziato."),
        ("Invita i collaboratori", "Da <b>Collaboratori</b> mandi l'invito e scegli il ruolo: collaboratore, solo i suoi clienti o sola consultazione."),
        ("Attiva i promemoria", "In <b>Referenti e promemoria</b> indichi chi segue ogni cliente: ogni mattina riceve le rate in scadenza."),
        ("Manda i piani ai clienti", "Dalla scheda cliente invii il PDF del piano o la situazione per tipo di atto."),
    ]
    li = "".join(f"<li style='margin:0 0 10px'><b>{escape(t)}</b><br>{d}</li>" for t, d in passi)
    return (f'<div style="font-family:Arial,sans-serif;color:#0F2942;font-size:14px;line-height:1.5">'
            f"<p>{'Gentile ' + escape(persona) if persona else 'Buongiorno'},</p>"
            f"<p>lo studio <b>{escape(nome)}</b> è attivo. Hai <b>{GIORNI_PROVA} giorni di prova gratuita, fino al {gg}</b>: "
            f"nessuna carta richiesta adesso. Per continuare dopo la prova attivi l'abbonamento ({PREZZO_TESTO}) dalla pagina Abbonamento.</p>"
            f"<p><b>Primi passi</b></p><ol style='padding-left:18px'>{li}</ol>"
            f'<p style="margin:20px 0"><a href="{escape(link)}" style="background:#0F2942;color:#ffffff;padding:10px 18px;border-radius:6px;text-decoration:none">Apri lo scadenziario</a></p>'
            f'<p style="font-size:12px;color:#64748B">I dati del tuo studio sono separati e visibili solo a te e ai collaboratori che inviti.</p></div>')


async def _admin_proprio_studio(member: dict = Depends(current_member)) -> dict:
    """Admin del proprio studio, anche se l'abbonamento non è (ancora) attivo: serve per pagarlo."""
    if not member.get("studio") or member.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Non autorizzato")
    return member


@router.post("/abbonamento/checkout", response_model=CheckoutOut)
async def checkout(body: CheckoutIn, member: dict = Depends(_admin_proprio_studio)):
    studio = member["studio"]
    if studio.get("gratuito"):
        raise HTTPException(status_code=409, detail="Questo studio non ha bisogno di abbonamento")
    prices = (await run_in_threadpool(stripe.Price.list, lookup_keys=[PREZZO], active=True, limit=1)).data
    if not prices:
        raise HTTPException(status_code=503, detail="Abbonamento non disponibile al momento")
    price = prices[0]
    origin = body.origin_url.rstrip("/")
    kwargs = dict(
        line_items=[{"price": price.id, "quantity": 1}], mode="subscription",
        success_url=f"{origin}/abbonamento?session_id={{CHECKOUT_SESSION_ID}}", cancel_url=f"{origin}/abbonamento?annullato=1",
        metadata={"studio_id": studio["id"], "user_id": member["user_id"], "lookup_key": PREZZO},
        subscription_data={"metadata": {"studio_id": studio["id"]}, **_fine_prova(studio)},
        customer_email=member.get("email") or None,
    )
    promo = await _promo_attivo(body.codice) if body.codice else None
    if promo:  # link sconto diretto: codice già applicato
        kwargs["discounts"] = [{"promotion_code": promo}]
    else:
        kwargs["allow_promotion_codes"] = True  # codici sconto creati dal titolare in "Studi abbonati"
    try:
        session = await run_in_threadpool(lambda: stripe.checkout.Session.create(**kwargs, managed_payments={"enabled": True}))
    except stripe.error.InvalidRequestError as e:
        msg = (e.user_message or str(e)).lower()
        if "managed" not in msg and "ineligible" not in msg:
            raise HTTPException(status_code=502, detail="Pagamento non disponibile, riprova più tardi")
        session = await run_in_threadpool(lambda: stripe.checkout.Session.create(**kwargs, automatic_tax={"enabled": True},
                                                                                billing_address_collection="required"))
    await raw_db.payment_transactions.insert_one({
        "session_id": session.id, "user_id": member["user_id"], "studio_id": studio["id"], "lookup_key": PREZZO,
        "amount": (price.unit_amount or 0) / 100, "currency": price.currency, "status": "initiated", "payment_status": "pending",
        "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)})
    return CheckoutOut(checkout_url=session.url, session_id=session.id)


def _fine_prova(studio: dict) -> dict:
    """Abbonamento attivato durante la prova: il primo addebito parte alla fine dei 14 giorni (Stripe vuole almeno 48 ore)."""
    if not studio.get("in_prova") or not studio.get("prova_fino"):
        return {}
    fine = datetime.fromisoformat(f"{studio['prova_fino']}T23:00:00+00:00")
    return {"trial_end": int(fine.timestamp())} if fine - datetime.now(timezone.utc) > timedelta(hours=49) else {}


async def _promo_attivo(codice: str):
    try:
        pcs = await run_in_threadpool(lambda: stripe.PromotionCode.list(code=codice, active=True, limit=1).data)
    except stripe.error.StripeError:
        return None
    return pcs[0].id if pcs else None


async def _attiva(session_id: str, subscription_id) -> None:
    rec = await raw_db.payment_transactions.find_one_and_update(
        {"session_id": session_id, "payment_status": {"$ne": "paid"}},
        {"$set": {"status": "completed", "payment_status": "paid", "stripe_subscription_id": subscription_id,
                  "updated_at": datetime.now(timezone.utc)}})
    rec = rec or await raw_db.payment_transactions.find_one({"session_id": session_id})
    if rec and rec.get("studio_id"):
        prima = await raw_db.studi.find_one_and_update(
            {"id": rec["studio_id"], "gratuito": {"$ne": True}},
            {"$set": {"stato": "attivo", "in_prova": False, "stripe_subscription_id": subscription_id, "abbonamento_stato": "active"}})
        if prima and prima.get("stripe_subscription_id") != subscription_id:  # solo alla prima attivazione
            await notifica_titolare("abbonato", prima, f"Abbonamento {subscription_id or ''}")


@router.get("/abbonamento/stato/{session_id}", response_model=StatoPagamento)
async def stato_pagamento(session_id: str, member: dict = Depends(current_member)):
    rec = await raw_db.payment_transactions.find_one({"session_id": session_id, "user_id": member["user_id"]}, P)
    if not rec:
        raise HTTPException(status_code=404, detail="Pagamento non trovato")
    if rec.get("payment_status") != "paid":
        try:
            s = await run_in_threadpool(stripe.checkout.Session.retrieve, session_id)
            if s.payment_status == "paid" or s.status == "complete":
                await _attiva(session_id, s.subscription)
                rec = await raw_db.payment_transactions.find_one({"session_id": session_id}, P)
        except stripe.error.StripeError:
            pass
    studio = await raw_db.studi.find_one({"id": rec.get("studio_id")}, P) or {}
    return StatoPagamento(session_id=session_id, status=rec["status"], payment_status=rec["payment_status"],
                          studio_attivo=studio.get("stato") == "attivo")


@router.post("/abbonamento/portale", response_model=CheckoutOut)
async def portale(body: CheckoutIn, member: dict = Depends(_admin_proprio_studio)):
    """Gestione dell'abbonamento (carta, disdetta) sul portale Stripe."""
    sub_id = (await raw_db.studi.find_one({"id": member["studio"]["id"]}, P) or {}).get("stripe_subscription_id")
    if not sub_id:
        raise HTTPException(status_code=404, detail="Nessun abbonamento attivo")
    try:
        sub = await run_in_threadpool(stripe.Subscription.retrieve, sub_id)
        s = await run_in_threadpool(lambda: stripe.billing_portal.Session.create(customer=sub.customer, return_url=f"{body.origin_url.rstrip('/')}/abbonamento"))
    except stripe.error.StripeError:
        raise HTTPException(status_code=502, detail="Portale abbonamento non disponibile al momento")
    return CheckoutOut(checkout_url=s.url, session_id=s.id)


STATI_ATTIVI = {"active", "trialing"}


@router.post("/stripe/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    try:
        event = stripe.Webhook.construct_event(payload, request.headers.get("stripe-signature", ""), os.environ.get("STRIPE_WEBHOOK_SECRET", ""))
    except (stripe.error.SignatureVerificationError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid signature")
    obj, t = event["data"]["object"], event["type"]
    if t == "checkout.session.completed" and obj.get("payment_status") in ("paid", "no_payment_required"):
        await _attiva(obj["id"], obj.get("subscription"))
    elif t in ("checkout.session.expired", "checkout.session.async_payment_failed"):
        await raw_db.payment_transactions.update_one({"session_id": obj["id"], "payment_status": {"$ne": "paid"}},
                                                     {"$set": {"status": "expired" if t.endswith("expired") else "failed",
                                                               "payment_status": "expired" if t.endswith("expired") else "failed"}})
    elif t in ("customer.subscription.updated", "customer.subscription.deleted"):
        stato = "canceled" if t.endswith("deleted") else obj.get("status")
        prima = await raw_db.studi.find_one_and_update(
            {"stripe_subscription_id": obj["id"], "gratuito": {"$ne": True}},
            {"$set": {"abbonamento_stato": stato, "in_prova": False, "stato": "attivo" if stato in STATI_ATTIVI else "sospeso"}})
        disdetta = bool(obj.get("cancel_at_period_end")) and t.endswith("updated")
        if prima and stato not in STATI_ATTIVI and prima.get("abbonamento_stato") != stato:
            await notifica_titolare("disdetto" if stato == "canceled" else "sospeso", prima, f"Stato Stripe: {stato}")
        elif prima and disdetta and not prima.get("disdetta_richiesta"):
            await raw_db.studi.update_one({"id": prima["id"]}, {"$set": {"disdetta_richiesta": True}})
            await notifica_titolare("disdetto", prima, "Disdetta richiesta: resta attivo fino alla fine del periodo pagato")
    return {"status": "ok"}


# ---------- Codici sconto (titolare della piattaforma) ----------
def _codice_out(pc) -> CodiceSconto:
    c = pc.coupon if hasattr(pc, "coupon") else pc["promotion"]["coupon"]
    c = c if not isinstance(c, str) else stripe.Coupon.retrieve(c)
    return CodiceSconto(id=pc.id, codice=pc.code, percentuale=c.percent_off or 0, mesi=c.duration_in_months or 0,
                        attivo=pc.active, utilizzi=pc.times_redeemed or 0, nota=(pc.metadata or {}).get("nota"))


@router.get("/piattaforma/codici", response_model=list[CodiceSconto])
async def elenco_codici(_: dict = Depends(require_platform)):
    try:
        pcs = await run_in_threadpool(lambda: list(stripe.PromotionCode.list(limit=100, expand=["data.coupon"]).auto_paging_iter()))
        return [_codice_out(p) for p in pcs if (p.metadata or {}).get("managed_by") == "scadenziario"]
    except stripe.error.StripeError:
        raise HTTPException(status_code=502, detail="Codici sconto non disponibili al momento")


@router.post("/piattaforma/codici", response_model=CodiceSconto, status_code=201)
async def crea_codice(body: CodiceScontoIn, _: dict = Depends(require_platform)):
    """Sconto in percentuale sui primi 12 mesi di abbonamento, da comunicare allo studio."""
    def crea():
        coupon = stripe.Coupon.create(percent_off=body.percentuale, duration="repeating", duration_in_months=12,
                                      name=f"Sconto {body.percentuale:g}% primo anno", metadata={"managed_by": "scadenziario"})
        kw = {"max_redemptions": body.utilizzi_max} if body.utilizzi_max else {}
        try:
            return stripe.PromotionCode.create(coupon=coupon.id, code=body.codice, metadata={"managed_by": "scadenziario", "nota": body.nota or ""}, **kw)
        except stripe.error.InvalidRequestError as e:
            if "coupon" not in str(e).lower():
                raise
            return stripe.PromotionCode.create(promotion={"type": "coupon", "coupon": coupon.id}, code=body.codice,
                                               metadata={"managed_by": "scadenziario", "nota": body.nota or ""}, **kw)
    try:
        pc = await run_in_threadpool(crea)
        pc = await run_in_threadpool(lambda: stripe.PromotionCode.retrieve(pc.id, expand=["coupon"]))
    except stripe.error.InvalidRequestError as e:
        msg = "Questo codice esiste già" if "already" in str(e).lower() or "exists" in str(e).lower() else "Codice non valido"
        raise HTTPException(status_code=409, detail=msg)
    except stripe.error.StripeError:
        raise HTTPException(status_code=502, detail="Creazione del codice non riuscita, riprova")
    return _codice_out(pc)


@router.post("/piattaforma/codici/{codice_id}/disattiva", response_model=CodiceSconto)
async def disattiva_codice(codice_id: str, _: dict = Depends(require_platform)):
    try:
        await run_in_threadpool(lambda: stripe.PromotionCode.modify(codice_id, active=False))
        pc = await run_in_threadpool(lambda: stripe.PromotionCode.retrieve(codice_id, expand=["coupon"]))
    except stripe.error.StripeError:
        raise HTTPException(status_code=404, detail="Codice non trovato")
    return _codice_out(pc)


@router.get("/piattaforma/andamento", response_model=AndamentoOut)
async def andamento(_: dict = Depends(require_platform)):
    """Ultimi 12 mesi: nuovi studi registrati, pagamenti e incassi (fatture Stripe pagate)."""
    oggi = date.fromisoformat(today_iso())
    mesi = [(oggi.replace(day=1) - timedelta(days=1)).replace(day=1) for _ in range(1)]
    inizio = oggi.replace(day=1)
    elenco = []
    for i in range(11, -1, -1):
        m = inizio.month - i
        y = inizio.year + (m - 1) // 12
        elenco.append(f"{y:04d}-{(m - 1) % 12 + 1:02d}")
    dati = {m: {"nuovi_studi": 0, "pagamenti": 0, "incassi": 0.0} for m in elenco}
    async for s in raw_db.studi.find({"gratuito": {"$ne": True}}, {"_id": 0, "created_at": 1}):
        k = s.get("created_at").strftime("%Y-%m") if s.get("created_at") else None
        if k in dati:
            dati[k]["nuovi_studi"] += 1
    ok = True
    t0 = int(datetime.fromisoformat(f"{elenco[0]}-01T00:00:00+00:00").timestamp())
    try:
        fatture = await run_in_threadpool(lambda: list(stripe.Invoice.list(status="paid", created={"gte": t0}, limit=100).auto_paging_iter()))
        for f in fatture:
            k = datetime.fromtimestamp(f.created, timezone.utc).strftime("%Y-%m")
            if k in dati and (f.amount_paid or 0) > 0:
                dati[k]["pagamenti"] += 1
                dati[k]["incassi"] = round(dati[k]["incassi"] + f.amount_paid / 100, 2)
    except stripe.error.StripeError:
        ok = False
    del mesi
    return AndamentoOut(mesi=[MeseAndamento(mese=m, **dati[m]) for m in elenco], incassi_disponibili=ok)


# ---------- Titolare della piattaforma ----------
@router.get("/piattaforma/studi", response_model=list[StudioPiattaforma])
async def elenco_studi(_: dict = Depends(require_platform)):
    out = []
    async for s in raw_db.studi.find({}, P).sort("created_at", 1):
        out.append(StudioPiattaforma(**s, utenti=await raw_db.users.count_documents({"studio_id": s["id"]}),
                                     clienti=await raw_db.clienti.count_documents({"studio_id": s["id"]})))
    return out


__all__ = ["router", "require_role"]
