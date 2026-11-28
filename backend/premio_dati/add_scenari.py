"""Foglio 'Scenari premio': premio lordo, netto in denaro e costo ditta per dipendente con quota aziendale attuale, 50%, 75% e 100%."""
import io, os, sys
from contextlib import redirect_stdout
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
with redirect_stdout(io.StringIO()):
    import add_prospetti as ap
XL = os.path.join(D, "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx")
NAVY = PatternFill("solid", fgColor="0F2942"); WH = Font(color="FFFFFF", bold=True); YEL = PatternFill("solid", fgColor="FFF4CC"); B = Font(bold=True)
EUR = '#,##0.00 €'

wb = openpyxl.load_workbook(XL)
if "Scenari premio" in wb.sheetnames: del wb["Scenari premio"]
ws = wb.create_sheet("Scenari premio", 2)
ws["A1"] = "Scenari del premio 2026 · Bellagio due srl"; ws["A1"].font = Font(bold=True, size=14)
ws["A2"] = (f"Monte premi {ap.MONTE:,.0f} € × quota aziendale raggiunta, ripartito in proporzione alle ore valide (opzione C). "
            "Le percentuali gialle sono modificabili. I cessati nel periodo non partecipano. Stima non vincolante.").replace(",", ".")
ws["A2"].alignment = Alignment(wrap_text=True); ws.merge_cells("A2:N2"); ws.row_dimensions[2].height = 32
ws["A4"] = "Monte premi"; ws["C4"] = ap.MONTE; ws["C4"].number_format = EUR; ws["C4"].fill = YEL
ws["A5"] = "Contributi dipendente / imposta sostitutiva / contributi ditta"
ws["C5"], ws["D5"], ws["E5"] = ap.CDIP, ap.IMP, ap.CDIT
for c in ("C5", "D5", "E5"): ws[c].number_format = "0.00%"; ws[c].fill = YEL

SC = [("Base (risultati 2026)", ap.QUOTA), ("50%", 0.5), ("75%", 0.75), ("100%", 1.0)]
# riga 7: titoli scenario, riga 8: quota, riga 9: intestazioni
ws.cell(7, 1, "Scenario").font = B; ws.cell(8, 1, "Quota aziendale raggiunta").font = B
heads = ["Dipendente", "Reparto", "Ore valide", "Quota del monte"]
for k, (nome, q) in enumerate(SC):
    c0 = 5 + k * 3
    ws.cell(7, c0, nome).font = B; ws.merge_cells(start_row=7, start_column=c0, end_row=7, end_column=c0 + 2)
    x = ws.cell(8, c0, q); x.number_format = "0.00%"; x.fill = YEL; x.font = B
    heads += ["Premio lordo", "Netto in denaro", "Costo ditta in denaro"]
for i, h in enumerate(heads, 1):
    x = ws.cell(9, i, h); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True, vertical="center")
    ws.column_dimensions[get_column_letter(i)].width = 26 if i == 1 else 14
ws.row_dimensions[9].height = 32

r = 10
people = sorted(ap.dip, key=lambda d: (d["rep"] != "Laboratorio", -d["quota_ore"], d["nome"]))
for d in people:
    ws.cell(r, 1, d["nome"] + (" (cessato)" if not d["ok"] else "")); ws.cell(r, 2, "Punto vendita" if d["rep"] == "Negozio" else d["rep"])
    ws.cell(r, 3, round(d["ore"], 1)).number_format = "#,##0.0"; ws.cell(r, 4, d["quota_ore"]).number_format = "0.00%"
    for k in range(len(SC)):
        c0 = 5 + k * 3; ql = get_column_letter(c0)
        L = f"MIN({ap.LIM},$C$4*{ql}$8*$D{r})"
        ws.cell(r, c0, f"={L}"); ws.cell(r, c0 + 1, f"={get_column_letter(c0)}{r}*(1-$C$5)*(1-$D$5)"); ws.cell(r, c0 + 2, f"={get_column_letter(c0)}{r}*(1+$E$5)")
        for c in range(c0, c0 + 3): ws.cell(r, c).number_format = EUR
    r += 1
first, lastr = 10, r - 1


