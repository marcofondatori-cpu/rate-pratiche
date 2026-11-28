"""Lettura AI (Gemini) di atti fiscali italiani: restituisce i campi per precompilare cliente e pratica."""

import json
import logging
import os
import re
import uuid
from datetime import date, timedelta
from typing import Optional

from emergentintegrations.llm.chat import FileContent, LlmChat, StreamDone, TextDelta, UserMessage

from lib.rate import DECORRENZA_ROTTAMAZIONE, PRIMA_RATA_ROTTAMAZIONE, tasso_default, decorrenza_avviso_bonario, prima_scadenza_avviso_bonario
from models.schemas import ENTI, TIPI_ATTO, CartellaItem, EstrazioneCliente, EstrazionePratica, Estrazione, RataAtto

logger = logging.getLogger(__name__)
MODELS = ["gemini-3.1-pro-preview", "gemini-2.5-flash"]  # il secondo come riserva se il primo non risponde

SYSTEM = f"""Sei un assistente di uno studio commercialista italiano. Ricevi un atto fiscale (PDF o foto/scansione):
avviso bonario / comunicazione di irregolarità, cartella di pagamento ADER, comunicazione delle somme dovute di
rottamazione / definizione agevolata, avviso di accertamento, o altro atto tributario.
Estrai i dati e rispondi SOLO con un oggetto JSON valido, senza testo prima o dopo, con questa forma:
{{
 "cliente": {{"ragione_sociale": str|null, "codice_fiscale_piva": str|null, "email": str|null}},
 "pratica": {{
   "tipo_atto": uno di {json.dumps(TIPI_ATTO, ensure_ascii=False)} oppure null,
   "ente": uno di {json.dumps(ENTI, ensure_ascii=False)} oppure null,
   "numero_atto": str|null,
   "data_notifica": "YYYY-MM-DD"|null,
   "importo_totale": number|null,
   "numero_rate": int|null,
   "cadenza_rate": "Unica soluzione"|"Mensile"|"Bimestrale"|"Trimestrale"|null,
   "data_prima_scadenza": "YYYY-MM-DD"|null,
   "a_fine_trimestre": bool,
   "tasso_interessi": number|null,
   "decorrenza_interessi": "YYYY-MM-DD"|null,
   "tramite_studio": bool,
   "cartelle": [{{"numero": str, "importo": number|null, "anno": str|null}}],
   "note": str|null
 }},
 "piano_documento": [{{"numero_rata": int, "data_scadenza": "YYYY-MM-DD"|null, "quota_capitale": number|null, "interessi": number|null, "importo": number|null}}],
 "avvisi": [str],
 "confidenza": "alta"|"media"|"bassa"
}}
Regole:
- ragione_sociale: il contribuente destinatario (persona o società), NON l'ente emittente.
- codice_fiscale_piva: codice fiscale o partita IVA del contribuente, maiuscolo senza spazi.
- ente: Agenzia delle Entrate per avvisi bonari/accertamenti; ADER per cartelle e rottamazioni (Agenzia delle Entrate-Riscossione); INPS; "Comune/Tributi Locali" per IMU/TARI ecc.
- numero_atto: numero della cartella, codice atto / protocollo della comunicazione, o identificativo della definizione.
- Piano di rateizzazione/dilazione ADER (provvedimento di accoglimento, "piano di ammortamento") che raccoglie PIÙ cartelle: è UNA sola pratica. tipo_atto "Cartella Esattoriale", ente "ADER" (o "INPS" se i carichi sono solo contributi INPS), numero_atto = numero/protocollo del provvedimento o del piano di rateizzazione (NON il numero di una singola cartella), data_notifica = data del provvedimento, importo_totale = "Importo complessivo rateizzato" (NON la somma delle rate con interessi), cadenza di solito "Mensile", data_prima_scadenza = scadenza della prima rata, piano_documento = tutte le rate del piano; in "cartelle" elenca OGNI cartella compresa nel piano (numero completo, importo rateizzato di quella cartella, anno se indicato). Per atti con una sola cartella o non ADER "cartelle" può essere vuota.
- importo_totale: importo complessivo da pagare in euro (numero con il punto decimale, es. 1234.56). Se c'è un piano rate, la somma delle rate.
- Definizione agevolata "rottamazione-quinquies" (Legge 199/2025, "Comunicazione delle somme dovute"): tipo_atto "Rottamazione quinquies", ente "ADER", numero_atto = "Documento rif." / numero del documento (es. AT - 0899...), data_notifica = data di elaborazione ("Debito residuo alla data del ..."), importo_totale = "Debito da pagare per la definizione" (C) SENZA interessi, numero_rate = rate del prospetto, cadenza "Bimestrale", tasso_interessi 3, decorrenza_interessi "2026-08-01", piano_documento = tutte le rate del prospetto (data scadenza, importo debito = quota_capitale, interessi di dilazione, totale = importo). Le altre rottamazioni (ter, quater) restano tipo_atto "Rottamazione".
- Se l'atto riporta un piano rate, usa numero rate, cadenza e data della prima rata. Rottamazione-quinquies: rate bimestrali (fino a 54) con scadenze 31/7/2026, 30/9, 30/11, poi 31/1, 31/3, 31/5, 31/7, 30/9, 30/11 di ogni anno; interessi 3% dal 1/8/2026. Rottamazioni precedenti: la cadenza indicata.
- Avvisi bonari / comunicazioni di irregolarità: le rate sono SEMPRE trimestrali (mai mensili); numero_rate = massimo indicato (8 o 20); le rate successive alla prima scadono l'ultimo giorno di ciascun trimestre successivo → "a_fine_trimestre": true; interessi di dilazione 3,5% annuo ("tasso_interessi": 3.5) dal primo giorno del secondo mese successivo alla data di elaborazione ("decorrenza_interessi").
- "tramite_studio": true se l'avviso bonario è stato trasmesso all'intermediario/commercialista (canale telematico, Entratel, "comunicazione inviata all'intermediario", termine di 30 giorni); false se spedito al contribuente.
- Cartelle INPS (contributi previdenziali/assistenziali): ente "INPS".
- "data_notifica": se manca la data di notifica usa la data di elaborazione della comunicazione.
- "tasso_interessi": tasso annuo degli interessi di rateazione/dilazione se indicato nell'atto, altrimenti null. "a_fine_trimestre" false se non indicato.
- Se non c'è rateizzazione: numero_rate 1 e cadenza "Unica soluzione".
- Se la data della prima scadenza non è scritta esplicitamente nell'atto, metti "data_prima_scadenza": null (la calcola l'applicazione: 60 giorni dalla notifica, 30 se tramite lo studio, escludendo la sospensione dal 1° agosto al 4 settembre). Non stimarla tu.
- note: breve sintesi in italiano (anni d'imposta, tributi, sanzioni) max 300 caratteri.
- "piano_documento": per ogni rata importo = totale della rata comprensivo di interessi; quota_capitale e interessi se indicati. SOLO le rate scritte esplicitamente nell'atto (tabella o elenco con data e/o importo), una voce per rata. Se l'atto indica solo la prima rata, metti solo quella. Se non c'è nessuna rata scritta, lista vuota. Non calcolare rate non scritte.
- "avvisi": elenca in italiano ogni dato incerto, illeggibile o stimato. Non inventare: se un dato manca usa null.
"""


