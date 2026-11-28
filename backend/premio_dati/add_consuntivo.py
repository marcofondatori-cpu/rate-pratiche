"""Costo consuntivo TeamSystem (RATEIM) confrontato con cedolini e contabilità; indicatori ricalcolati su ore lavorate e costo con ratei."""
import json, os
from collections import defaultdict
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

D = os.path.dirname(os.path.abspath(__file__))
XL = os.path.join(D, "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx")
NAVY = PatternFill("solid", fgColor="0F2942"); WH = Font(color="FFFFFF", bold=True); B = Font(bold=True); RED = PatternFill("solid", fgColor="FDE2E2")
EUR = '#,##0 €'
num = lambda s: float(s.replace(".", "").replace(",", ".")) if s else 0.0  # noqa: E731
it = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731
K = ("ore", "lordo", "contributi", "straord_importo", "straord_contributi", "ratei", "contributi_ratei", "tfr", "totale")

R = {(r["dal"], r["al"]): r for r in json.load(open(os.path.join(D, "rateim_bellagio_due_2026.json")))}
somma = lambda r: {k: sum(d[k] for d in r["dipendenti"]) for k in K}  # noqa: E731
cum = {al: somma(R[(1, al)]) for (dal, al) in R if dal == 1}
ott = somma(R[(10, 10)])
per = {"Gen–Mar": (1, 3, cum[3]), "Apr–Giu": (4, 6, {k: cum[6][k] - cum[3][k] for k in K}), "Lug–Set": (7, 9, {k: cum[9][k] - cum[6][k] for k in K}), "Ott": (10, 10, ott)}
tot = {k: cum[9][k] + ott[k] for k in K}

wb = openpyxl.load_workbook(XL)
for _n in ("Consuntivo personale", "Scritture da fare", "Assenze per dipendente"):
    if _n in wb.sheetnames: del wb[_n]
cm = wb["Costo mensile"]
righe = [dict(zip([c.value for c in cm[1]], [c.value for c in r])) for r in cm.iter_rows(min_row=2)]
ced = defaultdict(lambda: defaultdict(float))
for r in righe:
    for nome, (m1, m2, _) in per.items():
        if m1 <= r["Mese"] <= m2:
            c = ced[nome]; c["ore"] += r["Ore retribuite (INPS)"] or 0; c["lordo"] += r["Totale lordo"] or 0; c["tfr"] += r["TFR del mese"] or 0
            c["contr"] += r["Contributi a carico ditta (INPS+INAIL)"] or 0
cc = json.load(open(os.path.join(D, "contabilita_completa_bellagio_due_2026.json")))
acc = {k: {a: num(cc[k].get(a, ["", ""])[1]) for a in ("72/**/***", "72/05/***", "72/15/***", "72/20/***")} for k in ("03", "06", "09", "10")}
fine = {"Gen–Mar": ("03", None), "Apr–Giu": ("06", "03"), "Lug–Set": ("09", "06"), "Ott": ("10", "09")}
contab = {n: {a: acc[e][a] - (acc[p][a] if p else 0) for a in acc[e]} for n, (e, p) in fine.items()}

ws = wb.create_sheet("Consuntivo personale", 2)
ws["A1"] = "Costo del personale a consuntivo (TeamSystem) confrontato con cedolini e contabilità · Bellagio due srl · 2026"; ws["A1"].font = Font(bold=True, size=13)
ws["A2"] = ("Il costo consuntivo comprende anche i ratei maturati (tredicesima, quattordicesima, ferie e permessi) con i loro contributi: è il costo vero del personale per competenza. "
            "Le ore del consuntivo sono le ore effettivamente lavorate; quelle dei cedolini sono le ore retribuite (comprese ferie, permessi e festività).")
ws["A2"].alignment = Alignment(wrap_text=True); ws.merge_cells("A2:H2"); ws.row_dimensions[2].height = 45
hd = ["Voce", "Gen–Mar", "Apr–Giu", "Lug–Set", "Ott", "Gen–Ott", "Nota"]
for i, c in enumerate(hd, 1):
    x = ws.cell(4, i, c); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True)
