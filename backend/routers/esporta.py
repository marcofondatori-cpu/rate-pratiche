"""Esportazione completa dello Scadenziario rate fiscali in un unico file Excel (un foglio per tipo di dato).
I dati sono quelli dello studio dell'utente collegato: `db` aggiunge da solo il filtro dello studio
(e, per il collaboratore limitato, quello sui suoi clienti)."""

import io
from collections import defaultdict
from datetime import date, datetime

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from lib.auth import require_staff
from lib.dates import today_iso
from lib.db import db, nome_studio

router = APIRouter()
P = {"_id": 0}
NAVY = PatternFill("solid", fgColor="0F2942")
WH = Font(color="FFFFFF", bold=True)
EUR = '#,##0.00 €'
ROTTAMAZIONI = ("Rottamazione", "Rottamazione quinquies")


def _d(s):
    """Data ISO -> date per Excel (resta testo se non è una data)."""
    if not s:
        return None
    try:
        return date.fromisoformat(str(s)[:10])
    except ValueError:
        return s


def _sheet(wb: Workbook, title: str, heads: list[str], rows: list[list], money: tuple = (), dates: tuple = (), widths: dict | None = None):
    ws = wb.create_sheet(title)
    ws.append(heads)
    for i, h in enumerate(heads, 1):
        c = ws.cell(1, i); c.fill = NAVY; c.font = WH; c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = (widths or {}).get(h, max(12, min(40, len(h) + 4)))
    ws.row_dimensions[1].height = 32
    for r in rows:
        ws.append(r)
    for col in money:
        for (c,) in ws.iter_rows(min_row=2, min_col=col, max_col=col):
            c.number_format = EUR
    for col in dates:
        for (c,) in ws.iter_rows(min_row=2, min_col=col, max_col=col):
            c.number_format = "DD/MM/YYYY"
    ws.freeze_panes = "A2"
    if rows:
        ws.auto_filter.ref = ws.dimensions
    return ws


