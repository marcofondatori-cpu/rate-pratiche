"""Promemoria giornaliero: a ogni referente le sue rate (prossimi 7 giorni + in ritardo),
agli amministratori un riepilogo di tutto lo studio. Template solo lato server, dati sempre escapati."""

import logging
import os

from lib.google import calendar_attivo, gmail_attivo, gmail_send, sheets_attivo, sincronizza_calendario, sincronizza_sheets
from datetime import date, datetime, timedelta, timezone
from html import escape

from lib.auth import IN_ENV
from lib.dates import today_iso
from lib.db import db, studio_corrente
from lib.decadenza import aggiorna_decadenze
from lib.email import EmailPaused, send_email

logger = logging.getLogger(__name__)
NAVY = "#0F2942"


def _eur(n: float) -> str:
    s = f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"€ {s}"


def _it(d: str) -> str:
    return date.fromisoformat(d).strftime("%d/%m/%Y")


async def _rate_aperte(oggi: str, tra7: str) -> list[dict]:
    """Rate non pagate con scadenza <= oggi+7 (include quelle in ritardo), arricchite con cliente/pratica."""
    scad = await db.scadenze.find({"stato": {"$ne": "Pagata"}, "data_scadenza_effettiva": {"$lte": tra7}}, {"_id": 0}) \
        .sort("data_scadenza_effettiva", 1).to_list(10000)
    pratiche = {p["id"]: p for p in await db.pratiche.find({"id": {"$in": list({s["pratica_id"] for s in scad})}}, {"_id": 0}).to_list(10000)}
    clienti = {c["id"]: c for c in await db.clienti.find({"id": {"$in": list({p["cliente_id"] for p in pratiche.values()})}}, {"_id": 0}).to_list(10000)}
    out = []
    for s in scad:
        p = pratiche.get(s["pratica_id"])
        c = clienti.get(p["cliente_id"]) if p else None
        if not p or not c or p.get("stato_pratica") == "Decaduta":
            continue
        out.append({**s, "ritardo": s["data_scadenza_effettiva"] < oggi, "cliente": c["ragione_sociale"],
                    "referente": c.get("referente_studio") or "", "tipo_atto": p["tipo_atto"],
                    "numero_atto": p["numero_atto"], "numero_rate": p["numero_rate"]})
    return out


def _table(rows: list[dict], con_referente: bool = False) -> str:
    if not rows:
        return '<p style="color:#64748B;margin:8px 0 20px">Nessuna rata.</p>'
    th = "padding:8px;text-align:left;font-size:11px;text-transform:uppercase;color:#64748B;border-bottom:1px solid #E2E8F0"
    td = "padding:8px;font-size:13px;border-bottom:1px solid #F1F5F9;color:#0F172A"
    head = ["Scadenza", "Cliente"] + (["Referente"] if con_referente else []) + ["Atto", "Rata", "Importo"]
    html = ['<table role="presentation" width="100%" cellspacing="0" style="border-collapse:collapse;margin:8px 0 20px"><tr>']
    html += [f'<th style="{th}">{h}</th>' for h in head] + ["</tr>"]
    for r in rows:
        cells = [_it(r["data_scadenza_effettiva"]), escape(r["cliente"])]
        if con_referente:
            cells.append(escape(r["referente"] or "—"))
        cells += [f'{escape(r["tipo_atto"])}<br><span style="color:#64748B;font-size:12px">{escape(r["numero_atto"])}</span>',
                  f'{r["numero_rata"]}/{r["numero_rate"]}', f'<strong>{_eur(r["importo_rata"])}</strong>']
        html.append("<tr>" + "".join(f'<td style="{td}">{c}</td>' for c in cells) + "</tr>")
    return "".join(html) + "</table>"


def _decadenze_html(items: list, con_referente: bool) -> str:
    if not items:
        return ""
    td = "padding:8px;font-size:13px;border-bottom:1px solid #F1F5F9;color:#0F172A"
    rows = []
    for d in items:
        stato = "DECADUTA" if d.livello == "superato" else "A RISCHIO"
        color = "#9E2A2B" if d.livello == "superato" else "#92400E"
        limite = f"<br><span style='color:#64748B;font-size:12px'>Limite: {_it(d.data_limite)}</span>" if d.data_limite else ""
        ref = f"<td style='{td}'>{escape(d.referente_studio or '—')}</td>" if con_referente else ""
        rows.append(f"<tr><td style='{td}'><strong style='color:{color}'>{stato}</strong></td><td style='{td}'>{escape(d.ragione_sociale)}</td>{ref}"
                    f"<td style='{td}'>{escape(d.tipo_atto)}<br><span style='color:#64748B;font-size:12px'>{escape(d.numero_atto)}</span></td>"
                    f"<td style='{td}'>{escape(d.motivo)}{limite}</td></tr>")
    return (f'<h3 style="font-size:15px;color:#9E2A2B;margin:8px 0 0">Pratiche a rischio decadenza ({len(items)})</h3>'
            '<table role="presentation" width="100%" cellspacing="0" style="border-collapse:collapse;margin:8px 0 20px">'
            + "".join(rows) + "</table>")


