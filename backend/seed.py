"""Dati demo: clienti e pratiche di esempio con date relative a oggi. Idempotente
(non fa nulla se esistono già clienti). Esegui: cd /app/backend && python seed.py"""

import asyncio
from datetime import date, timedelta

from lib.dates import today_iso
from lib.db import db, ensure_indexes
from lib.rate import genera_piano
from models.schemas import Cliente, Pratica, Scadenza

CLIENTI = [
    ("Rossi Costruzioni S.r.l.", "01234567890", "amministrazione@rossicostruzioni.it", "Marco Fondatori"),
    ("Bianchi Mario", "BNCMRA70A01H501U", "mario.bianchi@email.it", "Giulia Neri"),
    ("Trattoria Da Luigi S.n.c.", "09876543210", "info@daluigi.it", "Marco Fondatori"),
    ("Verdi Anna", "VRDNNA82C41F205X", "anna.verdi@email.it", "Giulia Neri"),
]

# (cliente idx, tipo, numero, ente, importo, n rate, cadenza, offset prima scadenza in giorni, rate già pagate)
PRATICHE = [
    (0, "Rottamazione", "ROT-2025-001845", "ADER", 18450.00, 10, "Trimestrale", -200, 2),
    (0, "Avviso Bonario", "AB-0312-2025", "Agenzia delle Entrate", 3120.50, 8, "Trimestrale", -30, 0),
    (1, "Cartella Esattoriale", "097 2025 0012345 67", "ADER", 4800.00, 12, "Mensile", -95, 3),
    (2, "Avviso di Accertamento", "TJ3AC0102456", "Agenzia delle Entrate", 12600.00, 6, "Mensile", 4, 0),
    (3, "Altro", "IMU-2024-778", "Comune/Tributi Locali", 870.00, 1, "Unica soluzione", 20, 0),
    (3, "Avviso Bonario", "INPS-AB-55102", "INPS", 1950.00, 6, "Mensile", -12, 0),
]


async def main() -> None:
    await ensure_indexes()
    if await db.clienti.count_documents({}) > 0:
        print("Dati già presenti, seed saltato.")
        return
    oggi = date.fromisoformat(today_iso())
    clienti = []
    for rs, cf, email, ref in CLIENTI:
        c = Cliente(ragione_sociale=rs, codice_fiscale_piva=cf, email=email, referente_studio=ref, note="Cliente demo")
        clienti.append(c)
        await db.clienti.insert_one(c.model_dump())
    for ci, tipo, num, ente, imp, n, cad, off, pagate in PRATICHE:
        piano = genera_piano(oggi + timedelta(days=off), imp, n, cad)
        p = Pratica(cliente_id=clienti[ci].id, tipo_atto=tipo, numero_atto=num, ente=ente,
                    data_notifica=(oggi + timedelta(days=off - 30)).isoformat(), importo_totale=imp,
                    numero_rate=len(piano), cadenza_rate=cad, note="Pratica demo")
        await db.pratiche.insert_one(p.model_dump())
        for r in piano:
            s = Scadenza(pratica_id=p.id, numero_rata=r["numero_rata"],
                         data_scadenza_effettiva=r["data_scadenza_effettiva"], importo_rata=r["importo_rata"])
            if r["numero_rata"] <= pagate:
                s.stato = "Pagata"
                s.data_pagamento = r["data_scadenza_effettiva"]
                s.note_pagamento = "F24 pagato"
            await db.scadenze.insert_one(s.model_dump())
    print(f"Seed completato: {len(CLIENTI)} clienti, {len(PRATICHE)} pratiche.")


if __name__ == "__main__":
    asyncio.run(main())
