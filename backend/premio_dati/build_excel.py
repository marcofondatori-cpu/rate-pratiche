import json, re, sys
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
sys.path.insert(0, __import__("os").path.dirname(__file__))
from parse_cedolini import parse_file, num

MESI = ["GENNAIO","FEBBRAIO","MARZO","APRILE","MAGGIO","GIUGNO","LUGLIO","AGOSTO","SETTEMBRE","OTTOBRE","NOVEMBRE","DICEMBRE"]
files = sys.argv[1:]
rows, seen = [], set()
for f in files:
    import pymupdf
    for r in parse_file(f):
        t = pymupdf.open(f)[r["_page"]].get_text()
        m = re.search(r"\n(" + "|".join(MESI) + r")\s+(\d{4})", t)
        r["mese_n"], r["anno"] = MESI.index(m.group(1)) + 1, int(m.group(2))
        k = (r["anno"], r["mese_n"], r["codice"], r["codice_fiscale"])
        if k in seen:  # seconda copia del cedolino
            continue
        seen.add(k)
        rows.append(r)
rows.sort(key=lambda r: (r["anno"], r["mese_n"], int(r["codice"] or 0)))

def d(s):
    try: return datetime.strptime(s, "%d/%m/%y").date()
    except Exception: return None

NAVY = PatternFill("solid", fgColor="0F2942"); WH = Font(color="FFFFFF", bold=True)
YEL = PatternFill("solid", fgColor="FFF4CC")
def head(ws, cols, widths=None):
    ws.append(cols)
    for i, c in enumerate(cols, 1):
        cell = ws.cell(1, i); cell.fill = NAVY; cell.font = WH; cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = (widths or {}).get(i, max(12, min(30, len(c) + 3)))
    ws.freeze_panes = "A2"; ws.row_dimensions[1].height = 32

wb = Workbook()
# ---- Dipendenti (formato modello_dipendenti)
ws = wb.active; ws.title = "Dipendenti"
head(ws, ["Società","Matricola","Nome","Cognome","Codice fiscale","Reparto","Qualifica","Livello CCNL","Data assunzione","Data cessazione",
          "Tipo contratto","% part-time","Ore settimanali contratto","Reddito lavoro dipendente anno precedente","Mesi presenti nei cedolini"])
ultimi = {}
for r in rows: ultimi[r["codice_fiscale"]] = r
for cf, r in sorted(ultimi.items(), key=lambda x: x[1]["nome"]):
    parts = r["nome"].split()
    pt = num(r["part_time"]) or 100
    chiamata = "CHIAMATA" in r["qualifica"]
    mesi = sorted({x["mese_n"] for x in rows if x["codice_fiscale"] == cf})
    ws.append(["Bellagio due srl", r["codice"], " ".join(parts[1:]).title(), parts[0].title(), cf, (r["centro_costo"] or "").title(),
               "Operaio" if r["qualifica"].startswith("OPERAIO") else ("Impiegato" if r["qualifica"].startswith("IMPIEGATO") else r["qualifica"].title()),
               r["livello"].replace("^", "° livello"), d(r["data_assunzione"]), d(r["data_cessazione"]),
               "Lavoro intermittente (a chiamata)" if chiamata else "Da completare", None if chiamata else pt, None if chiamata else round(40 * pt / 100, 1), None,
               ", ".join(MESI[m - 1].title() for m in mesi)])
for row in ws.iter_rows(min_row=2):
    row[8].number_format = row[9].number_format = "DD/MM/YYYY"
    if row[10].value == "Da completare": row[10].fill = YEL
    row[13].fill = YEL

# ---- Costo mensile per dipendente
wc = wb.create_sheet("Costo mensile")
head(wc, ["Società","Anno","Mese","Matricola","Codice fiscale","Dipendente","Qualifica","Reparto","% part-time","Ore retribuite (INPS)","Giorni INPS",
          "Totale lordo","Imponibile INPS","TFR del mese","Contributi a carico dipendente","Contributi a carico ditta (INPS+INAIL)","Costo azienda","Netto in busta"],
     {6: 26, 16: 20, 17: 16})
