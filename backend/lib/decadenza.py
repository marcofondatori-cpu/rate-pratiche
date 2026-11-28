"""Rischio decadenza dei piani rateali, con regole configurabili per tipo di atto.

Tipi di regola:
- n_rate: decade con N rate scadute e non pagate, anche non consecutive (rateizzazione cartelle ADER).
- rata_successiva: prima rata non pagata oltre la tolleranza (lieve inadempimento, 7 gg), oppure una rata
  successiva non pagata entro la scadenza della rata seguente (art. 15-ter DPR 602/1973). Per l'ultima rata
  si applica la stessa tolleranza della prima.
- tolleranza: qualsiasi rata non pagata oltre X giorni dalla scadenza (definizione agevolata: 5 gg).
  Rottamazione-quinquies (Rottamazione con rate bimestrali): tolleranza solo su prima e ultima rata,
  le rate intermedie vanno pagate entro la scadenza.
- nessuna: nessun controllo.
Quando il limite è superato la pratica Attiva diventa Decaduta in automatico, salvo che un utente l'abbia
riportata manualmente ad Attiva (decadenza_override)."""

from datetime import date, datetime, timedelta, timezone
from typing import Optional

from lib.dates import today_iso
from lib.db import db
from models.schemas import DecadenzaItem, RegolaDecadenza

DEFAULT_REGOLE = {
    "Cartella Esattoriale": {"tipo_regola": "n_rate", "soglia_rate": 8, "tolleranza_giorni": 0},
    "Avviso Bonario": {"tipo_regola": "rata_successiva", "soglia_rate": 0, "tolleranza_giorni": 7},
    "Avviso di Accertamento": {"tipo_regola": "rata_successiva", "soglia_rate": 0, "tolleranza_giorni": 7},
    "Rottamazione": {"tipo_regola": "tolleranza", "soglia_rate": 0, "tolleranza_giorni": 5},
    "Rottamazione quinquies": {"tipo_regola": "tolleranza", "soglia_rate": 0, "tolleranza_giorni": 5},
    "Altro": {"tipo_regola": "nessuna", "soglia_rate": 0, "tolleranza_giorni": 0},
}


async def get_regole() -> dict[str, RegolaDecadenza]:
    saved = {r["tipo_atto"]: r for r in await db.regole_decadenza.find({}, {"_id": 0}).to_list(50)}
    return {t: RegolaDecadenza(tipo_atto=t, **{**d, **{k: v for k, v in saved.get(t, {}).items() if k != "tipo_atto"}})
            for t, d in DEFAULT_REGOLE.items()}


def _plus(d: str, days: int) -> str:
    return (date.fromisoformat(d) + timedelta(days=days)).isoformat()


def limite_rata(pratica: dict, r: dict, rate: list[dict], regola: RegolaDecadenza) -> Optional[str]:
    """Ultimo giorno utile per pagare la rata r senza far scattare la decadenza (None = nessun termine)."""
    t, n, ultima = regola.tolleranza_giorni, r["numero_rata"], rate[-1]["numero_rata"]
    if regola.tipo_regola == "tolleranza":
        quinquies = pratica.get("tipo_atto") == "Rottamazione quinquies" or (pratica.get("tipo_atto") == "Rottamazione" and pratica.get("cadenza_rate") == "Bimestrale")
        return r["data_scadenza_effettiva"] if quinquies and n not in (1, ultima) else _plus(r["data_scadenza_effettiva"], t)
    if regola.tipo_regola == "rata_successiva":
        nxt = next((x for x in rate if x["numero_rata"] == n + 1), None)
        return _plus(r["data_scadenza_effettiva"], t) if n == 1 or nxt is None else nxt["data_scadenza_effettiva"]
    return None  # n_rate / nessuna: un pagamento tardivo non fa decadere da solo


def pagate_oltre_termine(pratica: dict, rate: list[dict], regola: RegolaDecadenza) -> list[tuple[dict, str]]:
    rate = sorted(rate, key=lambda r: r["numero_rata"])
    out = []
    for r in rate:
        if r["stato"] == "Pagata" and r.get("data_pagamento"):
            lim = limite_rata(pratica, r, rate, regola)
            if lim and r["data_pagamento"] > lim:
                out.append((r, lim))
    return out


def valuta(pratica: dict, rate: list[dict], regola: RegolaDecadenza, oggi: str):
    """Ritorna (livello, motivo, data_limite) oppure None se nessun rischio. I pagamenti oltre il termine
    consentito generano solo un avviso ("attenzione"): la decisione sulla decadenza resta allo studio."""
    res = _valuta_non_pagate(pratica, rate, regola, oggi)
    if res and res[0] == "superato":
        return res
    tardive = [] if regola.tipo_regola == "nessuna" or not rate else pagate_oltre_termine(pratica, rate, regola)
    if tardive:
        r, lim = tardive[0]
        altre = f" (e altre {len(tardive) - 1})" if len(tardive) > 1 else ""
        return ("attenzione", f"Rata {r['numero_rata']} pagata il {date.fromisoformat(r['data_pagamento']).strftime('%d/%m/%Y')} "
                f"oltre il termine del {date.fromisoformat(lim).strftime('%d/%m/%Y')}{altre}: verifica la decadenza", lim)
    return res


