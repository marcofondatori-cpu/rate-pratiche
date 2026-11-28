"""Aggiunge al file di Bellagio due: produttività per reparto (laboratorio / negozio) e simulazione del premio 2026 con parametri modificabili."""
import json, os
from collections import defaultdict
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

D = os.path.dirname(os.path.abspath(__file__))
XL = os.path.join(D, "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx")
MESI = ["Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott", "Nov", "Dic"]
NAVY = PatternFill("solid", fgColor="0F2942"); WH = Font(color="FFFFFF", bold=True); YEL = PatternFill("solid", fgColor="FFF4CC")
EUR, PCT = '#,##0.00 €', "0.0%"
B = Font(bold=True)


def head(ws, row, cols, w=15):
    for i, c in enumerate(cols, 1):
        x = ws.cell(row, i, c); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = max(ws.column_dimensions[get_column_letter(i)].width or 0, w)
    ws.row_dimensions[row].height = 38


def note(ws, cell, text, h=45, last="J"):
    ws[cell] = text; ws[cell].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(f"{cell}:{last}{ws[cell].row}"); ws.row_dimensions[ws[cell].row].height = h


def reparto(r):
    rep = (r["Reparto"] or "").strip().lower()
    if rep == "laboratorio": return "Laboratorio"
    if rep == "operativo": return "Negozio"
    if (r["Qualifica"] or "").lower().startswith("impiegato"): return "Ufficio"
    return "Negozio"  # senza centro di costo nel cedolino: assegnato al negozio (da confermare)


wb = openpyxl.load_workbook(XL)
for n in ("Laboratorio e negozio", "Simulazione premio"):
    if n in wb.sheetnames: del wb[n]
cm = wb["Costo mensile"]
righe = [dict(zip([c.value for c in cm[1]], [c.value for c in r])) for r in cm.iter_rows(min_row=2)]
for r in righe:
    r["costo"] = (r["Totale lordo"] or 0) + (r["TFR del mese"] or 0) + (r["Contributi a carico ditta (INPS+INAIL)"] or 0)
    r["rep"] = reparto(r); r["ore"] = r["Ore retribuite (INPS)"] or 0
cont = json.load(open(os.path.join(D, "contabilita_bellagio_due_2026.json")))
num = lambda s: float(s.replace(".", "").replace(",", ".")) if s else 0.0  # noqa: E731
periodi, prev, pm = [], {}, 0
for k in sorted(cont, key=int):
    cur = {a: num(v[1]) for a, v in cont[k].items()}
    periodi.append((pm + 1, int(k), {a: cur.get(a, 0) - prev.get(a, 0) for a in cur})); prev, pm = cur, int(k)

# ---------- Laboratorio e negozio
ws = wb.create_sheet("Laboratorio e negozio", 3)
ws["A1"] = "Produttività per reparto · Bellagio due srl · 2026"; ws["A1"].font = Font(bold=True, size=13)
note(ws, "A2", "Laboratorio = dipendenti con centro di costo LABORATORIO nel cedolino; vendite = forniture fatturate a Pasticciando srl e ai punti vendita di Bellagio srl. "
     "Negozio = centro di costo OPERATIVO (e chi non ha il centro di costo nel cedolino, da confermare); vendite = corrispettivi + fatture a clienti terzi. "
     "Ufficio (impiegato) escluso dai due reparti. Attenzione: il laboratorio produce anche ciò che vende il negozio, quindi le sue vendite per ora sono sottostimate.", 70)
head(ws, 4, ["Periodo", "Ore laboratorio", "Vendite laboratorio", "Vendite per ora lab.", "Costo per ora lab.", "Ore negozio", "Vendite negozio",
             "Vendite per ora negozio", "Costo per ora negozio", "Ore ufficio"])
tot = defaultdict(float); sintesi = {}
for (m1, m2, dl) in periodi:
    pr = [r for r in righe if m1 <= r["Mese"] <= m2]
    h = {k: sum(r["ore"] for r in pr if r["rep"] == k) for k in ("Laboratorio", "Negozio", "Ufficio")}
    c = {k: sum(r["costo"] for r in pr if r["rep"] == k) for k in ("Laboratorio", "Negozio")}
    v_lab = sum(dl.get(a, 0) for a in ("58/05/504", "58/05/505", "58/05/506", "58/05/507"))
    v_neg = sum(dl.get(a, 0) for a in ("58/05/501", "58/05/502", "58/05/010"))
    for k, v in (("hl", h["Laboratorio"]), ("hn", h["Negozio"]), ("hu", h["Ufficio"]), ("vl", v_lab), ("vn", v_neg), ("cl", c["Laboratorio"]), ("cn", c["Negozio"])): tot[k] += v
    ws.append([MESI[m1 - 1] + ("" if m1 == m2 else "–" + MESI[m2 - 1]), round(h["Laboratorio"], 1), round(v_lab, 2), round(v_lab / h["Laboratorio"], 2),
               round(c["Laboratorio"] / h["Laboratorio"], 2), round(h["Negozio"], 1), round(v_neg, 2), round(v_neg / h["Negozio"], 2),
               round(c["Negozio"] / h["Negozio"], 2), round(h["Ufficio"], 1)])
