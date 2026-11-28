import uuid
"""Stampa PDF del piano rate per il cliente e logo dello studio."""

import io
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from html import escape
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from lib.auth import require_role, require_staff
from lib.dates import today_iso
from lib.db import db, imposta_studio, nome_studio, raw_db
from lib.email import EmailPaused, send_email
from lib.google import ConnectorError, gmail_attivo, gmail_indirizzo, gmail_send
from models.schemas import InvioAnteprimaOut, InvioPianoIn, InvioPianoOut, LogoInfo
from routers.studio import _rows

router = APIRouter()
P = {"_id": 0}
LOGO_MIME = {"image/png", "image/jpeg"}
NAVY = colors.HexColor("#0F2942")
GRIGIO = colors.HexColor("#64748B")


# ---------- Logo ----------
@router.get("/studio/logo-info", response_model=LogoInfo, dependencies=[Depends(require_staff)])
async def logo_info():
    doc = await db.impostazioni.find_one({"key": "logo"}, {"_id": 0, "filename": 1})
    return LogoInfo(presente=bool(doc), filename=doc.get("filename") if doc else None)


@router.get("/studio/logo", dependencies=[Depends(require_staff)])
async def get_logo():
    doc = await db.impostazioni.find_one({"key": "logo"})
    if not doc:
        raise HTTPException(status_code=404, detail="Logo non caricato")
    return Response(content=bytes(doc["data"]), media_type=doc["mime"])


@router.post("/studio/logo", response_model=LogoInfo, dependencies=[Depends(require_role("admin"))])
async def upload_logo(file: UploadFile = File(...)):
    data = await file.read()
    mime = file.content_type or ""
    if mime not in LOGO_MIME:
        raise HTTPException(status_code=415, detail="Il logo deve essere un'immagine PNG o JPG")
    if len(data) > 2 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Il logo non può superare 2 MB")
    try:
        ImageReader(io.BytesIO(data)).getSize()
    except Exception:
        raise HTTPException(status_code=415, detail="Immagine non leggibile")
    await db.impostazioni.update_one({"key": "logo"}, {"$set": {"data": data, "mime": mime, "filename": file.filename}}, upsert=True)
    return LogoInfo(presente=True, filename=file.filename)


@router.delete("/studio/logo", response_model=LogoInfo, dependencies=[Depends(require_role("admin"))])
async def delete_logo():
    await db.impostazioni.delete_one({"key": "logo"})
    return LogoInfo(presente=False)


# ---------- PDF ----------
def _eur(v: float) -> str:
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"€ {s}"


def _d(iso: Optional[str]) -> str:
    return date.fromisoformat(iso[:10]).strftime("%d/%m/%Y") if iso else "—"


def _header(logo: Optional[dict], titolo: str, sottotitolo: str) -> list:
    st = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=NAVY)
    sub = ParagraphStyle("s", fontName="Helvetica", fontSize=9.5, leading=13, textColor=GRIGIO)
    studio = ParagraphStyle("st", fontName="Helvetica-Bold", fontSize=12, textColor=NAVY, alignment=2)
    if logo:
        ir = ImageReader(io.BytesIO(bytes(logo["data"])))
        w, h = ir.getSize()
        hh = 22 * mm
        ww = min(80 * mm, hh * w / h)
        left = Image(io.BytesIO(bytes(logo["data"])), width=ww, height=ww * h / w)
    else:
        left = Paragraph(nome_studio(), ParagraphStyle("lg", fontName="Helvetica-Bold", fontSize=15, textColor=NAVY))
    top = Table([[left, Paragraph("", studio)]], colWidths=[100 * mm, 80 * mm])  # il logo contiene già il nome
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("LINEBELOW", (0, 0), (-1, 0), 1.2, NAVY),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    return [top, Spacer(1, 7 * mm), Paragraph(titolo, st), Paragraph(sottotitolo, sub), Spacer(1, 5 * mm)]


