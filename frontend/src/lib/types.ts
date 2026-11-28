// Hand-written mirrors of backend/models/schemas.py — keep in sync.
export type TipoAtto = "Avviso Bonario" | "Cartella Esattoriale" | "Rottamazione" | "Rottamazione quinquies" | "Avviso di Accertamento" | "Altro";
export type Ente = "Agenzia delle Entrate" | "ADER" | "INPS" | "Comune/Tributi Locali" | "Altro";
export type Cadenza = "Unica soluzione" | "Mensile" | "Bimestrale" | "Trimestrale";
export type StatoPratica = "Attiva" | "Completata" | "Decaduta";
export type StatoScadenza = "Da pagare" | "Pagata" | "In ritardo";
export type Badge = "pagata" | "entro_7_giorni" | "in_ritardo" | "futura";

export const TIPI_ATTO: TipoAtto[] = ["Avviso Bonario", "Cartella Esattoriale", "Rottamazione", "Rottamazione quinquies", "Avviso di Accertamento", "Altro"];
export const ENTI: Ente[] = ["Agenzia delle Entrate", "ADER", "INPS", "Comune/Tributi Locali", "Altro"];
export const CADENZE: Cadenza[] = ["Unica soluzione", "Mensile", "Bimestrale", "Trimestrale"];
export const STATI_PRATICA: StatoPratica[] = ["Attiva", "Completata", "Decaduta"];
export const STATI_SCADENZA: StatoScadenza[] = ["Da pagare", "Pagata", "In ritardo"];

export interface ClienteIn {
  ragione_sociale: string;
  codice_fiscale_piva: string;
  email: string | null;
  referente_studio: string | null;
  note: string | null;
}

export interface Cliente extends ClienteIn {
  id: string;
  promemoria_attivo: boolean;
  created_at: string;
}

export interface ClienteListItem extends Cliente {
  pratiche_attive: number;
  rate_da_pagare: number;
}

export interface PianoIn {
  data_prima_scadenza: string;
  importo_totale: number;
  numero_rate: number;
  cadenza_rate: Cadenza;
  a_fine_trimestre: boolean;
  tasso_interessi: number;
  decorrenza_interessi: string | null;
  rata_minima: number;
  rata_costante: boolean;
}

export interface RataAnteprima {
  numero_rata: number;
  data_scadenza_nominale: string;
  data_scadenza_effettiva: string;
  slittata: boolean;
  quota_capitale: number;
  interessi: number;
  importo_rata: number;
}

export interface PraticaIn extends PianoIn {
  cliente_id: string;
  tipo_atto: TipoAtto;
  numero_atto: string;
  ente: Ente;
  data_notifica: string | null;
  stato_pratica: StatoPratica;
  note: string | null;
  documento_id: string | null;
  tramite_studio: boolean;
  cartelle: CartellaItem[];
  piano_ufficiale: RataAtto[] | null;
}

export interface Pratica {
  id: string;
  cliente_id: string;
  tipo_atto: TipoAtto;
  numero_atto: string;
  ente: Ente;
  data_notifica: string | null;
  importo_totale: number;
  numero_rate: number;
  cadenza_rate: Cadenza;
  a_fine_trimestre: boolean;
  tasso_interessi: number;
  decorrenza_interessi: string | null;
  tramite_studio: boolean;
  cartelle: CartellaItem[];
  piano_da_agenzia: boolean;
  totale_interessi: number;
  stato_pratica: StatoPratica;
  note: string | null;
  soglia_decadenza: number | null;
  decaduta_auto_at: string | null;
  decadenza_motivo: string | null;
  created_at: string;
}

export type TipoRegola = "n_rate" | "rata_successiva" | "tolleranza" | "nessuna";

export interface RegolaDecadenzaIn {
  tipo_regola: TipoRegola;
  soglia_rate: number;
  tolleranza_giorni: number;
}

export interface RegolaDecadenza extends RegolaDecadenzaIn {
  tipo_atto: TipoAtto;
}

export interface DecadenzaItem {
  pratica_id: string;
  cliente_id: string;
  ragione_sociale: string;
  referente_studio: string | null;
  tipo_atto: TipoAtto;
  numero_atto: string;
  livello: "attenzione" | "superato";
  motivo: string;
  data_limite: string | null;
  rate_scadute: number;
  importo_scaduto: number;
  stato_pratica: StatoPratica;
  decaduta_auto: boolean;
}

export interface Scadenza {
  id: string;
  pratica_id: string;
  numero_rata: number;
  data_scadenza_effettiva: string;
  importo_rata: number;
  quota_capitale: number | null;
  interessi: number;
  stato: StatoScadenza;
  data_pagamento: string | null;
  note_pagamento: string | null;
}

