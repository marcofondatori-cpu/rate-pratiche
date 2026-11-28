"""Generazione piano rate con regola fiscale italiana: scadenze che cadono di sabato,
domenica o festività nazionale slittano al primo giorno feriale successivo."""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from dateutil.relativedelta import relativedelta

FESTIVITA_FISSE = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}
MESI_CADENZA = {"Unica soluzione": 0, "Mensile": 1, "Trimestrale": 3}


def is_festivo(d: date) -> bool:
    return d.weekday() >= 5 or (d.month, d.day) in FESTIVITA_FISSE


def primo_giorno_feriale(d: date) -> date:
    while is_festivo(d):
        d += timedelta(days=1)
    return d


def genera_piano(prima_scadenza: date, importo_totale: float, numero_rate: int, cadenza: str) -> list[dict]:
    n = 1 if cadenza == "Unica soluzione" else max(1, numero_rate)
    step = MESI_CADENZA.get(cadenza, 1)
    totale = Decimal(str(importo_totale)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    base = (totale / n).quantize(Decimal("0.01"), ROUND_HALF_UP)
    piano = []
    for i in range(n):
        # Ogni rata parte dalla data originale (31/01 → 28/02 → 31/03, senza deriva).
        nominale = prima_scadenza + relativedelta(months=step * i)
        importo = base if i < n - 1 else totale - base * (n - 1)  # l'ultima assorbe gli arrotondamenti
        effettiva = primo_giorno_feriale(nominale)
        piano.append({
            "numero_rata": i + 1,
            "data_scadenza_nominale": nominale.isoformat(),
            "data_scadenza_effettiva": effettiva.isoformat(),
            "slittata": effettiva != nominale,
            "importo_rata": float(importo),
        })
    return piano
