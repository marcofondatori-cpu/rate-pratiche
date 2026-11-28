"""Ore di assenza per tipo dai cedolini TeamSystem: ferie (8101), ROL (8116), festività godute (8109), assenze totali (8724/8725), malattia (8350/8356)."""
import glob, json, re, sys
from collections import defaultdict
import pymupdf
from parse_cedolini import parse_page, num

MESI = ["GENNAIO", "FEBBRAIO", "MARZO", "APRILE", "MAGGIO", "GIUGNO", "LUGLIO", "AGOSTO", "SETTEMBRE", "OTTOBRE", "NOVEMBRE", "DICEMBRE"]
VOCI = {"8101": "ferie", "8116": "rol", "8109": "festivita", "8724": "assenze", "8725": "assenze", "8350": "ind_malattia", "8356": "carenza"}


def parse(paths):
    out = defaultdict(lambda: defaultdict(float))
    for f in paths:
        d = pymupdf.open(f); seen, prev = set(), None
        for p in d:
            t = p.get_text(); h = parse_page(p)
            m = re.search(r"\n(" + "|".join(MESI) + r")\s+(\d{4})", t)
            key = (h["codice"], h["codice_fiscale"])
            if key in seen and prev != key:  # seconda copia del cedolino
                prev = key; continue
            seen.add(key); prev = key
            mese = MESI.index(m.group(1)) + 1
            rec = out[(h["codice_fiscale"], mese)]; rec["nome"] = h["nome"]
            for line in t.split("\n"):
                mm = re.match(r"^(\d{4})\s+(.+?)\s{2,}(-?[\d.]+,\d+)?\s*(-?[\d.]+,\d+)?\s*(-?[\d.]+,\d+)?", line.strip())
                if mm and mm.group(1) in VOCI:
                    k = VOCI[mm.group(1)]
                    if k == "ind_malattia": rec["malattia_flag"] = 1; rec["ind_malattia_euro"] += abs(num(mm.group(4) or mm.group(3)) or 0)
                    elif k == "carenza": rec["malattia_flag"] = 1; rec["carenza"] += abs(num(mm.group(3)) or 0)
                    else: rec[k] += abs(num(mm.group(3)) or 0)
    return [{"cf": cf, "mese": m, **v} for (cf, m), v in sorted(out.items(), key=lambda x: (x[0][1], x[0][0]))]


if __name__ == "__main__":
    print(json.dumps(parse(sys.argv[1:]), ensure_ascii=False))