def _tabella_rate(rate: list, oggi: str) -> Table:
    head = ["Rata", "Scadenza", "Capitale", "Interessi", "Totale rata", "Stato"]
    rows = [head]
    style = [
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5), ("FONT", (0, 1), (-1, -1), "Helvetica", 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (2, 0), (4, -1), "RIGHT"), ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for i, r in enumerate(rate, start=1):
        if r.stato == "Pagata":
            stato = f"Pagata il {_d(r.data_pagamento)}"
            style.append(("TEXTCOLOR", (0, i), (-1, i), colors.HexColor("#047857")))
        elif r.data_scadenza_effettiva < oggi:
            stato = "Scaduta, da pagare"
            style.append(("TEXTCOLOR", (0, i), (-1, i), colors.HexColor("#B91C1C")))
        else:
            stato = "Da pagare"
        rows.append([f"{r.numero_rata}/{r.numero_rate}", _d(r.data_scadenza_effettiva), _eur(r.quota_capitale),
                     _eur(r.interessi), _eur(r.importo_rata), stato])
    t = Table(rows, colWidths=[16 * mm, 24 * mm, 28 * mm, 24 * mm, 30 * mm, 58 * mm], repeatRows=1)
    t.setStyle(TableStyle(style))
    return t


def _box_totali(items: list[tuple[str, str]]) -> Table:
    t = Table([[Paragraph(f"<font size=8 color='#64748B'>{k}</font><br/><b>{v}</b>",
                          ParagraphStyle("b", fontName="Helvetica", fontSize=11, leading=15)) for k, v in items]],
              colWidths=[180 * mm / len(items)] * len(items))
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
                           ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


async def build_pdf(cliente_id: str, pratica_id: Optional[str], solo_da_pagare: bool) -> tuple[bytes, str]:
    c = await db.clienti.find_one({"id": cliente_id}, P)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    q: dict = {"cliente_id": cliente_id}
    if pratica_id:
        q["id"] = pratica_id
    pratiche = await db.pratiche.find(q, P).sort("created_at", 1).to_list(1000)
    if not pratiche:
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    scad = await db.scadenze.find({"pratica_id": {"$in": [p["id"] for p in pratiche]}}, P) \
        .sort([("numero_rata", 1)]).to_list(10000)
    rows = await _rows(scad)
    oggi = today_iso()
    logo = await db.impostazioni.find_one({"key": "logo"})

    if solo_da_pagare:
        titolo = "Promemoria rate da pagare"
    elif pratica_id:
        titolo = "Piano di rateizzazione"
    else:
        titolo = "Riepilogo piani di rateizzazione"
    sotto = f"{c['ragione_sociale']} · C.F./P.IVA {c['codice_fiscale_piva']} · situazione al {_d(oggi)}"
    story = _header(logo, titolo, sotto)

    sec = ParagraphStyle("sec", fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=NAVY, spaceBefore=4)
    info = ParagraphStyle("inf", fontName="Helvetica", fontSize=8.5, leading=12, textColor=GRIGIO)
    tot_versato = tot_residuo = 0.0
    for p in pratiche:
        rate = [r for r in rows if r.pratica_id == p["id"]]
        versato = sum(r.importo_rata for r in rate if r.stato == "Pagata")
        residuo = sum(r.importo_rata for r in rate if r.stato != "Pagata")
        tot_versato += versato
        tot_residuo += residuo
        mostra = [r for r in rate if r.stato != "Pagata"] if solo_da_pagare else rate
        if solo_da_pagare and not mostra:
            continue
        blocco = [Paragraph(f"{p['tipo_atto']} n. {p['numero_atto']}", sec),
                  Paragraph(f"Ente: {p['ente']} · Importo dilazionato {_eur(p['importo_totale'])} in {p['numero_rate']} rate"
                            + (f" · interessi {str(p['tasso_interessi']).replace('.', ',')}% annuo" if p.get("tasso_interessi") else ""), info),
                  Spacer(1, 2.5 * mm)]
        if not solo_da_pagare:
            scadute = sum(1 for r in rate if r.stato != "Pagata" and r.data_scadenza_effettiva < oggi)
            blocco += [_box_totali([("Totale piano", _eur(versato + residuo)), ("Già versato", _eur(versato)),
                                    ("Da versare", _eur(residuo)), ("Rate scadute non pagate", str(scadute))]),
                       Spacer(1, 3 * mm)]
        story += [KeepTogether(blocco), _tabella_rate(mostra, oggi), Spacer(1, 7 * mm)]

    if len(pratiche) > 1 or solo_da_pagare:
        story += [_box_totali([("Totale già versato", _eur(tot_versato)), ("Totale da versare", _eur(tot_residuo))])]
    if solo_da_pagare and tot_residuo == 0:
        story += [Paragraph("Non ci sono rate da pagare.", info)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GRIGIO)
        canvas.drawString(15 * mm, 10 * mm, f"{nome_studio()} · documento informativo, fanno fede gli atti dell'ente impositore")
        canvas.drawRightString(195 * mm, 10 * mm, f"Pagina {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=18 * mm,
                      title=titolo, author=nome_studio()).build(story, onFirstPage=footer, onLaterPages=footer)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", c["ragione_sociale"]).strip("_")[:40] or "cliente"
    suffix = "rate_da_pagare" if solo_da_pagare else (f"piano_{pratiche[0]['numero_atto']}" if pratica_id else "piani")
    return buf.getvalue(), f"{slug}_{suffix}.pdf"


