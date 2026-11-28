"""Fatture di acquisto di Bellagio due: confronto con la contabilità e indicatori economici (margine, valore aggiunto per ora lavorata)."""
import json, os
from collections import defaultdict
import openpyxl
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

D = os.path.dirname(os.path.abspath(__file__))
XL = os.path.join(D, "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx")
MESI = ["Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott", "Nov", "Dic"]
NAVY = PatternFill("solid", fgColor="0F2942"); WH = Font(color="FFFFFF", bold=True); B = Font(bold=True)
EUR, PCT = '#,##0 €', "0.0%"
num = lambda s: float(s.replace(".", "").replace(",", ".")) if s else 0.0  # noqa: E731
it = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731

# categoria del fornitore → gruppo di conti della contabilità
CAT = [("Energia e gas", ("DUFERCO", "MET ENERGIA"), ("68/05/025", "68/05/035")),
       ("Acqua", ("PUBLIACQUA",), ("68/05/045",)),
       ("Consulenze e servizi amministrativi", ("ATENA CONSULTING", "ISAQ", "VELLUZZI", "OMNIA SCRL"), ("68/05/602", "68/05/355")),
       ("Interessi a società del gruppo", ("PISTOIA INVESTIMENTI",), ("88/05/***",)),
       ("Manutenzioni, impianti, vigilanza e altri servizi", ("DUO TECH", "ALTA TENSIONE", "TECNOFRIGO", "SICURITALIA", "MED CARE", "TOP CASH", "MAGI SERVICE",
                                                            "FABBRO", "GRANDI IMPIANTI", "COMPUTER MANIA", "SIAE", "S.I.A.E", "TOO GOOD TO GO", "PAM FORNI",
                                                            "CREDITO EMILIANO", "STIIP", "SDH", "OMNIA S.R.L"), ()),
       ("Acquisti di prodotti da Pasticciando srl", ("PASTICCIANDO",), ()),
       ("Materie prime, merci e materiali", (), ("66/**/***",))]
SERV_CONTI = "68/**/***"


def categoria(a):
    f = a["fornitore"].upper()
    for nome, keys, _ in CAT[:-1]:
        if any(k in f for k in keys): return nome
    return CAT[-1][0]


wb = openpyxl.load_workbook(XL)
for n in ("Fatture di acquisto", "Acquisti e contabilità", "Indicatori economici", "Consulenze da verificare"):
    if n in wb.sheetnames: del wb[n]
A = sorted(json.load(open(os.path.join(D, "acquisti_bellagio_due_2026.json"))), key=lambda a: a["data"])
for a in A:
    a["netto"] = -abs(a["imponibile"]) if a["tipo"] == "TD04" else a["imponibile"]; a["cat"] = categoria(a); a["mese"] = int(a["data"][5:7]) if a["data"][:4] == "2026" else 0

# ---- elenco fatture
wf = wb.create_sheet("Fatture di acquisto")
cols = ["Data", "Anno", "Mese", "Fornitore", "Tipo", "Categoria", "Imponibile", "IVA", "Totale", "Descrizione"]
for i, c in enumerate(cols, 1):
    x = wf.cell(1, i, c); x.fill = NAVY; x.font = WH
for a in A:
    wf.append([a["data"], int(a["data"][:4]), int(a["data"][5:7]), a["fornitore"][:60], {"TD01": "Fattura", "TD24": "Fattura differita", "TD04": "Nota di credito"}.get(a["tipo"], a["tipo"]),
               a["cat"], a["netto"], a["iva"], a["totale"], a["descrizione"][:80]])
    for c in (7, 8, 9): wf.cell(wf.max_row, c).number_format = '#,##0.00 €'
for col, w in zip("ABCDEFGHIJ", (11, 6, 6, 40, 15, 38, 13, 11, 13, 50)): wf.column_dimensions[col].width = w
wf.freeze_panes = "A2"

# ---- contabilità
cc = json.load(open(os.path.join(D, "contabilita_completa_bellagio_due_2026.json")))
ott = {a: num(v[1]) for a, v in cc["10"].items()}
periodi, prev, pm = [], {}, 0
for k in sorted(cc, key=int):
    cur = {a: num(v[1]) for a, v in cc[k].items()}
    periodi.append((pm + 1, int(k), {a: cur.get(a, 0) - prev.get(a, 0) for a in cur})); prev, pm = cur, int(k)