P = list(per)
def riga(nome, vals, fmt=EUR, nota="", bold=False, warn=False):
    ws.append([nome] + [round(v, 2) for v in vals] + [round(sum(vals), 2), nota])
    for c in range(2, 7): ws.cell(ws.max_row, c).number_format = fmt
    if bold: [setattr(ws.cell(ws.max_row, c), "font", B) for c in range(1, 7)]
    if warn: ws.cell(ws.max_row, 7).fill = RED
    ws.cell(ws.max_row, 7).alignment = Alignment(wrap_text=True, vertical="top")
riga("CONSUNTIVO · ore lavorate", [per[p][2]["ore"] for p in P], "#,##0", bold=True)
riga("Cedolini · ore retribuite", [ced[p]["ore"] for p in P], "#,##0", "La differenza sono ore pagate ma non lavorate (ferie, permessi, festività, malattia).")
riga("Ore non lavorate in %", [(ced[p]["ore"] - per[p][2]["ore"]) / ced[p]["ore"] for p in P[:4]] , "0.0%")
ws.cell(ws.max_row, 6, (sum(ced[p]["ore"] for p in P) - tot["ore"]) / sum(ced[p]["ore"] for p in P)).number_format = "0.0%"
ws.append([])
riga("CONSUNTIVO · retribuzione lorda (con straordinari)", [per[p][2]["lordo"] + per[p][2]["straord_importo"] for p in P], bold=True)
riga("Cedolini · totale lordo", [ced[p]["lordo"] for p in P], nota="I cedolini comprendono anche tredicesima/quattordicesima pagate e conguagli: per questo differiscono dal consuntivo, che le distribuisce come ratei.")
riga("Contabilità · salari e stipendi", [contab[p]["72/05/***"] for p in P], nota="Ottobre non ancora registrato in contabilità.", warn=True)
ws.append([])
riga("CONSUNTIVO · contributi ditta (anche su straordinari)", [per[p][2]["contributi"] + per[p][2]["straord_contributi"] for p in P], bold=True)
riga("Stima dai cedolini (oneri sociali contabili ripartiti)", [ced[p]["contr"] for p in P])
riga("Contabilità · oneri sociali", [contab[p]["72/15/***"] for p in P])
ws.append([])
riga("CONSUNTIVO · ratei maturati (13ª, 14ª, ferie, permessi)", [per[p][2]["ratei"] for p in P], bold=True, nota="Costo di competenza non ancora pagato: in contabilità si registra solo a fine anno o al pagamento.", warn=True)
riga("CONSUNTIVO · contributi sui ratei", [per[p][2]["contributi_ratei"] for p in P])
ws.append([])
riga("CONSUNTIVO · TFR maturato", [per[p][2]["tfr"] for p in P], bold=True)
riga("Cedolini · TFR del mese", [ced[p]["tfr"] for p in P])
riga("Contabilità · TFR", [contab[p]["72/20/***"] for p in P], nota="In contabilità il TFR è quasi assente: va registrato l'accantonamento (o il versamento al fondo/tesoreria INPS).", warn=True)
ws.append([])
riga("CONSUNTIVO · COSTO TOTALE DEL PERSONALE", [per[p][2]["totale"] for p in P], bold=True)
my = [ced[p]["lordo"] + ced[p]["tfr"] + ced[p]["contr"] for p in P]
riga("Costo usato finora nel file (cedolini)", my)
riga("Contabilità · costi per il personale", [contab[p]["72/**/***"] for p in P], nota="Mancano ratei, TFR e il mese di ottobre.", warn=True)
riga("Differenza consuntivo − contabilità", [per[p][2]["totale"] - contab[p]["72/**/***"] for p in P], bold=True)
ws.append([])
riga("CONSUNTIVO · costo per ora lavorata", [per[p][2]["totale"] / per[p][2]["ore"] for p in P], '#,##0.00 €', bold=True)
ws.cell(ws.max_row, 6, tot["totale"] / tot["ore"]).number_format = '#,##0.00 €'
riga("Costo per ora retribuita usato finora", [my[i] / ced[p]["ore"] for i, p in enumerate(P)], '#,##0.00 €')
ws.cell(ws.max_row, 6, sum(my) / sum(ced[p]["ore"] for p in P)).number_format = '#,##0.00 €'
for col, w in zip("ABCDEFG", (52, 13, 13, 13, 13, 14, 70)): ws.column_dimensions[col].width = w

