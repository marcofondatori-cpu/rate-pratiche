# Scadenziario Studio — SPEC

App per studio commercialista: scadenziario rate di atti fiscali (avvisi bonari, cartelle, rottamazioni, accertamenti).
UI in italiano. Stack: FastAPI + MongoDB + React (Vite) + Emergent-managed Clerk (email + password).

## Accesso / ruoli
- Login Clerk (`/sign-in`, `/sign-up`). Chiunque può registrarsi ma parte con ruolo `in_attesa` → vede solo la schermata "Accesso in attesa di approvazione"; tutte le API dati rispondono 403.
- `ADMIN_EMAIL` (backend/.env) = marco.fondatori@gmail.com → admin automatico alla prima registrazione (email verificata).
- Ruoli (codice, lib/auth.py): `admin` > `collaboratore` > `in_attesa`. Dati dello studio condivisi tra admin e collaboratori (`require_staff`). Pagina `/utenti` solo admin (GET /api/users, PATCH /api/users/{id}/role; almeno un admin sempre).
- Frontend invia `Authorization: Bearer <Clerk getToken()>` tramite lib/api.ts (setTokenGetter in AppShell).

## Dati (Mongo, id uuid string, date ISO "YYYY-MM-DD")
- clienti: id, ragione_sociale*, codice_fiscale_piva*, email, referente_studio, note, created_at
- pratiche: id, cliente_id, tipo_atto, numero_atto*, ente, data_notifica, importo_totale, numero_rate, cadenza_rate, stato_pratica, note, created_at
- scadenze: id, pratica_id, numero_rata, data_scadenza_effettiva, importo_rata, stato (salvato "Da pagare"/"Pagata"; "In ritardo" calcolato in lettura se non pagata e data < oggi), data_pagamento, note_pagamento
- users: user_id (Clerk), email, name, role, env

## Logica rate (lib/rate.py)
- Rata i = prima scadenza + i×(1 mese Mensile | 3 mesi Trimestrale), sempre dalla data originale; Unica soluzione = 1 rata.
- Sabato/domenica/festività fisse (1/1, 6/1, 25/4, 1/5, 2/6, 15/8, 1/11, 8/12, 25/12, 26/12) → primo giorno feriale successivo.
- Importo = totale/n arrotondato a 2 decimali, l'ultima rata assorbe il resto.
- Pratica diventa "Completata" quando tutte le rate sono pagate (non tocca "Decaduta").
- "Oggi" = server, APP_TZ=Europe/Rome.

## Schermate
- `/` Scadenziario: KPI (7 giorni, mese corrente, rate in ritardo), filtri (cliente, tipo atto, stato, referente, dal/al), tabella con badge (pagata/entro_7_giorni/in_ritardo/futura), "Segna come pagata" (modale data+note), "Annulla", "Esporta Excel" (GET /api/scadenze/export con filtri, .xlsx).
- `/clienti` ricerca nome/CF, nuovo cliente; `/clienti/:id` scheda, modifica, pratiche (cambio stato), storico rate.
- `/pratiche/nuova` wizard 3 step: cliente (esistente o nuovo al volo) → dati atto → anteprima piano (POST /api/pratiche/anteprima) → salva (POST /api/pratiche).

