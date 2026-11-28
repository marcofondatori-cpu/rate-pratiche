"""Account Google dello studio collegati via Emergent connectors: Gmail (invio ai clienti) e Google Calendar (rate).

Il token resta in memoria nel backend; mai nel browser, nei file o nei log."""

import asyncio
import base64
import hashlib
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from typing import Optional

import httpx

from lib.db import db, e_fondatore

logger = logging.getLogger(__name__)
CONNECTORS_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
_tokens: dict[str, tuple[str, float]] = {}
_profile: dict[str, str] = {}


class ConnectorError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _expiry(expires_at: Optional[str]) -> float:
    try:
        return datetime.fromisoformat(expires_at.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return time.time() + 300


async def provider_token(connection_id: str, fresh: bool = False) -> str:
    token, expires = _tokens.get(connection_id, ("", 0.0))
    if token and not fresh and time.time() < expires - 60:
        return token
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(CONNECTORS_BASE.rstrip("/") + "/connectors/v2/access-token",
                              headers={"Authorization": f"Bearer {os.environ['EMERGENT_LLM_KEY']}"},
                              json={"connection_id": connection_id})
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200:
        raise ConnectorError(body.get("code", "provider_error"), body.get("message", r.text[:200]))
    _tokens[connection_id] = (body["access_token"], _expiry(body.get("expires_at")))
    return body["access_token"]


async def call_provider(connection_id: str, method: str, url: str, **kwargs) -> httpx.Response:
    r = None
    fresh = False
    for tentativo in range(4):  # 401 → token nuovo; 429/5xx (errori temporanei di Google) → ritenta con attesa
        token = await provider_token(connection_id, fresh=fresh)
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.request(method, url, headers={"Authorization": f"Bearer {token}"}, **kwargs)
        if r.status_code == 401 and not fresh:
            fresh = True
            continue
        if r.status_code in (429, 500, 502, 503, 504) and tentativo < 3:
            await asyncio.sleep(2 * (tentativo + 1))
            continue
        return r
    return r


# ---------- Gmail ----------
def gmail_attivo() -> bool:
    return e_fondatore() and bool(os.environ.get("GMAIL_CONNECTION_ID"))


async def gmail_indirizzo() -> str:
    cid = os.environ["GMAIL_CONNECTION_ID"]
    if cid not in _profile:
        r = await call_provider(cid, "GET", "https://gmail.googleapis.com/gmail/v1/users/me/profile")
        if r.status_code != 200:
            raise ConnectorError("provider_error", f"Gmail profile {r.status_code}")
        _profile[cid] = r.json()["emailAddress"]
    return _profile[cid]


async def gmail_send(*, to: str, subject: str, html: str, reply_to: Optional[str] = None,
                     attachments: Optional[list[tuple[str, bytes, str]]] = None) -> str:
    """Invia dal Gmail dello studio. attachments: [(nome, bytes, mime)]. Ritorna l'id del messaggio."""
    cid = os.environ["GMAIL_CONNECTION_ID"]
    msg = EmailMessage()
    msg["From"] = formataddr((os.environ.get("EMAIL_FROM_NAME", ""), await gmail_indirizzo()))
    msg["To"] = to
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content("Questo messaggio è in formato HTML.")
    msg.add_alternative(html, subtype="html")
    for name, data, mime in attachments or []:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode().rstrip("=")
    r = await call_provider(cid, "POST", "https://gmail.googleapis.com/gmail/v1/users/me/messages/send", json={"raw": raw})
    if r.status_code >= 300:
        logger.warning("gmail send %s: %s", r.status_code, r.text[:300])
        raise ConnectorError("provider_error", f"Gmail ha rifiutato l'invio ({r.status_code})")
    return r.json().get("id", "")


# ---------- Google Calendar ----------
CAL_API = "https://www.googleapis.com/calendar/v3"
CAL_NOME = "Rate clienti · Atena Consulting"


def calendar_attivo() -> bool:
    return e_fondatore() and bool(os.environ.get("GCAL_CONNECTION_ID"))


async def _calendar_id(cid: str) -> str:
    """Calendario dedicato (creato una volta): l'utente può nasconderlo o cambiarne il colore in Google."""
    cfg = await db.impostazioni.find_one({"key": "gcal", "connection_id": cid})
    if cfg:
        r = await call_provider(cid, "GET", f"{CAL_API}/calendars/{cfg['calendar_id']}")
        if r.status_code == 200:
            return cfg["calendar_id"]
    r = await call_provider(cid, "POST", f"{CAL_API}/calendars", json={"summary": CAL_NOME, "timeZone": os.environ.get("APP_TZ", "Europe/Rome")})
    if r.status_code >= 300:
        raise ConnectorError("provider_error", f"Creazione calendario non riuscita ({r.status_code})")
    cal_id = r.json()["id"]
    await db.impostazioni.update_one({"key": "gcal"}, {"$set": {"connection_id": cid, "calendar_id": cal_id}}, upsert=True)
    await db.scadenze.update_many({}, {"$set": {"gcal_event_id": None, "gcal_hash": None}})  # nuovo calendario: ricrea gli eventi
    return cal_id


def _eur(v: float) -> str:
    return "€ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


async def sincronizza_calendario() -> dict:
    """Crea/aggiorna un evento di un giorno per ogni rata (pratiche non chiuse). Rate pagate → titolo "✓ PAGATA"."""
    cid = os.environ["GCAL_CONNECTION_ID"]
    cal = await _calendar_id(cid)
    app_url = os.environ.get("APP_URL", "").rstrip("/")
    pratiche = {p["id"]: p async for p in db.pratiche.find({}, {"_id": 0})}
    clienti = {c["id"]: c async for c in db.clienti.find({}, {"_id": 0})}
    creati = aggiornati = errori = 0
    async for s in db.scadenze.find({}, {"_id": 0}):
        p = pratiche.get(s["pratica_id"])
        c = clienti.get(p["cliente_id"]) if p else None
        if not p or not c:
            continue
        pagata = s["stato"] == "Pagata"
        if not s.get("gcal_event_id") and (pagata or p["stato_pratica"] in ("Completata", "Annullata")):
            continue  # niente eventi nuovi per rate già chiuse
        titolo = f"{'✓ PAGATA · ' if pagata else ''}{c['ragione_sociale']} · rata {s['numero_rata']}/{p['numero_rate']} · {_eur(s['importo_rata'])}"
        desc = (f"{p['tipo_atto']} n. {p['numero_atto']} ({p['ente']})\nCliente: {c['ragione_sociale']}\n"
                f"Importo rata: {_eur(s['importo_rata'])}\nReferente: {c.get('referente_studio') or '—'}\n"
                + (f"Pagata il {s.get('data_pagamento')}\n" if pagata else "") + (f"\n{app_url}/clienti/{c['id']}" if app_url else ""))
        giorno = s["data_scadenza_effettiva"]
        body = {"summary": titolo, "description": desc, "start": {"date": giorno},
                "end": {"date": (date.fromisoformat(giorno) + timedelta(days=1)).isoformat()},
                "colorId": "10" if pagata else "11", "transparency": "transparent",
                # rate da pagare: avviso il giorno prima alle 9:00 (evento di un giorno: 15 h prima della mezzanotte)
                "reminders": {"useDefault": False, "overrides": [] if pagata else [{"method": "popup", "minutes": 900}]}}
        h = hashlib.sha1(repr(sorted(body.items())).encode()).hexdigest()
        if s.get("gcal_hash") == h and s.get("gcal_event_id"):
            continue
        if s.get("gcal_event_id"):
            r = await call_provider(cid, "PATCH", f"{CAL_API}/calendars/{cal}/events/{s['gcal_event_id']}", json=body)
            if r.status_code in (404, 410):
                r = await call_provider(cid, "POST", f"{CAL_API}/calendars/{cal}/events", json=body)
                creati += r.status_code < 300
            else:
                aggiornati += r.status_code < 300
        else:
            r = await call_provider(cid, "POST", f"{CAL_API}/calendars/{cal}/events", json=body)
            creati += r.status_code < 300
        if r.status_code >= 300:
            errori += 1
            logger.warning("calendar %s: %s", r.status_code, r.text[:200])
            continue
        await db.scadenze.update_one({"id": s["id"]}, {"$set": {"gcal_event_id": r.json()["id"], "gcal_hash": h}})
    esito = {"at": datetime.now(timezone.utc), "creati": creati, "aggiornati": aggiornati, "errori": errori, "calendario": CAL_NOME}
    await db.impostazioni.update_one({"key": "gcal"}, {"$set": {"ultima_sync": esito}})
    return esito


# ---------- Google Sheets ----------
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"
SHEET_TITOLO = "Rate studio · Atena Consulting"
SHEET_TAB = "Rate"
SHEET_HEADER = ["Cliente", "CF / P.IVA", "Referente", "Tipo atto", "Numero atto", "Ente", "Stato pratica", "Rata",
                "Scadenza", "Capitale", "Interessi", "Importo rata", "Stato rata", "Data pagamento", "Pagata in ritardo"]


def sheets_attivo() -> bool:
    return e_fondatore() and bool(os.environ.get("GSHEETS_CONNECTION_ID"))


def _it(iso: Optional[str]) -> str:
    return date.fromisoformat(iso[:10]).strftime("%d/%m/%Y") if iso else ""


async def _spreadsheet_id(cid: str) -> str:
    """Foglio dedicato (creato una volta dall'app)."""
    cfg = await db.impostazioni.find_one({"key": "gsheets", "connection_id": cid})
    if cfg:
        r = await call_provider(cid, "GET", f"{SHEETS_API}/{cfg['spreadsheet_id']}", params={"fields": "spreadsheetId"})
        if r.status_code == 200:
            return cfg["spreadsheet_id"]
    r = await call_provider(cid, "POST", SHEETS_API, json={
        "properties": {"title": SHEET_TITOLO, "locale": "it_IT", "timeZone": os.environ.get("APP_TZ", "Europe/Rome")},
        "sheets": [{"properties": {"title": SHEET_TAB, "gridProperties": {"frozenRowCount": 1}}}]})
    if r.status_code >= 300:
        logger.warning("sheets create %s: %s", r.status_code, r.text[:500])
        raise ConnectorError("provider_error", f"Creazione foglio non riuscita ({r.status_code})")
    body = r.json()
    await db.impostazioni.update_one({"key": "gsheets"}, {"$set": {"connection_id": cid, "spreadsheet_id": body["spreadsheetId"],
                                                                     "url": body.get("spreadsheetUrl")}}, upsert=True)
    sheet_id = body["sheets"][0]["properties"]["sheetId"]
    await call_provider(cid, "POST", f"{SHEETS_API}/{body['spreadsheetId']}:batchUpdate", json={"requests": [
        {"repeatCell": {"range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 1},
                        "cell": {"userEnteredFormat": {"textFormat": {"bold": True}, "backgroundColor": {"red": 0.88, "green": 0.92, "blue": 0.96}}},
                        "fields": "userEnteredFormat(textFormat,backgroundColor)"}},
        {"setBasicFilter": {"filter": {"range": {"sheetId": sheet_id}}}},
        {"repeatCell": {"range": {"sheetId": sheet_id, "startRowIndex": 1, "startColumnIndex": 9, "endColumnIndex": 12},
                        "cell": {"userEnteredFormat": {"numberFormat": {"type": "CURRENCY", "pattern": "€ #,##0.00"}}},
                        "fields": "userEnteredFormat.numberFormat"}}]})
    return body["spreadsheetId"]


TAB_RIEPILOGO = "Riepilogo clienti"
RIEPILOGO_HEADER = ["Cliente", "CF / P.IVA", "Referente", "Pratiche", "Totale piani", "Versato", "Residuo",
                    "Rate scadute non pagate", "Importo scaduto", "Prossima scadenza", "Importo prossima rata"]
PREFISSO_REF = "Ref. "
TAB_ENTI = "Per ente"
ENTI_HEADER = ["Ente", "Pratiche aperte", "Rate da pagare", "Da pagare", "di cui scaduto", "Già versato", "Totale piani"]
TAB_INCASSI = "Incassi previsti"
INCASSI_HEADER = ["Mese", "Incassato", "Da incassare", "Rate da pagare"]
MESI_INCASSI = 24
MESI_PASSATI = 12
TAB_SINTESI = "Sintesi per cliente"
TAB_DECADENZE = "Rischio decadenza"
DECADENZE_HEADER = ["Livello", "Cliente", "Referente", "Tipo atto", "Numero atto", "Stato pratica", "Motivo",
                    "Termine", "Rate scadute", "Importo scaduto", "Decaduta in automatico"]
_MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]


