"""Bozza di accordo aziendale (premio di risultato) e presentazione al gruppo per Bellagio due srl. Numeri letti dal file Excel e dalla simulazione."""
import io, json, os, sys
from contextlib import redirect_stdout
import openpyxl
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, KeepTogether

D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
with redirect_stdout(io.StringIO()):
    import add_prospetti as ap  # parametri, indicatori, quota e premi per dipendente (stessa logica dei prospetti)
XL = os.path.join(D, "Bellagio_due_srl_dipendenti_e_costo_2026.xlsx")
wb = openpyxl.load_workbook(XL)
NAVY = colors.HexColor("#0F2942"); SKY = colors.HexColor("#0369A1"); ROSE = colors.HexColor("#BE123C"); GRID = colors.HexColor("#CBD5E1")
SOFT = colors.HexColor("#F1F5F9"); SLATE = colors.HexColor("#475569"); GREEN = colors.HexColor("#047857")
eur, pct = ap.eur, ap.pct
e0 = lambda v: f"{v:,.0f} €".replace(",", ".")  # noqa: E731
S = dict(h1=ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=NAVY, spaceAfter=4),
         h2=ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=NAVY, spaceBefore=9, spaceAfter=3),
         p=ParagraphStyle("p", fontName="Helvetica", fontSize=9.2, leading=13, alignment=4),
         s=ParagraphStyle("s", fontName="Helvetica", fontSize=8, leading=10.5, textColor=SLATE),
         c=ParagraphStyle("c", fontName="Helvetica", fontSize=8.3, leading=10.3),
         big=ParagraphStyle("big", fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=NAVY),
         slide=ParagraphStyle("sl", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=NAVY, spaceAfter=6),
         lead=ParagraphStyle("ld", fontName="Helvetica", fontSize=11, leading=15, textColor=SLATE, spaceAfter=8),
         bul=ParagraphStyle("bu", fontName="Helvetica", fontSize=11, leading=15, leftIndent=12, bulletIndent=0, spaceAfter=4))