export interface ScadenzaRow extends Scadenza {
  badge: Badge;
  numero_rate: number;
  cliente_id: string;
  ragione_sociale: string;
  referente_studio: string | null;
  tipo_atto: TipoAtto;
  numero_atto: string;
  ente: Ente;
  pagata_in_ritardo: boolean;
  ricevuta_id: string | null;
}

export interface PagamentoIn {
  data_pagamento: string;
  note_pagamento: string | null;
}

export interface PagamentoRataIn extends PagamentoIn {
  scadenza_id: string;
}

export interface PagamentiIn {
  pagamenti: PagamentoRataIn[];
}

export interface PagamentiOut {
  aggiornate: number;
  stato_pratica: string;
}

export interface Riepilogo {
  oggi: string;
  totale_7_giorni: number;
  rate_7_giorni: number;
  totale_mese: number;
  rate_mese: number;
  rate_in_ritardo: number;
  totale_in_ritardo: number;
}

export interface ClienteDettaglio {
  cliente: Cliente;
  pratiche: Pratica[];
  scadenze: ScadenzaRow[];
}

export interface PraticaDettaglio {
  pratica: Pratica;
  scadenze: ScadenzaRow[];
}

export interface Documento {
  id: string;
  filename: string;
  mime_type: string;
  size: number;
  pratica_id: string | null;
  cliente_id: string | null;
  caricato_da: string | null;
  uploaded_at: string;
  cartella_numero: string | null;
  scadenza_id: string | null;
}

export interface EstrazioneCliente {
  ragione_sociale: string | null;
  codice_fiscale_piva: string | null;
  email: string | null;
}

export interface EstrazionePratica {
  tipo_atto: TipoAtto | null;
  ente: Ente | null;
  numero_atto: string | null;
  data_notifica: string | null;
  importo_totale: number | null;
  numero_rate: number | null;
  cadenza_rate: Cadenza | null;
  data_prima_scadenza: string | null;
  a_fine_trimestre: boolean;
  tasso_interessi: number | null;
  decorrenza_interessi: string | null;
  tramite_studio: boolean;
  cartelle: CartellaItem[];
  note: string | null;
}

export interface RataAtto {
  numero_rata: number;
  data_scadenza: string | null;
  importo: number | null;
  quota_capitale: number | null;
  interessi: number | null;
}

export interface ConfrontoOut {
  documento: Documento;
  piano_documento: RataAtto[];
  avvisi: string[];
}

export interface Estrazione {
  cliente: EstrazioneCliente;
  pratica: EstrazionePratica;
  piano_documento: RataAtto[];
  avvisi: string[];
  confidenza: "alta" | "media" | "bassa";
}

export interface ReferenteIn {
  nome: string;
  email: string | null;
}

export interface Referente {
  nome: string;
  email: string | null;
  clienti: number;
}

export interface EsitoPromemoria {
  data: string;
  inviati: string[];
  referenti_senza_email: string[];
  errori: string[];
  rate: number;
  prova: boolean;
  at: string;
}

export interface ImportazioneOut {
  documento: Documento;
  estrazione: Estrazione;
  cliente_esistente: Cliente | null;
  pratica_duplicata_id: string | null;
}

export interface StudioInfo {
  id: string;
  nome: string;
  stato: "attivo" | "in_attesa_pagamento" | "sospeso" | "prova_scaduta";
  gratuito: boolean;
  in_prova: boolean;
  prova_fino: string | null;
}

export interface Me {
  user_id: string;
  email: string | null;
  name: string | null;
  role: string | null;
  referente: string | null;
  studio: StudioInfo | null;
  platform_admin: boolean;
  premio: boolean;
  link_premio: string | null;
}

export interface EventoPremio {
  at: string;
  tipo: "primo_accesso" | "download";
  email: string | null;
  nome: string | null;
  file: string | null;
}

export interface SocietaPremio {
  nome: string;
  attiva: boolean;
}

export interface ProcedureIn {
  premio: boolean;
}

export interface StudioIn {
  nome: string;
}

export interface CheckoutIn {
  origin_url: string;
  codice?: string | null;
}

export interface MeseAndamento {
  mese: string;
  nuovi_studi: number;
  pagamenti: number;
  incassi: number;
}

export interface AndamentoOut {
  mesi: MeseAndamento[];
  incassi_disponibili: boolean;
}

export interface CheckoutOut {
  checkout_url: string;
  session_id: string;
}

export interface StatoPagamento {
  session_id: string;
  status: string;
  payment_status: string;
  studio_attivo: boolean;
}