ws.append(["Gen–Ott", round(tot["hl"], 1), round(tot["vl"], 2), round(tot["vl"] / tot["hl"], 2), round(tot["cl"] / tot["hl"], 2), round(tot["hn"], 1),
           round(tot["vn"], 2), round(tot["vn"] / tot["hn"], 2), round(tot["cn"] / tot["hn"], 2), round(tot["hu"], 1)])
for r in ws.iter_rows(min_row=5, max_row=ws.max_row):
    for i in (2, 3, 4, 6, 7, 8): r[i].number_format = EUR
for c in range(1, 11): ws.cell(ws.max_row, c).font = B
sintesi = {"vph": (tot["vl"] + tot["vn"]) / (tot["hl"] + tot["hn"] + tot["hu"]), "vph_neg": tot["vn"] / tot["hn"], "vph_lab": tot["vl"] / tot["hl"],
           "inc": sum(r["costo"] for r in righe) / (tot["vl"] + tot["vn"]), "vph_lab_tot": (tot["vl"] + tot["vn"]) / tot["hl"]}
# ---- consuntivo TeamSystem: ore effettivamente lavorate e costo con ratei
_R = {(r["dal"], r["al"]): r for r in json.load(open(os.path.join(D, "rateim_bellagio_due_2026.json")))}
norm = lambda n: " ".join((n or "").upper().split())  # noqa: E731
rep_nome = {norm(r["Dipendente"]): r["rep"] for r in righe}; cf_nome = {norm(r["Dipendente"]): r["Codice fiscale"] for r in righe}
ORE_LAV = defaultdict(float); COSTO_CONS = 0.0
for key in ((1, 9), (10, 10)):
    for d in _R[key]["dipendenti"]:
        ORE_LAV[cf_nome.get(norm(d["nome"]), d["nome"])] += d["ore"]; COSTO_CONS += d["totale"]
hl = sum(v for cf, v in ORE_LAV.items() if any(cf_nome[n] == cf and rep_nome[n] == "Laboratorio" for n in cf_nome))
hn = sum(v for cf, v in ORE_LAV.items() if any(cf_nome[n] == cf and rep_nome[n] == "Negozio" for n in cf_nome))
H_LAV = sum(ORE_LAV.values()); VEND = tot["vl"] + tot["vn"]
sintesi_retr = dict(sintesi)
sintesi = {"vph": VEND / H_LAV, "vph_neg": tot["vn"] / hn, "vph_lab_tot": VEND / hl, "inc": COSTO_CONS / VEND, "cp_ora": COSTO_CONS / H_LAV}
ORE_PIENE_LAV = round(max(ORE_LAV.values()) / 10) * 10
r0 = ws.max_row + 2
ws.cell(r0, 1, "Ore per reparto e mese").font = B
head(ws, r0 + 1, ["Mese", "Ore laboratorio", "Ore negozio", "Ore ufficio", "Persone laboratorio", "Persone negozio", "Incassi negozio (netto IVA)",
                  "Vendite per ora negozio", "Vendite totali per ora laboratorio"])
_ip = os.path.join(D, "incassi_bellagio_due_2026.json")
INC = {x["mese"]: x["totale_ivato"] / 1.10 for x in json.load(open(_ip))} if os.path.exists(_ip) else {}
VM = {r[0].value: r[6].value for r in wb["Vendite mensili"].iter_rows(min_row=5, max_row=16) if isinstance(r[6].value, (int, float))}
for m in range(1, 11):
    pr = [r for r in righe if r["Mese"] == m]
    hl, hn, hu = (round(sum(r["ore"] for r in pr if r["rep"] == k), 1) for k in ("Laboratorio", "Negozio", "Ufficio"))
    inc = INC.get(m); vt = VM.get(MESI[m - 1])
    ws.append([MESI[m - 1], hl, hn, hu] + [sum(1 for r in pr if r["rep"] == k and r["ore"]) for k in ("Laboratorio", "Negozio")]
              + [round(inc, 2) if inc else None, round(inc / hn, 2) if inc and hn else None, round(vt / hl, 2) if vt and hl else None])
    for c in (7, 8, 9): ws.cell(ws.max_row, c).number_format = EUR
