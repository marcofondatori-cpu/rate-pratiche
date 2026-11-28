"""Costo consuntivo del periodo (TeamSystem RATEIM): per dipendente ore lavorate, lordo, contributi, ratei, contributi su ratei, TFR, totale, costo orario."""
import glob, json, re, sys
import pymupdf
MESI = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno", "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"]
it = lambda s: float(s.replace(".", "").replace(",", "."))  # noqa: E731
CAMPI = ["ore", "lordo", "contributi", "ratei", "contributi_ratei", "tfr", "totale", "costo_orario", "incidenza"]


COL = [("ore", 203), ("lordo", 264), ("contributi", 325), ("straord_ore", 373), ("straord_importo", 435), ("straord_contributi", 496),
       ("ratei", 557), ("contributi_ratei", 619), ("tfr", 680), ("totale", 741), ("costo_orario", 790), ("incidenza", 820)]


def parse(path):
    doc = pymupdf.open(path)
    L = [l.strip() for p in doc for l in p.get_text().split("\n") if l.strip()]
    i = L.index("DAL MESE DI"); dal = (MESI.index(L[i + 1]) + 1, int(L[i + 2])); al = (MESI.index(L[i + 4]) + 1, int(L[i + 5]))
    dip, tot = [], None
    for page in doc:
        W = page.get_text("words")
        righe = {}
        for w in W:
            righe.setdefault(round(w[1]), []).append(w)
        for y, ws in sorted(righe.items()):
            ws.sort(key=lambda w: w[0])
            nums = [w for w in ws if re.fullmatch(r"-?[\d.]+,\d+", w[4])]
            if not nums: continue
            rec = {k: 0.0 for k, _ in COL}
            for w in nums:
                k = min(COL, key=lambda c: abs(c[1] - w[2]))[0]; rec[k] = it(w[4])
            testo = [w[4] for w in ws if w not in nums]
            if testo and re.fullmatch(r"\d+", testo[0]) and len(testo) > 1:
                dip.append({"matricola": testo[0], "nome": " ".join(testo[1:]), **rec})
            elif any(abs(w[1] - y) < 12 for w in W if w[4] == "A") and not testo and rec["lordo"] > 0 and tot is None:
                tot = rec
    return {"file": path.split("/")[-1], "dal": dal[0], "al": al[0], "anno": al[1], "dipendenti": dip, "totale": tot}


if __name__ == "__main__":
    print(json.dumps(sorted([parse(f) for f in glob.glob(sys.argv[1] + "/*.pdf")], key=lambda x: (x["dal"], x["al"])), ensure_ascii=False))