def tab(data, widths, head=True, bold_last=False, fs=8.5):
    t = Table(data, colWidths=widths, hAlign="LEFT")
    st = [("FONT", (0, 0), (-1, -1), "Helvetica", fs), ("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]
    if head: st += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", fs)]
    if bold_last: st += [("FONT", (0, -1), (-1, -1), "Helvetica-Bold", fs), ("BACKGROUND", (0, -1), (-1, -1), SOFT)]
    t.setStyle(TableStyle(st)); return t


val = lambda v, n: pct(v) if "Incidenza" in n else eur(v)  # noqa: E731
P = ap.par; FR = ap.FR; TOT_L = sum(d["lordo"] for d in ap.dip)

# ======================= BOZZA DI ACCORDO =======================
ACC = os.path.join(D, "Bellagio_due_srl_bozza_accordo_premio_2026.pdf")


def acc_page(c, doc):
    c.saveState()
    c.setFont("Helvetica-Bold", 60); c.setFillColor(colors.Color(0.85, 0.1, 0.1, alpha=0.07)); c.translate(300, 420); c.rotate(40); c.drawCentredString(0, 0, "BOZZA"); c.restoreState()
    c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(SLATE)
    c.drawString(20 * mm, 10 * mm, "Bozza di accordo aziendale · Premio di risultato 2026 · Bellagio due srl · da verificare con il consulente del lavoro e le parti sociali")
    c.drawRightString(190 * mm, 10 * mm, f"pag. {doc.page}"); c.restoreState()


A = []
A += [Paragraph("ACCORDO AZIENDALE PER L'EROGAZIONE DEL PREMIO DI RISULTATO 2026", S["h1"]),
      Paragraph("ai sensi dell'art. 1, commi 182–190, della Legge 28 dicembre 2015 n. 208, del D.M. 25 marzo 2016 e della Legge 30 dicembre 2025 n. 199 (Legge di Bilancio 2026)", S["s"]),
      Spacer(1, 8),
      Paragraph("<b>Tra</b> BELLAGIO DUE SRL, C.F./P.IVA 02109490470, con sede in Via Goffredo Mameli 27, 51100 Pistoia (PT), in persona del legale rappresentante "
                "pro tempore ____________________ (di seguito «l'Azienda»)", S["p"]),
      Paragraph("<b>e</b> la Rappresentanza Sindacale Aziendale / Unitaria ____________________, ovvero le Organizzazioni Sindacali territoriali "
                "____________________ (di seguito «le Parti sociali»)", S["p"]),
      Paragraph("Premesse", S["h2"]),
      Paragraph("Le Parti intendono riconoscere ai lavoratori un premio legato a incrementi misurabili e verificabili di produttività, redditività, qualità ed efficienza, "
                "da misurare rispetto a un periodo congruo precedente, secondo gli indicatori del presente accordo. Il premio ha natura variabile: il suo importo non è "
                "garantito e dipende dai risultati raggiunti.", S["p"]),
      Paragraph("Art. 1 · Destinatari", S["h2"]),
      Paragraph("Il premio spetta ai lavoratori dipendenti dell'Azienda con contratto a tempo indeterminato, determinato, di apprendistato e intermittente, in forza nel "
                "periodo di misurazione. " + ("I lavoratori cessati prima della data di erogazione partecipano in proporzione alle ore del periodo." if P.get("Premio anche ai cessati nel periodo") == "Sì"
                else "Non partecipano i lavoratori il cui rapporto sia cessato prima del termine del periodo di misurazione, salvo diverso accordo tra le Parti.") +
                " L'agevolazione fiscale spetta ai lavoratori con reddito di lavoro dipendente dell'anno precedente non superiore a 80.000 euro.", S["p"]),
      Paragraph("Art. 2 · Periodo di misurazione e periodo di confronto", S["h2"]),
      Paragraph("Periodo di misurazione: dal 1° gennaio al 31 ottobre 2026 [oppure: anno solare 2026]. Periodo di confronto: lo stesso periodo del 2025. "
                "Soglie e obiettivi dell'art. 3 sono fissati in modo che il premio sia dovuto solo in presenza di un incremento rispetto al periodo di confronto; "
                "i valori 2025 sono riportati nell'allegato A e verificati dalle Parti prima dell'erogazione.", S["p"]),
      Paragraph("Art. 3 · Indicatori e pesi", S["h2"]),
      Paragraph("Gli indicatori sono calcolati sui dati della contabilità aziendale, degli incassi di cassa, delle fatture emesse e ricevute e del costo del personale a "
                "consuntivo (ore effettivamente lavorate e costo comprensivo di ratei, contributi e TFR).", S["p"]), Spacer(1, 4)]
rows = [["Indicatore", "Peso", "Soglia (0%)", "Obiettivo (100%)", "Valore 2025*"]]
for (n, w, dz, s, o, res, g) in ap.ind:
    rows.append([Paragraph(n + (" (più basso è migliore)" if dz == "più basso" else ""), S["c"]), f"{w:.0%}", val(s, n), val(o, n), "________"])
rows.append(["Totale pesi", f"{sum(i[1] for i in ap.ind):.0%}", "", "", ""])
A += [tab(rows, [74 * mm, 14 * mm, 26 * mm, 28 * mm, 26 * mm], bold_last=True),
      Paragraph("* da compilare con i dati 2025: soglia e obiettivo devono essere superiori al valore 2025 (per l'incidenza del costo del personale: inferiori).", S["s"]),
      Paragraph("Definizioni: <b>valore aggiunto</b> = vendite e altri ricavi − acquisti di materie e merci − servizi − godimento beni di terzi − oneri diversi di gestione; "
                "<b>ore lavorate</b> = ore effettivamente lavorate dal costo consuntivo del personale; <b>vendite del negozio</b> = corrispettivi e fatture a clienti terzi; "
                "<b>margine del laboratorio</b> = fatture emesse + corrispettivi senza glutine − materie prime, diviso per le ore lavorate del laboratorio; "
                "<b>margine del punto vendita</b> = corrispettivi − merci c/vendite, diviso per le ore lavorate del punto vendita; "
                "<b>vendite totali per ora del laboratorio</b> = vendite totali divise per le ore lavorate del laboratorio, che produce sia per il negozio sia per le forniture.", S["p"]),
      Paragraph("Art. 4 · Calcolo del premio aziendale", S["h2"]),
      Paragraph("Per ogni indicatore il grado di raggiungimento è 0% fino alla soglia, 100% all'obiettivo, in proporzione lineare tra i due valori e fino a un massimo del 120% "
                "oltre l'obiettivo. La quota aziendale è la somma dei gradi di raggiungimento moltiplicati per i pesi, con un massimo del 100%. "
                f"Il monte premi aziendale è di {eur(ap.MONTE)} lordi complessivi, erogato per intero al raggiungimento del 100% degli obiettivi; il monte erogato è pari al "
                "monte premi × quota aziendale ed è ripartito tra i lavoratori in proporzione alle ore valide dell'art. 5, nel limite individuale di 5.000 euro annui.", S["p"]),
      Paragraph("Art. 5 · Quota individuale e trattamento delle assenze", S["h2"]),
      Paragraph("La quota di ciascun lavoratore è il rapporto tra le sue ore valide e la somma delle ore valide di tutti i lavoratori aventi diritto. Sono <b>ore valide</b>: (a) le ore effettivamente lavorate; (b) le ore di ferie, ROL, permessi retribuiti e festività godute; "
                "(c) le assenze tutelate per legge (maternità e congedi obbligatori, infortunio sul lavoro, donazione di sangue, permessi L. 104/1992); "
                f"(d) le ore di malattia fino a un massimo di {FR} ore nel periodo. Non sono ore valide la malattia oltre la franchigia e le assenze non retribuite."
                .replace("1,720", "1.720"), S["p"]),
      Paragraph("Art. 6 · Conversione in welfare", S["h2"]),
      Paragraph("Ciascun lavoratore può scegliere, entro il ____________, di ricevere il premio in tutto o in parte in beni e servizi di welfare aziendale (art. 51, commi 2 e 3, "
                "TUIR), secondo il piano welfare dell'Azienda. La quota convertita non è soggetta a imposte né a contributi nei limiti di legge. "
                "In mancanza di scelta il premio è erogato in denaro.", S["p"]),
      Paragraph("Art. 7 · Trattamento fiscale", S["h2"]),
      Paragraph("Il premio in denaro è assoggettato all'imposta sostitutiva dell'IRPEF e delle addizionali nella misura dell'1% prevista per il 2026, nel limite di 5.000 euro "
                "lordi, salvo rinuncia scritta del lavoratore. Restano dovuti i contributi previdenziali sulla quota in denaro.", S["p"]),
      Paragraph("Art. 8 · Erogazione, verifica e informazione", S["h2"]),
      Paragraph("Il premio è erogato con la retribuzione del mese di ____________ 2027, dopo la verifica dei risultati. Entro il ____________ l'Azienda comunica alle Parti "
                "sociali i valori raggiunti con i dati di supporto; le Parti si incontrano per la verifica. Il premio non incide su altri istituti retributivi né sul TFR.", S["p"]),
      Paragraph("Art. 9 · Deposito, durata e clausole finali", S["h2"]),
      Paragraph("L'accordo è depositato telematicamente presso l'Ispettorato territoriale del lavoro entro 30 giorni dalla sottoscrizione, con la dichiarazione di conformità "
                "del D.M. 25 marzo 2016. Ha validità per il periodo di misurazione 2026 e può essere rinnovato. Le Parti si incontrano in caso di eventi straordinari "
                "(operazioni societarie, variazioni dei rapporti con le società del gruppo) che alterino in modo rilevante gli indicatori.", S["p"]),
      Spacer(1, 14),
      tab([["Pistoia, ____________", ""], ["Per l'Azienda", "Per le Parti sociali"], ["\n\n______________________________", "\n\n______________________________"]],
          [85 * mm, 85 * mm], head=False),
      PageBreak(),
      Paragraph("Allegato A · Simulazione con i dati gennaio–ottobre 2026 (indicativa)", S["h1"]),
      Paragraph(f"Soglia = risultato di base gen–ott 2026; obiettivo = base migliorata del {ap.MIGL:.0%}. Con gli obiettivi raggiunti si eroga il monte pieno di {eur(ap.MONTE)}: "
                "la tabella dei dipendenti riporta il premio con il monte pieno.", S["p"]),
      Paragraph("Valori calcolati dai dati aziendali 2026, con soglie e obiettivi di prova. La simulazione non costituisce impegno: il premio dovuto risulterà dai dati "
                "verificati al termine del periodo e dal confronto con il 2025.", S["s"]), Spacer(1, 6)]
rows = [["Indicatore", "Peso", "Soglia", "Obiettivo", "Risultato 2026", "Raggiunto"]]
for (n, w, dz, s, o, res, g) in ap.ind: rows.append([Paragraph(n, S["c"]), f"{w:.0%}", val(s, n), val(o, n), val(res, n), pct(g)])
rows.append(["Quota aziendale raggiunta", "", "", "", "", pct(ap.QUOTA)])
A += [tab(rows, [70 * mm, 13 * mm, 22 * mm, 22 * mm, 25 * mm, 22 * mm], bold_last=True), Spacer(1, 8)]
rows = [["Dipendente", "Ore valide", "Quota del monte", "Premio lordo (monte pieno)", "Netto in denaro", "In welfare"]]
for d in ap.dip:
    L = d["lordo"]; net = L * (1 - ap.CDIP) * (1 - ap.IMP)
    rows.append([d["nome"], f"{d['ore']:,.1f}".replace(",", "X").replace(".", ",").replace("X", "."), pct(d["quota_ore"]), eur(L), eur(net), eur(L)])
rows.append(["Totale", "", "", eur(TOT_L), eur(TOT_L * (1 - ap.CDIP) * (1 - ap.IMP)), eur(TOT_L)])
A += [tab(rows, [52 * mm, 24 * mm, 20 * mm, 26 * mm, 28 * mm, 24 * mm], bold_last=True),
      Paragraph(f"Costo per l'Azienda: {eur(TOT_L * (1 + ap.CDIT))} se erogato in denaro, {eur(TOT_L)} se convertito in welfare.", S["s"])]
SimpleDocTemplate(ACC, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                  title="Bozza accordo premio di risultato 2026 · Bellagio due srl", author="Atena Consulting").build(A, onFirstPage=acc_page, onLaterPages=acc_page)

# ======================= PRESENTAZIONE =======================
PRE = os.path.join(D, "Bellagio_due_srl_presentazione_gruppo_2026.pdf")
W, H = landscape(A4)
g = wb["Grafici"]
mesi = [(r[0], r[1], r[2], r[3], r[4]) for r in g.iter_rows(min_row=1, max_row=60, values_only=True) if r[0] in ("Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott") and isinstance(r[3], (int, float)) and r[3] > 1000][-10:]  # solo la tabella mensile (l'ultima)
ie = wb["Indicatori economici"]
per = [r for r in ie.iter_rows(min_row=6, max_row=10, values_only=True) if r[0]]
rat = {(r["dal"], r["al"]): r for r in json.load(open(os.path.join(D, "rateim_bellagio_due_2026.json")))}
sm = lambda k, f: sum(d[f] for d in rat[k]["dipendenti"])  # noqa: E731
cons = {"Gen–Mar": (sm((1, 3), "ore"), sm((1, 3), "totale")), "Apr–Giu": (sm((1, 6), "ore") - sm((1, 3), "ore"), sm((1, 6), "totale") - sm((1, 3), "totale")),
        "Lug–Set": (sm((1, 9), "ore") - sm((1, 6), "ore"), sm((1, 9), "totale") - sm((1, 6), "totale")), "Ott": (sm((10, 10), "ore"), sm((10, 10), "totale"))}
vend_tot = sum(m[3] for m in mesi); ore_l = sum(v[0] for v in cons.values()); cost_t = sum(v[1] for v in cons.values())
va_tot = next(r[6] for r in per if r[0] == "Gen–Ott"); vend_tot = next(r[1] for r in per if r[0] == "Gen–Ott")  # stessa fonte della tabella (contabilità)
sg = wb["Senza glutine"]; sgr = [r for r in sg.iter_rows(min_row=4, max_row=13, values_only=True)]
ncat = len([c for c in next(sg.iter_rows(min_row=3, max_row=3, values_only=True)) if c]) - 7


def chart(kind, cats, series, names, cols, w=250 * mm, h=95 * mm, fmt="%.0f", title=""):
    d = Drawing(w, h); c = HorizontalLineChart() if kind == "line" else VerticalBarChart()
    c.x, c.y, c.width, c.height = 18 * mm, 14 * mm, w - 70 * mm, h - 26 * mm
    c.data = series; c.categoryAxis.categoryNames = cats; c.valueAxis.valueMin = 0
    c.valueAxis.labelTextFormat = fmt; c.valueAxis.labels.fontSize = 8; c.categoryAxis.labels.fontSize = 8
    c.valueAxis.labels.fontName = c.categoryAxis.labels.fontName = "Helvetica"
    for i, col in enumerate(cols):
        if kind == "line": c.lines[i].strokeColor = col; c.lines[i].strokeWidth = 2.2
        else: c.bars[i].fillColor = col; c.bars[i].strokeColor = None
    if kind == "bar": c.groupSpacing = 6; c.barSpacing = 1
    d.add(c)
    lg = Legend(); lg.x, lg.y = w - 48 * mm, h - 20 * mm; lg.fontSize = 8.5; lg.fontName = "Helvetica"; lg.colorNamePairs = list(zip(cols, names)); lg.alignment = "right"; d.add(lg)
    if title: d.add(String(18 * mm, h - 6 * mm, title, fontName="Helvetica-Bold", fontSize=10, fillColor=NAVY))
    return d


def kpi(items):
    k1 = ParagraphStyle("k1", fontName="Helvetica", fontSize=9, leading=12, textColor=SLATE)
    k2 = ParagraphStyle("k2", fontName="Helvetica-Bold", fontSize=19, leading=24, textColor=NAVY)
    k3 = ParagraphStyle("k3", fontName="Helvetica", fontSize=8, leading=10, textColor=SLATE)
    cells = [[[Paragraph(a, k1), Paragraph(b, k2), Paragraph(c, k3)] for a, b, c in items]]
    t = Table(cells, colWidths=[(W - 40 * mm) / len(items)] * len(items), rowHeights=[30 * mm])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.4, GRID), ("INNERGRID", (0, 0), (-1, -1), 0.4, GRID), ("BACKGROUND", (0, 0), (-1, -1), SOFT),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 8)])); return t


