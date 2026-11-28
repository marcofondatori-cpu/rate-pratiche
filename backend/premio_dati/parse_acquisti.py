"""Fatture di acquisto (stampa ministeriale PDF): fornitore, data, tipo, imponibile, IVA, prima descrizione."""
import glob, json, re, sys
from parse_fatture import parse as parse_doc
import pymupdf


def parse(path):
    r = parse_doc(path)
    t = "\n".join(p.get_text() for p in pymupdf.open(path))
    ced = t[t.find("Dati del cedente"):t.find("Dati del cessionario")] if "Dati del cedente" in t else t
    m = re.search(r"Denominazione:\s*(.+?)\n(?:Regime|Dati della sede|Indirizzo)", ced, re.S)
    if m:
        r["fornitore"] = re.sub(r"\s+", " ", m.group(1)).strip()
    else:
        n, c = re.search(r"Nome:\s*(.+)", ced), re.search(r"Cognome:\s*(.+)", ced)
        r["fornitore"] = f"{(c.group(1) if c else '').strip()} {(n.group(1) if n else '').strip()}".strip()
    r["piva_fornitore"] = (m2.group(1) if (m2 := re.search(r"Identificativo fiscale ai fini IVA:\s*(\S+)", ced)) else "")
    return r


if __name__ == "__main__":
    out = []
    for f in sorted(glob.glob(sys.argv[1] + "/*.pdf")):
        try: out.append(parse(f))
        except Exception as e: out.append({"file": f.split("/")[-1], "errore": str(e)})
    print(json.dumps(out, ensure_ascii=False))