export type RuoloInvito = "admin" | "collaboratore" | "collaboratore_limitato" | "consultazione";

export interface InvitoIn {
  email: string;
  role: RuoloInvito;
  origin_url: string;
}

export interface Invito {
  email: string;
  role: string;
  stato: "inviato" | "accettato" | "annullato";
  creato_at: string;
  creato_da: string | null;
  inviato_con: string | null;
}

export interface CodiceScontoIn {
  codice: string;
  percentuale: number;
  utilizzi_max: number | null;
  nota: string | null;
}

export interface CodiceSconto {
  id: string;
  codice: string;
  percentuale: number;
  mesi: number;
  attivo: boolean;
  utilizzi: number;
  nota: string | null;
}

export interface StudioPiattaforma {
  id: string;
  nome: string;
  stato: string;
  gratuito: boolean;
  created_at: string | null;
  utenti: number;
  clienti: number;
  abbonamento_stato: string | null;
  in_prova: boolean;
  prova_fino: string | null;
}

export interface Attivita {
  at: string;
  utente: string | null;
  nome: string | null;
  azione: string;
  descrizione: string;
  cliente_id: string | null;
  pratica_id: string | null;
  ragione_sociale: string | null;
}

export type Utente = Me;

export interface UtentiOut {
  roles: string[];
  users: Utente[];
}

export const ROLE_LABELS: Record<string, string> = {
  admin: "Amministratore",
  collaboratore: "Collaboratore",
  collaboratore_limitato: "Collaboratore (solo i suoi clienti)",
  consultazione: "Solo consultazione",
  in_attesa: "In attesa di approvazione",
};

export const ROLE_HINTS: Record<string, string> = {
  admin: "Tutto, compresi collaboratori, inviti, logo e regole",
  collaboratore: "Vede e modifica tutti i clienti dello studio",
  collaboratore_limitato: "Vede e modifica solo i clienti di cui è referente (stessa email in Referenti)",
  consultazione: "Vede clienti, pratiche e PDF senza poter modificare",
  in_attesa: "Nessun accesso ai dati",
};

export interface PrimaScadenzaOut {
  giorni: number;
  data_nominale: string;
  data_effettiva: string;
}

// Interessi di dilazione predefiniti (specchio di TASSI_DEFAULT in backend/lib/rate.py)
export const TASSI_DEFAULT: Partial<Record<TipoAtto, string>> = {
  "Avviso Bonario": "3,5",
  "Cartella Esattoriale": "4,5",
  Rottamazione: "3",
  "Rottamazione quinquies": "3",
};
export const TASSO_CARTELLE_INPS = "4,65";
export const DECORRENZA_ROTTAMAZIONE = "2026-08-01";
export const PRIMA_RATA_ROTTAMAZIONE = "2026-07-31";

export interface LogoInfo {
  presente: boolean;
  filename: string | null;
}

export interface CartellaItem {
  numero: string;
  importo: number | null;
  anno: string | null;
}

export interface CartelleIn {
  cartelle: CartellaItem[];
}

export interface InvioAnteprimaOut {
  mittente: string | null;
  destinatario: string | null;
  risposte_a: string | null;
  referente: string | null;
  oggetto: string;
  messaggio: string;
}

export interface InvioPianoIn {
  pratica_id: string | null;
  solo_da_pagare: boolean;
  sintesi: boolean;
  messaggio: string;
}

export interface InvioPianoOut {
  inviato_a: string;
  risposte_a: string | null;
  link_valido_fino: string | null;
  allegato: boolean;
}

export interface PromemoriaClienteIn {
  attivo: boolean;
}

export interface InvioLog {
  id: string | null;
  link_stato: "attivo" | "scaduto" | "revocato" | null;
  link_scade: string | null;
  inviato_at: string;
  tipo: "piano" | "promemoria";
  descrizione: string;
  to: string;
  inviato_da: string | null;
}

export interface ImportJob {
  id: string;
  filename: string;
  stato: "in_corso" | "completato" | "errore";
  risultato: ImportazioneOut | null;
  errore: string | null;
}

export interface StatoCalendario {
  collegato: boolean;
  calendario: string;
  in_corso: boolean;
  ultima_sync: string | null;
  creati: number;
  aggiornati: number;
  errori: number;
}

export interface StatoSheets {
  collegato: boolean;
  titolo: string;
  url: string | null;
  in_corso: boolean;
  ultima_sync: string | null;
  righe: number;
  errore: string | null;
}

export interface EsitoSettimanale {
  inviati: string[];
  errori: string[];
  rate_settimana: number;
  pratiche_rischio: number;
}