# per dipendente gen–ott
r0 = ws.max_row + 3
ws.cell(r0 - 1, 1, "Per dipendente · gennaio–ottobre").font = B
hd2 = ["Dipendente (matricola)", "Ore lavorate", "Ore retribuite (cedolini)", "Lordo consuntivo", "Lordo cedolini", "Ratei maturati", "Costo totale consuntivo", "Costo per ora lavorata"]
for i, c in enumerate(hd2, 1):
    x = ws.cell(r0, i, c); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True)
pd = defaultdict(lambda: defaultdict(float))
for key in ((1, 9), (10, 10)):
    for d in R[key]["dipendenti"]:
        p_ = pd[d["nome"]]; p_["mat"] = d["matricola"]
        for k in K: p_[k] += d[k]
cn = defaultdict(lambda: defaultdict(float))
for r in righe:
    n = " ".join((r["Dipendente"] or "").upper().split())
    cn[n]["ore"] += r["Ore retribuite (INPS)"] or 0; cn[n]["lordo"] += r["Totale lordo"] or 0
for n, p_ in sorted(pd.items()):
    ws.append([f"{n.title()} ({p_['mat']})", p_["ore"], round(cn[n]["ore"], 1), round(p_["lordo"] + p_["straord_importo"], 2), round(cn[n]["lordo"], 2), round(p_["ratei"], 2),
               round(p_["totale"], 2), round(p_["totale"] / p_["ore"], 2) if p_["ore"] else None])
    for c in (4, 5, 6, 7): ws.cell(ws.max_row, c).number_format = EUR
    ws.cell(ws.max_row, 8).number_format = '#,##0.00 €'
ws.append(["Totale", tot["ore"], round(sum(c["ore"] for c in cn.values()), 1), round(tot["lordo"] + tot["straord_importo"], 2), round(sum(c["lordo"] for c in cn.values()), 2),
           round(tot["ratei"], 2), round(tot["totale"], 2), round(tot["totale"] / tot["ore"], 2)])
for c in range(1, 9): ws.cell(ws.max_row, c).font = B
for c in (4, 5, 6, 7): ws.cell(ws.max_row, c).number_format = EUR

# indicatori ricalcolati
VA = 146299.66
vend = sum(v for v in [wb["Vendite mensili"].cell(r, 7).value for r in range(5, 15)] if isinstance(v, (int, float)))
ri = ws.max_row + 3
ws.cell(ri, 1, "Indicatori ricalcolati sulle ore lavorate e sul costo a consuntivo (gen–ott)").font = B
rows = [("Vendite per ora lavorata", vend / tot["ore"], vend / sum(c["ore"] for c in ced.values())),
        ("Valore aggiunto per ora lavorata", VA / tot["ore"], VA / sum(c["ore"] for c in ced.values())),
        ("Costo del personale per ora lavorata", tot["totale"] / tot["ore"], sum(my) / sum(c["ore"] for c in ced.values())),
        ("Incidenza del costo del personale sulle vendite", tot["totale"] / vend, sum(my) / vend),
        ("Valore aggiunto / costo del personale", VA / tot["totale"], VA / sum(my))]
for i, c in enumerate(["Indicatore", "Con il consuntivo", "Usato finora"], 1):
    x = ws.cell(ri + 1, i, c); x.fill = NAVY; x.font = WH
for j, (n, a, b) in enumerate(rows, start=ri + 2):
    ws.cell(j, 1, n); ws.cell(j, 2, round(a, 4)); ws.cell(j, 3, round(b, 4))
    f = "0.0%" if "Incidenza" in n else ("0.00" if "/" in n else '#,##0.00 €')
    ws.cell(j, 2).number_format = f; ws.cell(j, 3).number_format = f