def _tab_ref(nome: Optional[str]) -> str:
    pulito = "".join(ch for ch in (nome or "Senza referente") if ch not in "[]*?/\\:'").strip() or "Senza referente"
    return (PREFISSO_REF + pulito)[:90]


_nuove: set[str] = set()
ENTI_ORDINE = ["Agenzia delle Entrate", "ADER", "INPS", "Comune/Tributi Locali", "Altro"]


async def _grafico_incassi(cid: str, sid: str, sheet_id: int) -> None:
    """Grafico a colonne (una volta, alla creazione della scheda): da incassare per mese, prossimi 24 mesi."""
    src = lambda c: {"sourceRange": {"sources": [{"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": MESI_PASSATI + MESI_INCASSI + 1,
                                                  "startColumnIndex": c, "endColumnIndex": c + 1}]}}
    await call_provider(cid, "POST", f"{SHEETS_API}/{sid}:batchUpdate", json={"requests": [{"addChart": {"chart": {
        "spec": {"title": "Incassi: ultimi 12 mesi e previsti nei prossimi 24", "basicChart": {
            "chartType": "COLUMN", "legendPosition": "TOP_LEGEND", "headerCount": 1, "stackedType": "STACKED",
            "axis": [{"position": "BOTTOM_AXIS", "title": "Mese"}, {"position": "LEFT_AXIS", "title": "€"}],
            "domains": [{"domain": src(0)}],
            "series": [{"series": src(1), "targetAxis": "LEFT_AXIS", "color": {"red": 0.02, "green": 0.47, "blue": 0.34}},
                       {"series": src(2), "targetAxis": "LEFT_AXIS", "color": {"red": 0.06, "green": 0.16, "blue": 0.26}}]}},
        "position": {"overlayPosition": {"anchorCell": {"sheetId": sheet_id, "rowIndex": 1, "columnIndex": 4},
                                         "widthPixels": 760, "heightPixels": 380}}}}}]})