ws.column_dimensions["A"].width = 12

# ---------- Simulazione premio
wp = wb.create_sheet("Simulazione premio", 1)
wp["A1"] = "Simulazione del premio di produttività 2026 · Bellagio due srl"; wp["A1"].font = Font(bold=True, size=14)
note(wp, "A2", "PRIMA SIMULAZIONE, NON È UN CALCOLO DEFINITIVO. Le celle gialle sono modificabili: soglie e obiettivi sono valori di prova vicini ai risultati 2026, "
     "da sostituire con i dati 2025 e con quanto fissato nell'accordo aziendale. Per la tassazione agevolata serve un incremento misurabile rispetto al periodo precedente. "
     "Periodo misurato: gennaio–ottobre 2026.", 60, "L")
P = {}
params = [("Premio massimo per dipendente a tempo pieno", 1000, EUR), ("Ore di un tempo pieno nel periodo (172 × 10 mesi)", 1720, "#,##0"),
          ("Imposta sostitutiva sul premio (2026)", 0.01, PCT), ("Limite annuo premio agevolato", 5000, EUR),
          ("Contributi a carico dipendente sul premio in denaro", 0.0949, PCT), ("Contributi a carico ditta sul premio in denaro", 0.278, PCT),
          ("Premio anche ai cessati nel periodo (Sì/No)", "No", None),
          ("Base del premio individuale (C / Lavorate / Retribuite)", "C", None),
          ("Franchigia di malattia che non riduce il premio (ore, opzione C)", 40, "#,##0"),
          ("Ore lavorate di un tempo pieno nel periodo (dal consuntivo)", ORE_PIENE_LAV, "#,##0")]
wp["A4"] = "Parametri"; wp["A4"].font = B
for i, (lab, v, f) in enumerate(params, start=5):
    wp.cell(i, 1, lab); c = wp.cell(i, 4, v); c.fill = YEL
    if f: c.number_format = f
    P[lab.split(" (")[0]] = f"$D${i}"
base, ore_piene_lav, fr = P["Base del premio individuale"], P["Ore lavorate di un tempo pieno nel periodo"], P["Franchigia di malattia che non riduce il premio"]
ASS = defaultdict(lambda: defaultdict(float))
for a in json.load(open(os.path.join(D, "assenze_bellagio_due_2026.json"))):
    x = ASS[a["cf"]]; tut = a.get("ferie", 0) + a.get("rol", 0) + a.get("festivita", 0)
    altre = max(0, a.get("assenze", 0) - tut)
    x["tutelate"] += tut; x["malattia" if a.get("malattia_flag") else "altre"] += altre
pr_max, ore_piene, imp_sost, c_dip, c_dit, cess = (P["Premio massimo per dipendente a tempo pieno"], P["Ore di un tempo pieno nel periodo"],
                                                   P["Imposta sostitutiva sul premio"], P["Contributi a carico dipendente sul premio in denaro"],
                                                   P["Contributi a carico ditta sul premio in denaro"], P["Premio anche ai cessati nel periodo"])
note(wp, "A15", "Fonte normativa da verificare con il consulente del lavoro: Legge di Bilancio 2026 (L. 199/2025) — imposta sostitutiva 1% per il 2026–2027, limite 5.000 €, "
     "reddito da lavoro dipendente dell'anno precedente non oltre 80.000 €. Il premio convertito in welfare è esente da imposte e contributi nei limiti di legge.", 45, "L")

ri = 17
wp.cell(ri, 1, "Indicatori aziendali").font = B
head(wp, ri + 1, ["Indicatore", "Peso", "Migliore se", "Soglia (0%)", "Obiettivo (100%)", "Risultato 2026", "Raggiungimento", "Quota"], 16)
wp.column_dimensions["A"].width = 46
_cc = json.load(open(os.path.join(D, "contabilita_completa_bellagio_due_2026.json")))["10"]
_n = lambda a: num(_cc.get(a, ["", ""])[1])  # noqa: E731
VA = _n("58/**/***") + _n("64/**/***") - _n("66/**/***") - _n("68/**/***") - _n("70/**/***") - _n("84/**/***")
IND_PRIMA = [("Vendite per ora lavorata (totale)", 0.30, "più alto", 30.0, 33.0, sintesi["vph"], EUR),
             ("Vendite del negozio per ora del negozio", 0.30, "più alto", 45.0, 52.0, sintesi["vph_neg"], EUR),
             ("Vendite totali per ora del laboratorio (produce per negozio e forniture)", 0.20, "più alto", 52.0, 58.0, sintesi["vph_lab_tot"], EUR),
             ("Incidenza del costo del personale sulle vendite", 0.20, "più basso", 0.52, 0.46, sintesi["inc"], PCT)]