# ---- confronto acquisti / contabilità (gen–ott 2026)
wr = wb.create_sheet("Acquisti e contabilità", 4)
wr["A1"] = "Fatture di acquisto confrontate con la contabilità · Bellagio due srl · gennaio–ottobre 2026"; wr["A1"].font = Font(bold=True, size=13)
wr["A2"] = ("Fatture con data da gennaio a ottobre 2026 (imponibile, note di credito sottratte) a confronto con i saldi della situazione contabile al 31/10/2026. "
            "Le fatture di dicembre 2025 sono di competenza 2025; quelle di novembre 2026 sono escluse.")
wr["A2"].alignment = Alignment(wrap_text=True); wr.merge_cells("A2:F2"); wr.row_dimensions[2].height = 35
hd = ["Categoria", "Fatture gen–ott", "N. fatture", "Contabilità al 31/10", "Differenza", "Commento"]
for i, c in enumerate(hd, 1):
    x = wr.cell(4, i, c); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True)
somma = defaultdict(float); nf = defaultdict(int)
for a in A:
    if 1 <= a["mese"] <= 10 and a["data"][:4] == "2026": somma[a["cat"]] += a["netto"]; nf[a["cat"]] += 1
past_acq = somma["Acquisti di prodotti da Pasticciando srl"]
comm = {"Energia e gas": "Coincide con energia elettrica + gas in contabilità.",
        "Acqua": "Le fatture dell'acqua coprono periodi a cavallo: parte è già registrata in competenza.",
        "Consulenze e servizi amministrativi": "In contabilità ci sono solo le consulenze fiscali: le altre fatture di consulenza sono registrate in conti diversi o non ancora registrate. Da verificare.",
        "Interessi a società del gruppo": "Coincide con gli interessi verso imprese controllate.",
        "Manutenzioni, impianti, vigilanza e altri servizi": "Confronto nel totale servizi qui sotto.",
        "Acquisti di prodotti da Pasticciando srl": "Prodotti finiti comprati da Pasticciando (pezzi dolci): in contabilità sono tra gli acquisti di merci.",
        "Materie prime, merci e materiali": "Confronto insieme agli acquisti da Pasticciando, perché in contabilità sono tutti nei conti 66."}
for nome, _keys, conti in CAT:
    cont = sum(ott.get(c, 0) for c in conti) if conti else None
    if nome == "Materie prime, merci e materiali": cont = ott.get("66/**/***", 0)
    v = somma[nome] + (past_acq if nome == "Materie prime, merci e materiali" else 0)
    lab = nome + (" (compresi gli acquisti da Pasticciando)" if nome == "Materie prime, merci e materiali" else "")
    wr.append([lab, round(v if nome == "Materie prime, merci e materiali" else somma[nome], 2), nf[nome] + (nf["Acquisti di prodotti da Pasticciando srl"] if nome.startswith("Materie") else 0),
               cont, (round((v if nome.startswith("Materie") else somma[nome]) - cont, 2) if cont is not None else None), comm[nome]])
tot_f = sum(somma.values()); tot_c = sum(ott.get(c, 0) for c in ("66/**/***", "68/**/***", "70/**/***", "88/05/***"))
wr.append(["Totale fatture / costi per acquisti, servizi, affitti, interessi di gruppo", round(tot_f, 2), sum(nf.values()), tot_c, round(tot_f - tot_c, 2),
           "Le differenze residue: fatture non ancora registrate, costi senza fattura elettronica (affitti, commissioni, oneri bancari) e competenze."])
for r in wr.iter_rows(min_row=5, max_row=wr.max_row):
    for c in (1, 3, 4): r[c].number_format = EUR
    r[5].alignment = Alignment(wrap_text=True, vertical="top")
for c in range(1, 7): wr.cell(wr.max_row, c).font = B
wr.column_dimensions["A"].width = 50; wr.column_dimensions["F"].width = 70
for c in "BCDE": wr.column_dimensions[c].width = 15
r0 = wr.max_row + 2
wr.cell(r0, 1, "Principali fornitori gen–ott 2026").font = B
fo = defaultdict(float)
for a in A:
    if 1 <= a["mese"] <= 10 and a["data"][:4] == "2026": fo[a["fornitore"][:60]] += a["netto"]