@router.get("/clienti/{cliente_id}/piano.pdf", dependencies=[Depends(require_staff)])
async def piano_pdf(cliente_id: str, pratica_id: Optional[str] = None, solo_da_pagare: bool = Query(False)):
    data, nome = await build_pdf(cliente_id, pratica_id, solo_da_pagare)
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{nome}"'})


async def build_sintesi_pdf(cliente_id: str) -> tuple[bytes, str]:
    """Situazione del singolo cliente per tipo di atto (stessi gruppi del report "Situazione clienti")."""
    from lib.sintesi import GRUPPI, sintesi_clienti, stati_testo
    c = await db.clienti.find_one({"id": cliente_id}, P)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    righe = await sintesi_clienti(cliente_id)
    oggi = today_iso()
    logo = await db.impostazioni.find_one({"key": "logo"})
    story = _header(logo, "Situazione delle pratiche", f"{c['ragione_sociale']} · C.F./P.IVA {c['codice_fiscale_piva']} · situazione al {_d(oggi)}")
    cell = ParagraphStyle("sc", fontName="Helvetica", fontSize=9, leading=12)
    info = ParagraphStyle("si", fontName="Helvetica", fontSize=8.5, leading=12, textColor=GRIGIO)
    data = [["Tipo di atto", "Pratiche", "Residuo da pagare", "Rate scadute non pagate"]]
    style = [("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9), ("BACKGROUND", (0, 0), (-1, 0), NAVY),
             ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("ALIGN", (2, 0), (3, -1), "RIGHT"), ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
             ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
             ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]
    r = righe[0] if righe else None
    for n, _ in GRUPPI:
        g = r["gruppi"][n] if r else None
        if not g or not stati_testo(g):
            continue
        data.append([Paragraph(f"<b>{escape(n)}</b>", cell), Paragraph(stati_testo(g), cell), _eur(g["residuo"]),
                     f"{g['rate_scadute']} · {_eur(g['scaduto'])}" if g["rate_scadute"] else "—"])
        if g["rate_scadute"]:
            style.append(("TEXTCOLOR", (3, len(data) - 1), (3, len(data) - 1), colors.HexColor("#B91C1C")))
    if len(data) == 1:
        story += [Paragraph("Nessuna pratica registrata.", info)]
    else:
        data.append([Paragraph("<b>Totale</b>", cell), "", _eur(r["residuo"]), _eur(r["scaduto"]) if r["scaduto"] else "—"])
        style += [("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F1F5F9")), ("FONT", (2, -1), (3, -1), "Helvetica-Bold", 9)]
        t = Table(data, colWidths=[52 * mm, 50 * mm, 38 * mm, 40 * mm])
        t.setStyle(TableStyle(style))
        story += [t, Spacer(1, 5 * mm),
                  Paragraph("Il residuo comprende tutte le rate non ancora registrate come pagate. Per il dettaglio delle scadenze fa fede il piano di ciascuna pratica.", info)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GRIGIO)
        canvas.drawString(15 * mm, 10 * mm, f"{nome_studio()} · documento informativo, fanno fede gli atti dell'ente impositore")
        canvas.drawRightString(195 * mm, 10 * mm, f"Pagina {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=18 * mm,
                      title="Situazione delle pratiche", author=nome_studio()).build(story, onFirstPage=footer, onLaterPages=footer)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", c["ragione_sociale"]).strip("_")[:40] or "cliente"
    return buf.getvalue(), f"{slug}_situazione_{oggi}.pdf"