## Importazione documenti con AI (routers/documenti.py, lib/estrazione.py)
- `/pratiche/nuova` → riquadro "Importa da documento" (PDF, JPG, PNG, WEBP, HEIC; max 15 MB).
- POST /api/documenti/importa (multipart `file`): salva il file in GridFS (bucket `documenti`, filename = documento id) + metadati in `documenti`; Gemini (gemini-3.1-pro-preview, riserva gemini-2.5-flash, EMERGENT_LLM_KEY) estrae cliente + pratica in JSON. Non crea nulla: restituisce i dati, il cliente esistente (stesso CF) e un'eventuale pratica duplicata (stesso numero_atto).
- Revisione obbligatoria: il wizard viene precompilato, l'utente controlla i 3 step e salva. Il piano rate viene SEMPRE ricalcolato con la regola dell'app (non si usano le date dell'atto). Se manca la prima scadenza: notifica + 30 gg (cartella + 60 gg), con avviso.
- POST /api/pratiche accetta `documento_id` → collega il file alla pratica. Scheda cliente: elenco documenti per pratica, apertura in una nuova scheda (GET /api/documenti/{id}/file), "Allega" (POST /api/pratiche/{id}/documenti).
- Errori: 415 formato non supportato, 413 troppo grande, 502 lettura AI fallita.

## Importazione multipla e confronto piano
- `/pratiche/importa` (ImportaCoda): fino a 20 file, letti 2 alla volta; lista con stato (in coda / lettura / da rivedere / errore / salvato / saltato); revisione una per volta con lo stesso PraticaWizard (components/PraticaWizard.tsx), pulsante "Salta". Se il CF coincide con un cliente già in archivio (anche creato da un atto precedente della coda) compare "Usa il cliente esistente".
- Estrazione AI include `piano_documento` (rate scritte nell'atto). Nell'anteprima: colonne "Nell'atto: data/importo", celle rosse dove differiscono (data_diff/importo_diff), righe extra se l'atto ha più rate. Il piano salvato resta quello ricalcolato.

## Promemoria email (Emergent managed Resend)
- `.emergent/crons.yml`: `promemoria-rate`, ogni giorno 08:00 Europe/Rome → POST /api/cron/promemoria (Bearer WEBHOOK_CRON_SECRET, 401 se errato, 400 body non valido, 202 subito; idempotenza 1 invio/giorno in `cron_runs` key `promemoria-YYYY-MM-DD`).
- `/referenti` (admin): nome referente (da clienti.referente_studio) + email (collection `referenti`, PUT /api/referenti admin-only). GET /api/referenti (staff).
- Ogni referente con email: rate non pagate dei suoi clienti in ritardo + in scadenza entro 7 giorni (inviata anche se vuota). Ogni admin (users role admin, env corrente): riepilogo di tutto lo studio con colonna referente e lista referenti senza email.
- POST /api/promemoria/prova (admin): invia il riepilogo solo all'admin che clicca. GET /api/promemoria/ultimo: esito ultimo invio automatico (`promemoria_log`).
- Env: EMERGENT_EMAIL_KEY, EMAIL_FROM_NAME="Scadenziario Studio". Errore 402 insufficient_credits gestito come "invio sospeso".

## Login in italiano
- ClerkAuthProvider: `localization` = itIT (@clerk/localizations 4.28.0) + titoli combinati tradotti a mano.

## Interessi di dilazione e fine trimestre (fix segnalato dall'utente: piani diversi dall'AdE)
- PianoIn: `a_fine_trimestre` (rate successive alla prima all'ultimo giorno di ogni trimestre solare, poi slittamento festivi), `tasso_interessi` (% annuo), `decorrenza_interessi`. Interessi solo dalla 2ª rata: quota_capitale × tasso × giorni(decorrenza→scadenza effettiva)/365, arrotondati al centesimo; importo_rata = capitale + interessi. Scadenza ha quota_capitale + interessi; Pratica ha totale_interessi.
- Avviso Bonario (wizard e AI): trimestrale, fine trimestre, 3,5%, decorrenza = 1° giorno del 2° mese dopo la data di elaborazione/notifica. Esempio reale (piano AdE): elaborazione 20/07/2026, 1ª rata 23/10/2026 (745,81) → 2ª 01/02/2027 interessi 10,94 €, 4ª 20/08/2027.
- Confronto con piano AdE su pratica esistente: scheda cliente → "Confronta con il piano dell'Agenzia" (POST /api/pratiche/{id}/confronta, file allegato alla pratica) → dialog con differenze; "Usa il piano dell'Agenzia" (PUT /api/pratiche/{id}/piano) sostituisce le rate non pagate (le pagate restano; rate non pagate oltre l'ultima del piano AdE vengono rimosse).

## Regola AdE avvisi bonari (verificata su 3 piani ufficiali "Determinazione dei versamenti rateali", 60/60 rate identiche)
- a_fine_trimestre=True + Trimestrale ⇒ modalità AdE: rata i (i≥1) = ultimo giorno del mese (mese prima rata + 3·i), NON fine trimestre solare.
- Quota capitale = totale/n troncata al centesimo; il resto va sulla PRIMA rata.
- Interessi = capitale × tasso × giorni/365 con giorni = (scadenza teorica − decorrenza) + 1, arrotondati al centesimo.
- Scadenza effettiva: slittamento weekend/festivi (incluso Lunedì dell'Angelo) + proroga versamenti 1–20 agosto al 20 agosto.
- Test di riferimento: /tmp/ade/check.py (fuori repo), backend/tests/test_tscheck_avviso_bonario_interessi.py.

## Tassi predefiniti e prima scadenza (lib/rate.py)
- TASSI_DEFAULT (mirror TS in lib/types.ts): Avviso Bonario 3,5% · Cartella Esattoriale 4,5% (ADER art. 19, mensile) · Rottamazione 3% dal 01/08/2026 (quinquies). Applicati scegliendo il tipo nel wizard e nell'estrazione AI se l'atto non indica il tasso; sempre modificabili.
- Avviso bonario: prima scadenza = 60 giorni dalla notifica senza contare 1/8–4/9, poi primo giorno feriale (prima_scadenza_avviso_bonario). GET /api/pratiche/prima-scadenza?data_notifica= → {data_nominale, data_effettiva}. Wizard la compila da solo se vuota (o se era già automatica) + link "Usa questa data". L'AI non stima più la data: la calcola l'app.
- Cadenza "Bimestrale" (2 mesi). Se la prima rata è a fine mese, tutte le rate restano a fine mese (31/07 → 30/09 → 30/11 → 31/01…). Rottamazione nel wizard: Bimestrale, prima rata 31/07/2026 se vuota, 3% dal 01/08/2026 (54 rate → ultima 31/05/2035).
- Cartella Esattoriale con ente INPS → 4,65% (TASSO_CARTELLE_INPS), altrimenti 4,5%.
- Avviso bonario: casella "Ricevuto tramite lo studio" (Pratica.tramite_studio) → 30 giorni invece di 60; GET /api/pratiche/prima-scadenza?data_notifica=&tramite_studio=true → {giorni, data_nominale, data_effettiva}. L'AI imposta tramite_studio se l'atto è stato inviato all'intermediario.
- 28/11/2026: pratiche BELLAGIO SRL cancellate su richiesta (l'utente le reimporta con il piano AdE). Archivio di nuovo vuoto.

## Registrazione rate pagate (anche pregresse)
- Scheda cliente → card pratica → "Registra rate pagate" (components/RegistraPagamenti.tsx): elenco rate non pagate, preselezionate quelle scadute, data pagamento = data scadenza (modificabile), clic sul numero = seleziona fino a quella rata, nota unica.
- POST /api/pratiche/{id}/pagamenti {pagamenti:[{scadenza_id, data_pagamento, note_pagamento}]} → {aggiornate, stato_pratica}; 404 pratica, 422 rata di altra pratica.
- Dopo ogni pagamento la decadenza viene rivalutata: una pratica Decaduta in automatico torna Attiva (o Completata) se non supera più il limite.

## Clienti senza doppioni (fix segnalato dall'utente)
- POST /api/clienti: 409 se esiste già un cliente con lo stesso CF/P.IVA (confronto senza spazi, maiuscole). CF salvato normalizzato.
- POST /api/clienti/trova-o-crea: restituisce il cliente esistente con quel CF oppure lo crea. Usato dal wizard/importazione (anche coda multipla) → più atti dello stesso contribuente = un solo cliente.
- 28/11/2026: i 3 doppioni BELLAGIO SRL (CF 01606730479) uniti nel cliente più vecchio (e7f163db…): 6 pratiche e documenti spostati.

## Riepilogo cliente e PDF
- Scheda cliente: 4 riquadri (totale piani, già versato + barra, resta da pagare + prossima rata, rate scadute non pagate).
- GET /api/clienti/{id}/piano.pdf[?pratica_id=][&solo_da_pagare=true] (reportlab, routers/stampa.py): intestazione logo o nome studio, per pratica totali + tabella rate (pagate in verde con data, scadute in rosso). Pulsanti: "PDF di tutte le pratiche", "PDF solo rate da pagare" (scheda cliente), "Scarica piano PDF" (card pratica).
- Logo: collection `impostazioni` key "logo"; GET /api/studio/logo-info, GET /api/studio/logo (staff), POST/DELETE /api/studio/logo (admin, PNG/JPG ≤2 MB, 415/413). UI: pagina Collaboratori → "Logo per i PDF".

## Cartelle comprese (piani ADER)
- Pratica.cartelle: [{numero, importo, anno}] — estratte dall'AI dal piano di rateizzazione ADER (campo "cartelle") e modificabili nella card pratica (PUT /api/pratiche/{id}/cartelle). Card mostra elenco + totale per le Cartelle Esattoriali.

## Piano ufficiale dal documento (accoglimento ADER)
- PraticaIn.piano_ufficiale: [RataAtto] → POST /api/pratiche salva le rate ESATTE del documento (date/importi/capitale/interessi) invece del ricalcolo; Pratica.piano_da_agenzia=true. 422 se manca data o importo.
- Wizard step 3: se l'AI ha letto un piano completo (>1 rata con data+importo) compare la casella "Usa il piano scritto nel documento (N rate)", spuntata di default; togliendola si vede il ricalcolo dell'app.
- Prompt AI: accoglimento ADER = una pratica, numero_atto = identificativo istanza, importo_totale = importo complessivo rateizzato, cartelle = documenti elencati. Verificato su Accoglimento_AR089189085 (84 rate, 2 cartelle, 70.957,52 €).

## Importazione documenti asincrona (fix errore caricamento accoglimento ADER)
- POST /api/documenti/importa → 202 ImportJob {id, stato in_corso}; lettura AI in background (collection import_jobs). GET /api/documenti/importa/{id} → stato in_corso|completato|errore, risultato = ImportazioneOut. Job "in_corso" da oltre 8 minuti → errore.
- Frontend lib/importa.ts importaDocumento(file): upload + polling ogni 2,5 s (max 9 min), usato da ImportaDocumento e ImportaCoda.
- Ripresa automatica: il file è salvato nel job (campo data, rimosso a fine lettura). Se il server si riavvia durante la lettura, il primo GET di stato trova il job non in esecuzione (_RUNNING) e la rilancia (max 3 tentativi); timeout per tentativo 6 min. Polling frontend fino a 20 min.
- Motivo: l'accoglimento ADER con 84 rate richiede ~95 s di lettura; la richiesta sincrona veniva chiusa dal proxy prima della risposta.

## Account Google dello studio (Emergent connectors)
- backend/.env: GMAIL_CONNECTION_ID (marco.fondatori@gmail.com), GCAL_CONNECTION_ID. lib/google.py: token da /connectors/v2/access-token con EMERGENT_LLM_KEY (solo in memoria), gmail_send (MIME con allegati, From "Atena Consulting srl <gmail>", Reply-To referente), sincronizza_calendario.
- Invio piano al cliente: se Gmail collegato parte dal Gmail dello studio con il PDF ALLEGATO (niente link); anteprima mostra "Da". Promemoria automatici ai clienti: dal Gmail. Digest interni referenti/admin: restano sull'email dell'app.
- Report automatico: nel cron delle 8:00 del giorno 1 → email agli admin (dal Gmail) con report_{mese chiuso}.pdf + report_{mese nuovo}.pdf; idempotente (collection report_inviati).
- Google Calendar: calendario dedicato "Rate clienti · Atena Consulting" (creato alla prima sync, id in impostazioni key gcal). Un evento di un giorno per rata: "CLIENTE · rata n/N · € importo" (rosso), pagate "✓ PAGATA · …" (verde). Rate da pagare: promemoria popup il giorno prima alle 9:00 (minutes 900); pagate senza promemoria. scadenze.gcal_event_id/gcal_hash: aggiorna solo se cambia. Sync ogni mattina col cron + pulsante "Aggiorna Google Calendar" nel Calendario (GET /api/calendario/google, POST /api/calendario/google/sincronizza 202, 409 se non collegato).

## Google Sheets
- GSHEETS_CONNECTION_ID in .env. lib/google.sincronizza_sheets: crea una volta il foglio "Rate studio · Atena Consulting" (locale it_IT, scheda "Rate", intestazione bloccata, filtro, formato €), poi a ogni sync svuota e riscrive tutte le rate (cliente, CF, referente, atto, ente, stato pratica, rata, scadenza, capitale, interessi, importo, stato, data pagamento, in ritardo).
- Schede: "Rate" (tutte), "Riepilogo clienti" (pratiche, totale piani, versato, residuo, rate scadute e importo, prossima scadenza + riga TOTALE STUDIO), "Per ente" (per ogni ente: pratiche aperte, rate da pagare, da pagare, di cui scaduto, già versato, totale piani + TOTALE), "Incassi previsti" (ultimi 12 mesi + prossimi 24: incassato per mese di pagamento, da incassare e n. rate per mese di scadenza, righe "Oltre 24 mesi" e "scadute non pagate"; grafico a colonne impilate incassato/da incassare creato una sola volta alla creazione della scheda), "Rischio decadenza" (da aggiorna_decadenze: livello, cliente, referente, atto, stato, motivo, termine, rate e importo scaduti, decaduta in automatico), una scheda "Ref. <nome>" per referente ("Ref. Senza referente" per clienti senza referente) con solo le rate dei suoi clienti. Schede mancanti create in automatico; schede di referenti senza più rate svuotate.
- Sync ogni mattina col cron delle 8:00 + pulsante "Aggiorna foglio Google" nello Scadenziario (GET /api/sheets/google, POST /api/sheets/google/sincronizza 202, 409 se non collegato). La condivisione con i collaboratori si fa da Google Sheets (Condividi): l'app non gestisce i permessi (Drive non collegato).
- Google Drive: collegamento saltato dall'utente (archivio su Drive non realizzato).

## Allegati collegati: cartelle e ricevute
- Documento.cartella_numero / Documento.scadenza_id. POST /api/pratiche/{id}/documenti accetta i campi form opzionali cartella_numero (deve essere nell'elenco cartelle della pratica, altrimenti 422) e scadenza_id (rata della pratica, altrimenti 422).
- Card pratica → Cartelle comprese: graffetta per allegare il PDF della singola cartella; il numero diventa un link che apre il PDF.
- ScadenzaRow.ricevuta_id: nelle rate pagate pulsante "Ricevuta" (carica pagoPA/F24, poi la apre).

## Situazione clienti (sintesi)
- lib/sintesi.py: per cliente, gruppi Avvisi bonari / Rateizzazioni esattoriali / Rottamazioni / Altri atti → pratiche per stato (attive, decadute, completate), residuo, rate scadute e importo scaduto; totali cliente.
- GET /api/report/clienti.pdf (A4 orizzontale, riga TOTALE STUDIO), pulsante "Situazione clienti (PDF)" nella pagina Clienti. Stessa sintesi nella scheda "Sintesi per cliente" del foglio Google.
- call_provider ritenta su 429/5xx (Google a volte risponde 503). Foglio Google creato il 28/11/2026.

## Report mensile
- GET /api/report/mensile.pdf?mese=YYYY-MM (422 se formato errato): incassi del mese (per data pagamento), rate in scadenza nel mese, tutte le rate scadute non pagate, con logo. Pulsante "Report mensile" nello Scadenziario (scelta del mese).
- Logo Atena Consulting caricato in impostazioni (key logo) il 28/11/2026.
- Importazione multipla: la coda usa lo stesso wizard, quindi la casella "Usa il piano scritto nel documento" vale anche per più accoglimenti ADER.

## Pagamenti in ritardo
- ScadenzaRow.pagata_in_ritardo = pagata con data_pagamento > data_scadenza_effettiva → etichetta "in ritardo" in tabella.
- lib/decadenza.limite_rata: termine consentito per regola (tolleranza: +gg, quinquies intermedie: scadenza; rata_successiva: 1ª/ultima +gg, altre = scadenza rata successiva; n_rate/nessuna: nessun termine). Rate pagate oltre il termine → SOLO avviso "attenzione" nel pannello decadenza/email ("verifica la decadenza"); nessun cambio di stato automatico (scelta utente).

## Invio piano al cliente via email
- Scheda cliente → "Invia al cliente via email": scelta (tutte / solo da pagare / singola pratica), anteprima destinatario (email del cliente in archivio), risposte a = email del referente del cliente (collection referenti), testo modificabile.
- GET /api/clienti/{id}/invio-anteprima, POST /api/clienti/{id}/invia-piano {pratica_id, solo_da_pagare, messaggio}. Il proxy email Emergent non supporta allegati: l'email contiene il pulsante "Scarica il piano (PDF)" → GET /api/pubblico/piano/{token} (token casuale, collection pdf_link, valido 30 giorni, nessun login). Log in invii_email. 422 se il cliente non ha email; 503 se email sospese (crediti).

## Promemoria automatici ai clienti + storico invii
- Cliente.promemoria_attivo (default false), PATCH /api/clienti/{id}/promemoria {attivo}. Casella "Promemoria automatico al cliente" nella scheda cliente.
- Nel cron delle 8:00 (lib/promemoria.promemoria_clienti): per i clienti attivi con email, rate non pagate di pratiche Attive con scadenza in (oggi, oggi+7] e senza scadenze.promemoria_cliente_at → una email per cliente (tabella rate), reply-to email del referente; poi marca promemoria_cliente_at (ogni rata ricordata una sola volta).
- Storico: collection invii_email (tipo piano|promemoria, descrizione, to, inviato_da, inviato_at). GET /api/clienti/{id}/invii → sezione "Email inviate al cliente".

## Calendario e decadenza
- `/calendario`: griglia mensile lun→dom, intensità per n. rate/giorno, punti rosso/ambra, toggle "Solo rate da pagare", clic giorno → tabella rate del giorno.
- Decadenza (lib/decadenza.py): regole per tipo atto in `regole_decadenza` (admin, `/regole`): Cartella n_rate 8 (override per pratica `soglia_decadenza`, es. 5), Avviso Bonario/Accertamento rata_successiva (7 gg prima/ultima rata), Rottamazione tolleranza 5 gg, Altro nessuna. GET /api/decadenza valuta e rende Decaduta in automatico le pratiche Attive oltre il limite (decaduta_auto_at); riportata a mano ad Attiva → decadenza_override, non ridecade. Pannello in dashboard, badge su scheda pratica, sezione nell'email delle 8:00.

## Branding
- Nome studio "Atena Consulting srl" (frontend/src/lib/studio.ts): sidebar, login, titolo pagina, mittente/intestazione email.

## Seed (backend/seed.py, idempotente)
- 28/11/2026: database di anteprima AZZERATO su richiesta dell'utente (clienti, pratiche, scadenze, documenti, referenti, log). NON rieseguire seed.py: l'utente parte da archivio vuoto. Restano users e regole_decadenza.
4 clienti demo (Rossi Costruzioni S.r.l., Bianchi Mario, Trattoria Da Luigi S.n.c., Verdi Anna), 6 pratiche con date relative a oggi (rate pagate, in ritardo, entro 7 giorni, future). Referenti: "Marco Fondatori", "Giulia Neri".

## Scheda cliente: sintesi per tipo di atto e registrazione rate ADER
- In cima alla scheda cliente, riquadro "Situazione per tipo di atto" (stessi gruppi del PDF Situazione clienti: Avvisi bonari, Rateizzazioni esattoriali, Rottamazioni, Altri atti): numero pratiche per stato, residuo da pagare, rate scadute in rosso. Calcolato lato client da /api/clienti/{id}.
- Pulsante "Registra rate ADER pagate (N)" (componente RegistraRateAder): elenca tutte le rate scadute non pagate delle pratiche con ente ADER del cliente, raggruppate per pratica, preselezionate con data pagamento = scadenza (modificabile) e nota comune; salva chiamando POST /api/pratiche/{id}/pagamenti per ogni pratica, che ricalcola stato e decadenza.
- Finestra ADER: ricevuta pagoPA/F24 facoltativa per ogni rata (caricata dopo il pagamento con POST /api/pratiche/{id}/documenti, scadenza_id). Stessa finestra sulla pagina Clienti ("Rate ADER scadute di tutti i clienti"), raggruppata per cliente/pratica, dati da GET /api/scadenze.
- Situazione del singolo cliente: GET /api/clienti/{id}/sintesi.pdf; invio al cliente con l'opzione "Situazione per tipo di atto" (InvioPianoIn.sintesi=true, anche in invio-anteprima e nel link pubblico).

## Collaboratori, registro attività, invio multiplo
- GET /api/me restituisce `referente`: nome del referente (collezione referenti) con la stessa email dell'utente. Pagina Clienti: riquadro "Segui N clienti come referente", filtro "I miei clienti / Tutti" (predefinito "I miei" per i collaboratori), righe dei propri clienti evidenziate con etichetta "tuo".
- Registro attività (collezione `attivita`, lib/attivita.py): registrati pratica creata, rata/rate pagate, pagamento annullato, ricevuta allegata, PDF cartella allegato, cambio stato pratica, con utente e data/ora. GET /api/attivita?cliente_id&utente, GET /api/attivita/utenti. Pagina /attivita (menu "Registro attività", tutti gli utenti dello studio) e sezione in fondo alla scheda cliente.
- Pagina Clienti: "Invia situazione a tutti" → elenco clienti con email e pratiche aperte, testo unico con {cliente}, invio sequenziale via POST /api/clienti/{id}/invia-piano (sintesi=true) con esito per cliente.

## Sicurezza e link PDF
- GET /api/documenti/{id}/file (staff) apre PDF di atti, cartelle e ricevute.
- CORS: solo gli origin in CORS_ORIGINS (app pubblicata + anteprima), allow_credentials=False (accesso via Bearer).
- ClienteIn.email validata (formato nome@dominio, niente a-capo), salvata in minuscolo; errore 422 con messaggio in italiano.
- Invii via link: invii_email ha id + link_token; GET /api/clienti/{id}/invii riporta link_stato (attivo/scaduto/revocato) e link_scade; POST /api/invii/{id}/revoca disattiva il link (il link pubblico risponde 404) e lo annota nel registro attività. Gli invii da Gmail hanno il PDF allegato e nessun link.

## Più studi (multi-tenant), ruoli, inviti, abbonamento (nov 2026)
- Collezione `studi` {id, nome, stato attivo|in_attesa_pagamento|sospeso, gratuito, stripe_subscription_id, abbonamento_stato}. Studio fondatore `atena` (Atena Consulting srl, gratuito): tutti i dati preesistenti migrati con studio_id="atena" (lib/db.migra_studio_fondatore all'avvio).
- lib/db.py: `db` è un proxy SEPARATO PER STUDIO (contextvar impostata da lib/auth.tenant_member): ogni find/update/delete/insert/aggregate sulle collezioni SCOPED riceve studio_id (fail-closed se non impostato). `raw_db` solo per users, studi, inviti, payment_transactions, cron_runs, GridFS. Per il collaboratore limitato il proxy filtra anche per cliente_id/pratica_id dei clienti di cui è referente (referente con la sua stessa email).
- Ruoli per studio (users.role + users.studio_id): admin, collaboratore, collaboratore_limitato, consultazione (solo GET/HEAD: le altre richieste → 403), in_attesa. require_staff = tutti i ruoli abilitati; require_studio_completo = admin/collaboratore (sync Google). Studio non attivo → 402. Titolare piattaforma: users.platform_admin (ADMIN_EMAIL) → GET /api/piattaforma/studi.
- Inviti: POST/GET /api/inviti, DELETE /api/inviti/{email} (admin). Email dal Gmail dello studio fondatore, altrimenti email automatica dell'app. Alla registrazione con email verificata uguale all'invito l'utente entra nello studio col ruolo scelto (lib/auth._accetta_invito); se già registrato senza studio entra subito.
- Nuovo studio: utente senza invito e senza studio → pagina "Attiva lo scadenziario" → POST /api/studi → POST /api/abbonamento/checkout (Stripe Checkout, abbonamento 29 €/mese IVA inclusa, lookup_key studio_mensile) → ritorno su /abbonamento?session_id=… con polling GET /api/abbonamento/stato/{id}. Webhook POST /api/stripe/webhook (firma STRIPE_WEBHOOK_SECRET): checkout completato → attivo; subscription updated/deleted → attivo/sospeso. Portale Stripe: POST /api/abbonamento/portale. Stripe in sandbox di prova (Flow A).
- Integrazioni Google (Gmail, Calendar, Sheets) e connessioni attive solo per lo studio fondatore (lib/google.*_attivo → e_fondatore()). Gli altri studi inviano email con l'email automatica dell'app; nome studio nei PDF/email = nome dello studio (lib/db.nome_studio()).
- Cron promemoria: ciclo su tutti gli studi attivi, ognuno con i propri dati.
- Pagina Clienti: avviso "N clienti senza email" con email modificabile in riga (PUT /api/clienti/{id}). Banner e menu ridotto per la sola consultazione.

## Prova gratuita, benvenuto, presentazione, rottamazione quinquies
- Nuovo studio (POST /api/studi): attivo subito in prova gratuita di 14 giorni senza carta (in_prova, prova_fino). Alla scadenza senza abbonamento, current_member lo porta a stato "prova_scaduta" → API 402 e pagina abbonamento. Checkout durante la prova: trial_end = fine prova (nessun addebito prima). Email di benvenuto con i primi passi dall'indirizzo automatico dell'app alla creazione. Banner "Prova gratuita fino al…" nell'app.
- Prezzo: 29 €/mese IVA inclusa (Stripe lookup_key studio_mensile; frontend lib/studio.ts PREZZO_*; backend routers/studi.py PREZZO_TESTO, GIORNI_PROVA).
- Pagina pubblica /presentazione (chi non è collegato viene portato qui): funzioni, prezzo, Registrati/Accedi.
- Tipo di atto "Rottamazione quinquies" (L. 199/2025): ADER, fino a 54 rate bimestrali dal 31/07/2026, 3% dal 01/08/2026, rata minima 100 €, decadenza con tolleranza solo su prima e ultima rata; l'estrazione AI riconosce la "Comunicazione delle somme dovute" con il prospetto ufficiale delle rate. "Rottamazione" resta per ter/quater. Nella sintesi entrambe finiscono in "Rottamazioni".
- CORS_ORIGINS include https://studioatenaconsulting.it (dominio di produzione).
- lib/avvisi.py: avvisi_fine_prova(oggi) nel giro giornaliero delle 08:00 (routers/promemoria._run_daily): email agli admin degli studi in prova che scade entro 3 giorni, una sola volta (studi.avviso_fine_prova_at), con pulsante verso {app_url dello studio}/abbonamento. notifica_titolare(evento) → email ad ADMIN_EMAIL quando uno studio si registra, si abbona (prima attivazione), disdice o viene sospeso (webhook Stripe).
- Finestra "Registra rate ADER pagate": filtro "Solo rottamazione quinquies" quando ci sono rate quinquies scadute.
- Presentazione: sezione "Domande frequenti" (prova, fine prova, addebito, riservatezza dati, ruoli, disdetta, atti importabili).
- Riepilogo mensile al titolare: cron `riepilogo-abbonati` (.emergent/crons.yml, "0 7 1 * *" UTC) → POST /api/cron/riepilogo-mensile (bearer WEBHOOK_CRON_SECRET, idempotente per mese in cron_runs) → lib/avvisi.riepilogo_mensile: abbonati, in prova, bloccati, nuovi studi del mese, incassi del mese precedente da Stripe (fatture pagate).
- Codici sconto (titolare): GET/POST /api/piattaforma/codici, POST /api/piattaforma/codici/{id}/disattiva → coupon Stripe percentuale per 12 mesi + promotion code (metadata managed_by=scadenziario); Checkout con allow_promotion_codes. UI nella pagina "Studi abbonati".
- Presentazione: sezione "Come funziona" con dimostrazione animata in 4 passi (components/DemoImportazione.tsx, keyframes demo-drop/demo-bar in index.css).
- Confronto quinquies BELLAGIO SRL (AT - 08990202600724153101): pratica salvata col piano ufficiale (54 rate, 42.561,18 €). Il ricalcolo interno dà 42.758,48 €: l'ADER usa rata costante (787,17 €, ultima 841,17 €) e non sposta le scadenze festive al primo giorno feriale; il calcolatore interno usa quota capitale costante + interessi e sposta le date.
- Calcolo quinquies (lib/rate._piano_rata_costante, PianoIn.rata_costante, forzato lato server per tipo "Rottamazione quinquies"): rata costante R, quota capitale = R/(1+tasso·giorni/365) dalla decorrenza, scadenze sempre a fine mese senza spostamento festivo, ultima rata assorbe gli arrotondamenti. Su BELLAGIO SRL: rata 788,03 € vs ufficiale 787,17 €, totale 42.553,54 € vs 42.561,18 €, date identiche. Le pratiche già salvate non vengono ricalcolate.
- Link sconto diretto: /sign-up?codice=XYZ (o /presentazione?codice=XYZ) salva il codice in localStorage (lib/studio.salvaCodiceDaUrl); il checkout invia CheckoutIn.codice → promotion code Stripe applicato (discounts), altrimenti allow_promotion_codes. "Copia link di registrazione" accanto a ogni codice attivo.
- GET /api/piattaforma/andamento (titolare): ultimi 12 mesi nuovi studi, pagamenti e incassi (fatture Stripe pagate) → grafico in "Studi abbonati" (components/GraficoAbbonati.tsx, recharts).

## Procedure (portale) e Premio di produttività Gruppo Valiani
- Scelta: app SEPARATE su sottodomini. Il Premio di produttività sarà un'altra app Emergent (da creare in un nuovo progetto) pubblicata ad es. su premi.studioatenaconsulting.it, con login e utenti propri.
- In questa app: pagina "Scegli la procedura" (pages/Procedure.tsx) mostrata al posto della dashboard dopo l'accesso (una volta per sessione, sessionStorage "procedura-scelta") e voce di menu "Procedure", solo per chi vede il premio. Tessere: Scadenziario (entra) e Premio (link a PREMIO_URL; se la variabile non è impostata → "In preparazione").
- Tessera Scadenziario con anteprima (solo ruoli staff): rate nei prossimi 7 giorni + importo (GET /api/scadenze/riepilogo) e pratiche a rischio decadenza (livello "attenzione" da GET /api/decadenza) + rate in ritardo. Le anteprime sono cliccabili: "Prossimi 7 giorni" → `/?stato=Da pagare&dal=oggi&al=oggi+7` (Dashboard legge dal/al/stato dall'indirizzo come filtri iniziali e scorre alla tabella); "A rischio" → `/?vista=rischio` (pannello decadenze solo livello "attenzione", scorre al pannello); "Rate scadute non pagate" → `/?stato=In ritardo`.
- Prima videata pubblica (non loggati): /benvenuto (pages/Benvenuto.tsx) con le due procedure SENZA dati, nomi società o modelli; AppShell signed-out → /benvenuto. "Scadenziario" → /sign-in (imposta sessionStorage così dopo l'accesso va dritto allo scadenziario); link a /presentazione per gli altri studi. I dati (anteprime) solo nella pagina Procedure dopo l'accesso.
- Nella pagina di scelta (prima scelta su "/" o /procedure) il menu laterale è vuoto (AppShell `scelta`), sottotitolo "Scelta della procedura"; dopo "Entra" torna il menu completo con la voce "Procedure".
- Tessera premio: società del gruppo (Bellagio srl, Pasticciando srl, Bellagio due srl attive; Bellagio tre/quattro in arrivo) e link ai modelli Excel in frontend/public/modelli-premio/ (dipendenti, ricavi, orari settimanali, vendite).
- Dati elaborati riservati del premio: backend/premio_dati/*.xlsx (es. Bellagio_due_srl_dipendenti_e_costo_2026.xlsx, generato da parse_cedolini.py + build_excel.py dai cedolini TeamSystem STCED e da contabilita_bellagio_due_2026.json = conti 58/64/72 estratti dalle situazioni contabili INQSIT; poi add_analisi.py aggiunge Fatture emesse (fatture_bellagio_due_2026.json da parse_fatture.py), Vendite mensili, Analisi 3° trimestre e Grafici. Rigenerare: build_excel.py <cedolini...> && add_analisi.py && add_premio.py && add_sg.py && add_indicatori.py && add_consuntivo.py && add_prospetti.py && make_accordo_presentazione.py && make_lettere.py (lettere personalizzate ai dipendenti con modulo di scelta denaro/welfare; bozza accordo PDF + presentazione PDF al gruppo; add_consuntivo = costo consuntivo TeamSystem RATEIM da parse_rateim.py → rateim_bellagio_due_2026.json, fogli "Consuntivo personale", "Scritture da fare", "Assenze per dipendente"; simulazione su ore lavorate e costo a consuntivo (parametro Base C/Lavorate/Retribuite, default C con franchigia malattia 40 ore; assenze per tipo da parse_assenze.py → assenze_bellagio_due_2026.json); add_indicatori = fatture di acquisto da parse_acquisti.py → acquisti_bellagio_due_2026.json, confronto con contabilita_completa_bellagio_due_2026.json, fogli "Acquisti e contabilità", "Consulenze da verificare", "Indicatori economici" con valore aggiunto per ora e correzione rimanenze (celle gialle); simulazione premio con 5 indicatori (VA per ora 30%); add_sg = foglio "Senza glutine"; add_prospetti = PDF prospetti premio per dipendente + zip singoli; endpoint /api/premio/file serve .xlsx/.pdf/.zip; incassi mensili di cassa: incassi_bellagio_due_2026.json da parse_incassi.py, IVA 10% scorporata) — add_premio aggiunge "Laboratorio e negozio" e "Simulazione premio" con parametri gialli modificabili). GET /api/premio/file (lista) e /api/premio/file/{nome} (download) solo per chi vede il premio (_vede_premio); link "Dati elaborati (riservati)" nella tessera premio dopo l'accesso. Mai in frontend/public (contengono CF e retribuzioni).
- Riepilogo del lunedì: cron `riepilogo-settimanale` (lun 7:30 Europe/Rome) → POST /api/cron/settimanale (bearer WEBHOOK_CRON_SECRET, idempotente per giorno) → lib.promemoria.riepilogo_settimanale per ogni studio attivo: agli admin rate della settimana, rate in ritardo, pratiche a rischio. Prova manuale: POST /api/promemoria/settimanale/prova (admin, solo a sé), pulsante "Prova il riepilogo del lunedì" in Referenti.
- Visibilità: solo studio fondatore; admin sempre; altri utenti se users.premio=true, impostato dall'admin in Collaboratori (colonna "Premio produttività", PATCH /api/users/{id}/procedure). Me.premio, Me.link_premio.
- Il controllo vero degli accessi al premio starà nell'app separata; qui la tessera è solo un collegamento.
- Reparti premio Bellagio due (indicati dall'azienda): Laboratorio = Gori, Barricati, Capecchi, Hartan; tutti gli altri = punto vendita (PV). Vendite lab = fatture infragruppo (conti 58/05/504-507) + corrispettivi senza glutine (incassi di cassa, netto IVA 10%); vendite PV = corrispettivi − senza glutine + merci c/vendite. Costo lab = materie prime 66/05; costo PV = merci c/acquisti 66/25; 66/20 e 66/30 comuni. Logica in add_premio.py (LAB, GF, MARG).

## Sicurezza (aggiornamento)
- Sessione Clerk: verificati firma, scadenza, issuer (istanza dalla publishable key o relay /api/__clerk su un dominio dell app) e azp (domini in CORS_ORIGINS / host della richiesta).
- Cookie __session accettato solo per GET/HEAD/OPTIONS; modifiche e upload richiedono Authorization Bearer.
- GET /api/documenti/importa/{job_id}: il collaboratore limitato vede solo i job con creato_da = sua email.
- GET /api/premio/societa: elenco società Valiani solo per chi vede il premio (403 altrimenti); non più nel bundle frontend.
- Registro area premio: collezione premio_registro (primo_accesso, download con file); premio_accessi (una riga per utente). Primo accesso = prima chiamata a GET /api/premio/file, email a ADMIN_EMAIL. GET /api/premio/registro solo admin studio fondatore; pulsante "Registro accessi e download" nella tessera premio.

## Esportazione Excel
- Pagina /esporta (menu "Esporta in Excel", staff). GET /api/esporta/scadenziario -> xlsx con fogli Riepilogo, Clienti, Avvisi bonari, Cartelle esattoriali, Rottamazioni, Altri atti, Piani rateali, Rate, Pagamenti, Collegamenti (cartelle comprese in un atto e altri atti con lo stesso numero). Filtro studio/referente automatico via db.
