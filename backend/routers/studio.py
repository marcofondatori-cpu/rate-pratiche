import io
import re
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from lib.attivita import registra, registra_pratica
from lib.auth import require_staff
from lib.decadenza import aggiorna_decadenze
from lib.dates import today_iso
from lib.db import db, senza_limite_referente
from lib.rate import genera_piano, prima_scadenza_avviso_bonario
from models.schemas import (
    CartelleIn, Cliente, ClienteDettaglio, ClienteIn, InvioLog, PromemoriaClienteIn, ClienteListItem, PagamentiIn, PagamentiOut, PagamentoIn, PianoIn, Pratica,
    PraticaDettaglio, PraticaIn, PraticaStatoIn, PrimaScadenzaOut, RataAnteprima, Riepilogo, Scadenza, ScadenzaRow,
)

router = APIRouter(dependencies=[Depends(require_staff)])
P = {"_id": 0}


def _eur(v: float) -> str:
    return f"{v:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def _dit(iso: str | None) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if iso else "—"


# ---------- helpers ----------
def _badge(s: dict, oggi: str, tra7: str) -> str:
    if s["stato"] == "Pagata":
        return "pagata"
    if s["data_scadenza_effettiva"] < oggi:
        return "in_ritardo"
    if s["data_scadenza_effettiva"] <= tra7:
        return "entro_7_giorni"
    return "futura"


def _date_window() -> tuple[str, str]:
    oggi = today_iso()
    return oggi, (date.fromisoformat(oggi) + timedelta(days=7)).isoformat()


async def _rows(scadenze: list[dict]) -> list[ScadenzaRow]:
    """Arricchisce le scadenze con pratica + cliente e calcola stato/badge rispetto a oggi."""
    pids = list({s["pratica_id"] for s in scadenze})
    pratiche = {p["id"]: p for p in await db.pratiche.find({"id": {"$in": pids}}, P).to_list(10000)}
    cids = list({p["cliente_id"] for p in pratiche.values()})
    clienti = {c["id"]: c for c in await db.clienti.find({"id": {"$in": cids}}, P).to_list(10000)}
    oggi, tra7 = _date_window()
    paid = [s["id"] for s in scadenze if s["stato"] == "Pagata"]
    ricevute = {d["scadenza_id"]: d["id"] async for d in db.documenti.find({"scadenza_id": {"$in": paid}}, {"_id": 0, "id": 1, "scadenza_id": 1})} if paid else {}
    out = []
    for s in scadenze:
        p = pratiche.get(s["pratica_id"])
        c = clienti.get(p["cliente_id"]) if p else None
        if not p or not c:
            continue
        stato = s["stato"]
        if stato != "Pagata":
            stato = "In ritardo" if s["data_scadenza_effettiva"] < oggi else "Da pagare"
        out.append(ScadenzaRow(
            **{**s, "stato": stato}, badge=_badge(s, oggi, tra7), numero_rate=p["numero_rate"],
            cliente_id=c["id"], ragione_sociale=c["ragione_sociale"], referente_studio=c.get("referente_studio"),
            tipo_atto=p["tipo_atto"], numero_atto=p["numero_atto"], ente=p["ente"],
            ricevuta_id=ricevute.get(s["id"]),
            pagata_in_ritardo=bool(s["stato"] == "Pagata" and s.get("data_pagamento") and s["data_pagamento"] > s["data_scadenza_effettiva"]),
        ))
    return out