async def _pdf_invio(cliente_id: str, pratica_id: Optional[str], solo: bool, sintesi: bool) -> tuple[bytes, str]:
    return await build_sintesi_pdf(cliente_id) if sintesi else await build_pdf(cliente_id, pratica_id, solo)


@router.get("/clienti/{cliente_id}/sintesi.pdf", dependencies=[Depends(require_staff)])
async def sintesi_pdf(cliente_id: str):
    data, nome = await build_sintesi_pdf(cliente_id)
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{nome}"'})


# ---------- Invio al cliente (link sicuro al PDF, valido 30 giorni) ----------
LINK_GIORNI = 30


async def _referente_email(c: dict) -> Optional[str]:
    if not c.get("referente_studio"):
        return None
    r = await db.referenti.find_one({"nome": c["referente_studio"]}, P)
    return (r or {}).get("email") or None


def _messaggio_default(c: dict, solo: bool, pratica: Optional[dict], sintesi: bool = False) -> str:
    cosa = ("la situazione aggiornata delle sue pratiche, suddivisa per tipo di atto, con il residuo ancora da pagare" if sintesi else
            "il promemoria delle rate ancora da pagare" if solo else
            f"il piano di rateizzazione dell'atto n. {pratica['numero_atto']}" if pratica else "il riepilogo dei piani di rateizzazione")
    return (f"Gentile {c['ragione_sociale']},\n\ncome d'accordo le inviamo {cosa}, {'aggiornata' if sintesi else 'aggiornato'} al {_d(today_iso())}, "
            f"con le scadenze e gli importi da versare.\n\nPer qualsiasi chiarimento può rispondere direttamente a questa email.\n\nCordiali saluti")


@router.get("/clienti/{cliente_id}/invio-anteprima", response_model=InvioAnteprimaOut, dependencies=[Depends(require_staff)])
async def invio_anteprima(cliente_id: str, pratica_id: Optional[str] = None, solo_da_pagare: bool = False, sintesi: bool = False):
    c = await db.clienti.find_one({"id": cliente_id}, P)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    pratica = await db.pratiche.find_one({"id": pratica_id, "cliente_id": cliente_id}, P) if pratica_id else None
    mittente = None
    if gmail_attivo():
        try:
            mittente = await gmail_indirizzo()
        except ConnectorError:
            mittente = None
    return InvioAnteprimaOut(mittente=mittente, destinatario=c.get("email"), risposte_a=await _referente_email(c), referente=c.get("referente_studio"),
                             oggetto=f"{nome_studio()} · {_oggetto(solo_da_pagare, sintesi)}",
                             messaggio=_messaggio_default(c, solo_da_pagare, pratica, sintesi))


def _oggetto(solo: bool, sintesi: bool) -> str:
    return "Situazione delle pratiche" if sintesi else "Rate da pagare" if solo else "Piano di rateizzazione"