def pre_page(c, doc):
    c.saveState(); c.setFillColor(NAVY); c.rect(0, H - 6 * mm, W, 6 * mm, fill=1, stroke=0)
    c.setFont("Helvetica", 7.5); c.setFillColor(SLATE)
    c.drawString(20 * mm, 8 * mm, "Gruppo Valiani · Bellagio due srl · Premio di produttività 2026 · documento riservato · Atena Consulting"); c.drawRightString(W - 20 * mm, 8 * mm, str(doc.page)); c.restoreState()


bl = lambda t: Paragraph(t, S["bul"], bulletText="•")  # noqa: E731
Pz = []
Pz += [Spacer(1, 30 * mm), Paragraph("Bellagio due srl", S["big"]), Paragraph("Produttività del personale e premio di risultato 2026", S["slide"]),
       Paragraph("Risultati gennaio–ottobre 2026 · dati da cedolini, costo consuntivo del personale, contabilità, incassi di cassa e fatture", S["lead"]), Spacer(1, 10),
       kpi([("Vendite gen–ott", e0(vend_tot), "netto IVA"), ("Ore lavorate", f"{ore_l:,.0f}".replace(",", "."), "dal costo consuntivo"),
            ("Costo del personale", e0(cost_t), "con ratei, contributi e TFR"), ("Valore aggiunto", e0(va_tot), "vendite − costi esterni")]), PageBreak()]
