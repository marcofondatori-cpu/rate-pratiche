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
if "Consuntivo personale" in wb.sheetnames: del wb["Consuntivo personale"]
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
wb.save(XL)
out = {"per": {p: {k: round(per[p][2][k], 2) for k in ("ore", "totale")} for p in P}, "tot": {k: round(v, 2) for k, v in tot.items()},
       "ced_ore": round(sum(c["ore"] for c in ced.values()), 1), "mio": round(sum(my), 2), "contab": {p: round(contab[p]["72/**/***"], 2) for p in P},
       "ind": [(n, round(a, 4), round(b, 4)) for n, a, b in rows]}
print(json.dumps(out, ensure_ascii=False))
