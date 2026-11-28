import uuid
from datetime import date, datetime, timezone
from typing import Literal, Optional

import re

from pydantic import BaseModel, EmailStr, Field, field_validator

TipoAtto = Literal["Avviso Bonario", "Cartella Esattoriale", "Rottamazione", "Rottamazione quinquies", "Avviso di Accertamento", "Altro"]
Ente = Literal["Agenzia delle Entrate", "ADER", "INPS", "Comune/Tributi Locali", "Altro"]
Cadenza = Literal["Unica soluzione", "Mensile", "Bimestrale", "Trimestrale"]
StatoPratica = Literal["Attiva", "Completata", "Decaduta"]
StatoScadenza = Literal["Da pagare", "Pagata", "In ritardo"]
Badge = Literal["pagata", "entro_7_giorni", "in_ritardo", "futura"]
TIPI_ATTO = ["Avviso Bonario", "Cartella Esattoriale", "Rottamazione", "Rottamazione quinquies", "Avviso di Accertamento", "Altro"]
ENTI = ["Agenzia delle Entrate", "ADER", "INPS", "Comune/Tributi Locali", "Altro"]


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------- Clienti ----------
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")

class ClienteIn(BaseModel):
    ragione_sociale: str = Field(min_length=1)
    codice_fiscale_piva: str = Field(min_length=1)
    email: Optional[str] = None
    referente_studio: Optional[str] = None
    note: Optional[str] = None

    @field_validator("email", mode="before")
    @classmethod
    def _email_valida(cls, v):
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        v = str(v).strip()
        if not EMAIL_RE.fullmatch(v):
            raise ValueError("Email del cliente non valida: controlla che sia scritta come nome@dominio.it")
        return v.lower()


class Cliente(ClienteIn):
    id: str = Field(default_factory=_uuid)
    promemoria_attivo: bool = False  # avviso email automatico al cliente 7 giorni prima di ogni rata
    created_at: datetime = Field(default_factory=_now)


class ClienteListItem(Cliente):
    pratiche_attive: int = 0
    rate_da_pagare: int = 0


# ---------- Pratiche ----------
class CartellaItem(BaseModel):
    numero: str = Field(min_length=1, max_length=60)
    importo: Optional[float] = None
    anno: Optional[str] = None  # anno di riferimento / ruolo


class CartelleIn(BaseModel):
    cartelle: list[CartellaItem] = Field(default_factory=list, max_length=300)


class PianoIn(BaseModel):
    data_prima_scadenza: date
    importo_totale: float = Field(gt=0)
    numero_rate: int = Field(ge=1, le=240)
    cadenza_rate: Cadenza
    a_fine_trimestre: bool = False  # rate successive all'ultimo giorno di ogni trimestre (avvisi bonari)
    tasso_interessi: float = Field(default=0, ge=0, le=30)  # % annuo sulle rate successive alla prima
    decorrenza_interessi: Optional[date] = None
    rata_minima: float = Field(default=0, ge=0)  # rottamazione: 100 € → numero rate ridotto d'ufficio
    rata_costante: bool = False  # rottamazione-quinquies: metodo ADER a rata costante, scadenze a fine mese


class RataAnteprima(BaseModel):
    numero_rata: int
    data_scadenza_nominale: str
    data_scadenza_effettiva: str
    slittata: bool
    quota_capitale: float
    interessi: float
    importo_rata: float


class PraticaIn(PianoIn):
    cliente_id: str
    tipo_atto: TipoAtto
    numero_atto: str = Field(min_length=1)
    ente: Ente
    data_notifica: Optional[date] = None
    stato_pratica: StatoPratica = "Attiva"
    note: Optional[str] = None
    documento_id: Optional[str] = None  # documento importato da allegare alla pratica
    tramite_studio: bool = False  # avviso bonario ricevuto tramite lo studio (intermediario): 30 giorni
    cartelle: list[CartellaItem] = Field(default_factory=list)  # piano ADER: cartelle comprese
    piano_ufficiale: Optional[list["RataAtto"]] = Field(default=None, max_length=240)  # rate esatte dal documento dell'ente