Pz += [Paragraph("1 · Vendite per ora e costo per ora, mese per mese", S["slide"]),
       Paragraph("Vendite totali (forniture fatturate + incassi del negozio) e costo del personale per ora pagata.", S["lead"]),
       chart("line", [m[0] for m in mesi], [[m[1] for m in mesi], [m[2] for m in mesi]], ["Vendite per ora", "Costo per ora"], [SKY, ROSE], fmt="%.0f €"),
       bl("Le vendite per ora oscillano tra 28 € e 36 €; il costo per ora sale da 14,59 € a 16,12 €."), bl("Ottobre torna sopra i 31 € grazie alla crescita del negozio."), PageBreak()]
Pz += [Paragraph("2 · Cosa è cambiato da agosto", S["slide"]),
       Paragraph("Le forniture a Pasticciando srl si sono fermate; il negozio è cresciuto, soprattutto con i prodotti senza glutine.", S["lead"]),
       chart("bar", [r[0] for r in sgr], [[r[ncat + 1] for r in sgr], [r[ncat + 2] for r in sgr], [r[ncat + 5] for r in sgr]],
             ["Senza glutine in negozio", "Altri prodotti in negozio", "Forniture a Pasticciando"], [GREEN, SKY, ROSE], h=92 * mm, fmt="%.0f"),
       bl("Senza glutine: dal 10% degli incassi del negozio fino a luglio al 40% di ottobre."),
       bl("La produzione prima venduta a Pasticciando ora si vende al banco: per il premio conviene leggere anche i dati di gruppo."), PageBreak()]