def tot_row(row, label, cond=None):
    ws.cell(row, 1, label).font = B
    rng = lambda col: f"{col}{first}:{col}{lastr}"  # noqa: E731
    for col in range(3, 5 + len(SC) * 3):
        L = get_column_letter(col)
        ws.cell(row, col, f"=SUMIF({rng('B')},\"{cond}\",{rng(L)})" if cond else f"=SUM({rng(L)})").font = B
        ws.cell(row, col).number_format = EUR if col >= 5 else ("#,##0.0" if col == 3 else "0.00%")


tot_row(r, "Totale laboratorio", "Laboratorio"); tot_row(r + 1, "Totale punto vendita", "Punto vendita"); tot_row(r + 2, "Totale Bellagio due")
for c in range(1, 5 + len(SC) * 3): ws.cell(r + 2, c).fill = PatternFill("solid", fgColor="F1F5F9")
ws.cell(r + 4, 1, "Costo ditta in welfare = premio lordo (nessun contributo); il dipendente riceve in welfare il valore pieno.").font = Font(italic=True, size=9)
ws.freeze_panes = "C10"

# ---------- Obiettivi da raggiungere
if "Obiettivi da raggiungere" in wb.sheetnames: del wb["Obiettivi da raggiungere"]
wo = wb.create_sheet("Obiettivi da raggiungere", 3)
wo["A1"] = "Quali risultati servono per arrivare al 75% e al 100% degli obiettivi · Bellagio due srl"; wo["A1"].font = Font(bold=True, size=14)
wo["A2"] = ("Base = risultati gen–ott 2026 (da sostituire con il 2025). Monte pieno 5.000 € quando ogni indicatore raggiunge il proprio miglioramento (colonna H, modificabile). Valori necessari se tutti gli indicatori migliorano insieme. Per l'incidenza del costo del personale il valore deve scendere. "
            "Gli indicatori possono compensarsi (ciascuno vale fino al 120%). Soglie e obiettivi di prova, da sostituire con i dati 2025.")
wo["A2"].alignment = Alignment(wrap_text=True); wo.merge_cells("A2:K2"); wo.row_dimensions[2].height = 45
hh = ["Indicatore", "Peso", "Migliore se", "Soglia (0%) = base 2026", "Obiettivo (100%)", "Oggi", "Raggiunto oggi", "Miglioramento per il monte pieno", "Per il 50%", "Per il 75%", "Per il 100%"]
for i, h in enumerate(hh, 1):
    x = wo.cell(4, i, h); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True, vertical="center")
    wo.column_dimensions[get_column_letter(i)].width = 62 if i == 1 else 14
for k, (n, w, dz, s_, o_, res, g_) in enumerate(ap.ind, start=5):
    f = "0.00%" if "Incidenza" in n else EUR
    sg = "+" if dz == "più alto" else "-"
    wo.append([n, w, dz, s_, o_, res, g_, ap.MIGL_IND[n]] + [f"=D{k}*(1{sg}H{k}*{q})" for q in (0.5, 0.75, 1.0)])
    wo.cell(k, 8).fill = YEL
    wo.cell(k, 2).number_format = "0%"; wo.cell(k, 7).number_format = "0.0%"
    for c in (4, 5, 6, 9, 10, 11): wo.cell(k, c).number_format = f
    wo.cell(k, 8).number_format = "0%"
rq = 5 + len(ap.ind)
wo.cell(rq, 1, "Quota aziendale / premio totale").font = B; wo.cell(rq, 7, ap.QUOTA).number_format = "0.00%"
for c, q in ((9, 0.5), (10, 0.75), (11, 1)): wo.cell(rq, c, f"{q:.0%} · {ap.MONTE * q:,.0f} €".replace(",", "."))
wb.save(XL)
for (n, w, dz, s_, o_, res, g_) in ap.ind: print("OBJ", n[:45], round(res, 4), round(s_ + .75 * (o_ - s_), 4), round(o_, 4))

# riepilogo a video (stessa logica)
for nome, q in SC:
    tot = sum(min(ap.LIM, ap.MONTE * q * d["quota_ore"]) for d in ap.dip)
    print(nome, q, "tot", round(tot, 2), "costo denaro", round(tot * (1 + ap.CDIT), 2), "netto", round(tot * (1 - ap.CDIP) * (1 - ap.IMP), 2))
for d in people:
    print(f"{d['nome'][:22]:22} {d['rep'][:3]} {d['quota_ore']*100:5.2f}% " + " ".join(f"{min(ap.LIM, ap.MONTE*q*d['quota_ore']):8.2f}" for _, q in SC))
