"""Foglio 'Andamento mensile': per ogni mese, di quanto ogni indicatore del premio si scosta dalla base, quota raggiunta e premio che ne deriverebbe.
Vendite, incassi, ore e costo del personale sono mensili; valore aggiunto e margini vengono dalla contabilità, disponibile per trimestre."""
import json, os
from collections import defaultdict
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

D = os.path.dirname(os.path.abspath(__file__))
XL = os.path.join(D, "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx")
MESI = ["Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott"]
LAB = ("GORI", "BARRICATI", "CAPECCHI", "HARTAN")
NAVY = PatternFill("solid", fgColor="0F2942"); WH = Font(color="FFFFFF", bold=True); B = Font(bold=True)
GREEN = PatternFill("solid", fgColor="DCFCE7"); RED = PatternFill("solid", fgColor="FEE2E2"); SOFT = PatternFill("solid", fgColor="F1F5F9")
EUR = '#,##0.00 €'
TRIM = {"Gen–Mar": (1, 3), "Apr–Giu": (4, 6), "Lug–Set": (7, 9), "Ott": (10, 10)}
trim_of = lambda m: next(k for k, (a, b) in TRIM.items() if a <= m <= b)  # noqa: E731
rep = lambda nome: "Laboratorio" if (nome or "").upper().split()[0] in LAB else "Negozio"  # noqa: E731
num = lambda s: float(s.replace(".", "").replace(",", ".")) if s else 0.0  # noqa: E731

wb = openpyxl.load_workbook(XL)
# ---- indicatori, pesi e miglioramenti dal foglio della simulazione (stesso ordine)
sim = wb["Simulazione premio"]
r = next(x for x in range(1, 60) if sim.cell(x, 1).value == "Indicatore") + 1
IND = []
while sim.cell(r, 1).value and not str(sim.cell(r, 1).value).startswith("Quota aziendale"):
    IND.append((sim.cell(r, 1).value, sim.cell(r, 2).value, sim.cell(r, 3).value, sim.cell(r, 4).value, sim.cell(r, 9).value or 0)); r += 1
r = 5; par = {}
while sim.cell(r, 4).value is not None: par[sim.cell(r, 1).value.split(" (")[0]] = sim.cell(r, 4).value; r += 1
MONTE = par["Monte premi aziendale"]
KEYS = ["va_ora", "vph", "vph_neg", "vph_lab", "mlab_ora", "mpv_ora", "inc"]  # ordine degli indicatori in add_premio
assert len(IND) == len(KEYS), IND

# ---- ore retribuite e costo mensile dai cedolini
cm = wb["Costo mensile"]; hdr = [c.value for c in cm[1]]
paid = defaultdict(float); costo_m = defaultdict(float)
for row in cm.iter_rows(min_row=2, values_only=True):
    x = dict(zip(hdr, row))
    if not x.get("Mese"): continue
    paid[(x["Mese"], rep(x["Dipendente"]))] += x["Ore retribuite (INPS)"] or 0
    costo_m[x["Mese"]] += (x["Totale lordo"] or 0) + (x["TFR del mese"] or 0) + (x["Contributi a carico ditta (INPS+INAIL)"] or 0)
# ---- ore effettivamente lavorate per trimestre e reparto (consuntivo), distribuite sui mesi in proporzione alle ore retribuite
R = {(x["dal"], x["al"]): x for x in json.load(open(os.path.join(D, "rateim_bellagio_due_2026.json")))}
cum = lambda k, rp: sum(d["ore"] for d in R[k]["dipendenti"] if rep(d["nome"]) == rp)  # noqa: E731
lav_t = {}
for rp in ("Laboratorio", "Negozio"):
    lav_t[("Gen–Mar", rp)] = cum((1, 3), rp); lav_t[("Apr–Giu", rp)] = cum((1, 6), rp) - cum((1, 3), rp)
    lav_t[("Lug–Set", rp)] = cum((1, 9), rp) - cum((1, 6), rp); lav_t[("Ott", rp)] = cum((10, 10), rp)
COSTO_CONS = sum(d["totale"] for k in ((1, 9), (10, 10)) for d in R[k]["dipendenti"])
fatt_cost = COSTO_CONS / sum(costo_m[m] for m in range(1, 11))  # cedolini → costo a consuntivo (ratei, TFR)
lav = {}
for m in range(1, 11):
    t = trim_of(m); a, b = TRIM[t]
    for rp in ("Laboratorio", "Negozio"):
        p_t = sum(paid[(x, rp)] for x in range(a, b + 1)) or 1
        lav[(m, rp)] = lav_t[(t, rp)] * paid[(m, rp)] / p_t
