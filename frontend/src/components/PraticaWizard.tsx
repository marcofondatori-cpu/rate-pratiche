import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, ArrowRight, Check, Info, Save, UserCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Checkbox } from "@/components/ui/checkbox";
import { Table, TableBody, TableCell, TableFooter, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ClienteFields, EMPTY_CLIENTE, normalizeCliente } from "@/components/ClienteFormDialog";
import FieldSelect from "@/components/FieldSelect";
import ImportaDocumento from "@/components/ImportaDocumento";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import { formatData, formatEuro, giornoSettimana } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type {
  Cadenza, Cliente, ClienteIn, ClienteListItem, Ente, ImportazioneOut, PianoIn, PraticaDettaglio, PraticaIn,
  RataAnteprima, RataAtto, TipoAtto,
} from "@/lib/types";
import { CADENZE, DECORRENZA_ROTTAMAZIONE, ENTI, PRIMA_RATA_ROTTAMAZIONE, TASSI_DEFAULT, TASSO_CARTELLE_INPS, TIPI_ATTO } from "@/lib/types";
import type { PrimaScadenzaOut } from "@/lib/types";
import { cn } from "@/lib/utils";

const STEPS = ["Cliente", "Dati dell'atto", "Anteprima piano"];

interface Atto {
  tipo_atto: TipoAtto | "";
  numero_atto: string;
  ente: Ente | "";
  data_notifica: string;
  importo_totale: string;
  numero_rate: string;
  cadenza_rate: Cadenza;
  data_prima_scadenza: string;
  a_fine_trimestre: boolean;
  tasso_interessi: string;
  decorrenza_interessi: string;
  tramite_studio: boolean;
  note: string;
}
const EMPTY_ATTO: Atto = {
  tipo_atto: "", numero_atto: "", ente: "", data_notifica: "", importo_totale: "",
  numero_rate: "1", cadenza_rate: "Mensile", data_prima_scadenza: "", a_fine_trimestre: false,
  tasso_interessi: "0", decorrenza_interessi: "", tramite_studio: false, note: "",
};

// Avvisi bonari: interessi dal primo giorno del secondo mese successivo all'elaborazione.
function decorrenzaBonario(notifica: string): string {
  if (!notifica) return "";
  const [y, m] = notifica.split("-").map(Number);
  const t = y * 12 + (m - 1) + 2;
  return `${Math.floor(t / 12)}-${String((t % 12) + 1).padStart(2, "0")}-01`;
}
const num = (v: string) => Number(v.includes(",") ? v.replace(/\./g, "").replace(",", ".") : v);

function attoFromImport(r: ImportazioneOut): Atto {
  const p = r.estrazione.pratica;
  return {
    tipo_atto: p.tipo_atto ?? "",
    numero_atto: p.numero_atto ?? "",
    ente: p.ente ?? "",
    data_notifica: p.data_notifica ?? "",
    importo_totale: p.importo_totale != null ? p.importo_totale.toFixed(2).replace(".", ",") : "",
    numero_rate: String(p.numero_rate ?? 1),
    cadenza_rate: p.cadenza_rate ?? "Unica soluzione",
    data_prima_scadenza: p.data_prima_scadenza ?? "",
    a_fine_trimestre: p.a_fine_trimestre,
    tasso_interessi: String(p.tasso_interessi ?? 0).replace(".", ","),
    decorrenza_interessi: p.decorrenza_interessi ?? "",
    tramite_studio: p.tramite_studio,
    note: p.note ?? "",
  };
}

function clienteFromImport(r: ImportazioneOut): ClienteIn {
  const c = r.estrazione.cliente;
  return { ...EMPTY_CLIENTE, ragione_sociale: c.ragione_sociale ?? "", codice_fiscale_piva: c.codice_fiscale_piva ?? "", email: c.email ?? "" };
}