async def _assicura_schede(cid: str, sid: str, titoli: dict[str, list[int]]) -> dict[str, int]:
    """Crea le schede mancanti (intestazione in grassetto e bloccata, filtro, colonne in €). Ritorna titolo → sheetId."""
    r = await call_provider(cid, "GET", f"{SHEETS_API}/{sid}", params={"fields": "sheets.properties"})
    esistenti = {x["properties"]["title"]: x["properties"]["sheetId"] for x in r.json().get("sheets", [])}
    nuove = [t for t in titoli if t not in esistenti]
    _nuove.clear()
    _nuove.update(nuove)
    if nuove:
        r = await call_provider(cid, "POST", f"{SHEETS_API}/{sid}:batchUpdate", json={"requests": [
            {"addSheet": {"properties": {"title": t, "gridProperties": {"frozenRowCount": 1}}}} for t in nuove]})
        if r.status_code >= 300:
            raise ConnectorError("provider_error", f"Creazione schede non riuscita ({r.status_code})")
        for rep in r.json().get("replies", []):
            pr = rep["addSheet"]["properties"]
            esistenti[pr["title"]] = pr["sheetId"]
        req = []
        for t in nuove:
            sh = esistenti[t]
            req += [{"repeatCell": {"range": {"sheetId": sh, "startRowIndex": 0, "endRowIndex": 1},
                                    "cell": {"userEnteredFormat": {"textFormat": {"bold": True}, "backgroundColor": {"red": 0.88, "green": 0.92, "blue": 0.96}}},
                                    "fields": "userEnteredFormat(textFormat,backgroundColor)"}},
                    {"setBasicFilter": {"filter": {"range": {"sheetId": sh}}}}]
            for col in titoli[t]:
                req.append({"repeatCell": {"range": {"sheetId": sh, "startRowIndex": 1, "startColumnIndex": col, "endColumnIndex": col + 1},
                                           "cell": {"userEnteredFormat": {"numberFormat": {"type": "CURRENCY", "pattern": "€ #,##0.00"}}},
                                           "fields": "userEnteredFormat.numberFormat"}})
        await call_provider(cid, "POST", f"{SHEETS_API}/{sid}:batchUpdate", json={"requests": req})
    return esistenti