async def _filtered_scadenze(
    cliente_id: Optional[str], tipo_atto: Optional[str], stato: Optional[str],
    dal: Optional[str], al: Optional[str], referente: Optional[str],
) -> list[ScadenzaRow]:
    cq: dict = {}
    if cliente_id:
        cq["id"] = cliente_id
    if referente:
        cq["referente_studio"] = referente
    pq: dict = {}
    if cq:
        pq["cliente_id"] = {"$in": [c["id"] async for c in db.clienti.find(cq, {"id": 1})]}
    if tipo_atto:
        pq["tipo_atto"] = tipo_atto
    q: dict = {}
    if pq:
        q["pratica_id"] = {"$in": [p["id"] async for p in db.pratiche.find(pq, {"id": 1})]}
    oggi = today_iso()
    rng: dict = {}
    if dal:
        rng["$gte"] = dal
    if al:
        rng["$lte"] = al
    if stato == "Pagata":
        q["stato"] = "Pagata"
    elif stato == "In ritardo":
        q["stato"] = {"$ne": "Pagata"}
        rng["$lt"] = oggi
    elif stato == "Da pagare":
        q["stato"] = {"$ne": "Pagata"}
        rng["$gte"] = max(rng.get("$gte", oggi), oggi)
    if rng:
        q["data_scadenza_effettiva"] = rng
    docs = await db.scadenze.find(q, P).sort([("data_scadenza_effettiva", 1), ("numero_rata", 1)]).to_list(5000)
    return await _rows(docs)


async def _sync_stato_pratica(pratica_id: str) -> None:
    """Pratica attiva con tutte le rate pagate → Completata; se una rata torna da pagare → Attiva."""
    p = await db.pratiche.find_one({"id": pratica_id}, P)
    if not p or p["stato_pratica"] == "Decaduta":
        return
    da_pagare = await db.scadenze.count_documents({"pratica_id": pratica_id, "stato": {"$ne": "Pagata"}})
    nuovo = "Completata" if da_pagare == 0 else "Attiva"
    if nuovo != p["stato_pratica"]:
        await db.pratiche.update_one({"id": pratica_id}, {"$set": {"stato_pratica": nuovo}})


# ---------- Clienti ----------
@router.get("/clienti", response_model=list[ClienteListItem])
async def list_clienti(q: Optional[str] = None):
    query: dict = {}
    if q and q.strip():
        rx = {"$regex": re.escape(q.strip()), "$options": "i"}
        query = {"$or": [{"ragione_sociale": rx}, {"codice_fiscale_piva": rx}]}
    clienti = await db.clienti.find(query, P).sort("ragione_sociale", 1).to_list(5000)
    ids = [c["id"] for c in clienti]
    pratiche = await db.pratiche.find({"cliente_id": {"$in": ids}}, P).to_list(20000)
    attive: dict[str, int] = {}
    pr_cliente = {}
    for p in pratiche:
        pr_cliente[p["id"]] = p["cliente_id"]
        if p["stato_pratica"] == "Attiva":
            attive[p["cliente_id"]] = attive.get(p["cliente_id"], 0) + 1
    aperte: dict[str, int] = {}
    async for s in db.scadenze.find({"pratica_id": {"$in": list(pr_cliente)}, "stato": {"$ne": "Pagata"}}, {"pratica_id": 1}):
        cid = pr_cliente[s["pratica_id"]]
        aperte[cid] = aperte.get(cid, 0) + 1
    return [ClienteListItem(**c, pratiche_attive=attive.get(c["id"], 0), rate_da_pagare=aperte.get(c["id"], 0)) for c in clienti]


@router.get("/clienti/referenti", response_model=list[str])
async def list_referenti():
    vals = await db.clienti.distinct("referente_studio")
    return sorted(v for v in vals if v)


def _cf(v: str) -> str:
    return re.sub(r"\s+", "", v or "").upper()


async def _cliente_per_cf(cf: str) -> Optional[dict]:
    with senza_limite_referente():  # niente doppioni anche se il cliente è seguito da un altro referente
        return await db.clienti.find_one({"codice_fiscale_piva": {"$regex": f"^\\s*{re.escape(_cf(cf))}\\s*$", "$options": "i"}}, P)


def _referente_forzato(body: ClienteIn, member: dict) -> ClienteIn:
    """Il collaboratore limitato crea clienti solo a proprio nome (altrimenti non potrebbe più vederli)."""
    if member["role"] == "collaboratore_limitato":
        if not member.get("referente_limitato"):
            raise HTTPException(status_code=403, detail="Il tuo utente non è collegato a un referente: chiedi all'amministratore")
        return body.model_copy(update={"referente_studio": member["referente_limitato"]})
    return body