for i, (k, v) in enumerate(sorted(fo.items(), key=lambda x: -x[1])[:15], start=r0 + 1):
    wr.cell(i, 1, k); wr.cell(i, 2, round(v, 2)).number_format = EUR; wr.cell(i, 3, v / tot_f).number_format = PCT

# ---- indicatori economici
wv = wb["Vendite mensili"]
VM = {r[0].value: r[6].value for r in wv.iter_rows(min_row=5, max_row=14) if isinstance(r[6].value, (int, float))}
cm = wb["Costo mensile"]
righe = [dict(zip([c.value for c in cm[1]], [c.value for c in r])) for r in cm.iter_rows(min_row=2)]
ore = defaultdict(float); cper = defaultdict(float)
for r in righe:
    ore[r["Mese"]] += r["Ore retribuite (INPS)"] or 0
    cper[r["Mese"]] += (r["Totale lordo"] or 0) + (r["TFR del mese"] or 0) + (r["Contributi a carico ditta (INPS+INAIL)"] or 0)
wi = wb.create_sheet("Indicatori economici", 1)
wi["A1"] = "Indicatori economici e di produttività · Bellagio due srl · 2026"; wi["A1"].font = Font(bold=True, size=14)
wi["A2"] = ("Valore aggiunto = vendite − acquisti di materie e merci − servizi − affitti − oneri diversi: è la ricchezza prodotta dal lavoro e il miglior indicatore di produttività per il premio. "
            "Per periodo dalla contabilità; mese per mese con gli acquisti dalle fatture (data fattura) e i costi senza fattura ripartiti in modo uniforme. "
            "Le situazioni contabili infrannuali non considerano la variazione delle rimanenze di magazzino.")
wi["A2"].alignment = Alignment(wrap_text=True); wi.merge_cells("A2:K2"); wi.row_dimensions[2].height = 60
hd = ["Periodo", "Vendite", "Acquisti materie e merci", "Margine lordo", "Margine lordo %", "Servizi, affitti e altri costi", "Valore aggiunto", "Ore retribuite",
      "Valore aggiunto per ora", "Costo del personale per ora", "Valore aggiunto / costo del personale"]


def tabella(r_head, righe_t):
    for i, c in enumerate(hd, 1):
        x = wi.cell(r_head, i, c); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True, vertical="center")
        wi.column_dimensions[get_column_letter(i)].width = 15
    wi.row_dimensions[r_head].height = 45
    for j, (nome, v, acq, altri, h, cp) in enumerate(righe_t, start=r_head + 1):
        va = v - acq - altri
        vals = [nome, v, acq, v - acq, (v - acq) / v, altri, va, h, va / h, cp / h, va / cp]
        for i, x in enumerate(vals, 1):
            c = wi.cell(j, i, round(x, 4) if isinstance(x, float) else x)
            c.number_format = {5: PCT, 8: "#,##0", 9: '#,##0.00 €', 10: '#,##0.00 €', 11: "0.00"}.get(i, EUR)
    return r_head + len(righe_t)


ALTRI = ("68/**/***", "70/**/***", "84/**/***")
rp = []
for (m1, m2, dl) in periodi:
    nome = MESI[m1 - 1] + ("" if m1 == m2 else "–" + MESI[m2 - 1])
    h = sum(ore[m] for m in range(m1, m2 + 1)); cp = sum(cper[m] for m in range(m1, m2 + 1))
    rp.append((nome, dl.get("58/**/***", 0) + dl.get("64/**/***", 0), dl.get("66/**/***", 0), sum(dl.get(a, 0) for a in ALTRI), h, cp))
tv = sum(x[1] for x in rp); ta = sum(x[2] for x in rp); to = sum(x[3] for x in rp); th = sum(x[4] for x in rp); tc = sum(x[5] for x in rp)
rp.append(("Gen–Ott", tv, ta, to, th, tc))
wi["A4"] = "Per periodo (dalla contabilità)"; wi["A4"].font = B
end = tabella(5, rp)
for c in range(1, 12): wi.cell(end, c).font = B
# mensile: acquisti da fatture, altri costi = (costi contabili gen–ott − fatture di servizi) ripartiti per 10 + fatture di servizi del mese
acq_m = defaultdict(float); serv_m = defaultdict(float)
for a in A:
    if a["data"][:4] == "2026" and 1 <= a["mese"] <= 10:
        if a["cat"] in ("Materie prime, merci e materiali", "Acquisti di prodotti da Pasticciando srl"): acq_m[a["mese"]] += a["netto"]
        elif a["cat"] != "Interessi a società del gruppo": serv_m[a["mese"]] += a["netto"]