@router.post("/clienti/{cliente_id}/invia-piano", response_model=InvioPianoOut)
async def invia_piano(cliente_id: str, body: InvioPianoIn, request: Request, member: dict = Depends(require_staff)):
    c = await db.clienti.find_one({"id": cliente_id}, P)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    to = (c.get("email") or "").strip()
    if not to or "@" not in to:
        raise HTTPException(status_code=422, detail="Il cliente non ha un indirizzo email: aggiungilo con Modifica")
    if body.pratica_id and not await db.pratiche.find_one({"id": body.pratica_id, "cliente_id": cliente_id}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="Pratica non trovata")
    pdf, nome_pdf = await _pdf_invio(cliente_id, body.pratica_id, body.solo_da_pagare, body.sintesi)
    reply = await _referente_email(c)
    testo = "".join(f"<p style='margin:0 0 12px'>{escape(par).replace(chr(10), '<br>')}</p>" for par in body.messaggio.strip().split("\n\n"))
    oggetto = f"{nome_studio()} · {_oggetto(body.solo_da_pagare, body.sintesi)}"
    pr = await db.pratiche.find_one({"id": body.pratica_id}, P) if body.pratica_id else None
    desc = ("Situazione per tipo di atto" if body.sintesi else "Rate da pagare" if body.solo_da_pagare else f"Piano {pr['tipo_atto']} n. {pr['numero_atto']}" if pr else "Riepilogo di tutte le pratiche")
    if gmail_attivo():  # invio dal Gmail dello studio con il PDF allegato
        html = (f'<div style="font-family:Arial,sans-serif;color:#0F2942;font-size:14px">{testo}'
                f'<p style="font-size:12px;color:#64748B">In allegato: {escape(nome_pdf)}</p></div>')
        try:
            await gmail_send(to=to, subject=oggetto, html=html, reply_to=reply, attachments=[(nome_pdf, pdf, "application/pdf")])
        except ConnectorError as e:
            raise HTTPException(status_code=503, detail=f"Invio da Gmail non riuscito: ricollega Gmail nella chat ({e.code})")
        await db.invii_email.insert_one({"cliente_id": cliente_id, "pratica_id": body.pratica_id, "to": to, "reply_to": reply,
                                         "tipo": "piano", "descrizione": f"{desc} (PDF allegato, da Gmail)", "inviato_da": member.get("email"),
                                         "solo_da_pagare": body.solo_da_pagare, "inviato_at": datetime.now(timezone.utc)})
        return InvioPianoOut(inviato_a=to, risposte_a=reply, link_valido_fino=None, allegato=True)
    origin = (request.headers.get("origin") or "").rstrip("/")
    if not origin.startswith("https://"):
        raise HTTPException(status_code=422, detail="Invio disponibile solo dall'app pubblicata in https")
    token = secrets.token_urlsafe(24)
    scade = datetime.now(timezone.utc) + timedelta(days=LINK_GIORNI)
    await db.pdf_link.insert_one({"token": token, "cliente_id": cliente_id, "pratica_id": body.pratica_id,
                                  "solo_da_pagare": body.solo_da_pagare, "sintesi": body.sintesi, "scade_at": scade, "creato_da": member.get("email")})
    link = f"{origin}/api/pubblico/piano/{token}"
    html = (f'<table role="presentation" width="100%"><tr><td style="padding:24px;font-family:Arial,sans-serif;color:#0F2942;font-size:14px">'
            f'{testo}'
            f'<p style="margin:20px 0"><a href="{escape(link)}" style="background:#0F2942;color:#ffffff;padding:10px 18px;border-radius:6px;text-decoration:none">Scarica {"la situazione" if body.sintesi else "il piano"} (PDF)</a></p>'
            f'<p style="font-size:12px;color:#64748B">Il collegamento resta valido fino al {scade.strftime("%d/%m/%Y")}.</p>'
            f'<p style="font-size:12px;color:#64748B">Inviato da {escape(nome_studio())}. Non chiediamo mai password o dati di pagamento via email.</p>'
            f'</td></tr></table>')
    try:
        await send_email(to=to, subject=oggetto, html=html, reply_to=reply)
    except EmailPaused:
        raise HTTPException(status_code=503, detail="Invio email sospeso: crediti Emergent insufficienti o integrazione disattivata")
    except Exception:
        raise HTTPException(status_code=502, detail="Invio email non riuscito, riprova più tardi")
    await db.invii_email.insert_one({"id": str(uuid.uuid4()), "link_token": token, "cliente_id": cliente_id, "pratica_id": body.pratica_id, "to": to, "reply_to": reply,
                                     "tipo": "piano", "descrizione": desc,
                                     "solo_da_pagare": body.solo_da_pagare, "inviato_da": member.get("email"),
                                     "inviato_at": datetime.now(timezone.utc)})
    return InvioPianoOut(inviato_a=to, risposte_a=reply, link_valido_fino=scade.date().isoformat())


