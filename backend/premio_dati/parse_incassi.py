"""Legge i report cassa 'Vendite per Articolo' (Caffè Valiani): totale venduto del mese e totali per categoria, IVA compresa."""
import glob, json, os, re, sys
import pymupdf
MESI = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno", "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"]
it = lambda s: float(s.replace(".", "").replace(",", "."))  # noqa: E731


def parse(path):
    L = [l.strip() for p in pymupdf.open(path) for l in p.get_text().split("\n")]
    tot = next(it(m.group(1)) for l in L if (m := re.match(r"Totale Venduto € ([\d.,]+)", l)))
    cat = {}
    for i in range(1, len(L) - 1):  # riga totale categoria: quantità, nome, importo senza separatore delle migliaia
        if re.fullmatch(r"-?\d+,\d\d", L[i + 1]) and re.fullmatch(r"[\d,]+", L[i - 1]) and not re.match(r"^\d+ ", L[i]) and not re.fullmatch(r"-?[\d.,]+", L[i]):
            cat[L[i]] = cat.get(L[i], 0) + it(L[i + 1])
    sconti = sum(it(m.group(1)) for l in L if (m := re.fullmatch(r"(-\d[\d.]*,\d\d)", l))) if False else None
    return {"mese": MESI.index(os.path.basename(path).split()[0]) + 1, "totale_ivato": tot, "categorie": {k: round(v, 2) for k, v in cat.items()}}


if __name__ == "__main__":
    print(json.dumps(sorted([parse(f) for f in glob.glob(sys.argv[1] + "/*.pdf")], key=lambda x: x["mese"]), ensure_ascii=False))