senza_fatt = max(0, to - sum(serv_m.values())) / 10
rm = [(MESI[m - 1], VM.get(MESI[m - 1], 0), acq_m[m], serv_m[m] + senza_fatt, ore[m], cper[m]) for m in range(1, 11)]
wi.cell(end + 2, 1, "Mese per mese (acquisti dalle fatture, stima)").font = B
endm = tabella(end + 3, rm)
lc = LineChart(); lc.title = "Valore aggiunto per ora e costo del personale per ora (€)"; lc.height = 9; lc.width = 20
lc.add_data(Reference(wi, min_col=9, max_col=10, min_row=end + 3, max_row=endm), titles_from_data=True)
lc.set_categories(Reference(wi, min_col=1, min_row=end + 4, max_row=endm))
for s in lc.series: s.marker.symbol = "circle"
wi.add_chart(lc, f"A{endm + 3}")
va_tot = tv - ta - to
lett = [
    "COME LEGGERLI",
    f"Gen–ott: vendite {it(tv)} €, acquisti di materie e merci {it(ta)} € (margine lordo {(tv - ta) / tv:.1%}), valore aggiunto {it(va_tot)} €, "
    f"cioè {va_tot / th:.2f} € per ora retribuita contro {tc / th:.2f} € di costo del personale per ora: ogni euro di costo del personale genera {va_tot / tc:.2f} € di valore aggiunto.".replace(".", "§").replace(",", ".").replace("§", ","),
    "Se il valore aggiunto per ora resta sotto il costo del personale per ora, l'azienda non copre con il lavoro gli altri costi (ammortamenti, interessi, imposte): il premio "
    "andrebbe legato a un miglioramento di questo rapporto.",
    f"Acquisti da Pasticciando srl gen–ott: {it(past_acq)} € (pezzi dolci). Insieme alle vendite a Pasticciando fino a luglio, i rapporti con la società del gruppo pesano molto "
    "sugli indicatori: per il premio conviene valutare anche gli indicatori a livello di gruppo.",
]
for j, t in enumerate(lett):
    c = wi.cell(endm + 22 + j, 1, t); c.alignment = Alignment(wrap_text=True, vertical="top")
    wi.merge_cells(start_row=endm + 22 + j, start_column=1, end_row=endm + 22 + j, end_column=11); wi.row_dimensions[endm + 22 + j].height = 18 if j == 0 else 34
    if j == 0: c.font = B
# correzione magazzino (celle gialle): costo materie = acquisti + rimanenze iniziali − rimanenze finali
YEL = PatternFill("solid", fgColor="FFF4CC")
rm0 = endm + 27
wi.cell(rm0, 1, "Correzione con le rimanenze di magazzino (gen–ott)").font = B
lab = [("Rimanenze iniziali al 01/01/2026", None), ("Rimanenze finali al 31/10/2026", None), ("Acquisti di materie e merci (contabilità)", round(ta, 2)),
       ("Costo delle materie consumate", f"=C{rm0+3}+C{rm0+1}-C{rm0+2}"), ("Vendite", round(tv, 2)), ("Servizi, affitti e altri costi", round(to, 2)),
       ("Valore aggiunto corretto", f"=C{rm0+5}-C{rm0+4}-C{rm0+6}"), ("Margine lordo % corretto", f"=(C{rm0+5}-C{rm0+4})/C{rm0+5}"),
       ("Ore retribuite", round(th, 1)), ("Valore aggiunto per ora corretto", f"=C{rm0+7}/C{rm0+9}"), ("Costo del personale per ora", round(tc / th, 2)),
       ("Valore aggiunto / costo del personale corretto", f"=C{rm0+7}/{round(tc, 2)}")]
for j, (t, v) in enumerate(lab, start=1):
    wi.cell(rm0 + j, 1, t); c = wi.cell(rm0 + j, 3, v)
    c.number_format = PCT if "%" in t else ("0.00" if "/ costo" in t else ("#,##0" if t == "Ore retribuite" else ('#,##0.00 €' if "per ora" in t else EUR)))
    if j <= 2: c.fill = YEL