def _render(titolo: str, intro: str, rows: list[dict], con_referente: bool, decadenze: list | None = None) -> str:
    ritardo = [r for r in rows if r["ritardo"]]
    prossime = [r for r in rows if not r["ritardo"]]
    tot = lambda rs: _eur(sum(r["importo_rata"] for r in rs))  # noqa: E731
    return (
        '<table role="presentation" width="100%" cellspacing="0" style="background:#F8FAFC;padding:24px 0">'
        '<tr><td align="center"><table role="presentation" width="640" cellspacing="0" '
        'style="background:#FFFFFF;border:1px solid #E2E8F0;border-radius:8px;font-family:Arial,sans-serif">'
        f'<tr><td style="background:{NAVY};color:#FFFFFF;padding:20px 24px;border-radius:8px 8px 0 0">'
        f'<div style="font-size:12px;letter-spacing:2px;text-transform:uppercase;color:#93C5FD">Atena Consulting srl · Scadenziario</div>'
        f'<div style="font-size:20px;font-weight:bold;margin-top:4px">{escape(titolo)}</div></td></tr>'
        f'<tr><td style="padding:20px 24px"><p style="font-size:14px;color:#334155;margin:0 0 16px">{escape(intro)}</p>'
        f'{_decadenze_html(decadenze or [], con_referente)}'
        f'<h3 style="font-size:15px;color:#9E2A2B;margin:8px 0 0">Rate in ritardo ({len(ritardo)} · {tot(ritardo)})</h3>'
        f'{_table(ritardo, con_referente)}'
        f'<h3 style="font-size:15px;color:#92400E;margin:8px 0 0">In scadenza nei prossimi 7 giorni ({len(prossime)} · {tot(prossime)})</h3>'
        f'{_table(prossime, con_referente)}'
        '<p style="font-size:11px;color:#94A3B8;margin-top:24px">Email automatica inviata dallo scadenziario di Atena Consulting srl. '
        'Apri lo scadenziario dello studio per segnare i pagamenti.</p></td></tr></table></td></tr></table>'
    )


GIORNI_AVVISO_CLIENTE = 7


