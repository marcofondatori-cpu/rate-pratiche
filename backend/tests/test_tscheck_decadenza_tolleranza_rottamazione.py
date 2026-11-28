"""Criterion: rottamazione-quinquies (Rottamazione + Bimestrale) has tolerance only on the
first/last rata; intermediate rate get no tolerance ("superato" immediately when overdue).
Old-style (non-bimestrale) rottamazioni keep the 5-day tolerance on every rata (spec_deviation).

Unit-level test against lib.decadenza.valuta: pure function (pratica dict, rate list, regola,
oggi) with no DB/HTTP side effects, so it is exercised directly rather than over HTTP."""

from datetime import date, timedelta

from lib.decadenza import valuta
from models.schemas import RegolaDecadenza

REGOLA_TOLLERANZA = RegolaDecadenza(tipo_atto="Rottamazione", tipo_regola="tolleranza", soglia_rate=0, tolleranza_giorni=5)


def _rata(numero, scadenza, stato="Non pagata"):
    return {"numero_rata": numero, "data_scadenza_effettiva": scadenza, "stato": stato, "importo_rata": 100.0}


def test_rata_intermedia_bimestrale_nessuna_tolleranza():
    oggi = (date.fromisoformat("2026-09-30") + timedelta(days=2)).isoformat()
    pratica = {"tipo_atto": "Rottamazione", "cadenza_rate": "Bimestrale"}
    rate = [_rata(1, "2026-07-31", "Pagata"), _rata(2, "2026-09-30"), _rata(3, "2026-11-30")]
    livello, motivo, _ = valuta(pratica, rate, REGOLA_TOLLERANZA, oggi)
    assert livello == "superato"
    assert "nessuna tolleranza" in motivo


def test_rata_intermedia_trimestrale_vecchia_rottamazione_tollera_5_giorni():
    oggi = (date.fromisoformat("2026-09-30") + timedelta(days=2)).isoformat()
    pratica = {"tipo_atto": "Rottamazione", "cadenza_rate": "Trimestrale"}  # vecchia rottamazione, non bimestrale
    rate = [_rata(1, "2026-07-31", "Pagata"), _rata(2, "2026-09-30"), _rata(3, "2026-12-31")]
    livello, motivo, limite = valuta(pratica, rate, REGOLA_TOLLERANZA, oggi)
    assert livello == "attenzione"
    assert limite == "2026-10-05"


def test_prima_rata_bimestrale_tollera_5_giorni():
    oggi = (date.fromisoformat("2026-07-31") + timedelta(days=3)).isoformat()
    pratica = {"tipo_atto": "Rottamazione", "cadenza_rate": "Bimestrale"}
    rate = [_rata(1, "2026-07-31"), _rata(2, "2026-09-30"), _rata(3, "2026-11-30")]
    livello, motivo, _ = valuta(pratica, rate, REGOLA_TOLLERANZA, oggi)
    assert livello == "attenzione"