@router.get("/esporta/scadenziario")
async def esporta_scadenziario(member: dict = Depends(require_staff)):
    oggi = today_iso()
    clienti = {c["id"]: c async for c in db.clienti.find({}, P)}
    pratiche = [p async for p in db.pratiche.find({}, P)]
    pr = {p["id"]: p for p in pratiche}
    scad = [s async for s in db.scadenze.find({}, P).sort([("pratica_id", 1), ("numero_rata", 1)])]
    ricevute = {d["scadenza_id"]: d["filename"] async for d in db.documenti.find({"scadenza_id": {"$ne": None}}, {"_id": 0, "scadenza_id": 1, "filename": 1}) if d.get("scadenza_id")}
    doc_pratica = defaultdict(list)
    async for d in db.documenti.find({"pratica_id": {"$ne": None}, "scadenza_id": None}, {"_id": 0, "pratica_id": 1, "filename": 1}):
        doc_pratica[d["pratica_id"]].append(d["filename"])

    def stato(s):
        if s["stato"] == "Pagata":
            return "Pagata"
        return "Scaduta" if s["data_scadenza_effettiva"] < oggi else "Da pagare"

    per_pr = defaultdict(list)
    for s in scad:
        per_pr[s["pratica_id"]].append(s)

    def cli(p):
        c = clienti.get(p["cliente_id"]) or {}
        return [c.get("ragione_sociale", "(cliente non trovato)"), c.get("codice_fiscale_piva")]

    # ---- collegamenti: cartelle comprese in un atto e altri atti che riportano lo stesso numero
    per_numero = defaultdict(list)  # numero cartella/atto -> atti che lo riportano
    for p in pratiche:
        per_numero[str(p["numero_atto"]).strip()].append((p, "numero dell'atto"))
        for c in p.get("cartelle") or []:
            per_numero[str(c["numero"]).strip()].append((p, "cartella compresa"))

    def colleg(p):
        altri = set()
        for n in [str(p["numero_atto"]).strip()] + [str(c["numero"]).strip() for c in p.get("cartelle") or []]:
            for q, _ in per_numero[n]:
                if q["id"] != p["id"]:
                    altri.add(f'{q["tipo_atto"]} {q["numero_atto"]}')
        return ", ".join(sorted(altri))

    wb = Workbook(); wb.remove(wb.active)
    # ---- Riepilogo
    ws = wb.create_sheet("Riepilogo")
    ws["A1"] = f"Scadenziario rate fiscali · {nome_studio()}"; ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Esportato il {datetime.now().strftime('%d/%m/%Y %H:%M')} da {member.get('email') or member.get('name') or ''} · stato delle rate calcolato al {date.fromisoformat(oggi).strftime('%d/%m/%Y')}"
    righe = [("Clienti", len(clienti)), ("Avvisi bonari", sum(p["tipo_atto"] == "Avviso Bonario" for p in pratiche)),
             ("Cartelle esattoriali", sum(p["tipo_atto"] == "Cartella Esattoriale" for p in pratiche)),
             ("Rottamazioni", sum(p["tipo_atto"] in ROTTAMAZIONI for p in pratiche)),
             ("Altri atti (accertamenti e altro)", sum(p["tipo_atto"] not in ("Avviso Bonario", "Cartella Esattoriale", *ROTTAMAZIONI) for p in pratiche)),
             ("Piani rateali", len(pratiche)), ("Rate", len(scad)), ("Pagamenti registrati", sum(s["stato"] == "Pagata" for s in scad)),
             ("Rate scadute non pagate", sum(stato(s) == "Scaduta" for s in scad))]
    for i, (k, v) in enumerate(righe, start=4):
        ws.cell(i, 1, k); ws.cell(i, 2, v)
    ws.cell(14, 1, "Totale rate da pagare (comprese le scadute)"); ws.cell(14, 2, round(sum(s["importo_rata"] for s in scad if s["stato"] != "Pagata"), 2)).number_format = EUR
    ws.cell(15, 1, "Totale pagato"); ws.cell(15, 2, round(sum(s["importo_rata"] for s in scad if s["stato"] == "Pagata"), 2)).number_format = EUR
    ws.cell(17, 1, "Ogni atto ha un ID: lo stesso ID si ritrova nei fogli Piani rateali, Rate, Pagamenti e Collegamenti.").font = Font(italic=True, size=9)
    ws.column_dimensions["A"].width = 48; ws.column_dimensions["B"].width = 18

    # ---- Clienti
    n_atti = defaultdict(int)
    for p in pratiche:
        n_atti[p["cliente_id"]] += 1
    _sheet(wb, "Clienti", ["Ragione sociale", "Codice fiscale / P.IVA", "Email", "Referente dello studio", "Promemoria attivo", "Numero atti", "Note", "ID cliente"],
           [[c.get("ragione_sociale"), c.get("codice_fiscale_piva"), c.get("email"), c.get("referente_studio"),
             "Sì" if c.get("promemoria_attivo", True) else "No", n_atti[c["id"]], c.get("note"), c["id"]]
            for c in sorted(clienti.values(), key=lambda c: (c.get("ragione_sociale") or "").lower())],
           widths={"Ragione sociale": 34, "Note": 40, "ID cliente": 38, "Email": 30})

    # ---- Atti per tipo
    heads_atto = ["Cliente", "Codice fiscale / P.IVA", "Tipo atto", "Numero atto", "Ente", "Data notifica", "Importo totale", "Totale interessi",
                  "Stato pratica", "Ricevuto tramite lo studio", "Cartelle comprese", "Collegato ad altri atti", "Documenti allegati", "Note", "ID atto"]

    def riga_atto(p):
        cart = "; ".join(f'{c["numero"]}{" (" + format(c["importo"], ",.2f") + " €)" if c.get("importo") is not None else ""}' for c in p.get("cartelle") or [])
        return cli(p) + [p["tipo_atto"], p["numero_atto"], p["ente"], _d(p.get("data_notifica")), p.get("importo_totale"), p.get("totale_interessi") or 0,
                         p.get("stato_pratica"), "Sì" if p.get("tramite_studio") else "No", cart, colleg(p), "; ".join(doc_pratica.get(p["id"], [])),
                         p.get("note"), p["id"]]

    def ordina(lst):
        return sorted(lst, key=lambda p: ((clienti.get(p["cliente_id"]) or {}).get("ragione_sociale", ""), p.get("data_notifica") or "", p["numero_atto"]))

    w = {"Cliente": 30, "Cartelle comprese": 40, "Collegato ad altri atti": 34, "Note": 40, "ID atto": 38, "Documenti allegati": 34}
    for titolo, filtro in (("Avvisi bonari", lambda p: p["tipo_atto"] == "Avviso Bonario"),
                           ("Cartelle esattoriali", lambda p: p["tipo_atto"] == "Cartella Esattoriale"),
                           ("Rottamazioni", lambda p: p["tipo_atto"] in ROTTAMAZIONI),
                           ("Altri atti", lambda p: p["tipo_atto"] not in ("Avviso Bonario", "Cartella Esattoriale", *ROTTAMAZIONI))):
        _sheet(wb, titolo, heads_atto, [riga_atto(p) for p in ordina([p for p in pratiche if filtro(p)])], money=(7, 8), dates=(6,), widths=w)

    # ---- Piani rateali
    rows = []
    for p in ordina(pratiche):
        ss = per_pr[p["id"]]
        pag = [s for s in ss if s["stato"] == "Pagata"]; sca = [s for s in ss if stato(s) == "Scaduta"]; dap = [s for s in ss if stato(s) == "Da pagare"]
        prox = min((s["data_scadenza_effettiva"] for s in ss if s["stato"] != "Pagata"), default=None)
        rows.append(cli(p) + [p["tipo_atto"], p["numero_atto"], p.get("numero_rate"), p.get("cadenza_rate"), p.get("tasso_interessi") or 0,
                              "Sì" if p.get("piano_da_agenzia") else "No", len(ss), round(sum(s["importo_rata"] for s in ss), 2),
                              len(pag), round(sum(s["importo_rata"] for s in pag), 2), len(dap), round(sum(s["importo_rata"] for s in dap), 2),
                              len(sca), round(sum(s["importo_rata"] for s in sca), 2), _d(prox), p.get("stato_pratica"), p.get("decadenza_motivo"), p["id"]])
    _sheet(wb, "Piani rateali", ["Cliente", "Codice fiscale / P.IVA", "Tipo atto", "Numero atto", "Rate previste", "Cadenza", "Tasso interessi %",
                                 "Piano dal documento dell'ente", "Rate nel piano", "Totale piano", "Rate pagate", "Importo pagato", "Rate da pagare",
                                 "Importo da pagare", "Rate scadute", "Importo scaduto", "Prossima scadenza", "Stato pratica", "Motivo decadenza", "ID atto"],
           rows, money=(10, 12, 14, 16), dates=(17,), widths={"Cliente": 30, "Motivo decadenza": 36, "ID atto": 38})

    # ---- Rate
    def riga_s(s):
        p = pr.get(s["pratica_id"]) or {"cliente_id": None, "tipo_atto": "?", "numero_atto": "?", "id": s["pratica_id"]}
        return p, cli(p) if p.get("cliente_id") else ["(atto non trovato)", None]

    rows = []
    for s in sorted(scad, key=lambda s: (s["data_scadenza_effettiva"], s["numero_rata"])):
        p, c = riga_s(s)
        rows.append(c + [p["tipo_atto"], p["numero_atto"], s["numero_rata"], _d(s["data_scadenza_effettiva"]), s["importo_rata"], s.get("quota_capitale"),
                         s.get("interessi") or 0, stato(s), _d(s.get("data_pagamento")), s["id"], p["id"]])
    _sheet(wb, "Rate", ["Cliente", "Codice fiscale / P.IVA", "Tipo atto", "Numero atto", "Rata n.", "Scadenza", "Importo rata", "Quota capitale", "Interessi",
                        "Stato", "Data pagamento", "ID rata", "ID atto"], rows, money=(7, 8, 9), dates=(6, 11), widths={"Cliente": 30, "ID rata": 38, "ID atto": 38})

    # ---- Pagamenti
    rows = []
    for s in sorted([s for s in scad if s["stato"] == "Pagata"], key=lambda s: (s.get("data_pagamento") or "", s["numero_rata"])):
        p, c = riga_s(s)
        rit = (date.fromisoformat(s["data_pagamento"][:10]) - date.fromisoformat(s["data_scadenza_effettiva"])).days if s.get("data_pagamento") else None
        rows.append(c + [p["tipo_atto"], p["numero_atto"], s["numero_rata"], _d(s.get("data_pagamento")), s["importo_rata"], _d(s["data_scadenza_effettiva"]),
                         max(0, rit) if rit is not None else None, s.get("note_pagamento"), ricevute.get(s["id"]), s["id"], p["id"]])
    _sheet(wb, "Pagamenti", ["Cliente", "Codice fiscale / P.IVA", "Tipo atto", "Numero atto", "Rata n.", "Data pagamento", "Importo pagato", "Scadenza",
                             "Giorni di ritardo", "Note pagamento", "Ricevuta allegata", "ID rata", "ID atto"],
           rows, money=(7,), dates=(6, 8), widths={"Cliente": 30, "Note pagamento": 34, "Ricevuta allegata": 34, "ID rata": 38, "ID atto": 38})

    # ---- Collegamenti tra atti
    rows = []
    for p in ordina(pratiche):
        for c in p.get("cartelle") or []:
            n = str(c["numero"]).strip()
            altri = [q for q, _ in per_numero[n] if q["id"] != p["id"]]
            rows.append(cli(p) + [p["tipo_atto"], p["numero_atto"], "comprende la cartella", n, c.get("importo"), c.get("anno"),
                                  ", ".join(f'{q["tipo_atto"]} {q["numero_atto"]}' for q in altri) or None, ", ".join(q["id"] for q in altri) or None, p["id"]])
    _sheet(wb, "Collegamenti", ["Cliente", "Codice fiscale / P.IVA", "Atto", "Numero atto", "Collegamento", "Numero cartella", "Importo cartella", "Anno / ruolo",
                                "Presente anche in", "ID atti collegati", "ID atto"], rows, money=(7,),
           widths={"Cliente": 30, "Numero cartella": 24, "Presente anche in": 40, "ID atti collegati": 40, "ID atto": 38})

    buf = io.BytesIO(); wb.save(buf)
    nome = f"scadenziario_rate_fiscali_{oggi}.xlsx"
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store"})