async def sincronizza_sheets() -> dict:
    """Riscrive le schede: "Rate" (tutte), "Riepilogo clienti" (versato/residuo) e una scheda per referente."""
    from lib.dates import today_iso
    cid = os.environ["GSHEETS_CONNECTION_ID"]
    sid = await _spreadsheet_id(cid)
    oggi = today_iso()
    pratiche = {p["id"]: p async for p in db.pratiche.find({}, {"_id": 0})}
    clienti = {c["id"]: c async for c in db.clienti.find({}, {"_id": 0})}
    rows, per_ref, tot, enti, mesi, incassati = [], {}, {}, {}, {}, {}
    async for s in db.scadenze.find({}, {"_id": 0}).sort([("data_scadenza_effettiva", 1), ("numero_rata", 1)]):
        p = pratiche.get(s["pratica_id"])
        c = clienti.get(p["cliente_id"]) if p else None
        if not p or not c:
            continue
        pagata = s["stato"] == "Pagata"
        ritardo = pagata and s.get("data_pagamento") and s["data_pagamento"] > s["data_scadenza_effettiva"]
        row = [c["ragione_sociale"], c["codice_fiscale_piva"], c.get("referente_studio") or "", p["tipo_atto"], p["numero_atto"],
               p["ente"], p["stato_pratica"], f"{s['numero_rata']}/{p['numero_rate']}", _it(s["data_scadenza_effettiva"]),
               s.get("quota_capitale", 0), s.get("interessi", 0), s["importo_rata"],
               "Pagata" if pagata else "Da pagare", _it(s.get("data_pagamento")), "Sì" if ritardo else ""]
        rows.append(row)
        per_ref.setdefault(_tab_ref(c.get("referente_studio")), []).append(row)
        t = tot.setdefault(c["id"], {"pratiche": set(), "totale": 0.0, "versato": 0.0, "scadute": 0, "imp_scad": 0.0, "prossima": None})
        e = enti.setdefault(p["ente"], {"pratiche": set(), "rate": 0, "da_pagare": 0.0, "scaduto": 0.0, "versato": 0.0})
        if p["stato_pratica"] in ("Attiva", "Decaduta"):
            e["pratiche"].add(p["id"])
        if pagata:
            e["versato"] += s["importo_rata"]
            k = (s.get("data_pagamento") or s["data_scadenza_effettiva"])[:7]
            incassati[k] = incassati.get(k, 0.0) + s["importo_rata"]
        else:
            e["rate"] += 1
            e["da_pagare"] += s["importo_rata"]
            if s["data_scadenza_effettiva"] < oggi:
                e["scaduto"] += s["importo_rata"]
            else:
                k = s["data_scadenza_effettiva"][:7]
                m_ = mesi.setdefault(k, [0.0, 0])
                m_[0] += s["importo_rata"]
                m_[1] += 1
        t["pratiche"].add(p["id"])
        t["totale"] += s["importo_rata"]
        if pagata:
            t["versato"] += s["importo_rata"]
        elif s["data_scadenza_effettiva"] < oggi:
            t["scadute"] += 1
            t["imp_scad"] += s["importo_rata"]
        elif t["prossima"] is None:
            t["prossima"] = s
    riepilogo = []
    for cid_cli, t in sorted(tot.items(), key=lambda x: clienti[x[0]]["ragione_sociale"].lower()):
        c = clienti[cid_cli]
        nx = t["prossima"]
        riepilogo.append([c["ragione_sociale"], c["codice_fiscale_piva"], c.get("referente_studio") or "", len(t["pratiche"]),
                          round(t["totale"], 2), round(t["versato"], 2), round(t["totale"] - t["versato"], 2), t["scadute"],
                          round(t["imp_scad"], 2), _it(nx["data_scadenza_effettiva"]) if nx else "", nx["importo_rata"] if nx else ""])
    if riepilogo:
        riepilogo.append(["TOTALE STUDIO", "", "", sum(r[3] for r in riepilogo), round(sum(r[4] for r in riepilogo), 2),
                          round(sum(r[5] for r in riepilogo), 2), round(sum(r[6] for r in riepilogo), 2), sum(r[7] for r in riepilogo),
                          round(sum(r[8] for r in riepilogo), 2), "", ""])
    righe_enti = []
    for nome in ENTI_ORDINE + sorted(set(enti) - set(ENTI_ORDINE)):
        e = enti.get(nome, {"pratiche": set(), "rate": 0, "da_pagare": 0.0, "scaduto": 0.0, "versato": 0.0})
        righe_enti.append([nome, len(e["pratiche"]), e["rate"], round(e["da_pagare"], 2), round(e["scaduto"], 2),
                           round(e["versato"], 2), round(e["da_pagare"] + e["versato"], 2)])
    righe_enti.append(["TOTALE"] + [round(sum(x[i] for x in righe_enti), 2) for i in range(1, 7)])
    y, m = int(oggi[:4]), int(oggi[5:7])
    righe_mesi = []
    for i in range(-MESI_PASSATI, MESI_INCASSI):
        yy, mm = y + (m - 1 + i) // 12, (m - 1 + i) % 12 + 1
        k = f"{yy}-{mm:02d}"
        v = mesi.get(k, [0.0, 0])
        righe_mesi.append([f"'{_MESI[mm - 1]} {yy}", round(incassati.get(k, 0.0), 2), round(v[0], 2), v[1]])
    oltre = sum(v[0] for k, v in mesi.items() if k >= f"{y + (m - 1 + MESI_INCASSI) // 12}-{(m - 1 + MESI_INCASSI) % 12 + 1:02d}")
    righe_mesi += [[], ["Oltre 24 mesi", "", round(oltre, 2), ""],
                   ["Rate già scadute non pagate (non incluse)", "", round(sum(e["scaduto"] for e in enti.values()), 2), ""]]
    from lib.decadenza import aggiorna_decadenze
    righe_dec = [["Decaduta" if d.livello == "superato" else "A rischio", d.ragione_sociale, d.referente_studio or "", d.tipo_atto,
                  d.numero_atto, d.stato_pratica, d.motivo, _it(d.data_limite), d.rate_scadute, round(d.importo_scaduto, 2),
                  "Sì" if d.decaduta_auto else ""] for d in sorted(await aggiorna_decadenze(), key=lambda d: (d.livello != "superato", d.ragione_sociale))]
    if not righe_dec:
        righe_dec = [["Nessuna pratica a rischio decadenza"]]
    from lib.sintesi import GRUPPI, sintesi_clienti, stati_testo
    sint = await sintesi_clienti()
    sint_head = ["Cliente", "CF / P.IVA", "Referente"]
    for n, _ in GRUPPI:
        sint_head += [f"{n} · pratiche", f"{n} · residuo"]
    sint_head += ["Residuo totale", "di cui scaduto", "Pratiche decadute"]
    righe_sint = []
    for x in sint:
        riga = [x["cliente"], x["cf"], x["referente"]]
        for n, _ in GRUPPI:
            g = x["gruppi"][n]
            riga += [stati_testo(g), round(g["residuo"], 2) if stati_testo(g) else ""]
        righe_sint.append(riga + [x["residuo"], x["scaduto"], x["decadute"]])
    cur_sint = [4 + 2 * i for i in range(len(GRUPPI))] + [3 + 2 * len(GRUPPI), 4 + 2 * len(GRUPPI)]
    schede = {SHEET_TAB: [9, 10, 11], TAB_RIEPILOGO: [4, 5, 6, 8, 10], TAB_SINTESI: cur_sint, TAB_ENTI: [3, 4, 5, 6], TAB_INCASSI: [1, 2], TAB_DECADENZE: [9],
              **{t: [9, 10, 11] for t in per_ref}}
    esistenti = await _assicura_schede(cid, sid, schede)
    if TAB_INCASSI in _nuove:
        await _grafico_incassi(cid, sid, esistenti[TAB_INCASSI])
    vecchie_ref = [t for t in esistenti if t.startswith(PREFISSO_REF) and t not in per_ref]  # referenti senza più rate: svuotate
    r = await call_provider(cid, "POST", f"{SHEETS_API}/{sid}/values:batchClear",
                            json={"ranges": [f"'{t}'!A:Z" for t in list(schede) + vecchie_ref]})
    if r.status_code >= 300:
        raise ConnectorError("provider_error", f"Pulizia foglio non riuscita ({r.status_code})")
    data = [{"range": f"'{SHEET_TAB}'!A1", "values": [SHEET_HEADER] + rows},
            {"range": f"'{TAB_RIEPILOGO}'!A1", "values": [RIEPILOGO_HEADER] + riepilogo},
            {"range": f"'{TAB_ENTI}'!A1", "values": [ENTI_HEADER] + righe_enti},
            {"range": f"'{TAB_INCASSI}'!A1", "values": [INCASSI_HEADER] + righe_mesi},
            {"range": f"'{TAB_DECADENZE}'!A1", "values": [DECADENZE_HEADER] + righe_dec},
            {"range": f"'{TAB_SINTESI}'!A1", "values": [sint_head] + righe_sint}]
    data += [{"range": f"'{t}'!A1", "values": [SHEET_HEADER] + rr} for t, rr in per_ref.items()]
    r = await call_provider(cid, "POST", f"{SHEETS_API}/{sid}/values:batchUpdate", json={"valueInputOption": "USER_ENTERED", "data": data})
    if r.status_code >= 300:
        raise ConnectorError("provider_error", f"Scrittura foglio non riuscita ({r.status_code})")
    esito = {"at": datetime.now(timezone.utc), "righe": len(rows), "schede": len(schede)}
    await db.impostazioni.update_one({"key": "gsheets"}, {"$set": {"ultima_sync": esito}})
    return esito