function Stepper({ step }: { step: number }) {
  return (
    <ol className="mb-8 flex flex-wrap items-center gap-2" data-testid="wizard-stepper">
      {STEPS.map((s, i) => (
        <li key={s} className="flex items-center gap-2">
          <span
            className={cn(
              "grid size-7 place-items-center rounded-full border text-xs font-semibold transition-colors duration-200",
              i < step && "border-emerald-500 bg-emerald-500 text-white",
              i === step && "border-[#0F2942] bg-[#0F2942] text-white",
              i > step && "border-slate-300 bg-white text-slate-500",
            )}
          >
            {i < step ? <Check className="size-3.5" /> : i + 1}
          </span>
          <span className={cn("text-sm", i === step ? "font-semibold text-slate-900" : "text-muted-foreground")}>{s}</span>
          {i < STEPS.length - 1 && <span className="mx-2 hidden h-px w-10 bg-slate-300 sm:block" />}
        </li>
      ))}
    </ol>
  );
}

function ImportBanner({ imp, onRemove }: { imp: ImportazioneOut; onRemove?: () => void }) {
  const tone = { alta: "text-emerald-800", media: "text-amber-800", bassa: "text-rose-800" }[imp.estrazione.confidenza];
  return (
    <div className="mb-6 rounded-lg border border-sky-200 bg-sky-50 p-4 text-sm" data-testid="import-review-banner">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium text-sky-950">
          Dati letti dall'AI da <span className="font-mono" data-testid="import-filename">{imp.documento.filename}</span> — controlla ogni campo prima di salvare.
        </p>
        {onRemove && (
          <button type="button" onClick={onRemove} className="text-xs text-sky-800 underline hover:text-sky-950" data-testid="import-remove">
            Rimuovi documento
          </button>
        )}
      </div>
      <p className={cn("mt-1 text-xs", tone)} data-testid="import-confidenza">Affidabilità della lettura: {imp.estrazione.confidenza}</p>
      {imp.pratica_duplicata_id && (
        <p className="mt-2 font-medium text-rose-800" data-testid="import-duplicato">
          Attenzione: esiste già una pratica con numero atto "{imp.estrazione.pratica.numero_atto}".
        </p>
      )}
      {imp.estrazione.avvisi.length > 0 && (
        <ul className="mt-2 list-disc space-y-0.5 pl-5 text-amber-900" data-testid="import-avvisi">
          {imp.estrazione.avvisi.map((a) => <li key={a}>{a}</li>)}
        </ul>
      )}
    </div>
  );
}

interface Props {
  initialImport?: ImportazioneOut | null;
  initialClienteId?: string;
  allowImport?: boolean;
  onSaved: (d: PraticaDettaglio) => void;
  footerExtra?: React.ReactNode;
}