sintesi["va_ora"] = VA / H_LAV
ind = [("Valore aggiunto per ora lavorata", 0.30, "più alto", 12.0, 17.5, sintesi["va_ora"], EUR),
       ("Vendite per ora lavorata (totale)", 0.20, "più alto", 33.0, 37.0, sintesi["vph"], EUR),
       ("Vendite del negozio per ora lavorata del negozio", 0.20, "più alto", 50.0, 58.0, sintesi["vph_neg"], EUR),
       ("Vendite totali per ora lavorata del laboratorio (produce per negozio e forniture)", 0.15, "più alto", 58.0, 64.0, sintesi["vph_lab_tot"], EUR),
       ("Incidenza del costo del personale a consuntivo sulle vendite", 0.15, "più basso", 0.53, 0.47, sintesi["inc"], PCT)]
for j, (n, w, dirz, s, o, res, f) in enumerate(ind):
    r = ri + 2 + j
    wp.append([]) if False else None
    for col, v in enumerate([n, w, dirz, s, o, round(res, 4)], start=1): wp.cell(r, col, v)
    for col in (2, 4, 5): wp.cell(r, col).fill = YEL
    wp.cell(r, 2).number_format = "0%"; wp.cell(r, 4).number_format = f; wp.cell(r, 5).number_format = f; wp.cell(r, 6).number_format = f
    wp.cell(r, 7, f"=MAX(0,MIN(1.2,IF(C{r}=\"più basso\",(D{r}-F{r})/(D{r}-E{r}),(F{r}-D{r})/(E{r}-D{r}))))").number_format = PCT
    wp.cell(r, 8, f"=B{r}*G{r}").number_format = PCT
rq = ri + 2 + len(ind)
wp.cell(rq, 1, "Quota aziendale raggiunta (somma pesata, massimo 120%)").font = B
wp.cell(rq, 2, f"=SUM(B{ri+2}:B{rq-1})").number_format = "0%"
wp.cell(rq, 8, f"=MIN(1.2,SUM(H{ri+2}:H{rq-1}))").number_format = PCT; wp.cell(rq, 8).font = B
quota = f"$H${rq}"
note(wp, f"A{rq+1}", "Indicatori calcolati sulle ore effettivamente lavorate e sul costo del personale a consuntivo (con ratei). Valore aggiunto per ora: obiettivo 17,50 €, circa il costo del personale per ora lavorata (17,40 €), cioè il punto in cui il lavoro ripaga il proprio costo. Raggiungimento: sotto la soglia 0%, all'obiettivo 100%, in mezzo in proporzione, oltre fino al 120%. Il laboratorio è misurato su tutte le vendite (produce sia per il negozio sia per le forniture), così non viene penalizzato dalla fine delle forniture a Pasticciando.", 30, "L")

# premi per dipendente
rd = rq + 3
wp.cell(rd - 1, 1, "Premio per dipendente (in proporzione alle ore retribuite nel periodo)").font = B
cols = ["Dipendente", "Codice fiscale", "Reparto", "Ore per il premio", "Quota ore", "Cessato nel periodo", "Premio lordo", "Netto in denaro (stima)",
        "Netto in welfare", "Costo ditta in denaro", "Costo ditta in welfare", "Risparmio ditta con welfare", "Ore retribuite", "Ore lavorate", "Ore pagate non lavorate", "% non lavorate", "Ferie, ROL e festività", "Malattia", "Altre assenze (non retribuite)", "Ore opzione C"]
head(wp, rd, cols, 15)
per_cf = defaultdict(lambda: {"ore": 0.0})
dip = {r[4].value: r for r in wb["Dipendenti"].iter_rows(min_row=2)}
for r in righe:
    p = per_cf[r["Codice fiscale"]]; p["ore"] += r["ore"]; p["nome"] = r["Dipendente"]; p["rep"] = r["rep"]
