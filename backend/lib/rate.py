"""Generazione piano rate con regola fiscale italiana: scadenze che cadono di sabato,
domenica o festività nazionale slittano al primo giorno feriale successivo.
Opzioni: regola AdE degli avvisi bonari (rate successive all'ultimo giorno del mese ogni 3 mesi dalla prima)
e interessi di dilazione sulle rate successive alla prima (tasso annuo, giorni/365 dalla decorrenza)."""

import calendar
from datetime import date, timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Optional

from dateutil.relativedelta import relativedelta

FESTIVITA_FISSE = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}
MESI_CADENZA = {"Unica soluzione": 0, "Mensile": 1, "Bimestrale": 2, "Trimestrale": 3}
C = Decimal("0.01")


def pasqua(y: int) -> date:
    """Domenica di Pasqua (algoritmo gregoriano di Meeus)."""
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    mese = (h + l - 7 * m + 90) // 25
    return date(y, mese, (h + l - 7 * m + 33 * mese + 19) % 32)


def is_festivo(d: date) -> bool:
    return d.weekday() >= 5 or (d.month, d.day) in FESTIVITA_FISSE or d == pasqua(d.year) + timedelta(days=1)  # Pasquetta


def primo_giorno_feriale(d: date) -> date:
    while is_festivo(d):
        d += timedelta(days=1)
    return d


def fine_mese_dopo(d: date, mesi: int) -> date:
    """Ultimo giorno del mese che cade `mesi` mesi dopo la data d."""
    x = d.replace(day=1) + relativedelta(months=mesi)
    return x.replace(day=calendar.monthrange(x.year, x.month)[1])


def proroga_agosto(d: date) -> date:
    """Versamenti F24 in scadenza dal 1° al 20 agosto slittano al 20 agosto (art. 3-quater DL 16/2012)."""
    if d.month == 8 and d.day < 20:
        return primo_giorno_feriale(date(d.year, 8, 20))
    return d


def decorrenza_avviso_bonario(data_elaborazione: date) -> date:
    """Primo giorno del secondo mese successivo a quello di elaborazione della comunicazione."""
    return (data_elaborazione.replace(day=1) + relativedelta(months=2))


def in_sospensione_estiva(d: date) -> bool:
    return date(d.year, 8, 1) <= d <= date(d.year, 9, 4)


def prima_scadenza_avviso_bonario(data_notifica: date, giorni: int = 60) -> tuple[date, date]:
    """Termine di pagamento dell'avviso bonario: `giorni` dalla notifica senza contare
    il periodo di sospensione dal 1° agosto al 4 settembre, poi primo giorno feriale.
    Restituisce (data nominale, data effettiva)."""
    d, contati = data_notifica, 0
    while contati < giorni:
        d += timedelta(days=1)
        if not in_sospensione_estiva(d):
            contati += 1
    return d, primo_giorno_feriale(d)


# Interessi di dilazione predefiniti (modificabili su ogni pratica)
TASSI_DEFAULT = {"Avviso Bonario": 3.5, "Cartella Esattoriale": 4.5, "Rottamazione": 3.0, "Rottamazione quinquies": 3.0}
TASSO_CARTELLE_INPS = 4.65  # carichi previdenziali/assistenziali
DECORRENZA_ROTTAMAZIONE = "2026-08-01"  # rottamazione-quinquies: 3% annuo dal 1° agosto 2026
PRIMA_RATA_ROTTAMAZIONE = "2026-07-31"  # poi 30/9, 30/11, 31/1, 31/3, 31/5, 31/7 ... (bimestrale a fine mese)


def tasso_default(tipo: Optional[str], ente: Optional[str]) -> Optional[float]:
    if tipo == "Cartella Esattoriale" and ente == "INPS":
        return TASSO_CARTELLE_INPS
    return TASSI_DEFAULT.get(tipo or "")


def fine_mese(d: date) -> bool:
    return d.day == calendar.monthrange(d.year, d.month)[1]