class Pratica(BaseModel):
    id: str = Field(default_factory=_uuid)
    cliente_id: str
    tipo_atto: TipoAtto
    numero_atto: str
    ente: Ente
    data_notifica: Optional[str] = None
    importo_totale: float
    numero_rate: int
    cadenza_rate: Cadenza
    a_fine_trimestre: bool = False
    tasso_interessi: float = 0
    decorrenza_interessi: Optional[str] = None
    tramite_studio: bool = False
    cartelle: list[CartellaItem] = Field(default_factory=list)
    piano_da_agenzia: bool = False  # rate prese dal documento dell'ente
    totale_interessi: float = 0
    stato_pratica: StatoPratica = "Attiva"
    note: Optional[str] = None
    soglia_decadenza: Optional[int] = None  # override del numero di rate (es. 5 per vecchi piani ADER)
    decaduta_auto_at: Optional[datetime] = None
    decadenza_motivo: Optional[str] = None
    created_at: datetime = Field(default_factory=_now)


class PraticaStatoIn(BaseModel):
    stato_pratica: StatoPratica


# ---------- Scadenze ----------
class Scadenza(BaseModel):
    id: str = Field(default_factory=_uuid)
    pratica_id: str
    numero_rata: int
    data_scadenza_effettiva: str
    importo_rata: float
    quota_capitale: Optional[float] = None
    interessi: float = 0
    stato: StatoScadenza = "Da pagare"
    data_pagamento: Optional[str] = None
    note_pagamento: Optional[str] = None


class ScadenzaRow(Scadenza):
    badge: Badge
    numero_rate: int
    cliente_id: str
    ragione_sociale: str
    referente_studio: Optional[str] = None
    tipo_atto: TipoAtto
    numero_atto: str
    ente: Ente
    pagata_in_ritardo: bool = False  # pagata dopo la data di scadenza
    ricevuta_id: Optional[str] = None  # documento ricevuta allegato


class PagamentoIn(BaseModel):
    data_pagamento: date
    note_pagamento: Optional[str] = None


class PagamentoRataIn(PagamentoIn):
    scadenza_id: str


class PagamentiIn(BaseModel):
    pagamenti: list[PagamentoRataIn] = Field(min_length=1, max_length=240)


class PagamentiOut(BaseModel):
    aggiornate: int
    stato_pratica: str


class Riepilogo(BaseModel):
    oggi: str
    totale_7_giorni: float
    rate_7_giorni: int
    totale_mese: float
    rate_mese: int
    rate_in_ritardo: int
    totale_in_ritardo: float


class ClienteDettaglio(BaseModel):
    cliente: Cliente
    pratiche: list[Pratica]
    scadenze: list[ScadenzaRow]


class PraticaDettaglio(BaseModel):
    pratica: Pratica
    scadenze: list[ScadenzaRow]


# ---------- Documenti / importazione AI ----------
class Documento(BaseModel):
    id: str = Field(default_factory=_uuid)
    filename: str
    mime_type: str
    size: int
    pratica_id: Optional[str] = None
    cliente_id: Optional[str] = None
    cartella_numero: Optional[str] = None  # PDF della singola cartella del piano ADER
    scadenza_id: Optional[str] = None  # ricevuta di pagamento (pagoPA/F24) della rata
    caricato_da: Optional[str] = None
    uploaded_at: datetime = Field(default_factory=_now)


class EstrazioneCliente(BaseModel):
    ragione_sociale: Optional[str] = None
    codice_fiscale_piva: Optional[str] = None
    email: Optional[str] = None


class EstrazionePratica(BaseModel):
    tipo_atto: Optional[TipoAtto] = None
    ente: Optional[Ente] = None
    numero_atto: Optional[str] = None
    data_notifica: Optional[str] = None
    importo_totale: Optional[float] = None
    numero_rate: Optional[int] = None
    cadenza_rate: Optional[Cadenza] = None
    data_prima_scadenza: Optional[str] = None
    a_fine_trimestre: bool = False
    tasso_interessi: Optional[float] = None
    decorrenza_interessi: Optional[str] = None
    tramite_studio: bool = False
    cartelle: list[CartellaItem] = Field(default_factory=list)
    note: Optional[str] = None


class RataAtto(BaseModel):
    numero_rata: int
    data_scadenza: Optional[str] = None
    importo: Optional[float] = None  # totale rata (capitale + interessi)
    quota_capitale: Optional[float] = None
    interessi: Optional[float] = None