# ---------- Scritture da fare (proposta da verificare con lo studio paghe)
ott_ced = [r for r in righe if r["Mese"] == 10]
lordo_ott = sum(r["Totale lordo"] or 0 for r in ott_ced); netto_ott = sum(r["Netto in busta"] or 0 for r in ott_ced)
cdip_ott = sum(r["Contributi a carico dipendente"] or 0 for r in ott_ced); rit_ott = lordo_ott - netto_ott - cdip_ott
sal_reg = acc["10"]["72/05/***"]; one_reg = acc["10"]["72/15/***"]; tfr_reg = acc["10"]["72/20/***"]
retr_cons = tot["lordo"] + tot["straord_importo"] + tot["ratei"]; contr_cons = tot["contributi"] + tot["straord_contributi"] + tot["contributi_ratei"]
contr_ott = ott["contributi"] + ott["straord_contributi"]
ratei_da = retr_cons - sal_reg - lordo_ott; contr_ratei_da = contr_cons - one_reg - contr_ott; tfr_da = tot["tfr"] - tfr_reg
sc = wb.create_sheet("Scritture da fare", 3)
sc["A1"] = "Registrazioni mancanti in contabilità per il personale · Bellagio due srl · al 31/10/2026"; sc["A1"].font = Font(bold=True, size=13)
sc["A2"] = ("PROPOSTA da verificare con lo studio paghe e il commercialista prima di registrare. Importi calcolati per differenza tra il costo a consuntivo (TeamSystem), "
            "i cedolini di ottobre e i saldi della situazione contabile al 31/10/2026. Le scritture di rateo/TFR si possono fare a fine periodo e stornare all'apertura del successivo.")
sc["A2"].alignment = Alignment(wrap_text=True); sc.merge_cells("A2:F2"); sc.row_dimensions[2].height = 50
for i, c in enumerate(["N.", "Descrizione", "Dare", "Avere", "Importo", "Come è calcolato"], 1):
    x = sc.cell(4, i, c); x.fill = NAVY; x.font = WH
SCR = [
    (1, "Retribuzioni di ottobre (cedolini)", "72/05 Salari e stipendi", "Debiti v/dipendenti (netto)", netto_ott, "Netto in busta dei cedolini di ottobre"),
    ("", "", "", "Debiti v/INPS (quota dipendente)", cdip_ott, "Contributi a carico dei dipendenti, ottobre"),
    ("", "", "", "Erario c/ritenute (IRPEF e addizionali)", rit_ott, "Lordo − netto − contributi dipendente"),
    ("", "Totale scrittura 1", "", "", lordo_ott, "Totale lordo dei cedolini di ottobre"),
    (2, "Contributi a carico ditta di ottobre", "72/15 Oneri sociali", "Debiti v/INPS", contr_ott, "Contributi ditta di ottobre dal consuntivo"),
    (3, "Ratei di 13ª, 14ª, ferie e permessi maturati e non pagati", "72/05 Salari e stipendi", "Ratei passivi / Debiti v/dipendenti per ferie e mensilità aggiuntive",
     ratei_da, "Retribuzioni + ratei a consuntivo gen–ott − salari registrati − retribuzioni di ottobre"),
    (4, "Contributi sui ratei", "72/15 Oneri sociali", "Debiti v/INPS per contributi su ratei", contr_ratei_da,
     "Contributi a consuntivo gen–ott (anche su ratei) − oneri sociali registrati − contributi di ottobre"),
    (5, "Quote di TFR maturate gen–ott", "72/20 Trattamento di fine rapporto", "31/05 Fondo TFR (o Debiti v/Fondo Tesoreria INPS / fondi pensione)", tfr_da,
     "TFR a consuntivo gen–ott − TFR già registrato (510,98 €)"),
]
for row in SCR:
    sc.append(list(row[:4]) + [round(row[4], 2), row[5]])
    sc.cell(sc.max_row, 5).number_format = '#,##0.00 €'
    if row[1].startswith("Totale"): [setattr(sc.cell(sc.max_row, c), "font", B) for c in range(1, 7)]
tot_scr = lordo_ott + contr_ott + ratei_da + contr_ratei_da + tfr_da
sc.append(["", "TOTALE COSTI DA REGISTRARE", "", "", round(tot_scr, 2), "Costo a consuntivo gen–ott − costi del personale registrati (esclusi altri costi del personale 106,56 €)"])
for c in range(1, 7): sc.cell(sc.max_row, c).font = B
sc.cell(sc.max_row, 5).number_format = '#,##0.00 €'
sc.append(["", "Controllo", "", "", round(tot["totale"] - (sal_reg + one_reg + tfr_reg), 2), "Deve coincidere con il totale qui sopra"])
sc.cell(sc.max_row, 5).number_format = '#,##0.00 €'
for col, w in zip("ABCDEF", (5, 46, 30, 52, 14, 70)): sc.column_dimensions[col].width = w
for r in sc.iter_rows(min_row=5):
    for c in r: c.alignment = Alignment(wrap_text=True, vertical="top")

