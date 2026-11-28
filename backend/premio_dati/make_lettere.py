"""Lettera personalizzata ai dipendenti di Bellagio due srl: spiegazione del premio, importo stimato e modulo di scelta denaro / welfare."""
import io, os, re, sys, zipfile
from contextlib import redirect_stdout
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
with redirect_stdout(io.StringIO()):
    import add_prospetti as ap
OUT = os.path.join(D, "Bellagio_due_srl_lettere_dipendenti_premio_2026.pdf")
ZIP = os.path.join(D, "Bellagio_due_srl_lettere_dipendenti_premio_2026_singole.zip")
NAVY = colors.HexColor("#0F2942"); GRID = colors.HexColor("#CBD5E1"); SOFT = colors.HexColor("#F1F5F9"); SLATE = colors.HexColor("#475569")
eur, pct = ap.eur, ap.pct
S = dict(h=ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=NAVY, spaceAfter=6),
         h2=ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=NAVY, spaceBefore=7, spaceAfter=2),
         p=ParagraphStyle("p", fontName="Helvetica", fontSize=9.3, leading=13, alignment=4, spaceAfter=4),
         s=ParagraphStyle("s", fontName="Helvetica", fontSize=7.8, leading=10, textColor=SLATE),
         r=ParagraphStyle("r", fontName="Helvetica", fontSize=9.3, leading=12, alignment=2))
FR = ap.FR; PMAX = ap.PMAX


def box(rows, widths):
    t = Table(rows, colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 9), ("GRID", (0, 0), (-1, -1), 0.4, GRID), ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                           ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 9), ("BACKGROUND", (0, -1), (-1, -1), SOFT),
                           ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]))
    return t


