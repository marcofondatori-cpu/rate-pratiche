"""Generazione piano rate con regola fiscale italiana: scadenze che cadono di sabato,
domenica o festività nazionale slittano al primo giorno feriale successivo.
Opzioni: rate successive alla prima all'ultimo giorno di ogni trimestre solare (avvisi bonari)
e interessi di dilazione sulle rate successive alla prima (tasso annuo, giorni/365 dalla decorrenza)."""

import calendar
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from dateutil.relativedelta import relativedelta

FESTIVITA_FISSE = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}
MESI_CADENZA = {"Unica soluzione": 0, "Mensile": 1, "Bimestrale": 2, "Trimestrale": 3}
C = Decimal("0.01")


def is_festivo(d: date) -> bool:
    return d.weekday() >= 5 or (d.month, d.day) in FESTIVITA_FISSE


def primo_giorno_feriale(d: date) -> date:
    while is_festivo(d):
        d += timedelta(days=1)
    return d


def fine_trimestre(d: date, trimestri_dopo: int) -> date:
    q = (d.month - 1) // 3 + trimestri_dopo
    y, m = d.year + q // 4, (q % 4) * 3 + 3
    return date(y, m, calendar.monthrange(y, m)[1])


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
TASSI_DEFAULT = {"Avviso Bonario": 3.5, "Cartella Esattoriale": 4.5, "Rottamazione": 3.0}
TASSO_CARTELLE_INPS = 4.65  # carichi previdenziali/assistenziali
DECORRENZA_ROTTAMAZIONE = "2026-08-01"  # rottamazione-quinquies: 3% annuo dal 1° agosto 2026
PRIMA_RATA_ROTTAMAZIONE = "2026-07-31"  # poi 30/9, 30/11, 31/1, 31/3, 31/5, 31/7 ... (bimestrale a fine mese)


def tasso_default(tipo: Optional[str], ente: Optional[str]) -> Optional[float]:
    if tipo == "Cartella Esattoriale" and ente == "INPS":
        return TASSO_CARTELLE_INPS
    return TASSI_DEFAULT.get(tipo or "")


def fine_mese(d: date) -> bool:
    return d.day == calendar.monthrange(d.year, d.month)[1]


def genera_piano(prima_scadenza: date, importo_totale: float, numero_rate: int, cadenza: str,
                 a_fine_trimestre: bool = False, tasso_interessi: float = 0.0,
                 decorrenza_interessi: Optional[date] = None) -> list[dict]:
    n = 1 if cadenza == "Unica soluzione" else max(1, numero_rate)
    step = MESI_CADENZA.get(cadenza, 1)
    totale = Decimal(str(importo_totale)).quantize(C, ROUND_HALF_UP)
    base = (totale / n).quantize(C, ROUND_HALF_UP)
    tasso = Decimal(str(tasso_interessi or 0)) / 100
    decorrenza = decorrenza_interessi or prima_scadenza
    piano = []
    for i in range(n):
        if i and a_fine_trimestre and cadenza == "Trimestrale":
            nominale = fine_trimestre(prima_scadenza, i)
        else:  # ogni rata parte dalla data originale (31/01 → 28/02 → 31/03, senza deriva)
            nominale = prima_scadenza + relativedelta(months=step * i)
            if fine_mese(prima_scadenza):  # 30/09 → 30/11 → 31/01: resta a fine mese (calendario rottamazione)
                nominale = nominale.replace(day=calendar.monthrange(nominale.year, nominale.month)[1])
        capitale = base if i < n - 1 else totale - base * (n - 1)  # l'ultima assorbe gli arrotondamenti
        effettiva = primo_giorno_feriale(nominale)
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