def _piano_rata_costante(prima: date, importo: float, n: int, step: int, tasso: float, decorrenza: date) -> list[dict]:
    """Metodo ADER della rottamazione-quinquies (verificato su una "Comunicazione delle somme dovute"):
    rata costante R; ogni rata è R scontata a interesse semplice dalla decorrenza alla sua scadenza
    (quota capitale = R / (1 + tasso * giorni / 365), interessi = R - quota); la somma delle quote è il debito.
    Scadenze sempre all'ultimo giorno del mese, anche se festivo (nessuno spostamento al giorno feriale).
    L'ultima rata assorbe gli arrotondamenti del capitale. Scarto atteso dal piano ufficiale: pochi euro in totale."""
    r = Decimal(str(tasso or 0)) / 100
    debito = Decimal(str(importo)).quantize(C, ROUND_HALF_UP)
    date_ = []
    for i in range(n):
        d = prima + relativedelta(months=step * i)
        if fine_mese(prima):
            d = d.replace(day=calendar.monthrange(d.year, d.month)[1])
        date_.append(d)
    giorni = [max(0, (d - decorrenza).days) for d in date_]
    fattori = [1 + r * g / 365 for g in giorni]
    rata = (debito / sum(1 / f for f in fattori)).quantize(C, ROUND_HALF_UP)
    quote = [(rata / f).quantize(C, ROUND_HALF_UP) for f in fattori]
    quote[-1] = debito - sum(quote[:-1])
    piano = []
    for i, (d, q) in enumerate(zip(date_, quote)):
        interessi = (rata - q) if i < n - 1 else (q * r * giorni[i] / 365).quantize(C, ROUND_HALF_UP)
        piano.append({"numero_rata": i + 1, "data_scadenza_nominale": d.isoformat(), "data_scadenza_effettiva": d.isoformat(),
                      "slittata": False, "quota_capitale": float(q), "interessi": float(interessi), "importo_rata": float(q + interessi)})
    return piano


def genera_piano(prima_scadenza: date, importo_totale: float, numero_rate: int, cadenza: str,
                 a_fine_trimestre: bool = False, tasso_interessi: float = 0.0,
                 decorrenza_interessi: Optional[date] = None, rata_minima: float = 0, rata_costante: bool = False) -> list[dict]:
    n = 1 if cadenza == "Unica soluzione" else max(1, numero_rate)
    if rata_minima and n > 1:  # rottamazione: rate non inferiori a 100 € → meno rate
        n = max(1, min(n, int(Decimal(str(importo_totale)) // Decimal(str(rata_minima)))))
    if rata_costante and n > 1:
        return _piano_rata_costante(prima_scadenza, importo_totale, n, MESI_CADENZA.get(cadenza, 2), tasso_interessi,
                                    decorrenza_interessi or prima_scadenza)
    step = MESI_CADENZA.get(cadenza, 1)
    totale = Decimal(str(importo_totale)).quantize(C, ROUND_HALF_UP)
    tasso = Decimal(str(tasso_interessi or 0)) / 100
    decorrenza = decorrenza_interessi or prima_scadenza
    # Regola AdE (avvisi bonari, verificata sui piani "Determinazione dei versamenti rateali"):
    # rate successive all'ultimo giorno del mese che cade ogni 3 mesi dalla prima; quota capitale troncata al
    # centesimo con il resto sulla PRIMA rata; interessi sulla data di scadenza teorica, giorni contati
    # includendo il giorno di decorrenza; proroga dei versamenti 1–20 agosto al 20 agosto.
    ade = a_fine_trimestre and cadenza == "Trimestrale"
    if ade:
        base = (totale / n).quantize(C, ROUND_DOWN)
        prima_quota = totale - base * (n - 1)
    else:
        base = (totale / n).quantize(C, ROUND_HALF_UP)
    piano = []
    for i in range(n):
        if i and ade:
            nominale = fine_mese_dopo(prima_scadenza, step * i)
        else:  # ogni rata parte dalla data originale (31/01 → 28/02 → 31/03, senza deriva)
            nominale = prima_scadenza + relativedelta(months=step * i)
            if i and fine_mese(prima_scadenza):  # 30/09 → 30/11 → 31/01: resta a fine mese (calendario rottamazione)
                nominale = nominale.replace(day=calendar.monthrange(nominale.year, nominale.month)[1])
        if ade:
            capitale = prima_quota if i == 0 else base
        else:
            capitale = base if i < n - 1 else totale - base * (n - 1)  # l'ultima assorbe gli arrotondamenti
        effettiva = primo_giorno_feriale(nominale)
        if ade:
            effettiva = proroga_agosto(effettiva)
            giorni = max(0, (nominale - decorrenza).days + 1)
        else:
            giorni = max(0, (effettiva - decorrenza).days)
        interessi = (capitale * tasso * giorni / 365).quantize(C, ROUND_HALF_UP) if i and tasso else Decimal("0")
        piano.append({
            "numero_rata": i + 1,
            "data_scadenza_nominale": nominale.isoformat(),
            "data_scadenza_effettiva": effettiva.isoformat(),
            "slittata": effettiva != nominale,
            "quota_capitale": float(capitale),
            "interessi": float(interessi),
            "importo_rata": float(capitale + interessi),
        })
    return piano
