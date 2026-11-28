# Brief del nuovo progetto: Premio di produttività · Gruppo Valiani

> Da incollare come primo messaggio in un NUOVO progetto Emergent. È un programma separato dallo Scadenziario rate fiscali, con un accesso e utenti suoi.

## Obiettivo
Applicazione web in italiano per lo studio Atena Consulting srl che gestisce il premio di produttività (premio di risultato) del personale delle società del Gruppo Valiani: definizione dell'accordo e degli obiettivi, raccolta dei dati, calcolo del premio per dipendente, scelta denaro/welfare, prospetti, file per le paghe e verbale in PDF.
Dimensione di partenza: 3 società attive, 2 in arrivo (numero dipendenti da confermare).

### Società del gruppo
| Società | Stato | P.IVA | Dipendenti | CCNL |
|---|---|---|---|---|
| Bellagio srl | attiva | | | |
| Pasticciando srl | attiva | | | |
| Bellagio due srl | attiva | | | |
| Bellagio tre srl | in arrivo | | | |
| Bellagio quattro srl | in arrivo | | | |

Le società devono poter essere aggiunte dall'amministratore in qualsiasi momento (Bellagio tre e quattro si aggiungeranno dopo), senza modifiche al programma.

### Archivi (database) da creare, separati per società
1. **Dipendenti per società**: anagrafica di ogni dipendente legata alla sua società (vedi "Dati principali").
2. **Ricavi dettagliati per società**: ricavi per periodo (mese), per voce/categoria e per punto vendita o reparto; base per gli obiettivi aziendali (fatturato, margine, crescita sul periodo precedente). Importazione da Excel/CSV.
3. **Orari settimanali per dipendente**: per ogni settimana, ore previste e ore lavorate, straordinari, assenze per tipo; base per part-time, presenze e produttività per ora lavorata. Importazione da Excel/CSV.
4. **Dettaglio analitico delle vendite**: singole vendite o righe di vendita con data, società, punto vendita/reparto, prodotto o categoria, quantità, importo e, quando disponibile, il dipendente o il turno; serve per gli indicatori di produttività (vendite per ora lavorata, per dipendente, per reparto). Importazione da Excel/CSV del gestionale di cassa.

Collegamenti tra archivi: società → dipendenti → orari settimanali; società → ricavi; società → vendite (eventualmente → dipendente). Gli indicatori del premio si calcolano da questi archivi.

## Accessi (login separato, email e password, niente registrazione libera)
- **Studio (amministratore e collaboratori)**: vede tutte le società, configura accordi, obiettivi, parametri fiscali, calcola, approva, esporta.
- **Responsabile di società**: vede solo la propria società (o il proprio reparto); inserisce risultati degli obiettivi, valutazioni individuali, presenze/assenze; non vede le altre società né i parametri dello studio.
- L'amministratore invita gli utenti via email e assegna il ruolo e la società.
- Registro attività: chi ha inserito o modificato cosa, con data e ora.

## Dati principali
- **Società del gruppo**: ragione sociale, P.IVA, sede, CCNL applicato.
- **Dipendenti**: nome, codice fiscale, matricola, società, reparto, qualifica, data assunzione/cessazione, tipo contratto, percentuale part-time, reddito da lavoro dipendente dell'anno precedente (per il requisito della tassazione agevolata). Importazione da Excel.
- **Accordo / periodo di maturazione**: anno o periodo, società coinvolte, importo massimo per dipendente o monte premi, data dell'accordo, stato (bozza, deposito effettuato, chiuso).
- **Obiettivi aziendali**: indicatore (es. fatturato, margine, produttività per ora lavorata, riduzione scarti), valore di partenza del periodo precedente, valore obiettivo, soglia minima, peso %, risultato raggiunto. Possono essere di società o di reparto.
- **Obiettivi individuali**: punteggio o valutazione per dipendente (scala configurabile), peso %.
- **Presenze**: giorni/ore lavorate e assenze per tipo nel periodo; regole configurabili su quali assenze riducono il premio (es. malattia sì, maternità e infortunio no).

## Calcolo del premio (regole configurabili per accordo)
1. Per ogni obiettivo aziendale: percentuale di raggiungimento (sotto soglia = 0, eventuale proporzione lineare tra soglia e obiettivo, tetto massimo).
2. Quota aziendale = somma pesata degli obiettivi aziendali.
3. Quota individuale = valutazione del dipendente × peso.
4. Riproporzionamento per part-time e per i mesi di servizio nel periodo (assunti o cessati in corso d'anno).
5. Riduzione per assenze secondo le regole dell'accordo.
6. Premio lordo per dipendente, con il dettaglio di ogni passaggio visibile nel prospetto.
7. Verifica dei requisiti della tassazione agevolata: incremento misurabile e verificabile degli indicatori rispetto al periodo precedente, reddito dell'anno precedente entro il limite, importo entro il tetto annuo. **Aliquota dell'imposta sostitutiva, tetto annuo e limite di reddito vanno impostati come parametri modificabili per anno e verificati con la normativa vigente.**
8. Netto stimato in denaro (imposta sostitutiva e contributi) e valore in caso di conversione in welfare (esente nei limiti di legge).

## Scelta denaro o welfare
- Per ogni dipendente si registra la scelta (tutto denaro, tutto welfare, oppure una parte), con la data e chi l'ha inserita; in un secondo momento si potrà dare accesso anche ai dipendenti.
- Riepilogo per società: totale in denaro, totale welfare, risparmio stimato.

## Cosa produce
- **Prospetto per dipendente in PDF**: obiettivi e risultati, passaggi del calcolo, lordo, netto stimato, scelta welfare.
- **File per le paghe in Excel**: matricola, codice fiscale, società, importo in denaro, importo welfare, voce paga e mese di erogazione.
- **Verbale/accordo in PDF**: società, periodo, obiettivi e criteri, risultati raggiunti, riepilogo dei premi; con il logo dello studio.
- Riepiloghi per società e per gruppo: monte premi, media per dipendente, percentuale di obiettivi raggiunti.
- Promemoria delle scadenze (es. deposito dell'accordo, inserimento dei dati da parte dei responsabili, mese di erogazione).

## Flusso tipico
Bozza dell'accordo → obiettivi e parametri → i responsabili inseriscono risultati, valutazioni e presenze → lo studio controlla e calcola → approvazione → scelta denaro/welfare → export paghe + prospetti + verbale → periodo chiuso, non più modificabile.

## Note per lo sviluppo
- Interfaccia in italiano, importi in euro con due decimali, date gg/mm/aaaa.
- Dati di esempio con 2 società e 10 dipendenti per provare il flusso, chiaramente marcati come esempio.
- Il programma sarà pubblicato su un sottodominio (es. premi.studioatenaconsulting.it); lo Scadenziario ha già la tessera "Premio di produttività" che punterà a quell'indirizzo.