for i, r in enumerate(rows, start=2):
    wc.append(["Bellagio due srl", r["anno"], r["mese_n"], r["codice"], r["codice_fiscale"], r["nome"].title(), r["qualifica"].title(), (r["centro_costo"] or "").title(),
               num(r["part_time"]) or 100, num(r["ore_inps"]), num(r["gg_inps"]), num(r["totale_lordo"]), num(r["impon_contr"]), num(r["tfr_mese"]) or 0,
               num(r["contr_dip"]), None, f"=L{i}+N{i}+IF(P{i}=\"\",0,P{i})", num(r["netto"])])
    wc.cell(i, 16).fill = YEL
    for c in range(12, 19): wc.cell(i, c).number_format = '#,##0.00 €'
    wc.cell(i, 10).number_format = "0.00"
last = len(rows) + 1

# ---- Costo per società (riepilogo mensile)
wr = wb.create_sheet("Costo per società", 0)
wr["A1"] = "Costo del personale · Bellagio due srl · 2026 (dai cedolini TeamSystem)"; wr["A1"].font = Font(bold=True, size=13)
wr["A2"] = "Costo azienda = totale lordo + TFR del mese + contributi a carico ditta. I contributi ditta vanno inseriti nel foglio 'Costo mensile' (colonna gialla) dal riepilogo contributi: finché mancano il costo è parziale."
wr["A2"].alignment = Alignment(wrap_text=True); wr.merge_cells("A2:I2"); wr.row_dimensions[2].height = 45
cols = ["Mese","Dipendenti pagati","Ore retribuite","Totale lordo","TFR","Contributi ditta","Costo azienda","Costo per ora retribuita","Cedolino caricato"]
wr.append([]); wr.append(cols)
for i, c in enumerate(cols, 1):
    cell = wr.cell(4, i); cell.fill = NAVY; cell.font = WH; cell.alignment = Alignment(wrap_text=True)
    wr.column_dimensions[get_column_letter(i)].width = 18
caricati = {r["mese_n"] for r in rows}
rng = lambda col: f"'Costo mensile'!${col}$2:${col}${last}"
for m in range(1, 13):
    rr = 4 + m
    crit = f"{rng('C')},{m}"
    wr.append([MESI[m - 1].title(), f"=COUNTIFS({crit})", f"=SUMIFS({rng('J')},{crit})", f"=SUMIFS({rng('L')},{crit})", f"=SUMIFS({rng('N')},{crit})",
               f"=SUMIFS({rng('P')},{crit})", f"=SUMIFS({rng('Q')},{crit})", f"=IF(C{rr}=0,\"\",G{rr}/C{rr})", "Sì" if m in caricati else "No"])
    for c in range(4, 9): wr.cell(rr, c).number_format = '#,##0.00 €'
    wr.cell(rr, 3).number_format = "#,##0.00"
    if m not in caricati: wr.cell(rr, 9).fill = YEL
wr.append(["Totale", "=SUM(B5:B16)", "=SUM(C5:C16)", "=SUM(D5:D16)", "=SUM(E5:E16)", "=SUM(F5:F16)", "=SUM(G5:G16)", "=IF(C17=0,\"\",G17/C17)", ""])
for c in range(1, 10): wr.cell(17, c).font = Font(bold=True)
for c in range(4, 9): wr.cell(17, c).number_format = '#,##0.00 €'
wr.cell(17, 3).number_format = "#,##0.00"
# ---- Produttività: costo per ora confrontato con le vendite
wp = wb.create_sheet("Produttività", 1)
wp["A1"] = "Produttività del personale · Bellagio due srl · 2026"; wp["A1"].font = Font(bold=True, size=13)
wp["A2"] = ("Inserisci nella colonna gialla le vendite nette del mese (al netto di IVA, dai corrispettivi o dal gestionale di cassa): "
            "vendite per ora, incidenza del costo del personale e confronto con il mese precedente si calcolano da soli. "
            "Finché mancano i contributi ditta il costo è parziale (lordo + TFR).")
