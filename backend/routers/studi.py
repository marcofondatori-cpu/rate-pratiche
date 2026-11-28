"""Nuovi studi: creazione dello spazio vuoto, abbonamento mensile con Stripe, elenco per il titolare della piattaforma."""

import logging
import os
import uuid
from datetime import datetime, timezone

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from lib.auth import current_member, require_platform, require_role
from lib.db import raw_db
from models.schemas import CheckoutIn, CheckoutOut, StatoPagamento, StudioIn, StudioInfo, StudioPiattaforma

router = APIRouter()
logger = logging.getLogger(__name__)

stripe.api_key = os.environ.get("STRIPE_SECRET_KEY") or "sk_test_emergent"
PREZZO = "studio_mensile"  # 29 € al mese IVA inclusa (catalogo in setup_stripe.py)
P = {"_id": 0}


@router.post("/studi", response_model=StudioInfo, status_code=201)
async def crea_studio(body: StudioIn, member: dict = Depends(current_member)):
    """Chi si è registrato senza invito crea il proprio studio vuoto; resta da attivare con l'abbonamento."""
    if member.get("studio_id"):
        raise HTTPException(status_code=409, detail="Il tuo utente appartiene già a uno studio")
    studio = {"id": str(uuid.uuid4()), "nome": body.nome.strip(), "stato": "in_attesa_pagamento", "gratuito": False,
              "titolare_user_id": member["user_id"], "created_at": datetime.now(timezone.utc)}
    await raw_db.studi.insert_one(dict(studio))
    await raw_db.users.update_one({"user_id": member["user_id"], "studio_id": None}, {"$set": {"studio_id": studio["id"], "role": "admin"}})
    return StudioInfo(**studio)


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
        subscription_data={"metadata": {"studio_id": studio["id"]}},
        customer_email=member.get("email") or None,
    )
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


async def _attiva(session_id: str, subscription_id) -> None:
    rec = await raw_db.payment_transactions.find_one_and_update(
        {"session_id": session_id, "payment_status": {"$ne": "paid"}},
        {"$set": {"status": "completed", "payment_status": "paid", "stripe_subscription_id": subscription_id,
                  "updated_at": datetime.now(timezone.utc)}})
    rec = rec or await raw_db.payment_transactions.find_one({"session_id": session_id})
    if rec and rec.get("studio_id"):
        await raw_db.studi.update_one({"id": rec["studio_id"], "gratuito": {"$ne": True}},
                                      {"$set": {"stato": "attivo", "stripe_subscription_id": subscription_id, "abbonamento_stato": "active"}})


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
    if t == "checkout.session.completed" and obj.get("payment_status") == "paid":
        await _attiva(obj["id"], obj.get("subscription"))
    elif t in ("checkout.session.expired", "checkout.session.async_payment_failed"):
        await raw_db.payment_transactions.update_one({"session_id": obj["id"], "payment_status": {"$ne": "paid"}},
                                                     {"$set": {"status": "expired" if t.endswith("expired") else "failed",
                                                               "payment_status": "expired" if t.endswith("expired") else "failed"}})
    elif t in ("customer.subscription.updated", "customer.subscription.deleted"):
        stato = "canceled" if t.endswith("deleted") else obj.get("status")
        await raw_db.studi.update_one({"stripe_subscription_id": obj["id"], "gratuito": {"$ne": True}},
                                      {"$set": {"abbonamento_stato": stato, "stato": "attivo" if stato in STATI_ATTIVI else "sospeso"}})
    return {"status": "ok"}


# ---------- Titolare della piattaforma ----------
@router.get("/piattaforma/studi", response_model=list[StudioPiattaforma])
async def elenco_studi(_: dict = Depends(require_platform)):
    out = []
    async for s in raw_db.studi.find({}, P).sort("created_at", 1):
        out.append(StudioPiattaforma(**s, utenti=await raw_db.users.count_documents({"studio_id": s["id"]}),
                                     clienti=await raw_db.clienti.count_documents({"studio_id": s["id"]})))
    return out


__all__ = ["router", "require_role"]