for i, (cf, p) in enumerate(sorted(per_cf.items(), key=lambda x: x[1]["nome"]), start=rd + 1):
    dc = dip.get(cf); cess_d = dc[9].value if dc else None
    cessato = "Sì" if cess_d and cess_d.month <= 10 and cess_d.year == 2026 else "No"
    ol = round(ORE_LAV.get(cf, 0), 1)
    wp.append([p["nome"], cf, p["rep"], f"=IF({base}=\"Retribuite\",M{i},IF({base}=\"C\",T{i},N{i}))", f"=MIN(1,D{i}/IF({base}=\"Lavorate\",{ore_piene_lav},{ore_piene}))", cessato,
               f"=IF(AND(F{i}=\"Sì\",{cess}<>\"Sì\"),0,MIN({P['Limite annuo premio agevolato']},{pr_max}*{quota}*E{i}))",
               f"=G{i}*(1-{c_dip})*(1-{imp_sost})", f"=G{i}", f"=G{i}*(1+{c_dit})", f"=G{i}", f"=J{i}-K{i}", round(p["ore"], 1), ol, round(p["ore"] - ol, 1), f"=IF(M{i}=0,\"\",O{i}/M{i})",
               round(ASS[cf]["tutelate"], 1), round(ASS[cf]["malattia"], 1), round(ASS[cf]["altre"], 1), f"=MIN(M{i},N{i}+Q{i}+MIN(R{i},{fr}))"])
    wp.cell(i, 16).number_format = PCT
    wp.cell(i, 5).number_format = PCT; wp.cell(i, 4).number_format = "#,##0.0"
    for c in range(7, 13): wp.cell(i, c).number_format = EUR
last = rd + len(per_cf)
wp.append(["Totale", "", "", f"=SUM(D{rd+1}:D{last})", "", "", f"=SUM(G{rd+1}:G{last})", f"=SUM(H{rd+1}:H{last})", f"=SUM(I{rd+1}:I{last})",
           f"=SUM(J{rd+1}:J{last})", f"=SUM(K{rd+1}:K{last})", f"=SUM(L{rd+1}:L{last})", f"=SUM(M{rd+1}:M{last})", f"=SUM(N{rd+1}:N{last})", f"=SUM(O{rd+1}:O{last})", f"=O{last+1}/M{last+1}", f"=SUM(Q{rd+1}:Q{last})", f"=SUM(R{rd+1}:R{last})", f"=SUM(S{rd+1}:S{last})", f"=SUM(T{rd+1}:T{last})"])
wp.cell(last + 1, 16).number_format = PCT
for c in range(1, 13): wp.cell(last + 1, c).font = B
for c in range(7, 13): wp.cell(last + 1, c).number_format = EUR
wp.column_dimensions["B"].width = 19
note(wp, f"A{last+3}", "Netto in denaro = lordo − contributi dipendente − imposta sostitutiva. In welfare il dipendente riceve il valore pieno in beni e servizi e la ditta non paga contributi. "
     "Condizioni dell'accordo da decidere: premio ai cessati, ai lavoratori a chiamata, assenze: con l'opzione C contano come lavorate ferie, ROL e festività e la malattia fino alla franchigia; riducono il premio la malattia oltre la franchigia e le assenze non retribuite.", 45, "L")
wb.save(XL)

# stima per il messaggio (stessa logica delle formule)
def ragg(s, o, res, dirz):
    x = (s - res) / (s - o) if dirz == "più basso" else (res - s) / (o - s)
    return max(0, min(1.2, x))
q = min(1.2, sum(w * ragg(s, o, res, dz) for (_, w, dz, s, o, res, _) in ind))
q_prima = min(1.2, sum(w * ragg(s, o, res, dz) for (_, w, dz, s, o, res, _) in IND_PRIMA))
print("quota prima", round(q_prima, 4), "quota con valore aggiunto", round(q, 4), "va_ora", round(sintesi["va_ora"], 2))
tot_l = sum(0 if (dip.get(cf) and dip[cf][9].value and dip[cf][9].value.month <= 10) else min(5000, 1000 * q * min(1, ORE_LAV.get(cf, 0) / ORE_PIENE_LAV)) for cf, p in per_cf.items())
print("ore piene lavorate", ORE_PIENE_LAV, "H_LAV", H_LAV, "costo cons", round(COSTO_CONS, 2))
print(json.dumps({k: round(v, 4) for k, v in sintesi.items()}), "quota", round(q, 4), "monte premi", round(tot_l, 2),
      "costo denaro", round(tot_l * 1.278, 2), "netto denaro", round(tot_l * (1 - .0949) * .99, 2))
for (n, w, dz, s, o, res, _) in ind: print(n, round(res, 4), round(ragg(s, o, res, dz), 3))
