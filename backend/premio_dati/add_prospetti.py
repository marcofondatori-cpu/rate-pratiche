"""Prospetti PDF del premio stimato per ogni dipendente (denaro e welfare), dai valori del foglio 'Simulazione premio'.
Ricalcola con la stessa logica delle formule Excel, così i numeri coincidono con il file."""
import os, re, zipfile
import openpyxl
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

D = os.path.dirname(os.path.abspath(__file__))
XL = os.path.join(D, "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx")
OUT = os.path.join(D, "Bellagio_due_srl_prospetti_premio_2026.pdf")
ZIP = os.path.join(D, "Bellagio_due_srl_prospetti_premio_2026_singoli.zip")
NAVY = colors.HexColor("#0F2942"); GRID = colors.HexColor("#CBD5E1"); SOFT = colors.HexColor("#F1F5F9"); AMB = colors.HexColor("#FFF4CC")

ws = openpyxl.load_workbook(XL)["Simulazione premio"]
par = {}
r = 5
while ws.cell(r, 4).value is not None:
    par[ws.cell(r, 1).value.split(" (")[0]] = ws.cell(r, 4).value; r += 1
BASE = par.get("Base del premio individuale", "Retribuite"); ORE_PL = par.get("Ore lavorate di un tempo pieno nel periodo", 0)
FR = par.get("Franchigia di malattia che non riduce il premio", 0)
MONTE, ORE_P, IMP, LIM, CDIP, CDIT, CESS = (par["Monte premi aziendale"], par["Ore di un tempo pieno nel periodo"],
                                           par["Imposta sostitutiva sul premio"], par["Limite annuo premio agevolato"],
                                           par["Contributi a carico dipendente sul premio in denaro"], par["Contributi a carico ditta sul premio in denaro"],
                                           par["Premio anche ai cessati nel periodo"])
ind = []; MIGL_IND = {}
r = next(x for x in range(r, r + 30) if ws.cell(x, 1).value == "Indicatore") + 1
while ws.cell(r, 1).value and not str(ws.cell(r, 1).value).startswith("Quota aziendale"):
    n, w, dz, s, o, res = (ws.cell(r, c).value for c in range(1, 7))
    m = ws.cell(r, 9).value or 0; MIGL_IND[n] = m
    if isinstance(o, str):  # obiettivo come formula: base ± miglioramento dell'indicatore
        o = s * (1 + m) if dz == "più alto" else s * (1 - m)
    x = (s - res) / (s - o) if dz == "più basso" else (res - s) / (o - s)
    ind.append((n, w, dz, s, o, res, max(0, min(1.2, x)))); r += 1
QUOTA = min(1, sum(i[1] * i[6] for i in ind))
hdr = next(rr for rr in range(r, r + 10) if ws.cell(rr, 1).value == "Dipendente")
dip = []
rr = hdr + 1
while ws.cell(rr, 1).value and ws.cell(rr, 1).value != "Totale":
    nome, cf, rep, _o, _q, cess = (ws.cell(rr, c).value for c in range(1, 7))
    o_retr, o_lav = ws.cell(rr, 13).value or 0, ws.cell(rr, 14).value or 0
    tut, mal, alt = (ws.cell(rr, c).value or 0 for c in (17, 18, 19))
    ore_c = min(o_retr, o_lav + tut + min(mal, FR))
    ore = o_retr if BASE == "Retribuite" else (ore_c if BASE == "C" else o_lav)
    dip.append(dict(nome=nome, cf=cf, rep=rep, ore=ore, o_retr=o_retr, o_lav=o_lav, tut=tut, mal=mal, alt=alt, cess=cess,
                    ok=not (cess == "Sì" and CESS != "Sì"))); rr += 1
def _mt(i):
    segno = "−" if i[2] == "più basso" else "+"
    return i[0].split(" (")[0].lower() + " " + segno + format(MIGL_IND[i[0]], ".0%")


MIGL_TXT = ", ".join(_mt(i) for i in ind)
ORE_TOT = sum(d["ore"] for d in dip if d["ok"])  # ore valide di tutti gli aventi diritto
EROGATO = MONTE * QUOTA
for d in dip:
    d["quota_ore"] = d["ore"] / ORE_TOT if d["ok"] else 0
    d["lordo_oggi"] = min(LIM, EROGATO * d["quota_ore"])
    d["scen"] = {q: min(LIM, MONTE * q * d["quota_ore"]) for q in (0.5, 0.75, 1.0)}
    d["lordo"] = d["scen"][1.0]  # nei documenti: premio con il monte pieno (obiettivi raggiunti)
PMAX = max(d["lordo"] for d in dip) / QUOTA if QUOTA else 0  # premio di chi ha più ore valide con il 100% degli obiettivi

eur = lambda v: f"{v:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")  # noqa: E731
pct = lambda v: f"{v * 100:.2f}%".replace(".", ",")  # noqa: E731
val = lambda v, n: pct(v) if "Incidenza" in n else eur(v)  # noqa: E731
st = dict(t=ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=NAVY),
          s=ParagraphStyle("s", fontName="Helvetica", fontSize=9, leading=12, textColor=colors.HexColor("#475569")),
          h=ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=NAVY, spaceBefore=8, spaceAfter=4),
          p=ParagraphStyle("p", fontName="Helvetica", fontSize=8.5, leading=11.5),
          c=ParagraphStyle("c", fontName="Helvetica", fontSize=8.5, leading=10.5))