wp["A2"].alignment = Alignment(wrap_text=True); wp.merge_cells("A2:J2"); wp.row_dimensions[2].height = 48
pc = ["Mese", "Ore retribuite", "Costo azienda", "Costo per ora", "Vendite nette", "Vendite per ora", "Margine per ora (vendite − costo personale)",
      "Incidenza costo personale su vendite", "Vendite per € di costo", "Vendite per ora: variazione sul mese prima"]
wp.append([]); wp.append(pc)
for i, c in enumerate(pc, 1):
    cell = wp.cell(4, i); cell.fill = NAVY; cell.font = WH; cell.alignment = Alignment(wrap_text=True, vertical="center")
    wp.column_dimensions[get_column_letter(i)].width = 17
wp.row_dimensions[4].height = 45
for m in range(1, 13):
    r, s = 4 + m, 4 + m  # stessa riga del foglio "Costo per società"
    wp.append([MESI[m - 1].title(), f"='Costo per società'!C{s}", f"='Costo per società'!G{s}", f"=IF(B{r}=0,\"\",C{r}/B{r})", None,
               f"=IF(OR(B{r}=0,E{r}=\"\"),\"\",E{r}/B{r})", f"=IF(OR(B{r}=0,E{r}=\"\"),\"\",(E{r}-C{r})/B{r})",
               f"=IF(OR(E{r}=\"\",E{r}=0),\"\",C{r}/E{r})", f"=IF(OR(E{r}=\"\",C{r}=0),\"\",E{r}/C{r})",
               "" if m == 1 else f"=IF(OR(F{r}=\"\",F{r-1}=\"\"),\"\",F{r}/F{r-1}-1)"])
    wp.cell(r, 5).fill = YEL
    for c in (3, 4, 5, 6, 7): wp.cell(r, c).number_format = '#,##0.00 €'
    wp.cell(r, 2).number_format = "#,##0.00"
    for c in (8, 10): wp.cell(r, c).number_format = "0.0%"
    wp.cell(r, 9).number_format = "0.00"
wp.append(["Totale", "=SUM(B5:B16)", "=SUM(C5:C16)", "=IF(B17=0,\"\",C17/B17)", "=IF(COUNT(E5:E16)=0,\"\",SUM(E5:E16))",
           "=IF(E17=\"\",\"\",SUMIFS(E5:E16,E5:E16,\"<>\")/SUMIFS(B5:B16,E5:E16,\"<>\"))", "", 
           "=IF(E17=\"\",\"\",SUMIFS(C5:C16,E5:E16,\"<>\")/E17)", "=IF(E17=\"\",\"\",E17/SUMIFS(C5:C16,E5:E16,\"<>\"))", ""])
for c in range(1, 11): wp.cell(17, c).font = Font(bold=True)
for c in (3, 4, 5, 6): wp.cell(17, c).number_format = '#,##0.00 €'
wp.cell(17, 8).number_format = "0.0%"; wp.cell(17, 9).number_format = "0.00"; wp.cell(17, 2).number_format = "#,##0.00"
wp["A19"] = "Come leggerlo: vendite per ora in crescita e incidenza del costo in calo indicano più produttività; il totale considera solo i mesi con le vendite inserite."
wp["A19"].alignment = Alignment(wrap_text=True); wp.merge_cells("A19:J19"); wp.row_dimensions[19].height = 30

out = sys.argv[0].replace("build_excel.py", "") + "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx"
wb.save(out)
print(out, len(rows), "cedolini", len(ultimi), "dipendenti")
