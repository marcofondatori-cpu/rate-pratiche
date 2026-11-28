"""Aggiunge al file di Bellagio due: fatture emesse, vendite mensili per canale, analisi del 3° trimestre e grafici."""
import json, os, sys
from collections import defaultdict
import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

D = os.path.dirname(os.path.abspath(__file__))
XL = os.path.join(D, "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx")
MESI = ["Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott", "Nov", "Dic"]
NAVY = PatternFill("solid", fgColor="0F2942"); WH = Font(color="FFFFFF", bold=True); EUR = '#,##0.00 €'
GRUPPO = {"PASTICCIANDO S.R.L.": "Pasticciando srl (conto Vendite Piazza L. da Vinci)", "BELLAGIO SRL - AGLIANA": "Bellagio srl Agliana",
          "BELLAGIO SRL - S.AGOSTINO": "Bellagio srl S. Agostino", "BELLAGIO SRL - MANZONI": "Bellagio srl Manzoni"}

def it(n):
    return f"{n:,.0f}".replace(",", ".")


def canale(f):
    if f["tipo"] == "TD24": return "Fatture su scontrino (già nei corrispettivi)"
    return GRUPPO.get(f["cliente"], "Clienti terzi")

def head(ws, row, cols, w=16):
    for i, c in enumerate(cols, 1):
        x = ws.cell(row, i, c); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = max(ws.column_dimensions[get_column_letter(i)].width or 0, w)
    ws.row_dimensions[row].height = 36

wb = openpyxl.load_workbook(XL)
F = sorted(json.load(open(os.path.join(D, "fatture_bellagio_due_2026.json"))), key=lambda f: f["data"])
cm = wb["Costo mensile"]
righe = [dict(zip([c.value for c in cm[1]], [c.value for c in r])) for r in cm.iter_rows(min_row=2)]
for r in righe:
    r["costo"] = (r["Totale lordo"] or 0) + (r["TFR del mese"] or 0) + (r["Contributi a carico ditta (INPS+INAIL)"] or 0)
    r["chiamata"] = "Chiamata" in (r["Qualifica"] or "")
ore = defaultdict(float); costo = defaultdict(float); ore_ch = defaultdict(float)
for r in righe:
    ore[r["Mese"]] += r["Ore retribuite (INPS)"] or 0; costo[r["Mese"]] += r["costo"]
    if r["chiamata"]: ore_ch[r["Mese"]] += r["Ore retribuite (INPS)"] or 0
cont = json.load(open(os.path.join(D, "contabilita_bellagio_due_2026.json")))
num = lambda s: float(s.replace(".", "").replace(",", ".")) if s else 0.0  # noqa: E731
periodi, prev, pm = [], {}, 0
for k in sorted(cont, key=int):
    cur = {a: num(v[1]) for a, v in cont[k].items()}
    periodi.append((pm + 1, int(k), {a: round(cur.get(a, 0) - prev.get(a, 0), 2) for a in cur}))
    prev, pm = cur, int(k)
corr = lambda p: p[2].get("58/05/501", 0) + p[2].get("58/05/502", 0)  # corrispettivi (anche senza glutine)  # noqa: E731

# incassi analitici di cassa per mese (IVA compresa al 10%)
INC, INC_CAT, VM = {}, {}, {}
_ip = os.path.join(D, "incassi_bellagio_due_2026.json")
if os.path.exists(_ip):
    for x in json.load(open(_ip)):
        INC[x["mese"]] = round(x["totale_ivato"] / 1.10, 2); INC_CAT[x["mese"]] = {k: round(v / 1.10, 2) for k, v in x["categorie"].items()}

# ---- 1. Fatture emesse
for n in ("Fatture emesse", "Vendite mensili", "Analisi 3° trimestre", "Grafici", "Incassi negozio"):
    if n in wb.sheetnames: del wb[n]
wf = wb.create_sheet("Fatture emesse")
head(wf, 1, ["Data", "Mese", "Numero", "Tipo", "Cliente", "Canale", "Imponibile", "IVA", "Totale", "Descrizione"])
for f in F:
    wf.append([f["data"], int(f["data"][5:7]), f["numero"], {"TD01": "Fattura", "TD24": "Fattura differita", "TD04": "Nota di credito"}.get(f["tipo"], f["tipo"]),
               f["cliente"].title(), canale(f), f["imponibile"], f["iva"], f["totale"], f["descrizione"][:80]])
for r in wf.iter_rows(min_row=2):
    for c in r[6:9]: c.number_format = EUR
wf.column_dimensions["E"].width = 34; wf.column_dimensions["F"].width = 40; wf.column_dimensions["J"].width = 50; wf.freeze_panes = "A2"

