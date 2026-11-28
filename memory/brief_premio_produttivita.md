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

## Indicatori di produttività proposti (da ricavi, vendite e ore lavorate)
Ogni indicatore si calcola per società, per reparto/punto vendita e per periodo, e si confronta con lo stesso periodo dell'anno precedente: l'incremento è ciò che rende misurabile e verificabile il risultato per la tassazione agevolata.

| # | Indicatore | Formula | Archivi | Livello | Uso consigliato |
|---|---|---|---|---|---|
| 1 | **Vendite per ora lavorata** | vendite nette ÷ ore lavorate | vendite, orari | società / reparto | indicatore principale di produttività |
| 2 | Ricavi per dipendente equivalente | ricavi netti ÷ dipendenti a tempo pieno equivalenti (ore lavorate ÷ ore contrattuali piene) | ricavi, orari, dipendenti | società | crescita dimensionale a parità di personale |
| 3 | Margine lordo per ora lavorata | (ricavi − costo del venduto) ÷ ore lavorate | ricavi, orari | società / reparto | premia redditività, non solo volume |
| 4 | Crescita dei ricavi | (ricavi periodo − ricavi anno precedente) ÷ ricavi anno precedente | ricavi | società | obiettivo di gruppo semplice e verificabile |
| 5 | Scontrino medio | vendite nette ÷ numero di scontrini | vendite | punto vendita | qualità della vendita e vendita aggiuntiva |
| 6 | Scontrini per ora lavorata | numero di scontrini ÷ ore lavorate | vendite, orari | punto vendita / turno | efficienza del servizio |
| 7 | Incidenza dello straordinario | ore di straordinario ÷ ore lavorate (da ridurre) | orari | società / reparto | organizzazione dei turni |
| 8 | Tasso di presenza | ore lavorate ÷ ore previste, escluse le assenze tutelate (maternità, infortunio, ferie) | orari | dipendente / reparto | correttivo individuale del premio |
| 9 | Vendite per dipendente | vendite con matricola ÷ ore lavorate del dipendente | vendite, orari | dipendente | solo se la cassa registra la matricola; da usare come quota individuale minoritaria |

### Schema di partenza suggerito (modificabile in ogni accordo)
- **Quota aziendale 70%**: vendite per ora lavorata 40% + margine lordo per ora lavorata 30% + crescita dei ricavi 30%, ciascuno con soglia minima (es. almeno +2% sull'anno precedente) e tetto (es. 120% dell'obiettivo).
- **Quota individuale 30%**: tasso di presenza (con le assenze tutelate escluse) ed eventuale valutazione del responsabile.
- Il premio di ogni dipendente si riproporziona per part-time e mesi di servizio, come indicato in "Calcolo del premio".
- Le pesature, le soglie e la scelta degli indicatori vanno decise nell'accordo aziendale e verificate con il consulente del lavoro.

## Modelli Excel di importazione
Pronti nello Scadenziario (pagina "Scegli la procedura" → tessera del premio) e in `frontend/public/modelli-premio/`: `modello_dipendenti.xlsx`, `modello_ricavi.xlsx`, `modello_orari_settimanali.xlsx`, `modello_vendite.xlsx`. Ogni file ha il foglio "Dati" con righe di ESEMPIO e il foglio "Istruzioni" con il significato di ogni colonna; il nuovo programma deve importare esattamente queste colonne. Collegamento tra i file: Società + Matricola.

## Dati reali già elaborati: Bellagio due srl
- Dai cedolini TeamSystem (PDF "STCED", 2026: da gennaio a ottobre) è stato creato `Bellagio_due_srl_dipendenti_e_costo_2026.xlsx` (scaricabile dallo Scadenziario, tessera del premio, solo dopo l'accesso): 14 dipendenti, 104 cedolini; foglio "Produttività" con costo per ora; foglio "Vendite per periodo" con vendite (dalle situazioni contabili progressive INQSIT al 31/03, 30/06, 30/09, 31/10, per differenza) per ora lavorata e incidenza del costo; contributi ditta = oneri sociali 72/15 della contabilità ripartiti per imponibile INPS (ottobre stimato perché non ancora contabilizzato).
- Fogli: "Costo per società" (riepilogo mensile: dipendenti pagati, ore retribuite, lordo, TFR, contributi ditta, costo azienda, costo per ora), "Dipendenti" (formato del modello di importazione), "Costo mensile" (una riga per dipendente e mese).
- Costo azienda = totale lordo + TFR del mese + contributi a carico ditta (INPS+INAIL) dal riepilogo contributi (da inserire: colonna gialla).
- Il nuovo programma deve importare direttamente i PDF dei cedolini TeamSystem: un cedolino per pagina, il file contiene due copie identiche (tenerne una), i cedolini lunghi proseguono su più fogli (totali sull'ultimo), la chiave del dipendente è il codice fiscale (la matricola cambia nelle riassunzioni, es. lavoratori a chiamata).

## Prima simulazione (Bellagio due, gen–ott 2026)
Indicatori: vendite per ora totali 30%, vendite negozio per ora negozio 30%, vendite totali per ora laboratorio 20%, incidenza costo personale 20%; premio pieno 1.000 € per tempo pieno, in proporzione alle ore retribuite; soglie/obiettivi di prova da sostituire con i dati 2025. Normativa 2026: imposta sostitutiva 1%, limite 5.000 €, reddito anno precedente ≤ 80.000 € (L. 199/2025) — da verificare con il consulente del lavoro.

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

## Bellagio due · aggiornamento monte premi
- Monte premi aziendale 5.000 € (erogato per intero al 100% degli obiettivi; quota aziendale max 100%), ripartito per ore valide (opzione C) tra gli aventi diritto.
- 7 indicatori: VA/ora 25%, vendite/ora 10%, vendite PV/ora 10%, vendite lab/ora 10%, margine lab/ora 15%, margine PV/ora 15%, incidenza costo personale 15%.
- Risultato gen-ott 2026: quota 34,17%, erogato 1.708,30 €.
- Regola obiettivi (aggiornata): soglia = risultato base gen-ott 2026 (da sostituire con 2025); obiettivo = base x (1+30%) (incidenza: x(1-30%)); parametro "Miglioramento degli indicatori per il monte pieno" (env PREMIO_MIGL per rigenerare con 0.50). Documenti mostrano premio con monte pieno 5.000 EUR e scenari 50/75/100%; confronto regola 30% vs 50% in foglio Obiettivi e slide 6.
- Miglioramento per indicatore (col. I foglio Simulazione): VA/ora +30%, vendite/ora (tot, PV, lab) +15%, margini lab/PV +20%, incidenza costo personale -10%. Foglio "Andamento mensile" (add_andamento.py, dopo add_scenari): scostamento mensile dalla base per indicatore, VA e margini trimestrali, quota e premio indicativo per mese. Ordine rigenerazione: add_premio, add_consuntivo, add_prospetti, add_scenari, add_andamento, make_accordo_presentazione, make_lettere.