# ---------- Assenze per dipendente e effetto sul premio
sim = wb["Simulazione premio"]
par = {}; rr = 5
while sim.cell(rr, 4).value is not None: par[sim.cell(rr, 1).value.split(" (")[0]] = sim.cell(rr, 4).value; rr += 1
rr = next(x for x in range(rr, rr + 30) if sim.cell(x, 1).value == "Indicatore") + 1; q = 0
while sim.cell(rr, 1).value and not str(sim.cell(rr, 1).value).startswith("Quota aziendale"):
    _n, w_, dz, s_, o_, res = (sim.cell(rr, c).value for c in range(1, 7))
    if isinstance(o_, str):
        _m = par.get("Miglioramento degli indicatori per il monte pieno", 0.30); o_ = s_ * (1 + _m) if dz == "più alto" else s_ * (1 - _m)
    q += w_ * max(0, min(1.2, (s_ - res) / (s_ - o_) if dz == "più basso" else (res - s_) / (o_ - s_))); rr += 1
q = min(1, q); PM = par["Monte premi aziendale"]; OP_R = par["Ore di un tempo pieno nel periodo"]; OP_L = par["Ore lavorate di un tempo pieno nel periodo"]; FRC = par["Franchigia di malattia che non riduce il premio"]
hdr = next(x for x in range(rr, rr + 10) if sim.cell(x, 1).value == "Dipendente")
wa = wb.create_sheet("Assenze per dipendente", 3)
wa["A1"] = "Ore pagate ma non lavorate per dipendente (gen–ott 2026) e effetto sul premio"; wa["A1"].font = Font(bold=True, size=13)
wa["A2"] = ("Ore pagate = ore retribuite nei cedolini; ore lavorate = consuntivo TeamSystem. La differenza comprende ferie, permessi, festività, malattia e altre assenze retribuite "
            f"(il dettaglio per tipo è nei cedolini). Premio calcolato con il monte pieno di {PM:,.0f} € (obiettivi raggiunti), ripartito in proporzione alle ore di ciascuna base.").replace(",", ".")
wa["A2"].alignment = Alignment(wrap_text=True); wa.merge_cells("A2:J2"); wa.row_dimensions[2].height = 45
hh = ["Dipendente", "Reparto", "Ore pagate", "Ore lavorate", "Ore non lavorate", "% non lavorate", "Cessato", "Premio su ore lavorate", "Premio su ore pagate", "Differenza",
      "Ferie, ROL, festività", "Malattia", "Altre non retribuite", "Premio opzione C"]
for i, c in enumerate(hh, 1):
    x = wa.cell(4, i, c); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True)
x = hdr + 1; tl = tr = 0
_ok = lambda c: not (c == "Sì" and par.get("Premio anche ai cessati nel periodo") != "Sì")  # noqa: E731
_rows = []; y = hdr + 1
while sim.cell(y, 1).value and sim.cell(y, 1).value != "Totale":
    _orr, _ol = sim.cell(y, 13).value or 0, sim.cell(y, 14).value or 0; _t, _m = sim.cell(y, 17).value or 0, sim.cell(y, 18).value or 0
    if _ok(sim.cell(y, 6).value): _rows.append((_ol, _orr, min(_orr, _ol + _t + min(_m, FRC))))
    y += 1