wi.cell(rm0 + 14, 1, "Finché le celle gialle sono vuote, il valore corretto coincide con quello senza magazzino.").font = Font(italic=True)

# consulenze da verificare
wc = wb.create_sheet("Consulenze da verificare", 5)
wc["A1"] = "Fatture di consulenza e servizi professionali da verificare con la contabilità · gen–ott 2026"; wc["A1"].font = Font(bold=True, size=13)
wc["A2"] = ("In contabilità al 31/10 il conto 'Consulenze fiscali/contabilità' vale 4.800,00 € (zero al 31/03 e al 30/06, 800,00 € al 30/09). "
            "Le fatture Atena n. 41, 52 e 96 sommano esattamente 4.800,00 €: sono quelle che risultano registrate. Le altre non risultano nei conti di consulenza.")
wc["A2"].alignment = Alignment(wrap_text=True); wc.merge_cells("A2:H2"); wc.row_dimensions[2].height = 45
hh = ["Data", "Numero", "Fornitore", "Imponibile", "Totale fattura", "Contenuto", "Stato in contabilità", "Cosa verificare"]
for i, c in enumerate(hh, 1):
    x = wc.cell(4, i, c); x.fill = NAVY; x.font = WH
REG = {("ATENA", "41"), ("ATENA", "52"), ("ATENA", "96")}
cons = [a for a in A if a["cat"] == "Consulenze e servizi amministrativi" and a["data"][:4] == "2026" and 1 <= a["mese"] <= 10]
non_reg = 0
for a in cons:
    reg = any(k in a["fornitore"].upper() and a["numero"] == n for k, n in REG)
    if "ATENA" in a["fornitore"].upper():
        stato = "Registrata (consulenze fiscali)" if reg else "NON risulta nel conto consulenze"
        cosa = "" if reg else "Verificare se è registrata in un altro conto o se manca la registrazione"
    elif "ISAQ" in a["fornitore"].upper():
        stato = "Da verificare"; cosa = "Convenzione sicurezza: il conto formazione è fermo a 524,45 € dal 30/06, controllare dove è registrata"
    elif "OMNIA" in a["fornitore"].upper():
        stato = "NON risulta (formazione invariata a 524,45 €)"; cosa = "Corso di aggiornamento celiachia di ottobre: registrare in formazione"
    else:
        stato = "NON risulta nel conto consulenze"; cosa = "Prestazione professionale tecnica: verificare il conto (consulenze tecniche o costo pluriennale)"
    if not reg: non_reg += a["netto"]
    wc.append([a["data"], a["numero"], a["fornitore"][:40], a["netto"], a["totale"], (a["descrizione"] or a["causale"] or "")[:60], stato, cosa])
    for c in (4, 5): wc.cell(wc.max_row, c).number_format = '#,##0.00 €'
wc.append(["", "", "Totale non registrato nel conto consulenze", round(non_reg, 2)]); wc.cell(wc.max_row, 4).number_format = '#,##0.00 €'
for c in range(1, 9): wc.cell(wc.max_row, c).font = B
for col, w in zip("ABCDEFGH", (11, 10, 34, 13, 13, 40, 34, 60)): wc.column_dimensions[col].width = w
for r in wc.iter_rows(min_row=5):
    for c in r: c.alignment = Alignment(wrap_text=True, vertical="top")
print("consulenze non registrate", round(non_reg, 2), len(cons))
wb.save(XL)
print(json.dumps({"vendite": round(tv, 2), "acquisti": round(ta, 2), "altri": round(to, 2), "va": round(va_tot, 2), "ore": round(th, 1), "costo_pers": round(tc, 2),
                  "va_ora": round(va_tot / th, 2), "cp_ora": round(tc / th, 2), "va_cp": round(va_tot / tc, 3), "fatt_tot": round(tot_f, 2), "cont_tot": round(tot_c, 2),
                  "past_acq": round(past_acq, 2)}))
for x in rp: print(x[0], round(x[1]), round(x[2]), round(x[3]), round((x[1] - x[2] - x[3]) / x[4], 2), round(x[5] / x[4], 2))
for nome, *_ in CAT: print(nome, round(somma[nome], 2), nf[nome])