def lettera(d):
    nome = " ".join(w.capitalize() for w in d["nome"].split())
    L = d["lordo"]; cdip = L * ap.CDIP; imp = (L - cdip) * ap.IMP; net = L - cdip - imp
    el = [Paragraph("BELLAGIO DUE SRL · Via Goffredo Mameli 27 · 51100 Pistoia", S["s"]), Spacer(1, 6),
          Paragraph(f"Gentile <b>{nome}</b>", S["r"]), Paragraph("Pistoia, ____________", S["r"]), Spacer(1, 6),
          Paragraph("Oggetto: premio di produttività 2026 e scelta tra denaro e welfare", S["h"]),
          Paragraph("con questa lettera vogliamo spiegarti il premio di produttività che l'azienda intende riconoscere per il 2026, legato ai risultati che otteniamo "
                    "insieme, e la possibilità di scegliere come riceverlo.", S["p"]),
          Paragraph("Come funziona", S["h2"]),
          Paragraph("Il premio dipende da sette risultati aziendali: il <b>valore prodotto per ogni ora lavorata</b> (il più importante), le vendite per ora lavorata, "
                    "le vendite e il margine del punto vendita e del laboratorio per ora lavorata e il peso del costo del personale sulle vendite. Più miglioriamo questi risultati rispetto "
                    f"all'anno precedente, più alta è la parte erogata del monte premi aziendale di {eur(ap.MONTE)} lordi, che viene divisa tra tutti in proporzione alle ore valide.", S["p"]),
          Paragraph("La tua quota dipende dalle ore valide nel periodo. Contano come ore valide le ore lavorate, le <b>ferie, i ROL, i permessi retribuiti e le festività</b>, "
                    f"le assenze tutelate dalla legge (maternità, infortunio, permessi L. 104) e la <b>malattia fino a {FR} ore</b>. Non contano la malattia oltre {FR} ore "
                    "e le assenze non retribuite. Chi lavora part-time riceve il premio in proporzione alle ore.", S["p"]),
          Paragraph("La tua stima", S["h2"]),
          Paragraph(f"Il monte premi di {eur(ap.MONTE)} si raggiunge per intero se ogni risultato raggiunge il suo obiettivo di miglioramento rispetto alla base "
                    f"(per esempio valore aggiunto per ora +{ap.MIGL_IND[ap.ind[0][0]]:.0%}, vendite per ora +{ap.MIGL_IND[ap.ind[1][0]]:.0%}); con un miglioramento minore il premio è in proporzione. "
                    "Ecco la tua stima con il monte pieno. <b>È solo indicativa</b>: l'importo definitivo dipenderà dai risultati dell'intero "
                    "periodo, dal confronto con il 2025 e dall'accordo aziendale.", S["p"]),
          box([["", "In denaro (in busta paga)", "In welfare"],
               ["Premio lordo con il monte pieno", eur(L), eur(L)],
               [f"Contributi a tuo carico ({pct(ap.CDIP)})", "− " + eur(cdip), "nessuno"],
               [f"Imposta sostitutiva ({pct(ap.IMP)})", "− " + eur(imp), "nessuna"],
               ["Valore che ricevi", eur(net), eur(L)]], [70 * mm, 50 * mm, 50 * mm]),
          Paragraph("Ore valide nel periodo: " + f"{d['ore']:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") + f" · quota del monte premi {pct(d['quota_ore'])} · con metà del miglioramento il premio sarebbe {eur(d['scen'][0.5])}.", S["s"]),
          Paragraph("Denaro o welfare: cosa cambia", S["h2"]),
          Paragraph("<b>In denaro</b> il premio arriva in busta paga: si pagano i contributi e un'imposta ridotta all'1% (al posto delle normali aliquote IRPEF, "
                    "fino a 5.000 € e con reddito dell'anno precedente fino a 80.000 €). <b>In welfare</b> lo ricevi per intero, senza imposte né contributi, sotto forma di "
                    "beni e servizi: ad esempio spese per l'istruzione dei figli, assistenza a familiari, previdenza complementare, sanità integrativa, buoni acquisto "
                    "e carburante nei limiti di legge. Puoi anche dividere il premio tra le due forme. Se non scegli, il premio viene pagato in denaro.", S["p"]),
          Spacer(1, 6),
          Paragraph("Restiamo a disposizione per qualsiasi chiarimento. Grazie per il lavoro di quest'anno.", S["p"]),
          Paragraph("La Direzione · Bellagio due srl", S["r"]), Spacer(1, 10),
          Paragraph("- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -  da restituire entro il ____________", S["s"]),
          Paragraph("MODULO DI SCELTA DEL PREMIO DI PRODUTTIVITÀ 2026", S["h2"]),
          Paragraph(f"Io sottoscritto/a <b>{nome}</b>, codice fiscale {d['cf']}, chiedo che il premio di produttività 2026 mi sia riconosciuto:", S["p"])]
    t = Table([["[   ]", "interamente in denaro, in busta paga"], ["[   ]", "interamente in welfare"], ["[   ]", "in parte in welfare per € __________ e il resto in denaro"]],
              colWidths=[12 * mm, 156 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 9.3), ("FONT", (0, 0), (0, -1), "DejaVu" if False else "Helvetica", 11), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    el += [t, Spacer(1, 4),
           Paragraph("Dichiaro che il mio reddito di lavoro dipendente del 2025 non ha superato 80.000 € [   ] sì   [   ] no.", S["p"]),
           Paragraph("Data ____________          Firma ______________________________", S["p"])]
    return el


def foot(c, doc):
    c.saveState(); c.setFont("Helvetica", 7); c.setFillColor(SLATE)
    c.drawString(20 * mm, 9 * mm, "Stima indicativa basata sulla simulazione gennaio–ottobre 2026; l'importo definitivo è stabilito dall'accordo aziendale e dai risultati verificati."); c.restoreState()


def build(path, persone):
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=14 * mm, bottomMargin=15 * mm,
                            title="Lettera ai dipendenti · premio di produttività 2026", author="Bellagio due srl")
    st = []
    for i, d in enumerate(persone): st += lettera(d) + ([PageBreak()] if i < len(persone) - 1 else [])
    doc.build(st, onFirstPage=foot, onLaterPages=foot)


aventi = [d for d in ap.dip if d["lordo"] > 0]
build(OUT, aventi)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for d in aventi:
        p = f"/tmp/lettera_{re.sub(r'[^A-Za-z]+', '_', d['nome']).strip('_')}.pdf"; build(p, [d]); z.write(p, os.path.basename(p))
print("ok", len(aventi), "lettere", [d["nome"] for d in ap.dip if d["lordo"] == 0])
