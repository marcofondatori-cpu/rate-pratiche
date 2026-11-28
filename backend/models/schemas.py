import uuid
from datetime import date, datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field

TipoAtto = Literal["Avviso Bonario", "Cartella Esattoriale", "Rottamazione", "Avviso di Accertamento", "Altro"]
Ente = Literal["Agenzia delle Entrate", "ADER", "INPS", "Comune/Tributi Locali", "Altro"]
Cadenza = Literal["Unica soluzione", "Mensile", "Trimestrale"]
StatoPratica = Literal["Attiva", "Completata", "Decaduta"]
StatoScadenza = Literal["Da pagare", "Pagata", "In ritardo"]
Badge = Literal["pagata", "entro_7_giorni", "in_ritardo", "futura"]
TIPI_ATTO = ["Avviso Bonario", "Cartella Esattoriale", "Rottamazione", "Avviso di Accertamento", "Altro"]
ENTI = ["Agenzia delle Entrate", "ADER", "INPS", "Comune/Tributi Locali", "Altro"]


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------- Clienti ----------
class ClienteIn(BaseModel):
    ragione_sociale: str = Field(min_length=1)
    codice_fiscale_piva: str = Field(min_length=1)
    email: Optional[str] = None
    referente_studio: Optional[str] = None
    note: Optional[str] = None


class Cliente(ClienteIn):
    id: str = Field(default_factory=_uuid)
    created_at: datetime = Field(default_factory=_now)


class ClienteListItem(Cliente):
    pratiche_attive: int = 0
    rate_da_pagare: int = 0


# ---------- Pratiche ----------
class PianoIn(BaseModel):
    data_prima_scadenza: date
    importo_totale: float = Field(gt=0)
    numero_rate: int = Field(ge=1, le=240)
    cadenza_rate: Cadenza


class RataAnteprima(BaseModel):
    numero_rata: int
    data_scadenza_nominale: str
    data_scadenza_effettiva: str
    slittata: bool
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
    stato_pratica: StatoPratica = "Attiva"
    note: Optional[str] = None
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


class PagamentoIn(BaseModel):
    data_pagamento: date
    note_pagamento: Optional[str] = None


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
    note: Optional[str] = None


class RataAtto(BaseModel):
    numero_rata: int
    data_scadenza: Optional[str] = None
    importo: Optional[float] = None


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
class Me(BaseModel):
    user_id: str
    email: Optional[str] = None
    name: Optional[str] = None
    role: str


class UtenteOut(Me):
    pass


class UtentiOut(BaseModel):
    roles: list[str]
    users: list[UtenteOut]


class RoleIn(BaseModel):
    role: str