rows = [["Periodo", "Vendite", "Valore aggiunto", "Ore lavorate", "Valore aggiunto per ora", "Costo del personale per ora"]]
for r in per:
    if r[0] in cons:
        o, c_ = cons[r[0]]; rows.append([r[0], e0(r[1]), e0(r[6]), f"{o:,.0f}".replace(",", "."), eur(r[6] / o), eur(c_ / o)])
rows.append(["Gen–Ott", e0(vend_tot), e0(va_tot), f"{ore_l:,.0f}".replace(",", "."), eur(va_tot / ore_l), eur(cost_t / ore_l)])
Pz += [Paragraph("3 · Il valore prodotto dal lavoro", S["slide"]),
       Paragraph("Valore aggiunto = vendite − acquisti di materie e merci − servizi, affitti e altri costi; ore e costo dal consuntivo del personale.", S["lead"]),
       tab(rows, [35 * mm, 38 * mm, 40 * mm, 34 * mm, 50 * mm, 55 * mm], bold_last=True, fs=10), Spacer(1, 10),
       bl(f"Ogni ora lavorata produce {eur(va_tot / ore_l)} di valore aggiunto e costa {eur(cost_t / ore_l)}: il lavoro oggi non ripaga interamente il proprio costo."),
       bl("È il punto da migliorare con il premio: più valore per ogni ora lavorata, non solo più vendite."), PageBreak()]
