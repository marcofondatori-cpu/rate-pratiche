"""Sintesi per cliente: per gruppo di atti (avvisi bonari, cartelle/rateizzazioni ADER, rottamazioni, altri)
numero di pratiche per stato e residuo da pagare. Usata dal PDF "Situazione clienti" e dal foglio Google."""

from lib.dates import today_iso
from lib.db import db

GRUPPI = [("Avvisi bonari", {"Avviso Bonario"}), ("Rateizzazioni esattoriali", {"Cartella Esattoriale"}),
          ("Rottamazioni", {"Rottamazione", "Rottamazione quinquies"}), ("Altri atti", {"Avviso di Accertamento", "Altro"})]
STATI = [("Attiva", "attive"), ("Decaduta", "decadute"), ("Completata", "completate")]


def _vuoto() -> dict:
    return {"stati": {s: 0 for s, _ in STATI}, "residuo": 0.0, "scaduto": 0.0, "rate_scadute": 0}


def stati_testo(g: dict) -> str:
    """Es. "2 attive · 1 decaduta" ("" se nessuna pratica)."""
    parti = []
    for s, plur in STATI:
        n = g["stati"][s]
        if n:
            parti.append(f"{n} {plur[:-1] + 'a' if n == 1 else plur}")
    return " · ".join(parti)


async def sintesi_clienti(cliente_id: str | None = None) -> list[dict]:
    oggi = today_iso()
    q = {"id": cliente_id} if cliente_id else {}
    clienti = {c["id"]: c async for c in db.clienti.find(q, {"_id": 0})}
    pratiche = {p["id"]: p async for p in db.pratiche.find({"cliente_id": cliente_id} if cliente_id else {}, {"_id": 0})}
    out: dict[str, dict] = {}
    for p in pratiche.values():
        if p["cliente_id"] not in clienti:
            continue
        c = clienti[p["cliente_id"]]
        r = out.setdefault(c["id"], {"cliente": c["ragione_sociale"], "cf": c["codice_fiscale_piva"],
                                     "referente": c.get("referente_studio") or "", "gruppi": {n: _vuoto() for n, _ in GRUPPI}})
        nome = next(n for n, tipi in GRUPPI if p["tipo_atto"] in tipi or n == "Altri atti")
        r["gruppi"][nome]["stati"][p["stato_pratica"]] = r["gruppi"][nome]["stati"].get(p["stato_pratica"], 0) + 1
    async for s in db.scadenze.find({"stato": {"$ne": "Pagata"}, "pratica_id": {"$in": list(pratiche)}}, {"_id": 0, "pratica_id": 1, "importo_rata": 1, "data_scadenza_effettiva": 1}):
        p = pratiche.get(s["pratica_id"])
        if not p or p["cliente_id"] not in out:
            continue
        nome = next(n for n, tipi in GRUPPI if p["tipo_atto"] in tipi or n == "Altri atti")
        g = out[p["cliente_id"]]["gruppi"][nome]
        g["residuo"] += s["importo_rata"]
        if s["data_scadenza_effettiva"] < oggi:
            g["scaduto"] += s["importo_rata"]
            g["rate_scadute"] += 1
    righe = sorted(out.values(), key=lambda r: r["cliente"].lower())
    for r in righe:
        r["residuo"] = round(sum(g["residuo"] for g in r["gruppi"].values()), 2)
        r["scaduto"] = round(sum(g["scaduto"] for g in r["gruppi"].values()), 2)
        r["decadute"] = sum(g["stati"]["Decaduta"] for g in r["gruppi"].values())
    return righe
