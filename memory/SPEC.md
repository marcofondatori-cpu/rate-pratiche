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

## Seed (backend/seed.py, idempotente)
4 clienti demo (Rossi Costruzioni S.r.l., Bianchi Mario, Trattoria Da Luigi S.n.c., Verdi Anna), 6 pratiche con date relative a oggi (rate pagate, in ritardo, entro 7 giorni, future). Referenti: "Marco Fondatori", "Giulia Neri".
