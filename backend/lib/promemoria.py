"""Promemoria giornaliero: a ogni referente le sue rate (prossimi 7 giorni + in ritardo),
agli amministratori un riepilogo di tutto lo studio. Template solo lato server, dati sempre escapati."""

import logging
from datetime import date, datetime, timedelta, timezone
from html import escape

from lib.auth import IN_ENV
from lib.dates import today_iso
from lib.db import db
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
        con_email = {r["nome"] for r in referenti}
        saltati = sorted({r["referente"] or "(senza referente)" for r in rows} - con_email)

    admins = [solo_a] if solo_a else [u["email"] async for u in db.users.find({"role": "admin", "email": {"$nin": [None, ""]}, **IN_ENV}, {"email": 1})]
    subject = f"Riepilogo studio al {data_it}: {sum(r['ritardo'] for r in rows)} rate in ritardo, {sum(not r['ritardo'] for r in rows)} in scadenza"
    intro = f"Tutte le rate dello studio al {data_it}."
    if saltati:
        intro += f" Referenti senza email (non avvisati): {', '.join(saltati)}."
    for email in admins:
        await _send(email, subject, _render("Riepilogo amministratore", intro, rows, True, decadenze))

    esito = {"data": oggi, "inviati": inviati, "referenti_senza_email": saltati, "errori": errori,
             "rate": len(rows), "prova": bool(solo_a), "at": datetime.now(timezone.utc)}
    await db.promemoria_log.insert_one(dict(esito))
    logger.info("promemoria %s: %d inviati, %d errori", oggi, len(inviati), len(errori))
    return esito