export default function PraticaWizard({ initialImport = null, initialClienteId = "", allowImport = false, onSaved, footerExtra }: Props) {
  const [step, setStep] = useState(0);
  const [imp, setImp] = useState<ImportazioneOut | null>(initialImport);
  const [mode, setMode] = useState<"esistente" | "nuovo">(initialImport && !initialImport.cliente_esistente ? "nuovo" : "esistente");
  const [clienteId, setClienteId] = useState(initialImport?.cliente_esistente?.id ?? initialClienteId);
  const [nuovo, setNuovo] = useState<ClienteIn>(initialImport ? clienteFromImport(initialImport) : EMPTY_CLIENTE);
  const [atto, setAtto] = useState<Atto>(initialImport ? attoFromImport(initialImport) : EMPTY_ATTO);

  const applyImport = (r: ImportazioneOut) => {
    setImp(r);
    setMode(r.cliente_esistente ? "esistente" : "nuovo");
    if (r.cliente_esistente) setClienteId(r.cliente_esistente.id);
    else setNuovo(clienteFromImport(r));
    setAtto(attoFromImport(r));
    setStep(0);
  };

  const clienti = useQuery({ queryKey: ["clienti", ""], queryFn: () => apiGet<ClienteListItem[]>("/clienti") });
  const unica = atto.cadenza_rate === "Unica soluzione";
  const piano: PianoIn = {
    data_prima_scadenza: atto.data_prima_scadenza,
    importo_totale: num(atto.importo_totale),
    numero_rate: unica ? 1 : Number(atto.numero_rate),
    cadenza_rate: atto.cadenza_rate,
    a_fine_trimestre: atto.cadenza_rate === "Trimestrale" && atto.a_fine_trimestre,
    tasso_interessi: num(atto.tasso_interessi || "0") || 0,
    decorrenza_interessi: atto.decorrenza_interessi || null,
    rata_minima: atto.tipo_atto === "Rottamazione" || atto.tipo_atto === "Rottamazione quinquies" ? 100 : 0,
    rata_costante: atto.tipo_atto === "Rottamazione quinquies",
  };
  const anteprima = useQuery({
    queryKey: ["anteprima", piano],
    queryFn: () => apiPost<RataAnteprima[]>("/pratiche/anteprima", piano),
    enabled: step === 2,
  });

  // Same tax code already in the archive (e.g. created by a previous document in the queue).
  const cfMatch =
    mode === "nuovo" && nuovo.codice_fiscale_piva.trim()
      ? clienti.data?.find((c) => c.codice_fiscale_piva.toUpperCase() === nuovo.codice_fiscale_piva.trim().toUpperCase())
      : undefined;
  const clienteNome =
    mode === "esistente" ? clienti.data?.find((c) => c.id === clienteId)?.ragione_sociale ?? "" : nuovo.ragione_sociale;

  const save = useMutation({
    mutationFn: async () => {
      let cid = clienteId;
      if (mode === "nuovo") cid = (await apiPost<Cliente>("/clienti/trova-o-crea", normalizeCliente(nuovo))).id; // stesso CF = stesso cliente
      const body: PraticaIn = {
        ...piano,
        cliente_id: cid,
        tipo_atto: atto.tipo_atto as TipoAtto,
        numero_atto: atto.numero_atto.trim(),
        ente: atto.ente as Ente,
        data_notifica: atto.data_notifica || null,
        stato_pratica: "Attiva",
        note: atto.note.trim() || null,
        documento_id: imp?.documento.id ?? null,
        cartelle: imp?.estrazione.pratica.cartelle ?? [],
        piano_ufficiale: usaPianoDoc ? pianoDoc : null,
        tramite_studio: atto.tipo_atto === "Avviso Bonario" && atto.tramite_studio,
      };
      return apiPost<PraticaDettaglio>("/pratiche", body);
    },
    onSuccess: (d) => {
      queryClient.invalidateQueries();
      toast.success(`Pratica salvata: ${d.scadenze.length} rate generate`);
      onSaved(d);
    },
    onError: (e) => toast.error(errorMessage(e, "Salvataggio non riuscito")),
  });

  const next = () => {
    if (step === 0) {
      if (mode === "esistente" && !clienteId) return toast.error("Seleziona un cliente");
      if (mode === "nuovo" && (!nuovo.ragione_sociale.trim() || !nuovo.codice_fiscale_piva.trim()))
        return toast.error("Ragione sociale e codice fiscale sono obbligatori");
    }
    if (step === 1) {
      if (!atto.tipo_atto || !atto.ente || !atto.numero_atto.trim()) return toast.error("Tipo atto, numero atto ed ente sono obbligatori");
      if (!atto.data_prima_scadenza) return toast.error("Inserisci la data della prima scadenza");
      if (!(piano.importo_totale > 0)) return toast.error("Inserisci un importo totale valido");
      if (!unica && !(Number.isInteger(piano.numero_rate) && piano.numero_rate >= 1 && piano.numero_rate <= 240))
        return toast.error("Numero rate non valido (1–240)");
    }
    setStep((s) => s + 1);
  };

  const setA = (k: keyof Atto) => (v: string) =>
    setAtto((a) => {
      const n = { ...a, [k]: v };
      if (k === "tipo_atto" && v === "Avviso Bonario") {
        // Regola AdE per gli avvisi bonari: trimestrali, rate successive a fine trimestre, 3,5% annuo
        Object.assign(n, { cadenza_rate: "Trimestrale", a_fine_trimestre: true, tasso_interessi: "3,5", decorrenza_interessi: decorrenzaBonario(a.data_notifica) });
      } else if (k === "tipo_atto" && v === "Cartella Esattoriale") {
        // Rateizzazione ADER (art. 19 DPR 602/73): mensile, 4,5% annuo
        Object.assign(n, { cadenza_rate: a.cadenza_rate === "Unica soluzione" ? "Mensile" : a.cadenza_rate, a_fine_trimestre: false, tasso_interessi: a.ente === "INPS" ? TASSO_CARTELLE_INPS : TASSI_DEFAULT["Cartella Esattoriale"], decorrenza_interessi: "" });
      } else if (k === "tipo_atto" && v === "Rottamazione quinquies") {
        // Rottamazione-quinquies (L. 199/2025): fino a 54 rate bimestrali a fine mese dal 31/07/2026, 3% annuo dal 1° agosto 2026
        Object.assign(n, { cadenza_rate: "Bimestrale", a_fine_trimestre: false, tasso_interessi: TASSI_DEFAULT["Rottamazione quinquies"], decorrenza_interessi: DECORRENZA_ROTTAMAZIONE, data_prima_scadenza: a.data_prima_scadenza || PRIMA_RATA_ROTTAMAZIONE });
      } else if (k === "tipo_atto" && v === "Rottamazione") {
        // Rottamazioni precedenti: stessi valori di partenza della quinquies, modificabili
        Object.assign(n, { cadenza_rate: "Bimestrale", a_fine_trimestre: false, tasso_interessi: TASSI_DEFAULT.Rottamazione, decorrenza_interessi: DECORRENZA_ROTTAMAZIONE, data_prima_scadenza: a.data_prima_scadenza || PRIMA_RATA_ROTTAMAZIONE });
      } else if (k === "cadenza_rate" && v === "Bimestrale" && (a.tipo_atto === "Rottamazione" || a.tipo_atto === "Rottamazione quinquies") && !a.data_prima_scadenza) {
        n.data_prima_scadenza = PRIMA_RATA_ROTTAMAZIONE;
      } else if (k === "ente" && a.tipo_atto === "Cartella Esattoriale") {
        // Cartelle INPS (contributi previdenziali): 4,65%; erariali 4,5%
        n.tasso_interessi = v === "INPS" ? TASSO_CARTELLE_INPS : TASSI_DEFAULT["Cartella Esattoriale"]!;
      } else if (k === "data_notifica" && a.tipo_atto === "Avviso Bonario") {
        n.decorrenza_interessi = decorrenzaBonario(v);
      }
      if (k === "data_prima_scadenza") setPrimaAuto(false);
      return n;
    });

  // Avviso bonario: prima scadenza = 60 giorni (30 se ricevuto tramite lo studio) dalla notifica, esclusa la sospensione 1/8–4/9.
  const [primaAuto, setPrimaAuto] = useState(false);
  const bonario = atto.tipo_atto === "Avviso Bonario" && !!atto.data_notifica;
  const primaCalc = useQuery({
    queryKey: ["prima-scadenza", atto.data_notifica, atto.tramite_studio],
    queryFn: () => apiGet<PrimaScadenzaOut>(`/pratiche/prima-scadenza?data_notifica=${atto.data_notifica}&tramite_studio=${atto.tramite_studio}`),
    enabled: bonario,
  });
  const primaSuggerita = bonario ? primaCalc.data?.data_effettiva : undefined;
  if (primaSuggerita && atto.data_prima_scadenza !== primaSuggerita && (!atto.data_prima_scadenza || primaAuto)) {
    setPrimaAuto(true);
    setAtto((a) => ({ ...a, data_prima_scadenza: primaSuggerita }));
  }

  // Piano completo nel documento (es. accoglimento ADER "alla francese"): si salva così com'è.
  const pianoDoc = imp?.estrazione.piano_documento ?? [];
  const docCompleto = pianoDoc.length > 1 && pianoDoc.every((r) => r.data_scadenza && r.importo != null);
  const [usaDoc, setUsaDoc] = useState(true);
  const usaPianoDoc = docCompleto && usaDoc;
  const rateDoc: RataAnteprima[] = pianoDoc.map((r) => ({
    numero_rata: r.numero_rata, data_scadenza_nominale: r.data_scadenza ?? "", data_scadenza_effettiva: r.data_scadenza ?? "", slittata: false,
    quota_capitale: r.quota_capitale ?? (r.importo ?? 0) - (r.interessi ?? 0), interessi: r.interessi ?? 0, importo_rata: r.importo ?? 0,
  }));
  const rate = usaPianoDoc ? rateDoc : anteprima.data ?? [];
  const slittate = rate.filter((r) => r.slittata).length;
  const conInteressi = rate.some((r) => r.interessi > 0);

  // Comparison with the instalments written in the document.
  const pianoAtto = imp?.estrazione.piano_documento ?? [];
  const hasAtto = pianoAtto.length > 0 && !usaPianoDoc;
  const byNum = new Map<number, RataAtto>(pianoAtto.map((r) => [r.numero_rata, r]));
  const dateDiff = (r: RataAnteprima) => {
    const a = byNum.get(r.numero_rata);
    return !!a?.data_scadenza && a.data_scadenza !== r.data_scadenza_effettiva;
  };
  const impDiff = (r: RataAnteprima) => {
    const a = byNum.get(r.numero_rata);
    return a?.importo != null && Math.abs(a.importo - r.importo_rata) > 0.009;
  };
  const differenze = rate.filter((r) => dateDiff(r) || impDiff(r)).length;
  const extraAtto = pianoAtto.filter((a) => a.numero_rata > rate.length);
  const cols = (hasAtto ? 6 : 4) + (rate.some((r) => r.interessi > 0) ? 2 : 0);

  return (
    <div className="max-w-5xl rounded-xl border bg-card p-6 shadow-xs sm:p-8" data-testid="pratica-wizard">
      {allowImport && step === 0 && !imp && <ImportaDocumento onEstratto={applyImport} />}
      {imp && <ImportBanner imp={imp} onRemove={allowImport ? () => setImp(null) : undefined} />}
      <Stepper step={step} />

      {step === 0 && (
        <div className="animate-fade-up space-y-5" data-testid="wizard-step-cliente">
          <div className="inline-flex rounded-lg border bg-muted p-1">
            {(["esistente", "nuovo"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                data-testid={`mode-cliente-${m}`}
                className={cn(
                  "rounded-md px-4 py-1.5 text-sm transition-colors duration-150",
                  mode === m ? "bg-white font-medium text-slate-900 shadow-xs" : "text-muted-foreground hover:text-slate-900",
                )}
              >
                {m === "esistente" ? "Cliente esistente" : "Crea nuovo cliente"}
              </button>
            ))}
          </div>
          {imp?.cliente_esistente && mode === "esistente" && clienteId === imp.cliente_esistente.id && (
            <p className="text-sm text-sky-900" data-testid="import-cliente-esistente">
              Cliente già in archivio: <strong>{imp.cliente_esistente.ragione_sociale}</strong> (riconosciuto dal codice fiscale).
            </p>
          )}
          {cfMatch && (
            <div className="flex flex-wrap items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900" data-testid="cf-match-banner">
              <UserCheck className="size-4" />
              <span>
                Esiste già <strong>{cfMatch.ragione_sociale}</strong> con questo codice fiscale.
              </span>
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setMode("esistente");
                  setClienteId(cfMatch.id);
                }}
                data-testid="btn-usa-cliente-esistente"
              >
                Usa il cliente esistente
              </Button>
            </div>
          )}
          {mode === "esistente" ? (
            <div className="max-w-md space-y-1.5">
              <Label>Cliente *</Label>
              <FieldSelect
                testid="select-cliente"
                placeholder={clienti.isError ? "Clienti non disponibili" : "Seleziona un cliente"}
                value={clienteId}
                onChange={setClienteId}
                options={(clienti.data ?? []).map((c) => ({ value: c.id, label: `${c.ragione_sociale} — ${c.codice_fiscale_piva}` }))}
              />
            </div>
          ) : (
            <ClienteFields value={nuovo} onChange={setNuovo} />
          )}
        </div>
      )}

      {step === 1 && (
        <div className="grid animate-fade-up gap-4 sm:grid-cols-2" data-testid="wizard-step-atto">
          <div className="space-y-1.5">
            <Label>Tipo atto *</Label>
            <FieldSelect testid="select-tipo-atto" placeholder="Seleziona" value={atto.tipo_atto} onChange={setA("tipo_atto")} options={TIPI_ATTO.map((t) => ({ value: t, label: t }))} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="num-atto">Numero atto *</Label>
            <Input id="num-atto" className="font-mono" value={atto.numero_atto} onChange={(e) => setA("numero_atto")(e.target.value)} data-testid="input-numero-atto" />
          </div>
          <div className="space-y-1.5">
            <Label>Ente *</Label>
            <FieldSelect testid="select-ente" placeholder="Seleziona" value={atto.ente} onChange={setA("ente")} options={ENTI.map((t) => ({ value: t, label: t }))} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="data-notifica">Data notifica</Label>
            <Input id="data-notifica" type="date" value={atto.data_notifica} onChange={(e) => setA("data_notifica")(e.target.value)} data-testid="input-data-notifica" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="importo">Importo totale (€) *</Label>
            <Input id="importo" inputMode="decimal" placeholder="Es. 4800,00" className="font-mono" value={atto.importo_totale} onChange={(e) => setA("importo_totale")(e.target.value)} data-testid="input-importo-totale" />
          </div>
          <div className="space-y-1.5">
            <Label>Cadenza rate *</Label>
            <FieldSelect testid="select-cadenza" placeholder="Seleziona" value={atto.cadenza_rate} onChange={setA("cadenza_rate")} options={CADENZE.map((t) => ({ value: t, label: t }))} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="num-rate">Numero rate *</Label>
            <Input id="num-rate" type="number" min={1} max={240} disabled={unica} value={unica ? "1" : atto.numero_rate} onChange={(e) => setA("numero_rate")(e.target.value)} data-testid="input-numero-rate" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="prima-scad">Data prima scadenza *</Label>
            <Input id="prima-scad" type="date" value={atto.data_prima_scadenza} onChange={(e) => setA("data_prima_scadenza")(e.target.value)} data-testid="input-data-prima-scadenza" />
            {primaSuggerita && (
              <p className="text-xs text-slate-500" data-testid="prima-scadenza-suggerita">
                {primaCalc.data?.giorni} giorni dalla notifica senza 1/8–4/9: <span className="font-mono">{formatData(primaSuggerita)}</span>
                {atto.data_prima_scadenza !== primaSuggerita && (
                  <button type="button" className="ml-2 font-medium text-sky-700 underline-offset-2 hover:underline" onClick={() => { setPrimaAuto(true); setAtto((a) => ({ ...a, data_prima_scadenza: primaSuggerita })); }} data-testid="usa-prima-scadenza-suggerita">Usa questa data</button>
                )}
              </p>
            )}
          </div>
          {atto.tipo_atto === "Avviso Bonario" && (
            <label className="flex items-center gap-2 text-sm sm:col-span-2">
              <Checkbox checked={atto.tramite_studio} onCheckedChange={(v) => setAtto((a) => ({ ...a, tramite_studio: v === true }))} data-testid="input-tramite-studio" />
              Ricevuto tramite lo studio (prima rata entro 30 giorni invece di 60)
            </label>
          )}
          {atto.cadenza_rate === "Trimestrale" && (
            <label className="flex items-center gap-2 text-sm sm:col-span-2">
              <Checkbox checked={atto.a_fine_trimestre} onCheckedChange={(v) => setAtto((a) => ({ ...a, a_fine_trimestre: v === true }))} data-testid="input-fine-trimestre" />
              Rate successive alla prima a fine mese, ogni 3 mesi dalla prima (regola Agenzia per gli avvisi bonari)
            </label>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="tasso">Interessi di dilazione (% annuo)</Label>
            <Input id="tasso" inputMode="decimal" className="font-mono" value={atto.tasso_interessi} onChange={(e) => setA("tasso_interessi")(e.target.value)} data-testid="input-tasso-interessi" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="decorrenza">Interessi calcolati dal</Label>
            <Input id="decorrenza" type="date" value={atto.decorrenza_interessi} onChange={(e) => setA("decorrenza_interessi")(e.target.value)} data-testid="input-decorrenza-interessi" />
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="note-pratica">Note</Label>
            <Textarea id="note-pratica" value={atto.note} onChange={(e) => setA("note")(e.target.value)} data-testid="input-note-pratica" />
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="animate-fade-up space-y-4" data-testid="wizard-step-anteprima">
          {docCompleto && (
            <label className="flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-950" data-testid="usa-piano-documento">
              <Checkbox className="mt-0.5" checked={usaDoc} onCheckedChange={(v) => setUsaDoc(v === true)} data-testid="usa-piano-documento-check" />
              <span>
                <strong>Usa il piano scritto nel documento ({pianoDoc.length} rate)</strong>
                <span className="block text-xs text-emerald-900/80">Date e importi esatti dell'ente (consigliato per i piani ADER). Togli la spunta per vedere il piano ricalcolato dall'app.</span>
              </span>
            </label>
          )}
          <div className="grid gap-3 rounded-lg border bg-slate-50 p-4 text-sm sm:grid-cols-4">
            <div><p className="text-muted-foreground">Cliente</p><p className="font-medium" data-testid="anteprima-cliente">{clienteNome}</p></div>
            <div><p className="text-muted-foreground">Atto</p><p className="font-medium">{atto.tipo_atto} · <span className="font-mono">{atto.numero_atto}</span></p></div>
            <div><p className="text-muted-foreground">Ente</p><p className="font-medium">{atto.ente}</p></div>
            <div><p className="text-muted-foreground">Totale</p><p className="font-mono font-medium">{formatEuro(piano.importo_totale)}</p></div>
          </div>
          {!unica && rate.length > 0 && rate.length < piano.numero_rate && (
            <p className="flex items-center gap-2 rounded-md border border-sky-200 bg-sky-50 px-3 py-2 text-sm text-sky-900" data-testid="anteprima-rate-ridotte-info">
              <Info className="size-4" /> Rate ridotte da {piano.numero_rate} a {rate.length}: ogni rata della rottamazione deve essere almeno 100 €.
            </p>
          )}
          {slittate > 0 && (
            <p className="flex items-center gap-2 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900" data-testid="anteprima-slittate-info">
              <Info className="size-4" /> {slittate} {slittate === 1 ? "rata è stata spostata" : "rate sono state spostate"} al primo giorno feriale successivo.
            </p>
          )}
          {hasAtto && rate.length > 0 && (
            <p
              className={cn(
                "flex items-center gap-2 rounded-md border px-3 py-2 text-sm",
                differenze || extraAtto.length ? "border-rose-200 bg-rose-50 text-rose-900" : "border-emerald-200 bg-emerald-50 text-emerald-900",
              )}
              data-testid="confronto-atto-summary"
            >
              <Info className="size-4" />
              {differenze || extraAtto.length
                ? `Confronto con l'atto: ${differenze} ${differenze === 1 ? "rata differisce" : "rate differiscono"} per data o importo${extraAtto.length ? `; l'atto riporta ${pianoAtto.length} rate, il piano ne ha ${rate.length}` : ""}. Le celle evidenziate mostrano cosa c'è scritto nell'atto.`
                : "Confronto con l'atto: date e importi coincidono con il piano ricalcolato."}
            </p>
          )}
          <div className="overflow-hidden rounded-lg border" data-testid="anteprima-piano-table">
            <Table>
              <TableHeader>
                <TableRow className="bg-slate-50 hover:bg-slate-50">
                  {["Rata", "Data teorica", "Scadenza effettiva", ...(conInteressi ? ["Capitale", "Interessi"] : []), conInteressi ? "Totale rata" : "Importo", ...(hasAtto ? ["Nell'atto: data", "Nell'atto: importo"] : [])].map((h) => (
                    <TableHead key={h} className="text-xs font-semibold uppercase tracking-[0.08em] text-slate-500">{h}</TableHead>
                  ))}
                </TableRow>
              </TableHeader>
              <TableBody>
                {anteprima.isLoading && (
                  <TableRow><TableCell colSpan={cols} className="py-8 text-center text-muted-foreground">Calcolo del piano…</TableCell></TableRow>
                )}
                {anteprima.isError && (
                  <TableRow><TableCell colSpan={cols} className="py-8 text-center text-rose-700">Impossibile calcolare il piano. Controlla i dati.</TableCell></TableRow>
                )}
                {rate.map((r) => {
                  const a = byNum.get(r.numero_rata);
                  return (
                    <TableRow key={r.numero_rata} data-testid={`anteprima-rata-${r.numero_rata}`}>
                      <TableCell className="font-mono">{r.numero_rata}/{rate.length}</TableCell>
                      <TableCell className={cn("font-mono text-sm", r.slittata && "text-muted-foreground line-through")}>
                        {formatData(r.data_scadenza_nominale)}
                      </TableCell>
                      <TableCell className="font-mono text-sm" data-testid="anteprima-data-effettiva">
                        {formatData(r.data_scadenza_effettiva)}
                        <span className="ml-2 font-sans text-xs text-muted-foreground">{giornoSettimana(r.data_scadenza_effettiva)}</span>
                        {r.slittata && <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 font-sans text-[11px] text-amber-900">slittata</span>}
                      </TableCell>
                      {conInteressi && (
                        <>
                          <TableCell className="font-mono text-sm text-muted-foreground">{formatEuro(r.quota_capitale)}</TableCell>
                          <TableCell className="font-mono text-sm text-muted-foreground" data-testid="anteprima-interessi">{formatEuro(r.interessi)}</TableCell>
                        </>
                      )}
                      <TableCell className="font-mono">{formatEuro(r.importo_rata)}</TableCell>
                      {hasAtto && (
                        <>
                          <TableCell
                            className={cn("font-mono text-sm", dateDiff(r) ? "bg-rose-50 font-semibold text-rose-800" : "text-muted-foreground")}
                            data-testid="confronto-data-atto"
                            data-diff={dateDiff(r) ? "true" : "false"}
                          >
                            {a?.data_scadenza ? formatData(a.data_scadenza) : "—"}
                          </TableCell>
                          <TableCell
                            className={cn("font-mono text-sm", impDiff(r) ? "bg-rose-50 font-semibold text-rose-800" : "text-muted-foreground")}
                            data-testid="confronto-importo-atto"
                            data-diff={impDiff(r) ? "true" : "false"}
                          >
                            {a?.importo != null ? formatEuro(a.importo) : "—"}
                          </TableCell>
                        </>
                      )}
                    </TableRow>
                  );
                })}
                {extraAtto.map((a) => (
                  <TableRow key={`extra-${a.numero_rata}`} className="bg-rose-50/60" data-testid={`confronto-extra-${a.numero_rata}`}>
                    <TableCell className="font-mono text-rose-800">{a.numero_rata}</TableCell>
                    <TableCell colSpan={conInteressi ? 5 : 3} className="text-sm text-rose-800">Rata presente nell'atto ma non nel piano ricalcolato</TableCell>
                    <TableCell className="font-mono text-sm font-semibold text-rose-800">{a.data_scadenza ? formatData(a.data_scadenza) : "—"}</TableCell>
                    <TableCell className="font-mono text-sm font-semibold text-rose-800">{a.importo != null ? formatEuro(a.importo) : "—"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
              {rate.length > 0 && (
                <TableFooter>
                  <TableRow>
                    <TableCell colSpan={3} className="font-medium">Totale piano</TableCell>
                    {conInteressi && (
                      <>
                        <TableCell className="font-mono text-sm">{formatEuro(rate.reduce((s, r) => s + r.quota_capitale, 0))}</TableCell>
                        <TableCell className="font-mono text-sm" data-testid="anteprima-totale-interessi">{formatEuro(rate.reduce((s, r) => s + r.interessi, 0))}</TableCell>
                      </>
                    )}
                    <TableCell className="font-mono font-semibold" data-testid="anteprima-totale">
                      {formatEuro(rate.reduce((s, r) => s + r.importo_rata, 0))}
                    </TableCell>
                    {hasAtto && (
                      <>
                        <TableCell />
                        <TableCell className="font-mono text-sm text-muted-foreground" data-testid="confronto-totale-atto">
                          {formatEuro(pianoAtto.reduce((s, r) => s + (r.importo ?? 0), 0))}
                        </TableCell>
                      </>
                    )}
                  </TableRow>
                </TableFooter>
              )}
            </Table>
          </div>
        </div>
      )}

      <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t pt-6">
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setStep((s) => s - 1)} disabled={step === 0 || save.isPending} data-testid="wizard-back">
            <ArrowLeft className="size-4" /> Indietro
          </Button>
          {footerExtra}
        </div>
        {step < 2 ? (
          <Button onClick={next} data-testid={step === 1 ? "btn-anteprima-rate" : "wizard-next"}>
            {step === 1 ? "Genera anteprima" : "Avanti"} <ArrowRight className="size-4" />
          </Button>
        ) : (
          <Button onClick={() => save.mutate()} disabled={save.isPending || rate.length === 0} data-testid="btn-salva-pratica">
            <Save className="size-4" /> {save.isPending ? "Salvataggio…" : "Conferma e salva pratica"}
          </Button>
        )}
      </div>
    </div>
  );
}
