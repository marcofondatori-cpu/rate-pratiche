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

# ---- contabilità (situazioni contabili progressive): vendite e oneri sociali per periodo
import os
CONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contabilita_bellagio_due_2026.json")
periodi = []  # (mese_inizio, mese_fine, vendite, oneri, dettaglio vendite)
if os.path.exists(CONT):
    cj = json.load(open(CONT))
    prev_m, prev = 0, {}
    for k in sorted(cj, key=int):
        cur = {a: num(v[1]) or 0 for a, v in cj[k].items()}
        nomi = {a: v[0] for a, v in cj[k].items()}
        delta = lambda a: cur.get(a, 0) - prev.get(a, 0)  # noqa: E731
        dett = {nomi[a].title(): round(delta(a), 2) for a in cur if a.startswith("58/05/") and not a.endswith("***")}
        periodi.append((prev_m + 1, int(k), round(delta("58/05/***"), 2), round(delta("72/15/***"), 2), dett,
                        round(delta("72/05/***"), 2)))
        prev_m, prev = int(k), cur
# oneri per riga: quota del periodo in proporzione all'imponibile INPS; periodo senza paghe contabilizzate → stima con l'aliquota dell'ultimo periodo
oneri_riga, fonte_riga, aliq = {}, {}, None
for (m1, m2, _v, oneri, _d, salari) in periodi:
    pr = [r for r in rows if m1 <= r["mese_n"] <= m2]
    imp = sum(num(r["impon_contr"]) or 0 for r in pr)
    if salari > 0 and oneri > 0 and imp:
        aliq = oneri / imp
        for r in pr:
            oneri_riga[id(r)] = round(oneri * (num(r["impon_contr"]) or 0) / imp, 2); fonte_riga[id(r)] = "Contabilità"
    elif aliq:
        for r in pr:
            oneri_riga[id(r)] = round(aliq * (num(r["impon_contr"]) or 0), 2); fonte_riga[id(r)] = f"Stima ({aliq:.1%} dell'imponibile)"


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
          "Totale lordo","Imponibile INPS","TFR del mese","Contributi a carico dipendente","Contributi a carico ditta (INPS+INAIL)","Costo azienda","Netto in busta","Fonte contributi ditta"],
     {6: 26, 16: 20, 17: 16})
for i, r in enumerate(rows, start=2):
    wc.append(["Bellagio due srl", r["anno"], r["mese_n"], r["codice"], r["codice_fiscale"], r["nome"].title(), r["qualifica"].title(), (r["centro_costo"] or "").title(),
               num(r["part_time"]) or 100, num(r["ore_inps"]), num(r["gg_inps"]), num(r["totale_lordo"]), num(r["impon_contr"]), num(r["tfr_mese"]) or 0,
               num(r["contr_dip"]), oneri_riga.get(id(r)), f"=L{i}+N{i}+IF(P{i}=\"\",0,P{i})", num(r["netto"]), fonte_riga.get(id(r), "Da inserire")])
    if id(r) not in oneri_riga or fonte_riga[id(r)].startswith("Stima"): wc.cell(i, 16).fill = YEL
    for c in range(12, 19): wc.cell(i, c).number_format = '#,##0.00 €'
    wc.cell(i, 10).number_format = "0.00"
last = len(rows) + 1

# ---- Costo per società (riepilogo mensile)
wr = wb.create_sheet("Costo per società", 0)
wr["A1"] = "Costo del personale · Bellagio due srl · 2026 (dai cedolini TeamSystem)"; wr["A1"].font = Font(bold=True, size=13)
wr["A2"] = ("Costo azienda = totale lordo + TFR del mese + contributi a carico ditta. I contributi ditta vengono dagli oneri sociali della contabilità "
            "(situazioni contabili), ripartiti per dipendente in base all'imponibile INPS; per i mesi non ancora contabilizzati sono stimati (celle gialle nel foglio 'Costo mensile').")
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
    v_mese = next((p[2] for p in periodi if p[0] == p[1] == m), None)
    wp.append([MESI[m - 1].title(), f"='Costo per società'!C{s}", f"='Costo per società'!G{s}", f"=IF(B{r}=0,\"\",C{r}/B{r})", v_mese,
               f"=IF(OR(B{r}=0,E{r}=\"\"),\"\",E{r}/B{r})", f"=IF(OR(B{r}=0,E{r}=\"\"),\"\",(E{r}-C{r})/B{r})",
               f"=IF(OR(E{r}=\"\",E{r}=0),\"\",C{r}/E{r})", f"=IF(OR(E{r}=\"\",C{r}=0),\"\",E{r}/C{r})",
               "" if m == 1 else f"=IF(OR(F{r}=\"\",F{r-1}=\"\"),\"\",F{r}/F{r-1}-1)"])
    if v_mese is None: wp.cell(r, 5).fill = YEL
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