def _parse_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("risposta senza JSON")
    return json.loads(m.group(0))


def _clean_date(v) -> Optional[str]:
    try:
        return date.fromisoformat(str(v)[:10]).isoformat() if v else None
    except ValueError:
        return None


def _num(v) -> Optional[float]:
    try:
        return round(float(v), 2) if v is not None else None
    except (TypeError, ValueError):
        return None


def _cartelle(v) -> list[CartellaItem]:
    out = []
    for x in v or []:
        if isinstance(x, dict) and str(x.get("numero") or "").strip():
            out.append(CartellaItem(numero=re.sub(r"\s+", "", str(x["numero"]))[:60], importo=_num(x.get("importo")),
                                    anno=str(x["anno"]) if x.get("anno") else None))
    return out


def _normalize(raw: dict) -> Estrazione:
    c = raw.get("cliente") or {}
    p = raw.get("pratica") or {}
    avvisi = [str(a) for a in (raw.get("avvisi") or []) if a]
    tipo = p.get("tipo_atto") if p.get("tipo_atto") in TIPI_ATTO else None
    ente = p.get("ente") if p.get("ente") in ENTI else None
    cad = p.get("cadenza_rate") if p.get("cadenza_rate") in ("Unica soluzione", "Mensile", "Bimestrale", "Trimestrale") else None
    try:
        importo = round(float(p["importo_totale"]), 2) if p.get("importo_totale") is not None else None
    except (TypeError, ValueError):
        importo = None
    try:
        n = int(p["numero_rate"]) if p.get("numero_rate") is not None else None
    except (TypeError, ValueError):
        n = None
    if cad == "Unica soluzione":
        n = 1
    fine_trim = bool(p.get("a_fine_trimestre"))
    tasso = _num(p.get("tasso_interessi"))
    if tipo == "Avviso Bonario" and (n or 1) > 1:  # regola AdE: trimestrali, fine trimestre, 3,5%
        cad, fine_trim, tasso = "Trimestrale", True, tasso if tasso is not None else 3.5
    if tasso is None and (n or 1) > 1 and tasso_default(tipo, ente) is not None:
        tasso = tasso_default(tipo, ente)
        avvisi.append(f"Tasso di dilazione non indicato nell'atto: applicato il predefinito {str(tasso).replace('.', ',')}% annuo.")
    notifica = _clean_date(p.get("data_notifica"))
    prima = _clean_date(p.get("data_prima_scadenza"))
    tramite = tipo == "Avviso Bonario" and bool(p.get("tramite_studio"))
    if (tipo == "Rottamazione quinquies" or (tipo == "Rottamazione" and cad == "Bimestrale")) and not prima:
        prima = PRIMA_RATA_ROTTAMAZIONE
        avvisi.append("Prima rata non trovata: usato il calendario della rottamazione-quinquies (31/07/2026), verificala.")
    if not prima and notifica:
        if tipo == "Avviso Bonario":
            g = 30 if tramite else 60
            prima = prima_scadenza_avviso_bonario(date.fromisoformat(notifica), g)[1].isoformat()
            avvisi.append(f"Data prima scadenza non trovata: calcolata a {g} giorni dalla notifica escludendo la sospensione dal 1° agosto al 4 settembre, verificala.")
        else:
            prima = (date.fromisoformat(notifica) + timedelta(days=60)).isoformat()
            avvisi.append("Data prima scadenza non trovata: stimata a 60 giorni dalla notifica, verificala.")
    decorrenza = _clean_date(p.get("decorrenza_interessi"))
    if tasso and not decorrenza:
        if tipo == "Avviso Bonario" and notifica:
            decorrenza = decorrenza_avviso_bonario(date.fromisoformat(notifica)).isoformat()
        elif tipo in ("Rottamazione", "Rottamazione quinquies"):
            decorrenza = DECORRENZA_ROTTAMAZIONE
    cf = re.sub(r"\s+", "", str(c.get("codice_fiscale_piva") or "")).upper() or None
    piano = []
    for i, r in enumerate(raw.get("piano_documento") or []):
        if not isinstance(r, dict):
            continue
        try:
            imp_r = round(float(r["importo"]), 2) if r.get("importo") is not None else None
        except (TypeError, ValueError):
            imp_r = None
        try:
            num = int(r.get("numero_rata") or i + 1)
        except (TypeError, ValueError):
            num = i + 1
        piano.append(RataAtto(numero_rata=num, data_scadenza=_clean_date(r.get("data_scadenza")), importo=imp_r,
                              quota_capitale=_num(r.get("quota_capitale")), interessi=_num(r.get("interessi"))))
    return Estrazione(
        piano_documento=piano,
        cliente=EstrazioneCliente(ragione_sociale=c.get("ragione_sociale") or None, codice_fiscale_piva=cf,
                                  email=c.get("email") or None),
        pratica=EstrazionePratica(tipo_atto=tipo, ente=ente, numero_atto=p.get("numero_atto") or None,
                                  data_notifica=notifica, importo_totale=importo, numero_rate=n, cadenza_rate=cad,
                                  data_prima_scadenza=prima, a_fine_trimestre=fine_trim, tasso_interessi=tasso,
                                  decorrenza_interessi=decorrenza, tramite_studio=tramite, cartelle=_cartelle(p.get("cartelle")), note=(p.get("note") or None)),
        avvisi=avvisi,
        confidenza=raw.get("confidenza") if raw.get("confidenza") in ("alta", "media", "bassa") else "media",
    )


async def _ask(model: str, mime: str, b64: str) -> str:
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=f"estrazione-{uuid.uuid4()}",
                   system_message=SYSTEM).with_model("gemini", model)
    msg = UserMessage(text="Estrai i dati da questo atto e rispondi solo con il JSON richiesto.",
                      file_contents=[FileContent(mime, b64)])
    out = []
    async for ev in chat.stream_message(msg):
        if isinstance(ev, TextDelta):
            out.append(ev.content)
        elif isinstance(ev, StreamDone):
            if not out and ev.content:
                out.append(ev.content)
            break
    return "".join(out)


async def estrai_atto(mime: str, b64: str) -> Estrazione:
    last: Exception | None = None
    for model in MODELS:
        try:
            return _normalize(_parse_json(await _ask(model, mime, b64)))
        except Exception as exc:  # prova il modello di riserva
            logger.warning("estrazione con %s fallita: %s", model, exc)
            last = exc
    raise RuntimeError(f"Lettura del documento non riuscita: {last}")