rows = [["Indicatore", "Peso", "Soglia", "Obiettivo", "Risultato", "Raggiunto"]]
for (n, w, dz, s, o, res, g_) in ap.ind: rows.append([Paragraph(n, S["c"]), f"{w:.0%}", val(s, n), val(o, n), val(res, n), pct(g_)])
rows.append(["Quota aziendale raggiunta", "", "", "", "", pct(ap.QUOTA)])
Pz += [Paragraph("4 · Il premio proposto", S["slide"]),
       Paragraph(f"Monte premi {eur(ap.MONTE)} erogato per intero con gli indicatori migliorati del {ap.MIGL:.0%} rispetto alla base 2026 · ripartito in base alle ore valide "
                 f"(regola C: contano ferie, ROL, festività e malattia fino a {FR} ore).", S["lead"]),
       tab(rows, [95 * mm, 18 * mm, 30 * mm, 30 * mm, 30 * mm, 30 * mm], bold_last=True, fs=9.5), Spacer(1, 8),
       kpi([("Premio lordo più alto", eur(max(d["lordo"] for d in ap.dip)), "monte pieno, chi ha più ore valide"), ("Totale premi lordi", eur(TOT_L), f"monte pieno · {sum(1 for d in ap.dip if d['lordo'])} dipendenti"),
            ("Costo in denaro", eur(TOT_L * (1 + ap.CDIT)), "con contributi ditta"), ("Costo in welfare", eur(TOT_L), f"risparmio {eur(TOT_L * ap.CDIT)}")]), PageBreak()]
# --- scenari 50/75/100 e risultati necessari
SCN = [("Base", ap.QUOTA), ("50%", 0.5), ("75%", 0.75), ("100%", 1.0)]
elig = sorted([d for d in ap.dip if d["ok"]], key=lambda d: (d["rep"] != "Laboratorio", -d["quota_ore"]))
cogn = [d["nome"].split()[0].capitalize() for d in elig]
ser = [[round(min(ap.LIM, ap.MONTE * q * d["quota_ore"]), 2) for d in elig] for _, q in SCN]
AMBER = colors.HexColor("#B45309")
ch = chart("bar", cogn, ser, [n for n, _ in SCN], [colors.HexColor("#94A3B8"), SKY, AMBER, GREEN], h=88 * mm, fmt="%.0f €")
trep = lambda r, q: sum(ap.MONTE * q * d["quota_ore"] for d in elig if d["rep"] == r)  # noqa: E731
rows = [["Quota obiettivi (miglioramento con regola 30% / 50%)", "Base", "50% (+15% / +25%)", "75% (+22,5% / +37,5%)", "100% (+30% / +50%)"],
        ["Laboratorio (4 persone)"] + [eur(trep("Laboratorio", q)) for _, q in SCN],
        ["Punto vendita"] + [eur(trep("Negozio", q)) for _, q in SCN],
        ["Totale premi lordi"] + [eur(ap.MONTE * q) for _, q in SCN],
        ["Costo ditta in denaro"] + [eur(ap.MONTE * q * (1 + ap.CDIT)) for _, q in SCN]]