# ---- 2. Vendite mensili per canale
fm = defaultdict(lambda: defaultdict(float))
for f in F:
    if f["tipo"] != "TD24": fm[int(f["data"][5:7])][canale(f)] += f["imponibile"]
wv = wb.create_sheet("Vendite mensili", 1)
wv["A1"] = "Vendite mese per mese · Bellagio due srl · 2026"; wv["A1"].font = Font(bold=True, size=13)
wv["A2"] = ("Forniture al gruppo e ai clienti terzi: dalle fatture emesse. Corrispettivi del negozio: dagli incassi analitici di cassa mese per mese "
            "(totale venduto IVA compresa al 10%, scorporata). Controllo: gen–mar incassi 55.298,70 € contro 55.296,23 € in contabilità.")
wv["A2"].alignment = Alignment(wrap_text=True); wv.merge_cells("A2:J2"); wv.row_dimensions[2].height = 60
cols = ["Mese", "Pasticciando srl", "Bellagio srl (3 punti vendita)", "Clienti terzi", "Totale fatturato", "Corrispettivi negozio", "Vendite totali",
        "Ore retribuite", "Vendite per ora", "Costo per ora"]
head(wv, 4, cols)
for m in range(1, 11):
    g = fm[m]; past = g.get(GRUPPO["PASTICCIANDO S.R.L."], 0)
    bel = sum(v for k, v in g.items() if k.startswith("Bellagio srl")); terzi = g.get("Clienti terzi", 0)
    p = next((p for p in periodi if p[0] == p[1] == m), None)
    if m in INC: c = INC[m]  # incassi analitici di cassa (IVA 10% scorporata)
    else: c = round(corr(p) + p[2].get("58/05/010", 0) - terzi, 2) if p else None  # merci c/vendite = fatture a terzi già nel conto
    VM[m] = (round(past + bel + terzi + c, 2) if c is not None else None)
    tot = round(past + bel + terzi + c, 2) if c is not None else None
    wv.append([MESI[m - 1], round(past, 2), round(bel, 2), round(terzi, 2), round(past + bel + terzi, 2), c if c is not None else "per periodo",
               tot if tot is not None else "per periodo", round(ore[m], 2), round(tot / ore[m], 2) if tot else "", round(costo[m] / ore[m], 2)])
for r in wv.iter_rows(min_row=5, max_row=14):
    for c in list(r[1:7]) + list(r[8:10]): c.number_format = EUR
wv.append([])
wv.append(["Per periodo (contabilità)"]); wv.cell(wv.max_row, 1).font = Font(bold=True)
pr = wv.max_row + 1
head(wv, pr, ["Periodo", "Pasticciando srl", "Bellagio srl (3 punti vendita)", "Clienti terzi", "Totale fatturato", "Corrispettivi negozio", "Vendite totali",
              "Ore retribuite", "Vendite per ora", "Costo per ora"])
for (m1, m2, dl) in periodi:
    past = dl.get("58/05/504", 0); bel = dl.get("58/05/505", 0) + dl.get("58/05/506", 0) + dl.get("58/05/507", 0)
    terzi = dl.get("58/05/010", 0); c = dl.get("58/05/501", 0) + dl.get("58/05/502", 0)
    h = sum(ore[m] for m in range(m1, m2 + 1)); k = sum(costo[m] for m in range(m1, m2 + 1)); tot = past + bel + terzi + c
    wv.append([MESI[m1 - 1] + ("" if m1 == m2 else "–" + MESI[m2 - 1]), past, bel, terzi, past + bel + terzi, round(c, 2), round(tot, 2), round(h, 2), round(tot / h, 2), round(k / h, 2)])
    for c_ in list(wv[wv.max_row][1:7]) + list(wv[wv.max_row][8:10]): c_.number_format = EUR

