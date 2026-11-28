"""Estrae i dati principali dalle fatture elettroniche in PDF (stampa ministeriale): data, numero, tipo, cliente, imponibile, IVA, totale."""
import glob, json, re, sys
import pymupdf


def parse(path):
    t = "\n".join(p.get_text() for p in pymupdf.open(path))
    g = lambda rx: (m.group(1).strip() if (m := re.search(rx, t, re.S)) else "")  # noqa: E731
    ces = t[t.find("Dati del cessionario"):]
    cliente = re.search(r"Denominazione:\s*(.+?)\n(?:Dati della sede|Regime)", ces, re.S)
    if not cliente:
        n, c = re.search(r"Nome:\s*(.+)", ces), re.search(r"Cognome:\s*(.+)", ces)
        cliente_s = f"{(c.group(1) if c else '').strip()} {(n.group(1) if n else '').strip()}".strip()
    else:
        cliente_s = re.sub(r"\s+", " ", cliente.group(1)).strip()
    imp = sum(float(x) for x in re.findall(r"Totale imponibile/importo:\s*(-?[\d.]+)", t))
    iva = sum(float(x) for x in re.findall(r"Totale imposta:\s*(-?[\d.]+)", t))
    righe = re.findall(r"Descrizione bene/servizio:\s*(.+?)\nQuantit", t, re.S)
    return {"file": path.split("/")[-1], "tipo": g(r"Tipologia documento:.*?\n(TD\d\d)"), "data": g(r"Data documento:.*?\n(\d{4}-\d\d-\d\d)"),
            "numero": g(r"Numero documento:\s*(\S+)"), "cliente": cliente_s, "piva_cliente": g(r"cessionario.*?Identificativo fiscale ai fini IVA:\s*(\S+)"),
            "imponibile": round(imp, 2), "iva": round(iva, 2), "totale": float(g(r"Importo totale documento:\s*(-?[\d.]+)") or 0),
            "causale": re.sub(r"\s+", " ", g(r"Causale:\s*(.+?)\n(?:Dati relativi|Causale)")),
            "descrizione": re.sub(r"\s+", " ", righe[0]).strip() if righe else "", "righe": len(righe)}


if __name__ == "__main__":
    print(json.dumps([parse(f) for f in sorted(glob.glob(sys.argv[1] + "/*.pdf"))], ensure_ascii=False))