# ---- vendite mensili
vm = {row[0]: row for row in wb["Vendite mensili"].iter_rows(min_row=5, max_row=16, values_only=True) if row[0] in MESI}
inc = json.load(open(os.path.join(D, "incassi_bellagio_due_2026.json")))
GF = {x["mese"]: sum(v for k, v in x["categorie"].items() if "S.G." in k) / 1.10 for x in inc}


def mese(m):
    v = vm[MESI[m - 1]]
    lab = (v[1] or 0) + (v[2] or 0) + GF.get(m, 0)
    pv = (v[5] or 0) - GF.get(m, 0) + (v[3] or 0)
    hl, hn = lav[(m, "Laboratorio")], lav[(m, "Negozio")]
    return dict(lab=lab, pv=pv, hl=hl, hn=hn, costo=costo_m[m] * fatt_cost)


def proxy(ms):
    s = defaultdict(float)
    for m in ms:
        for k, v in mese(m).items(): s[k] += v
    tot = s["lab"] + s["pv"]
    return {"vph": tot / (s["hl"] + s["hn"]), "vph_neg": s["pv"] / s["hn"], "vph_lab": s["lab"] / s["hl"], "inc": s["costo"] / tot}


# ---- valore aggiunto e margini per trimestre dalla contabilità (situazioni progressive 03, 06, 09, 10)
cont = json.load(open(os.path.join(D, "contabilita_completa_bellagio_due_2026.json")))
prev, Q = {}, {}
for k, t in zip(sorted(cont, key=int), TRIM):
    cur = {a: num(v[1]) for a, v in cont[k].items()}
    dl = {a: cur.get(a, 0) - prev.get(a, 0) for a in cur}; prev = cur
    a, b = TRIM[t]; gf = sum(GF.get(m, 0) for m in range(a, b + 1))
    va = dl.get("58/**/***", 0) + dl.get("64/**/***", 0) - sum(dl.get(x, 0) for x in ("66/**/***", "68/**/***", "70/**/***", "84/**/***"))
    vl = sum(dl.get(x, 0) for x in ("58/05/504", "58/05/505", "58/05/506", "58/05/507")) + gf
    vn = sum(dl.get(x, 0) for x in ("58/05/501", "58/05/502", "58/05/010")) - gf
    hl, hn = lav_t[(t, "Laboratorio")], lav_t[(t, "Negozio")]
    Q[t] = dict(va=va, ml=vl - dl.get("66/05/***", 0), mp=vn - dl.get("66/25/***", 0), hl=hl, hn=hn,
                h=sum(d["ore"] for d in (R[(1, 3)] if t == "Gen–Mar" else R[(10, 10)] if t == "Ott" else R[(1, 6 if t == "Apr–Giu" else 9)])["dipendenti"])
                - (0 if t in ("Gen–Mar", "Ott") else sum(d["ore"] for d in R[(1, 3) if t == "Apr–Giu" else (1, 6)]["dipendenti"])))
qt = {t: {"va_ora": q["va"] / q["h"], "mlab_ora": q["ml"] / q["hl"], "mpv_ora": q["mp"] / q["hn"]} for t, q in Q.items()}
qtot = {"va_ora": sum(q["va"] for q in Q.values()) / sum(q["h"] for q in Q.values()),
        "mlab_ora": sum(q["ml"] for q in Q.values()) / sum(q["hl"] for q in Q.values()),
        "mpv_ora": sum(q["mp"] for q in Q.values()) / sum(q["hn"] for q in Q.values())}
P_BASE = proxy(range(1, 11))


def delta(key, m=None, t=None):
    """Scostamento dalla base (positivo = meglio)."""
    if key in qtot:
        return qt[t or trim_of(m)][key] / qtot[key] - 1
    p = proxy([m])[key] / P_BASE[key]
    return (1 - p) if key == "inc" else p - 1


def quota(ds):
    return min(1, sum(w * max(0, min(1.2, d / mg if mg else 0)) for (_, w, _, _, mg), d in zip(IND, ds)))