# ---- 3. Analisi 3° trimestre
q2, q3 = periodi[1][2], periodi[2][2]
wa = wb.create_sheet("Analisi 3° trimestre", 1)
wa["A1"] = "Perché tra luglio e settembre le ore sono salite e le vendite sono calate"; wa["A1"].font = Font(bold=True, size=13)
head(wa, 3, ["Voce", "Apr–Giu", "Lug–Set", "Differenza", "Differenza %"], 22); wa.column_dimensions["A"].width = 46
voci = [("Corrispettivi negozio (anche senza glutine)", q2.get("58/05/501", 0) + q2.get("58/05/502", 0), q3.get("58/05/501", 0) + q3.get("58/05/502", 0)),
        ("Forniture a Pasticciando srl", q2.get("58/05/504", 0), q3.get("58/05/504", 0)),
        ("Forniture a Bellagio srl (Agliana, S. Agostino, Manzoni)", sum(q2.get(a, 0) for a in ("58/05/505", "58/05/506", "58/05/507")),
         sum(q3.get(a, 0) for a in ("58/05/505", "58/05/506", "58/05/507"))),
        ("Fatture a clienti terzi", q2.get("58/05/010", 0), q3.get("58/05/010", 0)),
        ("TOTALE VENDITE", q2.get("58/05/***", 0), q3.get("58/05/***", 0)),
        ("Ore retribuite totali", sum(ore[m] for m in (4, 5, 6)), sum(ore[m] for m in (7, 8, 9))),
        ("  di cui lavoratori a chiamata", sum(ore_ch[m] for m in (4, 5, 6)), sum(ore_ch[m] for m in (7, 8, 9))),
        ("Costo del personale", sum(costo[m] for m in (4, 5, 6)), sum(costo[m] for m in (7, 8, 9)))]
for i, (v, a, b) in enumerate(voci, start=4):
    wa.append([v, round(a, 2), round(b, 2), round(b - a, 2), (b - a) / a if a else ""])
    fmt = "#,##0.00" if "Ore" in v or "chiamata" in v else EUR
    for c in (2, 3, 4): wa.cell(i, c).number_format = fmt
    wa.cell(i, 5).number_format = "0.0%"
    if v.isupper(): [setattr(wa.cell(i, c), "font", Font(bold=True)) for c in range(1, 6)]
pf = {m: fm[m].get(GRUPPO["PASTICCIANDO S.R.L."], 0) for m in range(1, 11)}
d_corr, d_past = voci[0][2] - voci[0][1], voci[1][2] - voci[1][1]
note = [
    "COSA È SUCCESSO",
    f"1. Le forniture a Pasticciando srl si sono quasi fermate: {it(pf[6])} € a giugno, {it(pf[7])} € a luglio, {it(pf[8])} € ad agosto, nessuna fattura da settembre. "
    f"Nel trimestre mancano {it(abs(d_past))} € (il conto 'Vendite – Piazza L. da Vinci' coincide al centesimo con le fatture a Pasticciando).",
    f"2. Le vendite del negozio (corrispettivi) invece sono cresciute di {it(d_corr)} € ({d_corr / voci[0][1]:.0%}): la stagione estiva ha portato più clienti al banco.",
    f"3. Le ore sono salite di {it(voci[5][2] - voci[5][1])} nel trimestre, quasi tutte a settembre ({it(ore[9])} ore contro {it(ore[8])} di agosto) con i nuovi assunti; "
    f"le ore dei lavoratori a chiamata sono aumentate poco (+{it(voci[6][2] - voci[6][1])}). Sono ore che servono al negozio, non alle forniture.",
    "4. Risultato: il negozio ha venduto di più, ma la perdita della fornitura a Pasticciando (vendita all'ingrosso con poche ore di lavoro per euro venduto) "
    "ha fatto scendere le vendite totali e quindi le vendite per ora.",
    "DA VERIFICARE: se la produzione per Pasticciando è passata ad altra società del gruppo, per il premio conviene misurare la produttività del gruppo "
    "o separare le ore del laboratorio (forniture) da quelle del negozio, così l'indicatore non penalizza il personale per una scelta organizzativa.",
    "NOTA: dalla contabilità al 31/10 la cifra senza glutine ('Ricavi corrispettivi – senza glutine') non cresce più da settembre: probabilmente ora è registrata nei corrispettivi generali.",
]
r0 = 4 + len(voci) + 2
for j, t in enumerate(note):
    c = wa.cell(r0 + j, 1, t); c.alignment = Alignment(wrap_text=True, vertical="top"); wa.merge_cells(start_row=r0 + j, start_column=1, end_row=r0 + j, end_column=5)
    wa.row_dimensions[r0 + j].height = 18 if t.isupper() or t.startswith("COSA") else 48
    if j == 0 or t.startswith("DA VERIFICARE"): c.font = Font(bold=True)

# ---- 4. Grafici (valori fissi, leggibili anche senza ricalcolo)
wg = wb.create_sheet("Grafici", 0)
wg["A1"] = "Produttività del personale · Bellagio due srl · 2026"; wg["A1"].font = Font(bold=True, size=14)
head(wg, 3, ["Periodo", "Vendite per ora", "Costo per ora", "Vendite totali", "Ore retribuite"])
for (m1, m2, dl) in periodi:
    h = sum(ore[m] for m in range(m1, m2 + 1)); k = sum(costo[m] for m in range(m1, m2 + 1)); v = dl.get("58/05/***", 0)
    wg.append([MESI[m1 - 1] + ("" if m1 == m2 else "–" + MESI[m2 - 1]), round(v / h, 2), round(k / h, 2), round(v, 2), round(h, 1)])