@router.post("/clienti", response_model=Cliente, status_code=201)
async def create_cliente(body: ClienteIn, member: dict = Depends(require_staff)):
    body = _referente_forzato(body, member)
    if await _cliente_per_cf(body.codice_fiscale_piva):
        raise HTTPException(status_code=409, detail="Esiste già un cliente con questo codice fiscale / partita IVA")
    cliente = Cliente(**{**body.model_dump(), "codice_fiscale_piva": _cf(body.codice_fiscale_piva)})
    await db.clienti.insert_one(cliente.model_dump())
    return cliente


@router.patch("/clienti/{cliente_id}/promemoria", response_model=Cliente)
async def set_promemoria_cliente(cliente_id: str, body: PromemoriaClienteIn):
    doc = await db.clienti.find_one_and_update({"id": cliente_id}, {"$set": {"promemoria_attivo": body.attivo}},
                                               projection=P, return_document=True)
    if not doc:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    return Cliente(**doc)


@router.get("/clienti/{cliente_id}/invii", response_model=list[InvioLog])
async def storico_invii(cliente_id: str):
    out = []
    async for x in db.invii_email.find({"cliente_id": cliente_id}, P).sort("inviato_at", -1).limit(200):
        desc = x.get("descrizione") or ("Rate da pagare" if x.get("solo_da_pagare") else "Piano di rateizzazione")
        stato, scade = None, None
        if x.get("link_token"):
            t = await db.pdf_link.find_one({"token": x["link_token"]}, {"_id": 0, "scade_at": 1, "revocato": 1}) or {}
            sc = t.get("scade_at")
            sc = sc.replace(tzinfo=timezone.utc) if sc and sc.tzinfo is None else sc
            scade = sc.date() if sc else None
            stato = "revocato" if t.get("revocato") or not sc else "scaduto" if sc < datetime.now(timezone.utc) else "attivo"
        out.append(InvioLog(id=x.get("id"), link_stato=stato, link_scade=scade, inviato_at=x["inviato_at"], tipo=x.get("tipo", "piano"),
                            descrizione=desc, to=x["to"], inviato_da=x.get("inviato_da")))
    return out


@router.post("/invii/{invio_id}/revoca", response_model=InvioLog)
async def revoca_link(invio_id: str, member: dict = Depends(require_staff)):
    """Disattiva subito il link PDF di un invio: il cliente non potrà più scaricarlo."""
    x = await db.invii_email.find_one({"id": invio_id}, P)
    if not x or not x.get("link_token"):
        raise HTTPException(status_code=404, detail="Invio senza link PDF da revocare")
    await db.pdf_link.update_one({"token": x["link_token"]}, {"$set": {"revocato": True, "revocato_da": member.get("email"),
                                                                     "revocato_at": datetime.now(timezone.utc)}})
    await registra(member, "link_revocato", f"Link PDF revocato · {x.get('descrizione', 'invio')} a {x['to']}", x["cliente_id"], x.get("pratica_id"))
    return InvioLog(id=invio_id, link_stato="revocato", inviato_at=x["inviato_at"], tipo=x.get("tipo", "piano"),
                    descrizione=x.get("descrizione") or "Piano di rateizzazione", to=x["to"], inviato_da=x.get("inviato_da"))


@router.post("/clienti/trova-o-crea", response_model=Cliente)
async def trova_o_crea_cliente(body: ClienteIn, member: dict = Depends(require_staff)):
    """Usato da importazione/wizard: se il codice fiscale è già in archivio restituisce quel cliente (niente doppioni)."""
    body = _referente_forzato(body, member)
    esistente = await _cliente_per_cf(body.codice_fiscale_piva)
    if esistente:
        if not await db.clienti.find_one({"id": esistente["id"]}, {"_id": 0, "id": 1}):
            raise HTTPException(status_code=409, detail="Questo cliente è già in archivio ed è seguito da un altro referente")
        return Cliente(**esistente)
    cliente = Cliente(**{**body.model_dump(), "codice_fiscale_piva": _cf(body.codice_fiscale_piva)})
    await db.clienti.insert_one(cliente.model_dump())
    return cliente