def tab(data, widths, head=True, bold_last=False, zebra=True):
    t = Table(data, colWidths=widths, hAlign="LEFT")
    sty = [("FONT", (0, 0), (-1, -1), "Helvetica", 8.5), ("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
           ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5), ("ALIGN", (1, 0), (-1, -1), "RIGHT")]
    if head: sty += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5)]
    if bold_last: sty += [("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 8.5), ("BACKGROUND", (0, -1), (-1, -1), SOFT)]
    t.setStyle(TableStyle(sty)); return t


def pagina(d):
    L = d["lordo"]; cdip = L * CDIP; imp = (L - cdip) * IMP; netto = L - cdip - imp
    el = [Paragraph("Prospetto del premio di produttività 2026", st["t"]),
          Paragraph("Bellagio due srl · periodo misurato gennaio–ottobre 2026 · <b>STIMA</b> da simulazione, non vincolante", st["s"]), Spacer(1, 8)]
    el.append(tab([["Dipendente", d["nome"]], ["Codice fiscale", d["cf"]], ["Reparto", d["rep"]], ["Ore retribuite / ore effettivamente lavorate", f"{d['o_retr']:,.1f} / {d['o_lav']:,.1f}".replace(".", ",")],
                   ["Assenze: ferie/ROL/festività · malattia · non retribuite", f"{d['tut']:,.1f} · {d['mal']:,.1f} · {d['alt']:,.1f}".replace(".", ",")],
                   ["Ore valide per il premio" + (f" (lavorate + ferie/ROL/festività + malattia fino a {FR} ore)" if BASE == "C" else ""), f"{d['ore']:,.1f}".replace(".", ",")],
                   ["Quota del monte premi (ore valide / %s ore valide di tutti)" % f"{ORE_TOT:,.1f}".replace(",", "X").replace(".", ",").replace("X", "."), pct(d["quota_ore"])]],
                  [70 * mm, 105 * mm], head=False, zebra=False))
    el += [Paragraph("Risultati aziendali", st["h"])]
    rows = [["Indicatore", "Peso", "Soglia", "Obiettivo", "Risultato", "Raggiunto"]]
    for (n, w, _dz, s, o, res, g) in ind:
        rows.append([Paragraph(n, st["c"]), f"{w:.0%}", val(s, n), val(o, n), val(res, n), pct(g)])
    rows.append(["Quota aziendale raggiunta", "", "", "", "", pct(QUOTA)])
    el.append(tab(rows, [70 * mm, 14 * mm, 22 * mm, 22 * mm, 22 * mm, 22 * mm], bold_last=True))
    el += [Paragraph("Calcolo del premio", st["h"]),
           Paragraph(f"Monte premi {eur(MONTE)} × quota aziendale raggiunta × quota del monte {pct(d['quota_ore'])}. Il monte pieno si raggiunge quando ogni indicatore "
                     f"raggiunge il proprio obiettivo ({MIGL_TXT}); con i risultati di base la quota è {pct(QUOTA)}.", st["p"]), Spacer(1, 3),
           tab([["Parte del miglioramento raggiunta", "Quota aziendale", "Premio lordo"]] +
               [[lab, f"{q:.0%}", eur(d["scen"][q])] for lab, q in (("metà", 0.5), ("tre quarti", 0.75), ("tutto (obiettivi raggiunti)", 1.0))], [70 * mm, 50 * mm, 55 * mm]),
           ]
    if d["cess"] == "Sì" and CESS != "Sì":
        el.append(Paragraph("Rapporto di lavoro cessato nel periodo: con le regole della simulazione il premio non spetta (da decidere nell'accordo aziendale).", st["p"]))
    el += [Paragraph(f"In denaro o in welfare · con il monte pieno ({eur(L)} lordi)", st["h"])]
    el.append(tab([["", "In denaro (busta paga)", "In welfare"],
                   ["Premio lordo", eur(L), eur(L)],
                   ["Contributi a carico del dipendente (%s)" % pct(CDIP), "− " + eur(cdip), "esenti"],
                   ["Imposta sostitutiva (%s)" % pct(IMP), "− " + eur(imp), "esente"],
                   ["Valore che riceve il dipendente", eur(netto), eur(L)],
                   ["Costo per l'azienda (contributi ditta %s)" % pct(CDIT), eur(L * (1 + CDIT)), eur(L)]],
                  [80 * mm, 47.5 * mm, 47.5 * mm], bold_last=False))
    if L:
        el.append(Spacer(1, 4)); el.append(Paragraph(f"Scegliendo il welfare il dipendente riceve <b>{eur(L - netto)}</b> in più di valore e l'azienda risparmia <b>{eur(L * CDIT)}</b>.", st["p"]))
    el += [Spacer(1, 4), Paragraph(
        "Note: base 2026 da sostituire con i dati 2025 e con le regole dell'accordo aziendale. Imposta sostitutiva 1% e limite 5.000 € (L. 199/2025), da verificare con il "
        "consulente del lavoro; spetta con reddito di lavoro dipendente dell'anno precedente fino a 80.000 €. Welfare esente nei limiti del piano aziendale.", st["s"])]
    return el


def footer(c, doc):
    c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(colors.HexColor("#64748B"))
    c.drawString(18 * mm, 10 * mm, "Atena Consulting · Premio di produttività Gruppo Valiani · documento riservato"); c.restoreState()


def build(path, people):
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title="Prospetti premio di produttività 2026 · Bellagio due srl", author="Atena Consulting")
    story = []
    for i, d in enumerate(people):
        story += [KeepTogether(pagina(d))] + ([PageBreak()] if i < len(people) - 1 else [])
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


build(OUT, dip)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for d in dip:
        p = f"/tmp/prospetto_{re.sub(r'[^A-Za-z]+', '_', d['nome']).strip('_')}.pdf"; build(p, [d]); z.write(p, os.path.basename(p))
print("ok", len(dip), "dipendenti · quota", round(QUOTA, 4), "· totale lordo", round(sum(d["lordo"] for d in dip), 2))