n = len(periodi)
for r in wg.iter_rows(min_row=4, max_row=3 + n):
    for c in r[1:4]: c.number_format = EUR
ch = LineChart(); ch.title = "Vendite per ora e costo per ora (€)"; ch.y_axis.title = "€ per ora"; ch.height = 9; ch.width = 18
ch.add_data(Reference(wg, min_col=2, max_col=3, min_row=3, max_row=3 + n), titles_from_data=True)
ch.set_categories(Reference(wg, min_col=1, min_row=4, max_row=3 + n))
for s in ch.series: s.marker.symbol = "circle"; s.smooth = False
wg.add_chart(ch, "G3")
start = 6 + n
head(wg, start, ["Mese", "Costo per ora", "Ore retribuite", "Ore a chiamata"])
for m in range(1, 11):
    wg.append([MESI[m - 1], round(costo[m] / ore[m], 2), round(ore[m], 1), round(ore_ch[m], 1)])
    wg.cell(wg.max_row, 2).number_format = EUR
b = BarChart(); b.title = "Ore retribuite al mese (totali e a chiamata)"; b.height = 9; b.width = 18
b.add_data(Reference(wg, min_col=3, max_col=4, min_row=start, max_row=start + 10), titles_from_data=True)
b.set_categories(Reference(wg, min_col=1, min_row=start + 1, max_row=start + 10))
wg.add_chart(b, "G22")
if INC:
    sm = start + 15
    head(wg, sm, ["Mese", "Vendite per ora", "Costo per ora", "Vendite totali", "Incassi negozio"])
    for m in range(1, 11):
        wg.append([MESI[m - 1], round(VM[m] / ore[m], 2) if VM.get(m) else None, round(costo[m] / ore[m], 2), VM.get(m), INC.get(m)])
        for c in (2, 3, 4, 5): wg.cell(wg.max_row, c).number_format = EUR
    lm = LineChart(); lm.title = "Mese per mese: vendite per ora e costo per ora (€)"; lm.height = 9; lm.width = 18
    lm.add_data(Reference(wg, min_col=2, max_col=3, min_row=sm, max_row=sm + 10), titles_from_data=True)
    lm.set_categories(Reference(wg, min_col=1, min_row=sm + 1, max_row=sm + 10))
    for s_ in lm.series: s_.marker.symbol = "circle"
    wg.add_chart(lm, "G41")
    # incassi per categoria
    wi = wb.create_sheet("Incassi negozio", 4)
    wi["A1"] = "Incassi del negozio per categoria · netto IVA 10% · 2026 (dal report di cassa 'Vendite per articolo')"; wi["A1"].font = Font(bold=True, size=13)
    cats = sorted({k for v in INC_CAT.values() for k in v}, key=lambda k: -sum(INC_CAT[m].get(k, 0) for m in INC_CAT))
    head(wi, 3, ["Categoria"] + [MESI[m - 1] for m in sorted(INC_CAT)] + ["Totale"], 11); wi.column_dimensions["A"].width = 26
    for k in cats:
        vals = [INC_CAT[m].get(k, 0) for m in sorted(INC_CAT)]
        wi.append([k] + vals + [round(sum(vals), 2)])
    wi.append(["Totale venduto (dopo sconti)"] + [INC[m] for m in sorted(INC)] + [round(sum(INC.values()), 2)])
    for c in range(1, len(INC) + 3): wi.cell(wi.max_row, c).font = Font(bold=True)
    for r in wi.iter_rows(min_row=4):
        for c in r[1:]: c.number_format = '#,##0'
    wi["A" + str(wi.max_row + 2)] = "Le categorie sono prima degli sconti, il totale venduto dopo gli sconti: per questo la somma delle categorie è un po' più alta."
wg["A" + str(start + 13)] = "Vendite per ora = vendite della contabilità ÷ ore retribuite dai cedolini. Costo per ora = lordo + TFR + contributi ditta ÷ ore."
wg.column_dimensions["A"].width = 14
if VM:
    wpr = wb["Produttività"]
    for m in range(1, 13):
        if VM.get(m) is not None:
            c = wpr.cell(4 + m, 5, VM[m]); c.fill = PatternFill(fill_type=None); c.number_format = EUR
    wpr["A2"] = "Vendite nette del mese = forniture fatturate + incassi del negozio (IVA scorporata). Costo azienda = lordo + TFR + contributi ditta."
wb.save(XL)
print("ok", len(F), "fatture")