@router.get("/clienti/{cliente_id}", response_model=ClienteDettaglio)
async def get_cliente(cliente_id: str):
    c = await db.clienti.find_one({"id": cliente_id}, P)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    pratiche = await db.pratiche.find({"cliente_id": cliente_id}, P).sort("created_at", -1).to_list(1000)
    scad = await db.scadenze.find({"pratica_id": {"$in": [p["id"] for p in pratiche]}}, P) \
        .sort([("data_scadenza_effettiva", 1), ("numero_rata", 1)]).to_list(10000)
    return ClienteDettaglio(cliente=Cliente(**c), pratiche=[Pratica(**p) for p in pratiche], scadenze=await _rows(scad))


@router.put("/clienti/{cliente_id}", response_model=Cliente)
async def update_cliente(cliente_id: str, body: ClienteIn, member: dict = Depends(require_staff)):
    body = _referente_forzato(body, member)
    doc = await db.clienti.find_one_and_update(
        {"id": cliente_id}, {"$set": body.model_dump()}, projection=P, return_document=True
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    return Cliente(**doc)


# ---------- Pratiche ----------
def _piano(b: PianoIn) -> list[dict]:
    return genera_piano(b.data_prima_scadenza, b.importo_totale, b.numero_rate, b.cadenza_rate,
                        b.a_fine_trimestre, b.tasso_interessi, b.decorrenza_interessi, b.rata_minima,
                        b.rata_costante or getattr(b, "tipo_atto", None) == "Rottamazione quinquies")


@router.get("/pratiche/prima-scadenza", response_model=PrimaScadenzaOut)
async def calcola_prima_scadenza(data_notifica: date = Query(...), tramite_studio: bool = False):
    giorni = 30 if tramite_studio else 60
    nominale, effettiva = prima_scadenza_avviso_bonario(data_notifica, giorni)
    return PrimaScadenzaOut(giorni=giorni, data_nominale=nominale.isoformat(), data_effettiva=effettiva.isoformat())


@router.post("/pratiche/anteprima", response_model=list[RataAnteprima])
async def anteprima_piano(body: PianoIn):
    return _piano(body)


@router.post("/pratiche", response_model=PraticaDettaglio, status_code=201)
async def create_pratica(body: PraticaIn, member: dict = Depends(require_staff)):
    if not await db.clienti.find_one({"id": body.cliente_id}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    if body.piano_ufficiale:  # piano dell'ente (es. ADER "alla francese"): salvato così com'è
        uff = sorted(body.piano_ufficiale, key=lambda r: r.numero_rata)
        if any(not r.data_scadenza or r.importo is None for r in uff):
            raise HTTPException(status_code=422, detail="Ogni rata del piano del documento deve avere data e importo")
        piano = [{"numero_rata": r.numero_rata, "data_scadenza_effettiva": r.data_scadenza, "importo_rata": round(r.importo, 2),
                  "quota_capitale": round(r.quota_capitale if r.quota_capitale is not None else r.importo - (r.interessi or 0), 2),
                  "interessi": round(r.interessi or 0, 2)} for r in uff]
    else:
        piano = _piano(body)
    pratica = Pratica(
        **body.model_dump(exclude={"data_prima_scadenza", "data_notifica", "numero_rate", "documento_id", "decorrenza_interessi", "rata_minima", "piano_ufficiale"}),
        piano_da_agenzia=bool(body.piano_ufficiale),
        numero_rate=len(piano),
        data_notifica=body.data_notifica.isoformat() if body.data_notifica else None,
        decorrenza_interessi=body.decorrenza_interessi.isoformat() if body.decorrenza_interessi else None,
        totale_interessi=round(sum(r["interessi"] for r in piano), 2),
    )
    scadenze = [
        Scadenza(pratica_id=pratica.id, numero_rata=r["numero_rata"], data_scadenza_effettiva=r["data_scadenza_effettiva"],
                 importo_rata=r["importo_rata"], quota_capitale=r["quota_capitale"], interessi=r["interessi"])
        for r in piano
    ]
    await db.pratiche.insert_one(pratica.model_dump())
    await db.scadenze.insert_many([s.model_dump() for s in scadenze])
    if body.documento_id:  # allega il documento importato (solo se non già collegato ad altra pratica)
        await db.documenti.update_one({"id": body.documento_id, "pratica_id": None},
                                      {"$set": {"pratica_id": pratica.id, "cliente_id": pratica.cliente_id}})
    await registra_pratica(member, "pratica_creata", f"Pratica caricata ({pratica.numero_rate} rate, {_eur(pratica.importo_totale)})", pratica.id)
    return PraticaDettaglio(pratica=pratica, scadenze=await _rows([s.model_dump() for s in scadenze]))


@router.patch("/pratiche/{pratica_id}/stato", response_model=Pratica)
async def set_stato_pratica(pratica_id: str, body: PraticaStatoIn, member: dict = Depends(require_staff)):
    prev = await db.pratiche.find_one({"id": pratica_id}, P)
    if not prev:
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    update: dict = {"stato_pratica": body.stato_pratica}
    if prev["stato_pratica"] == "Decaduta" and body.stato_pratica != "Decaduta":
        # riattivata a mano: non farla ridecadere in automatico e toglila dall'elenco delle decadute automatiche
        update.update({"decadenza_override": True, "decaduta_auto_at": None})
    doc = await db.pratiche.find_one_and_update(
        {"id": pratica_id}, {"$set": update}, projection=P, return_document=True
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    if prev["stato_pratica"] != body.stato_pratica:
        await registra_pratica(member, "stato_pratica", f"Stato cambiato da {prev['stato_pratica']} a {body.stato_pratica}", pratica_id)
    return Pratica(**doc)


# ---------- Scadenze ----------
@router.get("/scadenze", response_model=list[ScadenzaRow])
async def list_scadenze(
    cliente_id: Optional[str] = None, tipo_atto: Optional[str] = None, stato: Optional[str] = None,
    dal: Optional[str] = None, al: Optional[str] = None, referente: Optional[str] = None,
):
    return await _filtered_scadenze(cliente_id, tipo_atto, stato, dal, al, referente)


@router.get("/scadenze/riepilogo", response_model=Riepilogo)
async def riepilogo():
    oggi, tra7 = _date_window()
    mese = oggi[:7]
    t7 = tm = tr = 0.0
    n7 = nm = nr = 0
    async for s in db.scadenze.find({"stato": {"$ne": "Pagata"}}, P):
        d, imp = s["data_scadenza_effettiva"], s["importo_rata"]
        if oggi <= d <= tra7:
            t7, n7 = t7 + imp, n7 + 1
        if d[:7] == mese:
            tm, nm = tm + imp, nm + 1
        if d < oggi:
            tr, nr = tr + imp, nr + 1
    return Riepilogo(oggi=oggi, totale_7_giorni=round(t7, 2), rate_7_giorni=n7, totale_mese=round(tm, 2),
                     rate_mese=nm, rate_in_ritardo=nr, totale_in_ritardo=round(tr, 2))


@router.get("/scadenze/export")
async def export_scadenze(
    cliente_id: Optional[str] = None, tipo_atto: Optional[str] = None, stato: Optional[str] = None,
    dal: Optional[str] = None, al: Optional[str] = None, referente: Optional[str] = None,
):
    rows = await _filtered_scadenze(cliente_id, tipo_atto, stato, dal, al, referente)
    wb = Workbook()
    ws = wb.active
    ws.title = "Scadenziario"
    headers = ["Scadenza", "Cliente", "Referente", "Tipo atto", "N. atto", "Ente", "Rata", "Importo (€)",
               "Stato", "Data pagamento", "Note pagamento"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0F2942")
    fmt = lambda d: date.fromisoformat(d).strftime("%d/%m/%Y") if d else ""  # noqa: E731
    for r in rows:
        ws.append([fmt(r.data_scadenza_effettiva), r.ragione_sociale, r.referente_studio or "", r.tipo_atto,
                   r.numero_atto, r.ente, f"{r.numero_rata}/{r.numero_rate}", r.importo_rata, r.stato,
                   fmt(r.data_pagamento), r.note_pagamento or ""])
        ws.cell(row=ws.max_row, column=8).number_format = "#,##0.00"
    for col, w in zip("ABCDEFGHIJK", [12, 32, 18, 22, 18, 22, 8, 14, 12, 15, 30]):
        ws.column_dimensions[col].width = w
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    name = f"scadenziario_{today_iso()}.xlsx"
    return StreamingResponse(
        buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.post("/scadenze/{scadenza_id}/paga", response_model=ScadenzaRow)
async def paga_scadenza(scadenza_id: str, body: PagamentoIn, member: dict = Depends(require_staff)):
    doc = await db.scadenze.find_one_and_update(
        {"id": scadenza_id},
        {"$set": {"stato": "Pagata", "data_pagamento": body.data_pagamento.isoformat(), "note_pagamento": body.note_pagamento}},
        projection=P, return_document=True,
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Scadenza non trovata")
    await _sync_stato_pratica(doc["pratica_id"])
    await aggiorna_decadenze()
    await registra_pratica(member, "rata_pagata", f"Rata {doc['numero_rata']} segnata pagata ({_eur(doc['importo_rata'])}, pagamento del {_dit(doc['data_pagamento'])})", doc["pratica_id"])
    return (await _rows([doc]))[0]


@router.put("/pratiche/{pratica_id}/cartelle", response_model=Pratica)
async def aggiorna_cartelle(pratica_id: str, body: CartelleIn):
    doc = await db.pratiche.find_one_and_update(
        {"id": pratica_id}, {"$set": {"cartelle": [c.model_dump() for c in body.cartelle]}}, projection=P, return_document=True)
    if not doc:
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    return Pratica(**doc)


@router.post("/pratiche/{pratica_id}/pagamenti", response_model=PagamentiOut)
async def registra_pagamenti(pratica_id: str, body: PagamentiIn, member: dict = Depends(require_staff)):
    """Registra in un colpo solo più rate già pagate della stessa pratica (es. rate pregresse)."""
    if not await db.pratiche.find_one({"id": pratica_id}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    ids = [x.scadenza_id for x in body.pagamenti]
    if await db.scadenze.count_documents({"id": {"$in": ids}, "pratica_id": pratica_id}) != len(set(ids)):
        raise HTTPException(status_code=422, detail="Alcune rate non appartengono a questa pratica")
    for x in body.pagamenti:
        await db.scadenze.update_one({"id": x.scadenza_id, "pratica_id": pratica_id}, {"$set": {
            "stato": "Pagata", "data_pagamento": x.data_pagamento.isoformat(), "note_pagamento": x.note_pagamento}})
    await _sync_stato_pratica(pratica_id)
    await aggiorna_decadenze()  # una pratica decaduta in automatico torna Attiva se ora è in regola
    p = await db.pratiche.find_one({"id": pratica_id}, P)
    rate = await db.scadenze.find({"id": {"$in": ids}}, {"_id": 0, "numero_rata": 1, "importo_rata": 1}).sort("numero_rata", 1).to_list(len(ids))
    await registra_pratica(member, "rata_pagata", f"{'Rata' if len(rate) == 1 else 'Rate'} {', '.join(str(r['numero_rata']) for r in rate)} "
                           f"{'segnata pagata' if len(rate) == 1 else 'segnate pagate'} ({_eur(sum(r['importo_rata'] for r in rate))})", pratica_id)
    return PagamentiOut(aggiornate=len(set(ids)), stato_pratica=p["stato_pratica"])


@router.post("/scadenze/{scadenza_id}/annulla-pagamento", response_model=ScadenzaRow)
async def annulla_pagamento(scadenza_id: str, member: dict = Depends(require_staff)):
    doc = await db.scadenze.find_one_and_update(
        {"id": scadenza_id},
        {"$set": {"stato": "Da pagare", "data_pagamento": None, "note_pagamento": None}},
        projection=P, return_document=True,
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Scadenza non trovata")
    await _sync_stato_pratica(doc["pratica_id"])
    await registra_pratica(member, "pagamento_annullato", f"Pagamento della rata {doc['numero_rata']} annullato", doc["pratica_id"])
    return (await _rows([doc]))[0]