@router.get("/pubblico/piano/{token}")
async def piano_pubblico(token: str):
    """Link inviato al cliente via email: nessun login, token casuale con scadenza."""
    t = await raw_db.pdf_link.find_one({"token": token}, P)
    studio = await raw_db.studi.find_one({"id": (t or {}).get("studio_id")}, P) if t else None
    if not studio or studio.get("stato") != "attivo":
        raise HTTPException(status_code=404, detail="Collegamento scaduto, revocato o non valido")
    imposta_studio(studio["id"], studio["nome"])
    scade = t["scade_at"].replace(tzinfo=timezone.utc) if t and t["scade_at"].tzinfo is None else (t or {}).get("scade_at")
    if not t or t.get("revocato") or scade < datetime.now(timezone.utc):
        raise HTTPException(status_code=404, detail="Collegamento scaduto, revocato o non valido")
    data, nome = await _pdf_invio(t["cliente_id"], t.get("pratica_id"), t.get("solo_da_pagare", False), t.get("sintesi", False))
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{nome}"'})


# ---------- Report mensile dello studio ----------
@router.get("/report/mensile.pdf", dependencies=[Depends(require_staff)])
async def report_mensile(mese: str = Query(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$")):
    return Response(content=await build_report(mese), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="report_{mese}.pdf"'})


async def build_report(mese: str) -> bytes:
    y, m = map(int, mese.split("-"))
    inizio = f"{mese}-01"
    fine = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)).isoformat()
    oggi = today_iso()
    pagate = await _rows(await db.scadenze.find({"stato": "Pagata", "data_pagamento": {"$gte": inizio, "$lte": fine}}, P)
                         .sort("data_pagamento", 1).to_list(5000))
    in_mese = await _rows(await db.scadenze.find({"data_scadenza_effettiva": {"$gte": inizio, "$lte": fine}}, P)
                          .sort("data_scadenza_effettiva", 1).to_list(5000))
    scadute = await _rows(await db.scadenze.find({"stato": {"$ne": "Pagata"}, "data_scadenza_effettiva": {"$lt": oggi}}, P)
                          .sort("data_scadenza_effettiva", 1).to_list(5000))
    logo = await db.impostazioni.find_one({"key": "logo"})
    nomi = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
    story = _header(logo, f"Report mensile · {nomi[m - 1]} {y}", f"Situazione dello studio al {_d(oggi)}")
    sec = ParagraphStyle("sec", fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=NAVY, spaceBefore=6)
    vuoto = ParagraphStyle("v", fontName="Helvetica", fontSize=9, textColor=GRIGIO)
    da_pagare_mese = [r for r in in_mese if r.stato != "Pagata"]
    story += [_box_totali([("Incassato nel mese", _eur(sum(r.importo_rata for r in pagate))),
                           ("In scadenza nel mese", _eur(sum(r.importo_rata for r in in_mese))),
                           ("Ancora da pagare nel mese", _eur(sum(r.importo_rata for r in da_pagare_mese))),
                           ("Scadute non pagate", f"{len(scadute)} · {_eur(sum(r.importo_rata for r in scadute))}")]), Spacer(1, 5 * mm)]

    def tabella(rows, data_col: str, titolo: str):
        out = [Paragraph(f"{titolo} ({len(rows)})", sec), Spacer(1, 2 * mm)]
        if not rows:
            return out + [Paragraph("Nessuna rata.", vuoto), Spacer(1, 4 * mm)]
        cell = ParagraphStyle("c", fontName="Helvetica", fontSize=8, leading=10)
        data = [["Data", "Cliente", "Atto", "Rata", "Importo", "Stato"]]
        for r in rows:
            stato = f"Pagata {_d(r.data_pagamento)}" if r.stato == "Pagata" else ("Scaduta" if r.data_scadenza_effettiva < oggi else "Da pagare")
            data.append([_d(getattr(r, data_col)), Paragraph(r.ragione_sociale, cell), Paragraph(f"{r.tipo_atto} n. {r.numero_atto}", cell),
                         f"{r.numero_rata}/{r.numero_rate}", _eur(r.importo_rata), stato])
        t = Table(data, colWidths=[20 * mm, 46 * mm, 50 * mm, 15 * mm, 24 * mm, 25 * mm], repeatRows=1)
        t.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8), ("FONT", (0, 1), (-1, -1), "Helvetica", 8),
                               ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("ALIGN", (4, 0), (4, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#E2E8F0"))]))
        return out + [t, Spacer(1, 6 * mm)]

    story += tabella(pagate, "data_pagamento", "Incassi del mese")
    story += tabella(in_mese, "data_scadenza_effettiva", "Rate in scadenza nel mese")
    story += tabella(scadute, "data_scadenza_effettiva", "Rate scadute non pagate (tutte)")

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GRIGIO)
        canvas.drawString(15 * mm, 10 * mm, f"{nome_studio()} · report interno")
        canvas.drawRightString(195 * mm, 10 * mm, f"Pagina {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=18 * mm,
                      title=f"Report {mese}", author=nome_studio()).build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


# ---------- Situazione clienti (sintesi per tipo di atto) ----------
@router.get("/report/clienti.pdf", dependencies=[Depends(require_staff)])
async def report_clienti():
    from reportlab.lib.pagesizes import landscape
    from lib.sintesi import GRUPPI, sintesi_clienti, stati_testo
    righe = await sintesi_clienti()
    oggi = today_iso()
    logo = await db.impostazioni.find_one({"key": "logo"})
    story = _header(logo, "Situazione clienti", f"Pratiche per tipo di atto e residuo da pagare · aggiornata al {_d(oggi)}")
    cell = ParagraphStyle("c", fontName="Helvetica", fontSize=7.8, leading=10)
    bold = ParagraphStyle("cb", parent=cell, fontName="Helvetica-Bold")
    head = ["Cliente"] + [n for n, _ in GRUPPI] + ["Residuo totale", "di cui scaduto"]
    data = [head]
    style = [("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8), ("BACKGROUND", (0, 0), (-1, 0), NAVY),
             ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("ALIGN", (5, 0), (6, -1), "RIGHT"), ("FONT", (5, 1), (6, -1), "Helvetica", 8),
             ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    tot = {n: 0.0 for n, _ in GRUPPI}
    for i, r in enumerate(righe, start=1):
        celle = [Paragraph(f"<b>{escape(r['cliente'])}</b><br/><font color='#64748B'>{escape(r['cf'])}"
                           f"{' · ' + escape(r['referente']) if r['referente'] else ''}</font>", cell)]
        for n, _ in GRUPPI:
            g = r["gruppi"][n]
            tot[n] += g["residuo"]
            testo = stati_testo(g)
            if not testo:
                celle.append(Paragraph("<font color='#94A3B8'>—</font>", cell))
                continue
            extra = f"<br/>residuo <b>{_eur(g['residuo'])}</b>" if g["residuo"] else "<br/>nulla da pagare"
            if g["rate_scadute"]:
                extra += f"<br/><font color='#B91C1C'>{g['rate_scadute']} rate scadute ({_eur(g['scaduto'])})</font>"
            if g["stati"]["Decaduta"]:
                testo = testo.replace("decadut", "<font color='#B91C1C'><b>decadut") + "</b></font>" if "decadut" in testo else testo
            celle.append(Paragraph(testo + extra, cell))
        celle += [_eur(r["residuo"]), _eur(r["scaduto"]) if r["scaduto"] else "—"]
        if r["scaduto"]:
            style.append(("TEXTCOLOR", (6, i), (6, i), colors.HexColor("#B91C1C")))
        data.append(celle)
    data.append([Paragraph("<b>TOTALE nome_studio()</b>", bold)] + [Paragraph(f"<b>{_eur(tot[n])}</b>", cell) for n, _ in GRUPPI]
                + [_eur(sum(r["residuo"] for r in righe)), _eur(sum(r["scaduto"] for r in righe))])
    style += [("BACKGROUND", (0, len(data) - 1), (-1, len(data) - 1), colors.HexColor("#F1F5F9")),
              ("FONT", (5, len(data) - 1), (6, len(data) - 1), "Helvetica-Bold", 8)]
    t = Table(data, colWidths=[62 * mm, 44 * mm, 44 * mm, 40 * mm, 34 * mm, 26 * mm, 24 * mm], repeatRows=1)
    t.setStyle(TableStyle(style))
    story += [t if righe else Paragraph("Nessun cliente in archivio.", cell)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GRIGIO)
        canvas.drawString(15 * mm, 10 * mm, f"{nome_studio()} · report interno")
        canvas.drawRightString(282 * mm, 10 * mm, f"Pagina {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=16 * mm,
                      title="Situazione clienti", author=nome_studio()).build(story, onFirstPage=footer, onLaterPages=footer)
    return Response(content=buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="situazione_clienti_{oggi}.pdf"'})
