"""Estrae dai cedolini TeamSystem (PDF 'STCED') i dati per dipendente e mese. Uso: python parse_cedolini.py file1.pdf ..."""
import re, sys, pymupdf

# (chiave, prima parola etichetta, y etichetta approssimata)
LABELS = {
    97: [("mese", "MESE"), ("cod_azi", "COD."), ("fil", "COD.F"), ("matr_inps", "MATR."), ("pos_inail", "POSIZIONE"),
         ("codice", "CODICE"), ("nome", "COGNOME"), ("data_assunzione", "DATA"), ("scad_doc", "SCAD."), ("scatti", "SCATTI")],
    121: [("codice_fiscale", "CODICE"), ("comune", "COMUNE"), ("data_nascita", "DATA"), ("data_ass_conv", "DATA2"),
          ("anf", "SITUAZIONE"), ("data_cessazione", "DATA3"), ("gg_contr", "GG."), ("ore_contr", "ORE.CONTR.")],
    145: [("qual", "QUAL."), ("qualifica", "QUALIFICA"), ("centro_costo", "CENTRO"), ("reparto", "REPARTO"),
          ("part_time", "%"), ("cartel", "CARTEL."), ("livello", "LIVELLO."), ("cod_liv", "COD.")],
    505: [("totale_lordo", "TOTALE"), ("impon_contr", "IMPON."), ("c1", "CONTRIBUTO"), ("c2", "CONTRIBUTO"), ("c3", "CONTRIBUTO"),
          ("c4", "CONTRIBUTO"), ("c5", "CONTRIBUTO"), ("contr_dip", "TOT.")],
    625: [("irpef_erario", "IRPEF"), ("add_reg", "ADDIZ."), ("add_com", "ADDIZ."), ("arr_att", "ARR."), ("netto", "NETTO")],
    697: [("q_inps", "Q/"), ("pos", "POS."), ("sett", "SETT."), ("ore_inps", "ORE"), ("gg_inps", "GG."), ("gg_minim", "GG."),
          ("ore_inail", "ORE"), ("gg_inail", "GG."), ("imp_inail", "IMPONIBILE"), ("imp_silicosi", "IMPONIBILI"), ("tfr_mese", "TFR")],
}


def num(s):
    s = (s or "").strip()
    if not s:
        return None
    neg = s.startswith("-") or s.endswith("-")
    s = s.strip("-").replace(".", "").replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def parse_page(page):
    words = page.get_text("words")
    out = {}
    for ly, labels in LABELS.items():
        row = sorted([w for w in words if abs(w[1] - ly) <= 2.5 and (w[0] < 415 or ly < 200)], key=lambda w: w[0])
        # inizio celle = parole etichetta che aprono una cella (prima parola di ogni gruppo)
        starts, prev_x1 = [], -99
        for w in row:
            if w[0] - prev_x1 > 4:
                starts.append(w[0])
            prev_x1 = w[2]
        # la riga 121 ha "DATA CESSAZIONE" a y=120 e righe sovrapposte: ordiniamo per x
        cells = []
        for i, x in enumerate(starts):
            nx = starts[i + 1] if i + 1 < len(starts) else (415 if ly >= 500 else 560)
            cells.append((x - 6, nx - 1))
        vals = [w for w in words if ly + 7 < w[1] < ly + 21]
        for i, (key, _) in enumerate(labels):
            if i >= len(cells):
                break
            a, b = cells[i]
            out[key] = " ".join(w[4] for w in sorted(vals, key=lambda w: w[0]) if w[0] >= a and w[2] <= b + 6 and w[0] < b)
    # azienda
    t = page.get_text()
    m = re.search(r"Elaborato da[^\n]*\n([^\n]+)\n", t)
    out["azienda"] = m.group(1).strip() if m else ""
    m = re.search(r"Cod\.fiscale : (\d+)", t)
    out["cf_azienda"] = m.group(1) if m else ""
    return out


def parse_file(path):
    d = pymupdf.open(path)
    n = d.page_count
    # i file contengono due copie identiche (ditta + dipendente): teniamo la prima metà
    pages = range(n // 2) if n % 2 == 0 and d[0].get_text() == d[n // 2].get_text() else range(n)
    recs = []
    for i in pages:
        r = parse_page(d[i])
        r["_page"] = i
        recs.append(r)
    # cedolini su più fogli: si tiene l'ultimo foglio (con i totali) e si conservano i campi anagrafici
    merged = []
    for r in recs:
        if merged and merged[-1]["codice"] == r["codice"] and merged[-1]["nome"] == r["nome"] and not num(merged[-1].get("totale_lordo")):
            base = merged[-1]
            base.update({k: v for k, v in r.items() if v})
        else:
            merged.append(r)
    return merged


if __name__ == "__main__":
    import json
    for f in sys.argv[1:]:
        for r in parse_file(f):
            print(json.dumps(r, ensure_ascii=False))