# ---------- foglio
if "Andamento mensile" in wb.sheetnames: del wb["Andamento mensile"]
ws = wb.create_sheet("Andamento mensile", 4)
ws["A1"] = "Andamento mese per mese rispetto alla base · premio 2026 · Bellagio due srl"; ws["A1"].font = Font(bold=True, size=14)
ws["A2"] = ("Per ogni indicatore: valore del mese, scostamento dalla base (verde = meglio, rosso = peggio) e parte dell'obiettivo raggiunta. "
            "Vendite, incassi, ore e costo del personale sono mensili; valore aggiunto e margini vengono dalla contabilità, disponibile per trimestre, e valgono per tutti i mesi del trimestre. "
            "Ore effettivamente lavorate: consuntivo del trimestre distribuito sui mesi in proporzione alle ore retribuite. "
            "ATTENZIONE: oggi la base è lo stesso periodo gen–ott 2026, quindi gli scostamenti mostrano solo l'andamento dei mesi intorno alla media; "
            "con la base 2025, o aggiungendo i mesi del 2027, il foglio mostra il miglioramento reale.")
ws["A2"].alignment = Alignment(wrap_text=True, vertical="top"); ws.merge_cells("A2:R2"); ws.row_dimensions[2].height = 75

short = ["Valore aggiunto per ora", "Vendite per ora", "Vendite PV per ora", "Vendite lab. per ora", "Margine lab. per ora", "Margine PV per ora", "Costo personale / vendite"]
ws.cell(4, 1, "Obiettivo di miglioramento").font = B
ws.cell(5, 1, "Base (gen–ott 2026)").font = B
heads = ["Mese"]
for j, ((n, w, dz, base, mg), sh) in enumerate(zip(IND, short)):
    c = 2 + j * 2
    ws.cell(4, c, ("−" if dz == "più basso" else "+") + f"{mg:.0%} · peso {w:.0%}"); ws.merge_cells(start_row=4, start_column=c, end_row=4, end_column=c + 1)
    x = ws.cell(5, c, base); x.number_format = "0.00%" if KEYS[j] == "inc" else EUR
    heads += [sh + (" (trim.)" if KEYS[j] in qtot else ""), "Scostamento dalla base"]
heads += ["Quota del mese", "Premio se tutto il periodo fosse come questo mese"]
for i, h in enumerate(heads, 1):
    x = ws.cell(6, i, h); x.fill = NAVY; x.font = WH; x.alignment = Alignment(wrap_text=True, vertical="center")
    ws.column_dimensions[get_column_letter(i)].width = 11 if i == 1 else 13
ws.row_dimensions[6].height = 48

row = 7; out = []
for m in range(1, 11):
    ds = [delta(k, m=m) for k in KEYS]
    ws.cell(row, 1, MESI[m - 1]).font = B
    for j, ((n, w, dz, base, mg), d) in enumerate(zip(IND, ds)):
        c = 2 + j * 2
        val = base * (1 - d) if KEYS[j] == "inc" else base * (1 + d)
        ws.cell(row, c, round(val, 4)).number_format = "0.00%" if KEYS[j] == "inc" else EUR
        x = ws.cell(row, c + 1, round(d, 4)); x.number_format = '+0.0%;-0.0%;0.0%'; x.fill = GREEN if d > 0.005 else RED if d < -0.005 else SOFT
    q = quota(ds); out.append((MESI[m - 1], q, ds))
    ws.cell(row, 16, q).number_format = "0.0%"; ws.cell(row, 17, round(MONTE * q, 2)).number_format = EUR
    row += 1
# riga di sintesi trimestrale
row += 1; ws.cell(row, 1, "Per trimestre").font = B; row += 1
for t, (a, b) in TRIM.items():
    ms = range(a, b + 1)
    ds = [delta(k, t=t) if k in qtot else ((1 - proxy(ms)[k] / P_BASE[k]) if k == "inc" else proxy(ms)[k] / P_BASE[k] - 1) for k in KEYS]
    ws.cell(row, 1, t).font = B
    for j, d in enumerate(ds):
        x = ws.cell(row, 3 + j * 2, round(d, 4)); x.number_format = '+0.0%;-0.0%;0.0%'; x.fill = GREEN if d > 0.005 else RED if d < -0.005 else SOFT
    q = quota(ds); ws.cell(row, 16, q).number_format = "0.0%"; ws.cell(row, 17, round(MONTE * q, 2)).number_format = EUR
    print("TRIM", t, [round(d * 100, 1) for d in ds], round(q, 3)); row += 1
ws.cell(row + 1, 1, "Quota del mese: ogni indicatore conta per il suo peso in proporzione a quanto del suo obiettivo è stato raggiunto (fino al 120%), "
        "con un massimo complessivo del 100%. Il premio indicato è solo un segnale: quello dovuto si calcola sull'intero periodo.").font = Font(italic=True, size=9)
ws.freeze_panes = "B7"
wb.save(XL)
for mm, q, ds in out: print(mm, [round(d * 100, 1) for d in ds], "quota", round(q, 3))