Pz += [Paragraph("5 · Il premio per dipendente al 50%, 75% e 100% degli obiettivi", S["slide"]),
       Paragraph(f"Monte premi {eur(ap.MONTE)} × quota raggiunta, diviso per ore valide. Tempo pieno: circa {eur(ser[2][0])} al 75% e {eur(ser[3][0])} al 100%. Con i risultati di base il premio è zero: si paga solo il miglioramento.", S["lead"]),
       ch, tab(rows, [90 * mm, 30 * mm, 45 * mm, 50 * mm, 45 * mm], fs=9.5), PageBreak()]
need = lambda s_, o_, q: s_ + q * (o_ - s_)  # noqa: E731
dlt = lambda v, n: (("+" if v >= 0 else "−") + (f"{abs(v) * 100:.1f} punti".replace(".", ",") if "Incidenza" in n else eur(abs(v))))  # noqa: E731
tgt = lambda s_, dz, m: s_ * (1 + m) if dz == "più alto" else s_ * (1 - m)  # noqa: E731
rows = [["Indicatore", "Peso", "Base 2026", "30% · per il 75%", "30% · per il 100%", "50% · per il 75%", "50% · per il 100%"]]
for (n, w, dz, s_, o_, res, g_) in ap.ind:
    rows.append([Paragraph(n, S["c"]), f"{w:.0%}", val(s_, n)] + [val(tgt(s_, dz, m * q), n) for m in (0.30, 0.50) for q in (0.75, 1.0)])
va = next(i for i in ap.ind if i[0].startswith("Valore aggiunto"))
Pz += [Paragraph("6 · Quali risultati servono: regola del 30% o del 50%", S["slide"]),
       Paragraph("Risultato che ogni indicatore deve raggiungere se tutti migliorano insieme. Base = gen–ott 2026, da sostituire con il 2025.", S["lead"]),
       tab(rows, [92 * mm, 14 * mm, 26 * mm, 28 * mm, 28 * mm, 28 * mm, 28 * mm], fs=9), Spacer(1, 6),
       bl(f"Regola 30%: il valore aggiunto per ora deve passare da {eur(va[3])} a {eur(va[3] * 1.3)}, circa il costo del personale per ora: obiettivo ambizioso ma raggiungibile."),
       bl(f"Regola 50%: servono {eur(va[3] * 1.5)} di valore aggiunto per ora e l'incidenza del personale al {pct(next(i for i in ap.ind if 'Incidenza' in i[0])[3] * 0.5)}: difficilmente raggiungibile in un anno."),
       bl("Gli indicatori possono compensarsi: ogni indicatore oltre l'obiettivo vale fino al 120%, quindi un forte miglioramento dei margini può coprire un indicatore più debole."),
       PageBreak()]
Pz += [Paragraph("7 · Prossimi passi", S["slide"]), Spacer(1, 4),
       bl("Inserire i dati 2025 per fissare soglie e obiettivi reali: l'agevolazione all'1% richiede un incremento rispetto al periodo precedente."),
       bl("Completare la contabilità: costo di ottobre, ratei, contributi sui ratei e TFR (32.380 € da registrare) e le consulenze da verificare."),
       bl("Inserire le rimanenze di magazzino per correggere margine e valore aggiunto."),
       bl("Decidere con le parti sociali monte premi, pesi, regola sulle assenze e trattamento di cessati e lavoratori a chiamata; firmare e depositare l'accordo entro 30 giorni."),
       bl("Valutare un indicatore di gruppo con Pasticciando srl, visti gli scambi tra le due società."),
       Spacer(1, 10), Paragraph("Numeri di questa presentazione: simulazione con soglie e obiettivi di prova, non vincolante.", S["s"])]
SimpleDocTemplate(PRE, pagesize=landscape(A4), leftMargin=20 * mm, rightMargin=20 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                  title="Bellagio due srl · Produttività e premio 2026", author="Atena Consulting").build(Pz, onFirstPage=pre_page, onLaterPages=pre_page)
print("ok", ACC, PRE, round(TOT_L, 2), round(ap.QUOTA, 4))