async def promemoria_clienti(oggi: str) -> tuple[list[str], list[str]]:
    """Avviso al cliente (solo clienti con promemoria_attivo) per le rate non pagate che scadono entro 7 giorni.
    Ogni rata viene ricordata una sola volta (scadenze.promemoria_cliente_at)."""
    entro = (date.fromisoformat(oggi) + timedelta(days=GIORNI_AVVISO_CLIENTE)).isoformat()
    inviati, errori = [], []
    async for c in db.clienti.find({"promemoria_attivo": True, "email": {"$nin": [None, ""]}}, {"_id": 0}):
        pratiche = {p["id"]: p for p in await db.pratiche.find({"cliente_id": c["id"], "stato_pratica": "Attiva"}, {"_id": 0}).to_list(500)}
        rate = await db.scadenze.find({"pratica_id": {"$in": list(pratiche)}, "stato": {"$ne": "Pagata"},
                                       "data_scadenza_effettiva": {"$gt": oggi, "$lte": entro},
                                       "promemoria_cliente_at": None}, {"_id": 0}).sort("data_scadenza_effettiva", 1).to_list(200)
        if not rate:
            continue
        ref = await db.referenti.find_one({"nome": c.get("referente_studio")}, {"_id": 0}) if c.get("referente_studio") else None
        righe = "".join(
            f"<tr><td style='padding:6px 8px;border-bottom:1px solid #E2E8F0'>{escape(pratiche[r['pratica_id']]['tipo_atto'])} n. {escape(pratiche[r['pratica_id']]['numero_atto'])}</td>"
            f"<td style='padding:6px 8px;border-bottom:1px solid #E2E8F0'>Rata {r['numero_rata']}/{pratiche[r['pratica_id']]['numero_rate']}</td>"
            f"<td style='padding:6px 8px;border-bottom:1px solid #E2E8F0'><b>{_it(r['data_scadenza_effettiva'])}</b></td>"
            f"<td style='padding:6px 8px;border-bottom:1px solid #E2E8F0;text-align:right'><b>{_eur(r['importo_rata'])}</b></td></tr>" for r in rate)
        studio = os.environ.get("EMAIL_FROM_NAME", "lo studio")
        html = (f'<table role="presentation" width="100%"><tr><td style="padding:24px;font-family:Arial,sans-serif;color:{NAVY};font-size:14px">'
                f"<p>Gentile {escape(c['ragione_sociale'])},</p><p>le ricordiamo le prossime rate in scadenza:</p>"
                f'<table role="presentation" style="border-collapse:collapse;font-size:13px">{righe}</table>'
                f"<p style='margin-top:16px'>Se ha già effettuato il pagamento non tenga conto di questo messaggio. Per chiarimenti può rispondere a questa email.</p>"
                f"<p>Cordiali saluti<br>{escape(studio)}</p>"
                f'<p style="font-size:12px;color:#64748B">Promemoria automatico inviato da {escape(studio)}. Non chiediamo mai password o dati di pagamento via email.</p>'
                f"</td></tr></table>")
        prima = _it(rate[0]["data_scadenza_effettiva"])
        try:
            if gmail_attivo():
                await gmail_send(to=c["email"], subject=f"{studio} · Promemoria rata in scadenza il {prima}", html=html,
                                 reply_to=(ref or {}).get("email") or None)
            else:
                await send_email(to=c["email"], subject=f"{studio} · Promemoria rata in scadenza il {prima}", html=html,
                                 reply_to=(ref or {}).get("email") or None)
        except EmailPaused as e:
            errori.append(f"{c['email']}: invio sospeso ({e})")
            break  # stato di fatturazione: inutile continuare
        except Exception as e:
            errori.append(f"{c['email']}: {type(e).__name__}")
            continue
        now = datetime.now(timezone.utc)
        await db.scadenze.update_many({"id": {"$in": [r["id"] for r in rate]}}, {"$set": {"promemoria_cliente_at": now}})
        await db.invii_email.insert_one({"cliente_id": c["id"], "to": c["email"], "tipo": "promemoria", "inviato_da": "automatico",
                                         "descrizione": f"Promemoria {len(rate)} rata/e in scadenza dal {prima}", "inviato_at": now,
                                         "scadenze_ids": [r["id"] for r in rate]})
        inviati.append(c["email"])
    return inviati, errori


async def _report_mensile(oggi: str, admins: list[str], inviati: list, errori: list) -> None:
    """Il 1° del mese: report PDF del mese appena chiuso (incassi) e del mese che inizia (rate in arrivo) agli admin."""
    from routers.stampa import build_report  # import locale: evita il ciclo lib → routers all'avvio
    d = date.fromisoformat(oggi)
    chiuso = (d - timedelta(days=1)).strftime("%Y-%m")
    nuovo = d.strftime("%Y-%m")
    if await db.report_inviati.find_one({"mese": nuovo}):
        return
    allegati = [(f"report_{chiuso}.pdf", await build_report(chiuso), "application/pdf"),
                (f"report_{nuovo}.pdf", await build_report(nuovo), "application/pdf")]
    html = (f"<div style='font-family:Arial,sans-serif;color:{NAVY};font-size:14px'><p>Buongiorno,</p>"
            f"<p>in allegato il report del mese appena chiuso ({_it(chiuso + '-01')[3:]}: incassi e rate scadute) "
            f"e quello del mese che inizia ({_it(nuovo + '-01')[3:]}: rate in arrivo).</p><p>Report automatico dello scadenziario.</p></div>")
    for to in admins:
        try:
            if gmail_attivo():
                await gmail_send(to=to, subject=f"Report mensile scadenziario · {_it(oggi)}", html=html, attachments=allegati)
            else:
                raise RuntimeError("Gmail non collegato: il report con allegati richiede Gmail")
            inviati.append(f"{to} (report mensile)")
        except Exception as e:
            errori.append(f"report {to}: {e}")
    await db.report_inviati.insert_one({"mese": nuovo, "at": datetime.now(timezone.utc), "a": admins})