if periodi:
    wv = wb.create_sheet("Vendite per periodo", 1)
    wv["A1"] = "Vendite per ora lavorata · Bellagio due srl · 2026 (vendite dalla contabilità, ore e costo dai cedolini)"; wv["A1"].font = Font(bold=True, size=13)
    wv["A2"] = ("Le situazioni contabili sono progressive (al 31/03, 30/06, 30/09, 31/10): le vendite di ogni periodo sono la differenza tra due situazioni. "
                "Per avere il dato mese per mese servono le situazioni contabili mensili o i corrispettivi mensili.")
    wv["A2"].alignment = Alignment(wrap_text=True); wv.merge_cells("A2:I2"); wv.row_dimensions[2].height = 45
    hv = ["Periodo", "Mesi", "Vendite nette", "Ore retribuite", "Vendite per ora", "Costo azienda", "Costo per ora", "Incidenza costo personale su vendite", "Vendite per € di costo"]
    wv.append([]); wv.append(hv)
    for i, c in enumerate(hv, 1):
        cell = wv.cell(4, i); cell.fill = NAVY; cell.font = WH; cell.alignment = Alignment(wrap_text=True, vertical="center")
        wv.column_dimensions[get_column_letter(i)].width = 18
    wv.row_dimensions[4].height = 40
    for j, (m1, m2, v, _o, _d, _s) in enumerate(periodi):
        rr = 5 + j
        nome = MESI[m1 - 1].title() if m1 == m2 else f"{MESI[m1 - 1].title()} – {MESI[m2 - 1].title()}"
        wv.append([nome, m2 - m1 + 1, v, f"=SUMIFS({rng('J')},{rng('C')},\">={m1}\",{rng('C')},\"<={m2}\")", f"=IF(D{rr}=0,\"\",C{rr}/D{rr})",
                   f"=SUMIFS({rng('Q')},{rng('C')},\">={m1}\",{rng('C')},\"<={m2}\")", f"=IF(D{rr}=0,\"\",F{rr}/D{rr})", f"=IF(C{rr}=0,\"\",F{rr}/C{rr})", f"=IF(F{rr}=0,\"\",C{rr}/F{rr})"])
    tr = 5 + len(periodi)
    wv.append(["Totale " + MESI[periodi[0][0] - 1].title() + " – " + MESI[periodi[-1][1] - 1].title(), f"=SUM(B5:B{tr-1})", f"=SUM(C5:C{tr-1})", f"=SUM(D5:D{tr-1})",
               f"=IF(D{tr}=0,\"\",C{tr}/D{tr})", f"=SUM(F5:F{tr-1})", f"=IF(D{tr}=0,\"\",F{tr}/D{tr})", f"=IF(C{tr}=0,\"\",F{tr}/C{tr})", f"=IF(F{tr}=0,\"\",C{tr}/F{tr})"])
    for c in range(1, 10): wv.cell(tr, c).font = Font(bold=True)
    for rr in range(5, tr + 1):
        for c in (3, 5, 6, 7): wv.cell(rr, c).number_format = '#,##0.00 €'
        wv.cell(rr, 4).number_format = "#,##0.00"; wv.cell(rr, 8).number_format = "0.0%"; wv.cell(rr, 9).number_format = "0.00"
    # dettaglio vendite per conto / punto vendita
    r0 = tr + 3
    wv.cell(r0 - 1, 1, "Vendite per conto / punto vendita").font = Font(bold=True)
    conti_v = sorted({k for p in periodi for k in p[4]})
    wv.cell(r0, 1, "Conto")
    for j, p in enumerate(periodi):
        wv.cell(r0, 2 + j, MESI[p[0] - 1][:3].title() + ("" if p[0] == p[1] else "–" + MESI[p[1] - 1][:3].title()))
    wv.cell(r0, 2 + len(periodi), "Totale")
    for c in range(1, 3 + len(periodi)): wv.cell(r0, c).fill = NAVY; wv.cell(r0, c).font = WH
    for i, k in enumerate(conti_v, 1):
        wv.cell(r0 + i, 1, k)
        for j, p in enumerate(periodi):
            wv.cell(r0 + i, 2 + j, p[4].get(k, 0)).number_format = '#,##0.00 €'
        wv.cell(r0 + i, 2 + len(periodi), f"=SUM({get_column_letter(2)}{r0+i}:{get_column_letter(1+len(periodi))}{r0+i})").number_format = '#,##0.00 €'
    wv.column_dimensions["A"].width = 34

out = sys.argv[0].replace("build_excel.py", "") + "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx"
wb.save(out)
print(out, len(rows), "cedolini", len(ultimi), "dipendenti")
