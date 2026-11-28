"""Aggiunge al file di Bellagio due il foglio 'Senza glutine': vendite S.G. mese per mese, peso sugli incassi del negozio, confronto con le forniture a Pasticciando."""
import json, os
import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

D = os.path.dirname(os.path.abspath(__file__))
XL = os.path.join(D, "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx")
MESI = ["Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott", "Nov", "Dic"]
NAVY = PatternFill("solid", fgColor="0F2942"); WH = Font(color="FFFFFF", bold=True); EUR = '#,##0 €'; B = Font(bold=True)

I = {x["mese"]: x for x in json.load(open(os.path.join(D, "incassi_bellagio_due_2026.json")))}
F = json.load(open(os.path.join(D, "fatture_bellagio_due_2026.json")))
past = {m: sum(f["imponibile"] for f in F if f["cliente"] == "PASTICCIANDO S.R.L." and f["tipo"] != "TD24" and int(f["data"][5:7]) == m) for m in I}
cats = sorted({k for x in I.values() for k in x["categorie"] if "S.G." in k}, key=lambda k: -sum(I[m]["categorie"].get(k, 0) for m in I))

wb = openpyxl.load_workbook(XL)
if "Senza glutine" in wb.sheetnames: del wb["Senza glutine"]
ws = wb.create_sheet("Senza glutine", 3)
ws["A1"] = "Prodotti senza glutine · Bellagio due srl · 2026 (incassi del negozio, netto IVA 10%)"; ws["A1"].font = Font(bold=True, size=13)
cols = ["Mese"] + cats + ["Totale senza glutine", "Altri prodotti", "Incassi negozio (categorie)", "Peso senza glutine", "Forniture a Pasticciando",
                         "Senza glutine + forniture Pasticciando"]
for i, c in enumerate(cols, 1):
    x = ws.cell(3, i, c); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True, vertical="center")
    ws.column_dimensions[get_column_letter(i)].width = 13
ws.row_dimensions[3].height = 45; ws.column_dimensions["A"].width = 8
n = len(cats)
for m in sorted(I):
    cat = {k: v / 1.10 for k, v in I[m]["categorie"].items()}
    sg = [round(cat.get(k, 0), 2) for k in cats]; tot = sum(cat.values()); tsg = sum(sg)
    ws.append([MESI[m - 1]] + sg + [round(tsg, 2), round(tot - tsg, 2), round(tot, 2), tsg / tot, round(past[m], 2), round(tsg + past[m], 2)])
    for c in range(2, len(cols) + 1): ws.cell(ws.max_row, c).number_format = EUR
    ws.cell(ws.max_row, n + 5).number_format = "0.0%"
last = ws.max_row
ws.append(["Totale"] + [f"=SUM({get_column_letter(c)}4:{get_column_letter(c)}{last})" for c in range(2, n + 5)]
          + [f"={get_column_letter(n + 2)}{last + 1}/{get_column_letter(n + 4)}{last + 1}", f"=SUM({get_column_letter(n + 6)}4:{get_column_letter(n + 6)}{last})",
             f"=SUM({get_column_letter(n + 7)}4:{get_column_letter(n + 7)}{last})"])
for c in range(1, len(cols) + 1):
    ws.cell(last + 1, c).font = B; ws.cell(last + 1, c).number_format = EUR
ws.cell(last + 1, n + 5).number_format = "0.0%"

g = lambda m: sum(v for k, v in I[m]["categorie"].items() if "S.G." in k) / 1.10  # noqa: E731
media_pre = sum(g(m) for m in range(1, 8)) / 7; media_post = sum(g(m) for m in (8, 9, 10)) / 3
past_pre = sum(past[m] for m in range(1, 8)) / 7
it = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731
testo = [
    "COSA DICONO I NUMERI",
    f"1. Da gennaio a luglio il senza glutine valeva circa il 10% degli incassi del negozio ({it(media_pre)} € al mese in media). "
    f"Da agosto è salito a {it(media_post)} € al mese: 33% ad agosto, 38% a settembre, 40% a ottobre.",
    f"2. Nello stesso momento si sono fermate le forniture a Pasticciando srl (in media {it(past_pre)} € al mese fino a luglio). "
    f"L'aumento del senza glutine in negozio (circa {it(media_post - media_pre)} € al mese) recupera gran parte di quelle forniture: "
    "sembra che i prodotti senza glutine prima venduti tramite Pasticciando ora siano venduti direttamente al banco di Bellagio due.",
    "3. Crescono soprattutto pizza, colazioni, pane e pasticceria senza glutine: sono prodotti del laboratorio, quindi le ore del laboratorio "
    "ora producono vendite del negozio invece che forniture fatturate.",
    "DA VERIFICARE: se Pasticciando ha chiuso o cambiato attività, e se il senza glutine è un obiettivo del gruppo. "
    "In quel caso può diventare un indicatore del premio (es. crescita delle vendite senza glutine o loro peso sugli incassi).",
]
r0 = last + 3
for j, t in enumerate(testo):
    c = ws.cell(r0 + j, 1, t); c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=r0 + j, start_column=1, end_row=r0 + j, end_column=len(cols))
    ws.row_dimensions[r0 + j].height = 18 if j == 0 else 34
    if j == 0 or t.startswith("DA VERIFICARE"): c.font = B

bc = BarChart(); bc.type = "col"; bc.grouping = "stacked"; bc.overlap = 100; bc.title = "Incassi del negozio: senza glutine e altri prodotti (€)"
bc.add_data(Reference(ws, min_col=n + 2, max_col=n + 3, min_row=3, max_row=last), titles_from_data=True)
bc.set_categories(Reference(ws, min_col=1, min_row=4, max_row=last)); bc.height = 9; bc.width = 18
ws.add_chart(bc, f"A{r0 + 7}")
lc = LineChart(); lc.title = "Senza glutine in negozio e forniture a Pasticciando (€)"; lc.height = 9; lc.width = 18
lc.add_data(Reference(ws, min_col=n + 2, min_row=3, max_row=last), titles_from_data=True)
lc.add_data(Reference(ws, min_col=n + 6, min_row=3, max_row=last), titles_from_data=True)
lc.set_categories(Reference(ws, min_col=1, min_row=4, max_row=last))
for s in lc.series: s.marker.symbol = "circle"
ws.add_chart(lc, f"J{r0 + 7}")
wb.save(XL)
print("ok", [round(g(m)) for m in sorted(I)], round(media_pre), round(media_post), round(past_pre))