async def esegui_promemoria(solo_a: str | None = None) -> dict:
    """Invia i promemoria. `solo_a`: email di un admin → invia solo a lui il riepilogo (prova manuale)."""
    oggi = today_iso()
    tra7 = (date.fromisoformat(oggi) + timedelta(days=7)).isoformat()
    rows = await _rate_aperte(oggi, tra7)
    decadenze = await aggiorna_decadenze()
    data_it = _it(oggi)
    inviati, saltati, errori = [], [], []

    async def _send(to: str, subject: str, html: str):
        try:
            await send_email(to=to, subject=subject, html=html)
            inviati.append(to)
        except EmailPaused as e:
            errori.append(f"{to}: invio sospeso ({e})")
        except Exception as e:  # un destinatario fallito non blocca gli altri
            errori.append(f"{to}: {type(e).__name__}")

    if not solo_a:
        referenti = await db.referenti.find({"email": {"$nin": [None, ""]}}, {"_id": 0}).to_list(500)
        for ref in referenti:
            mine = [r for r in rows if r["referente"] == ref["nome"]]
            mie_dec = [d for d in decadenze if (d.referente_studio or "") == ref["nome"]]
            subject = f"Rate dello studio al {data_it}: {sum(r['ritardo'] for r in mine)} in ritardo, {sum(not r['ritardo'] for r in mine)} in scadenza"
            await _send(ref["email"], subject, _render(f"Buongiorno {ref['nome']}",
                        f"Ecco le rate dei tuoi clienti al {data_it}.", mine, False, mie_dec))
        cli_inviati, cli_errori = await promemoria_clienti(oggi)
        inviati += cli_inviati
        errori += cli_errori
        con_email = {r["nome"] for r in referenti}
        saltati = sorted({r["referente"] or "(senza referente)" for r in rows} - con_email)

    admins = [solo_a] if solo_a else [u["email"] async for u in db.users.find({"role": "admin", "studio_id": studio_corrente(), "email": {"$nin": [None, ""]}, **IN_ENV}, {"email": 1})]
    subject = f"Riepilogo studio al {data_it}: {sum(r['ritardo'] for r in rows)} rate in ritardo, {sum(not r['ritardo'] for r in rows)} in scadenza"
    intro = f"Tutte le rate dello studio al {data_it}."
    if saltati:
        intro += f" Referenti senza email (non avvisati): {', '.join(saltati)}."
    for email in admins:
        await _send(email, subject, _render("Riepilogo amministratore", intro, rows, True, decadenze))

    if not solo_a and oggi.endswith("-01"):
        await _report_mensile(oggi, admins, inviati, errori)
    if not solo_a and calendar_attivo():
        try:
            await sincronizza_calendario()
        except Exception as e:
            errori.append(f"Google Calendar: {type(e).__name__}")
    if not solo_a and sheets_attivo():
        try:
            await sincronizza_sheets()
        except Exception as e:
            errori.append(f"Google Sheets: {type(e).__name__}")

    esito = {"data": oggi, "inviati": inviati, "referenti_senza_email": saltati, "errori": errori,
             "rate": len(rows), "prova": bool(solo_a), "at": datetime.now(timezone.utc)}
    await db.promemoria_log.insert_one(dict(esito))
    logger.info("promemoria %s: %d inviati, %d errori", oggi, len(inviati), len(errori))
    return esito


async def riepilogo_settimanale(solo_a: str | None = None) -> dict:
    """Lunedì mattina, agli admin dello studio corrente: rate della settimana (oggi → +7), rate in ritardo
    e pratiche a rischio decadenza. Stesso modello del riepilogo giornaliero."""
    oggi = today_iso()
    tra7 = (date.fromisoformat(oggi) + timedelta(days=7)).isoformat()
    rows = await _rate_aperte(oggi, tra7)
    rischio = [d for d in await aggiorna_decadenze() if d.livello == "attenzione"]
    settimana = [r for r in rows if not r["ritardo"]]
    admins = [solo_a] if solo_a else [u["email"] async for u in db.users.find(
        {"role": "admin", "studio_id": studio_corrente(), "email": {"$nin": [None, ""]}, **IN_ENV}, {"email": 1})]
    subject = (f"La settimana dello studio dal {_it(oggi)}: {len(settimana)} rate in scadenza, "
               f"{len(rischio)} pratiche a rischio")
    intro = f"Rate da pagare dal {_it(oggi)} al {_it(tra7)}, rate già scadute e pratiche a rischio decadenza."
    html = _render("Riepilogo della settimana", intro, rows, True, rischio)
    inviati, errori = [], []
    for to in admins:
        try:
            await send_email(to=to, subject=subject, html=html)
            inviati.append(to)
        except Exception as e:  # un destinatario fallito non blocca gli altri
            errori.append(f"{to}: {type(e).__name__}")
    logger.info("riepilogo settimanale %s: %d inviati, %d errori", oggi, len(inviati), len(errori))
    return {"inviati": inviati, "errori": errori, "rate_settimana": len(settimana), "pratiche_rischio": len(rischio)}