class ConfrontoOut(BaseModel):
    documento: "Documento"
    piano_documento: list[RataAtto]
    avvisi: list[str] = []


class ApplicaPianoIn(BaseModel):
    rate: list[RataAtto] = Field(min_length=1, max_length=240)


class Estrazione(BaseModel):
    cliente: EstrazioneCliente
    pratica: EstrazionePratica
    piano_documento: list[RataAtto] = []  # rate come scritte nell'atto, solo per confronto
    avvisi: list[str] = []
    confidenza: Literal["alta", "media", "bassa"] = "media"


class ImportazioneOut(BaseModel):
    documento: Documento
    estrazione: Estrazione
    cliente_esistente: Optional[Cliente] = None
    pratica_duplicata_id: Optional[str] = None


# ---------- Decadenza ----------
TipoRegola = Literal["n_rate", "rata_successiva", "tolleranza", "nessuna"]


class RegolaDecadenzaIn(BaseModel):
    tipo_regola: TipoRegola
    soglia_rate: int = Field(default=0, ge=0, le=100)
    tolleranza_giorni: int = Field(default=0, ge=0, le=365)


class RegolaDecadenza(RegolaDecadenzaIn):
    tipo_atto: TipoAtto


class DecadenzaItem(BaseModel):
    pratica_id: str
    cliente_id: str
    ragione_sociale: str
    referente_studio: Optional[str] = None
    tipo_atto: TipoAtto
    numero_atto: str
    livello: Literal["attenzione", "superato"]
    motivo: str
    data_limite: Optional[str] = None
    rate_scadute: int
    importo_scaduto: float
    stato_pratica: StatoPratica
    decaduta_auto: bool


class SogliaIn(BaseModel):
    soglia_decadenza: Optional[int] = Field(default=None, ge=1, le=100)


# ---------- Referenti / promemoria ----------
class ReferenteIn(BaseModel):
    nome: str
    email: Optional[EmailStr] = None


class Referente(BaseModel):
    nome: str
    email: Optional[str] = None
    clienti: int = 0


class EsitoPromemoria(BaseModel):
    data: str
    inviati: list[str]
    referenti_senza_email: list[str]
    errori: list[str]
    rate: int
    prova: bool
    at: datetime


# ---------- Utenti ----------
class StudioInfo(BaseModel):
    id: str
    nome: str
    stato: Literal["attivo", "in_attesa_pagamento", "sospeso", "prova_scaduta"]
    gratuito: bool = False
    in_prova: bool = False  # prova gratuita senza carta
    prova_fino: Optional[date] = None


class Me(BaseModel):
    user_id: str
    email: Optional[str] = None
    name: Optional[str] = None
    role: Optional[str] = None  # ruolo nello studio; None = nessuno studio
    referente: Optional[str] = None  # nome del referente con la stessa email (clienti seguiti)
    studio: Optional[StudioInfo] = None
    platform_admin: bool = False
    premio: bool = False  # vede la procedura "Premio di produttività" (solo studio fondatore)
    link_premio: Optional[str] = None  # indirizzo dell'app separata (PREMIO_URL), None = in preparazione


class EventoPremio(BaseModel):
    at: datetime
    tipo: str  # primo_accesso | download
    email: Optional[str] = None
    nome: Optional[str] = None
    file: Optional[str] = None


class SocietaPremio(BaseModel):
    nome: str
    attiva: bool  # False = in arrivo


class StudioIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)


class CheckoutIn(BaseModel):
    origin_url: str = Field(pattern=r"^https?://")
    codice: Optional[str] = Field(default=None, max_length=30, pattern=r"^[A-Za-z0-9_-]*$")  # da link sconto diretto


class CheckoutOut(BaseModel):
    checkout_url: str
    session_id: str


class StatoPagamento(BaseModel):
    session_id: str
    status: str
    payment_status: str
    studio_attivo: bool


class InvitoIn(BaseModel):
    email: EmailStr
    role: Literal["admin", "collaboratore", "collaboratore_limitato", "consultazione"]
    origin_url: str = Field(pattern=r"^https?://")


class Invito(BaseModel):
    email: str
    role: str
    stato: Literal["inviato", "accettato", "annullato"]
    creato_at: datetime
    creato_da: Optional[str] = None
    inviato_con: Optional[str] = None  # "gmail" | "email"