def _valuta_non_pagate(pratica: dict, rate: list[dict], regola: RegolaDecadenza, oggi: str):
    rate = sorted(rate, key=lambda r: r["numero_rata"])
    unpaid = [r for r in rate if r["stato"] != "Pagata"]
    overdue = [r for r in unpaid if r["data_scadenza_effettiva"] < oggi]
    if not overdue or regola.tipo_regola == "nessuna":
        return None
    t = regola.tolleranza_giorni

    if regola.tipo_regola == "n_rate":
        n = pratica.get("soglia_decadenza") or regola.soglia_rate or 8
        late = [r for r in overdue if _plus(r["data_scadenza_effettiva"], t) < oggi]
        if len(late) >= n:
            return "superato", f"{len(late)} rate scadute non pagate (limite {n})", late[n - 1]["data_scadenza_effettiva"]
        if len(late) >= max(1, n - 2):
            future = [r for r in unpaid if r not in late]
            limite = future[n - len(late) - 1]["data_scadenza_effettiva"] if len(future) >= n - len(late) else None
            return "attenzione", f"{len(late)} rate scadute non pagate su {n} consentite", limite
        return None

    if regola.tipo_regola == "tolleranza":
        r = overdue[0]
        quinquies = pratica.get("tipo_atto") == "Rottamazione quinquies" or (pratica.get("tipo_atto") == "Rottamazione" and pratica.get("cadenza_rate") == "Bimestrale")
        if quinquies and r["numero_rata"] not in (1, rate[-1]["numero_rata"]):
            return "superato", f"Rata {r['numero_rata']} non pagata entro la scadenza (nessuna tolleranza sulle rate intermedie)", r["data_scadenza_effettiva"]
        limite = _plus(r["data_scadenza_effettiva"], t)
        if limite < oggi:
            return "superato", f"Rata {r['numero_rata']} non pagata oltre i {t} giorni di tolleranza", limite
        return "attenzione", f"Rata {r['numero_rata']} scaduta: pagare entro i {t} giorni di tolleranza", limite

    # rata_successiva
    worst = None
    for r in overdue:
        nxt = next((x for x in rate if x["numero_rata"] == r["numero_rata"] + 1), None)
        if r["numero_rata"] == 1 or nxt is None:
            limite = _plus(r["data_scadenza_effettiva"], t)
            quale = "Prima rata" if r["numero_rata"] == 1 else "Ultima rata"
            motivo_sup = f"{quale} non pagata oltre {t} giorni dalla scadenza"
        else:
            limite = nxt["data_scadenza_effettiva"]
            motivo_sup = f"Rata {r['numero_rata']} non pagata entro la scadenza della rata successiva"
        if limite < oggi:
            return "superato", motivo_sup, limite
        cand = ("attenzione", f"Rata {r['numero_rata']} scaduta: pagare entro il {date.fromisoformat(limite).strftime('%d/%m/%Y')}", limite)
        if worst is None or limite < worst[2]:
            worst = cand
    return worst


async def aggiorna_decadenze() -> list[DecadenzaItem]:
    """Valuta tutte le pratiche, applica la decadenza automatica e restituisce quelle a rischio o decadute in automatico."""
    oggi = today_iso()
    regole = await get_regole()
    pratiche = await db.pratiche.find(
        {"$or": [{"stato_pratica": "Attiva"}, {"stato_pratica": "Decaduta", "decaduta_auto_at": {"$ne": None}}]}, {"_id": 0}
    ).to_list(20000)
    if not pratiche:
        return []
    by_p: dict[str, list[dict]] = {}
    async for s in db.scadenze.find({"pratica_id": {"$in": [p["id"] for p in pratiche]}}, {"_id": 0}):
        by_p.setdefault(s["pratica_id"], []).append(s)
    clienti = {c["id"]: c for c in await db.clienti.find({"id": {"$in": list({p["cliente_id"] for p in pratiche})}}, {"_id": 0}).to_list(20000)}
    out = []
    for p in pratiche:
        rate = by_p.get(p["id"], [])
        c = clienti.get(p["cliente_id"])
        if not c:
            continue
        auto = False
        res = valuta(p, rate, regole[p["tipo_atto"]], oggi)
        if p["stato_pratica"] == "Decaduta" and (not res or res[0] != "superato"):
            # decaduta in automatico ma le rate arretrate risultano ora pagate → torna Attiva (o Completata)
            tutte = bool(rate) and all(r["stato"] == "Pagata" for r in rate)
            await db.pratiche.update_one({"id": p["id"], "stato_pratica": "Decaduta"}, {"$set": {
                "stato_pratica": "Completata" if tutte else "Attiva", "decaduta_auto_at": None,
                "decadenza_motivo": None, "decadenza_data_limite": None}})
            p["stato_pratica"] = "Attiva"
        if p["stato_pratica"] == "Decaduta":  # già decaduta in automatico: resta in elenco
            livello, motivo, limite, auto = "superato", p.get("decadenza_motivo") or "Decaduta in automatico", p.get("decadenza_data_limite"), True
        else:
            if not res:
                continue
            livello, motivo, limite = res
            if livello == "superato" and not p.get("decadenza_override"):
                await db.pratiche.update_one({"id": p["id"], "stato_pratica": "Attiva"}, {"$set": {
                    "stato_pratica": "Decaduta", "decaduta_auto_at": datetime.now(timezone.utc),
                    "decadenza_motivo": motivo, "decadenza_data_limite": limite}})
                auto = True
        unpaid = [r for r in rate if r["stato"] != "Pagata" and r["data_scadenza_effettiva"] < oggi]
        out.append(DecadenzaItem(
            pratica_id=p["id"], cliente_id=c["id"], ragione_sociale=c["ragione_sociale"],
            referente_studio=c.get("referente_studio"), tipo_atto=p["tipo_atto"], numero_atto=p["numero_atto"],
            livello=livello, motivo=motivo, data_limite=limite, rate_scadute=len(unpaid),
            importo_scaduto=round(sum(r["importo_rata"] for r in unpaid), 2),
            stato_pratica="Decaduta" if auto else p["stato_pratica"], decaduta_auto=auto,
        ))
    out.sort(key=lambda x: (x.livello != "superato", x.data_limite or "9999"))
    return out