SL, SR, SC = (sum(r[k] for r in _rows) or 1 for k in range(3)); ER = PM  # confronto tra le basi con il monte pieno
while sim.cell(x, 1).value and sim.cell(x, 1).value != "Totale":
    nome, _cf, rep, _o, _q, cess = (sim.cell(x, c).value for c in range(1, 7)); orr, olav = sim.cell(x, 13).value or 0, sim.cell(x, 14).value or 0
    ok = _ok(cess)
    pl = ER * olav / SL if ok else 0; pr_ = ER * orr / SR if ok else 0; tl += pl; tr += pr_
    tut, mal, alt = (sim.cell(x, c).value or 0 for c in (17, 18, 19))
    pc = ER * min(orr, olav + tut + min(mal, FRC)) / SC if ok else 0; tc_ = globals().get("tc_", 0) + pc; globals()["tc_"] = tc_
    wa.append([nome, rep, orr, olav, round(orr - olav, 1), (orr - olav) / orr if orr else None, cess, round(pl, 2), round(pr_, 2), round(pl - pr_, 2), tut, mal, alt, round(pc, 2)])
    wa.cell(wa.max_row, 14).number_format = '#,##0.00 €' 
    wa.cell(wa.max_row, 6).number_format = "0.0%"
    for c in (8, 9, 10): wa.cell(wa.max_row, c).number_format = '#,##0.00 €'
    x += 1
wa.append(["Totale", "", f"=SUM(C5:C{wa.max_row})", f"=SUM(D5:D{wa.max_row})", f"=SUM(E5:E{wa.max_row})", "", "", round(tl, 2), round(tr, 2), round(tl - tr, 2),
           f"=SUM(K5:K{wa.max_row})", f"=SUM(L5:L{wa.max_row})", f"=SUM(M5:M{wa.max_row})", round(globals().get("tc_", 0), 2)])
wa.cell(wa.max_row, 14).number_format = '#,##0.00 €' 
for c in range(1, 11): wa.cell(wa.max_row, c).font = B
for c in (8, 9, 10): wa.cell(wa.max_row, c).number_format = '#,##0.00 €'
opz = ["COME TRATTARE LE ASSENZE NEL PREMIO (da decidere nell'accordo)",
       f"A) Ore lavorate: chi lavora di più prende di più; ferie e permessi riducono il premio. Ore di un tempo pieno = {OP_L:,.0f}.".replace(",", "."),
       "B) Ore pagate: ferie, permessi e festività non riducono il premio; si premia la presenza in forza più che il lavoro effettivo.",
       f"C) IMPOSTAZIONE ATTUALE: ore lavorate + ferie, ROL e festività + malattia fino a {FRC} ore; riducono il premio solo la malattia oltre la franchigia e le assenze non retribuite "
       "(ore lette dai cedolini: voci 8101 ferie, 8116 ROL, 8109 festività, 8724 assenze, 8350/8356 malattia).",
       "Per cambiare base: foglio 'Simulazione premio', cella 'Base del premio individuale' = C, Lavorate oppure Retribuite; franchigia di malattia modificabile."]
r0 = wa.max_row + 2
for j, t in enumerate(opz):
    c = wa.cell(r0 + j, 1, t); c.alignment = Alignment(wrap_text=True, vertical="top")
    wa.merge_cells(start_row=r0 + j, start_column=1, end_row=r0 + j, end_column=14); wa.row_dimensions[r0 + j].height = 18 if j == 0 else 32
    if j == 0: c.font = B
for col, w in zip("ABCDEFGHIJ", (24, 13, 11, 11, 12, 11, 9, 14, 14, 12)): wa.column_dimensions[col].width = w
print("PREMIO C", round(globals().get("tc_", 0), 2)); print("SCR", json.dumps({"netto": round(netto_ott, 2), "cdip": round(cdip_ott, 2), "rit": round(rit_ott, 2), "lordo_ott": round(lordo_ott, 2), "contr_ott": round(contr_ott, 2),
      "ratei": round(ratei_da, 2), "contr_ratei": round(contr_ratei_da, 2), "tfr": round(tfr_da, 2), "tot": round(tot_scr, 2)}), "premio lav/retr", round(tl, 2), round(tr, 2), round(q, 4))
wb.save(XL)
out = {"per": {p: {k: round(per[p][2][k], 2) for k in ("ore", "totale")} for p in P}, "tot": {k: round(v, 2) for k, v in tot.items()},
       "ced_ore": round(sum(c["ore"] for c in ced.values()), 1), "mio": round(sum(my), 2), "contab": {p: round(contab[p]["72/**/***"], 2) for p in P},
       "ind": [(n, round(a, 4), round(b, 4)) for n, a, b in rows]}
print(json.dumps(out, ensure_ascii=False))