class CodiceScontoIn(BaseModel):
    codice: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    percentuale: float = Field(gt=0, le=100)
    utilizzi_max: Optional[int] = Field(default=None, ge=1, le=1000)
    nota: Optional[str] = Field(default=None, max_length=120)


class CodiceSconto(BaseModel):
    id: str
    codice: str
    percentuale: float
    mesi: int
    attivo: bool
    utilizzi: int
    nota: Optional[str] = None


class MeseAndamento(BaseModel):
    mese: str  # YYYY-MM
    nuovi_studi: int
    pagamenti: int
    incassi: float


class AndamentoOut(BaseModel):
    mesi: list[MeseAndamento]
    incassi_disponibili: bool


class StudioPiattaforma(BaseModel):
    id: str
    nome: str
    stato: str
    gratuito: bool = False
    created_at: Optional[datetime] = None
    utenti: int
    clienti: int
    abbonamento_stato: Optional[str] = None
    in_prova: bool = False
    prova_fino: Optional[date] = None


class Attivita(BaseModel):
    at: datetime
    utente: Optional[str] = None
    nome: Optional[str] = None
    azione: str
    descrizione: str
    cliente_id: Optional[str] = None
    pratica_id: Optional[str] = None
    ragione_sociale: Optional[str] = None


class UtenteOut(Me):
    pass


class UtentiOut(BaseModel):
    roles: list[str]
    users: list[UtenteOut]


class RoleIn(BaseModel):
    role: str


class ProcedureIn(BaseModel):
    premio: bool


class PrimaScadenzaOut(BaseModel):
    giorni: int
    data_nominale: str  # 30/60 giorni dalla notifica, sospensione 1/8–4/9 esclusa
    data_effettiva: str  # dopo slittamento festivi/weekend


class LogoInfo(BaseModel):
    presente: bool
    filename: Optional[str] = None


class InvioAnteprimaOut(BaseModel):
    mittente: Optional[str] = None  # indirizzo Gmail dello studio se collegato
    destinatario: Optional[str] = None  # email del cliente in archivio
    risposte_a: Optional[str] = None  # email del referente del cliente
    referente: Optional[str] = None
    oggetto: str
    messaggio: str


class InvioPianoIn(BaseModel):
    pratica_id: Optional[str] = None
    solo_da_pagare: bool = False
    sintesi: bool = False  # invia la situazione per tipo di atto invece del piano
    messaggio: str = Field(min_length=1, max_length=2000)  # testo semplice, inserito escapato nel modello


class InvioPianoOut(BaseModel):
    inviato_a: str
    risposte_a: Optional[str] = None
    link_valido_fino: Optional[str] = None  # solo invio senza Gmail (link al PDF)
    allegato: bool = False  # PDF allegato all'email (invio da Gmail)


class PromemoriaClienteIn(BaseModel):
    attivo: bool


class InvioLog(BaseModel):
    id: Optional[str] = None
    link_stato: Optional[Literal["attivo", "scaduto", "revocato"]] = None  # solo per invii con link PDF
    link_scade: Optional[date] = None
    inviato_at: datetime
    tipo: Literal["piano", "promemoria"] = "piano"
    descrizione: str
    to: str
    inviato_da: Optional[str] = None  # utente dello studio, "automatico" per i promemoria


PraticaIn.model_rebuild()


class ImportJob(BaseModel):
    id: str = Field(default_factory=_uuid)
    filename: str
    stato: Literal["in_corso", "completato", "errore"] = "in_corso"
    risultato: Optional[ImportazioneOut] = None
    errore: Optional[str] = None


class StatoCalendario(BaseModel):
    collegato: bool
    calendario: str
    in_corso: bool = False
    ultima_sync: Optional[datetime] = None
    creati: int = 0
    aggiornati: int = 0
    errori: int = 0


class StatoSheets(BaseModel):
    collegato: bool
    titolo: str
    url: Optional[str] = None
    in_corso: bool = False
    ultima_sync: Optional[datetime] = None
    righe: int = 0
    errore: Optional[str] = None


class EsitoSettimanale(BaseModel):
    inviati: list[str]
    errori: list[str]
    rate_settimana: int
    pratiche_rischio: int
