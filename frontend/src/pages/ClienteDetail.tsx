import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, FileDown, FilePlus2, Mail, Pencil, UserRound } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import ClienteFormDialog from "@/components/ClienteFormDialog";
import { DecadenzaBadge } from "@/components/DecadenzaPanel";
import DocumentiPratica from "@/components/DocumentiPratica";
import ConfrontoPianoAde from "@/components/ConfrontoPianoAde";
import RegistraPagamenti from "@/components/RegistraPagamenti";
import RegistroAttivita from "@/components/RegistroAttivita";
import RegistraRateAder, { rateAderScadute } from "@/components/RegistraRateAder";
import CartellePratica from "@/components/CartellePratica";
import InviaPiano from "@/components/InviaPiano";
import StoricoInvii, { PromemoriaCliente } from "@/components/StoricoInvii";
import FieldSelect from "@/components/FieldSelect";
import ScadenzeTable from "@/components/ScadenzeTable";
import { apiDownload, apiGet, apiPatch, errorMessage } from "@/lib/api";
import { formatData, formatEuro } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { ClienteDettaglio, DecadenzaItem, Pratica, Riepilogo, ScadenzaRow, StatoPratica } from "@/lib/types";
import { STATI_PRATICA } from "@/lib/types";
import { cn } from "@/lib/utils";

async function scaricaPdf(path: string, nome: string) {
  try {
    await apiDownload(path, nome);
  } catch (e) {
    toast.error(errorMessage(e, "PDF non disponibile"));
  }
}

function RiepilogoCliente({ scadenze, oggi, clienteId, pratiche }: { scadenze: ScadenzaRow[]; oggi: string; clienteId: string; pratiche: Pratica[] }) {
  const totale = scadenze.reduce((s, x) => s + x.importo_rata, 0);
  const versato = scadenze.filter((x) => x.stato === "Pagata").reduce((s, x) => s + x.importo_rata, 0);
  const scadute = scadenze.filter((x) => x.stato !== "Pagata" && x.data_scadenza_effettiva < oggi);
  const prossima = scadenze.filter((x) => x.stato !== "Pagata" && x.data_scadenza_effettiva >= oggi)
    .sort((a, b) => a.data_scadenza_effettiva.localeCompare(b.data_scadenza_effettiva))[0];
  const pct = totale > 0 ? (versato / totale) * 100 : 0;
  const box = "rounded-lg border bg-card p-4 shadow-xs";
  return (
    <div className="mb-8 animate-fade-up" data-testid="riepilogo-cliente">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className={box}>
          <p className="text-xs text-muted-foreground">Totale dei piani</p>
          <p className="mt-1 font-mono text-xl font-semibold" data-testid="riepilogo-totale">{formatEuro(totale)}</p>
          <p className="text-xs text-muted-foreground">{scadenze.length} rate</p>
        </div>
        <div className={box}>
          <p className="text-xs text-muted-foreground">Già versato</p>
          <p className="mt-1 font-mono text-xl font-semibold text-emerald-700" data-testid="riepilogo-versato">{formatEuro(versato)}</p>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-emerald-500 transition-[width] duration-500" style={{ width: `${pct}%` }} />
          </div>
        </div>
        <div className={box}>
          <p className="text-xs text-muted-foreground">Resta da pagare</p>
          <p className="mt-1 font-mono text-xl font-semibold" data-testid="riepilogo-residuo">{formatEuro(totale - versato)}</p>
          <p className="text-xs text-muted-foreground" data-testid="riepilogo-prossima">
            {prossima ? `Prossima: ${formatData(prossima.data_scadenza_effettiva)} · ${formatEuro(prossima.importo_rata)}` : "Nessuna rata futura"}
          </p>
        </div>
        <div className={cn(box, scadute.length > 0 && "border-rose-200 bg-rose-50")}>
          <p className="text-xs text-muted-foreground">Rate scadute non pagate</p>
          <p className={cn("mt-1 font-mono text-xl font-semibold", scadute.length > 0 && "text-rose-700")} data-testid="riepilogo-scadute">{scadute.length}</p>
          <p className="text-xs text-muted-foreground">{formatEuro(scadute.reduce((s, x) => s + x.importo_rata, 0))}</p>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button variant="outline" size="sm" onClick={() => scaricaPdf(`/clienti/${clienteId}/piano.pdf`, "piani.pdf")} data-testid="btn-pdf-cliente">
          <FileDown className="size-4" /> PDF di tutte le pratiche
        </Button>
        <Button variant="outline" size="sm" onClick={() => scaricaPdf(`/clienti/${clienteId}/piano.pdf?solo_da_pagare=true`, "rate_da_pagare.pdf")} data-testid="btn-pdf-da-pagare">
          <FileDown className="size-4" /> PDF solo rate da pagare
        </Button>
        <InviaPiano clienteId={clienteId} pratiche={pratiche} />
        <RegistraRateAder rate={rateAderScadute(scadenze, oggi)} />
      </div>
    </div>
  );
}

// Stessi gruppi del PDF "Situazione clienti" (backend/lib/sintesi.py).
const GRUPPI: { nome: string; tipi: string[] }[] = [
  { nome: "Avvisi bonari", tipi: ["Avviso Bonario"] },
  { nome: "Rateizzazioni esattoriali", tipi: ["Cartella Esattoriale"] },
  { nome: "Rottamazioni", tipi: ["Rottamazione", "Rottamazione quinquies"] },
  { nome: "Altri atti", tipi: ["Avviso di Accertamento", "Altro"] },
];

function SintesiAtti({ clienteId, pratiche, scadenze, oggi }: { clienteId: string; pratiche: Pratica[]; scadenze: ScadenzaRow[]; oggi: string }) {
  const gruppi = GRUPPI.map((g) => {
    const ps = pratiche.filter((p) => g.tipi.includes(p.tipo_atto));
    const ids = new Set(ps.map((p) => p.id));
    const aperte = scadenze.filter((s) => ids.has(s.pratica_id) && s.stato !== "Pagata");
    const scadute = aperte.filter((s) => s.data_scadenza_effettiva < oggi);
    return {
      ...g,
      n: ps.length,
      stati: STATI_PRATICA.map((st) => ({ st, n: ps.filter((p) => p.stato_pratica === st).length })).filter((x) => x.n > 0),
      residuo: aperte.reduce((s, x) => s + x.importo_rata, 0),
      scadute: scadute.length,
      scaduto: scadute.reduce((s, x) => s + x.importo_rata, 0),
    };
  }).filter((g) => g.n > 0);
  if (gruppi.length === 0) return null;
  return (
    <div className="mb-6 animate-fade-up" data-testid="sintesi-atti">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">Situazione per tipo di atto</p>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => scaricaPdf(`/clienti/${clienteId}/sintesi.pdf`, "situazione.pdf")} data-testid="btn-pdf-sintesi">
            <FileDown className="size-4" /> PDF situazione
          </Button>
          <InviaPiano clienteId={clienteId} pratiche={pratiche} iniziale="sintesi" label="Invia situazione al cliente" testid="btn-invia-sintesi" variant="outline" />
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {gruppi.map((g) => {
          const slug = g.nome.toLowerCase().replace(/\s+/g, "-");
          return (
            <div key={g.nome} className={cn("rounded-lg border bg-card p-4 shadow-xs", g.scadute > 0 && "border-rose-200")} data-testid={`sintesi-${slug}`}>
              <p className="font-heading text-sm font-semibold text-slate-900">{g.nome}</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {g.stati.map((x) => (
                  <span key={x.st} className={cn("rounded-full px-2 py-0.5 text-xs font-medium", STATO_TONE[x.st])} data-testid={`sintesi-${slug}-${x.st.toLowerCase()}`}>
                    {x.n} {x.n === 1 ? x.st.toLowerCase() : x.st.toLowerCase().slice(0, -1) + "e"}
                  </span>
                ))}
              </div>
              <p className="mt-3 text-xs text-muted-foreground">Residuo da pagare</p>
              <p className="font-mono text-lg font-semibold" data-testid={`sintesi-${slug}-residuo`}>{formatEuro(g.residuo)}</p>
              {g.scadute > 0 && (
                <p className="text-xs font-medium text-rose-700" data-testid={`sintesi-${slug}-scadute`}>
                  {g.scadute} rate scadute · {formatEuro(g.scaduto)}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

const STATO_TONE: Record<StatoPratica, string> = {
  Attiva: "bg-sky-100 text-sky-900",
  Completata: "bg-emerald-100 text-emerald-900",
  Decaduta: "bg-rose-100 text-rose-900",
};

function PraticaCard({ p, scadenze, decadenza }: { p: Pratica; scadenze: ScadenzaRow[]; decadenza?: DecadenzaItem }) {
  const [soglia, setSoglia] = useState(p.soglia_decadenza ? String(p.soglia_decadenza) : "");
  const saveSoglia = useMutation({
    mutationFn: (v: number | null) => apiPatch<Pratica>(`/pratiche/${p.id}/soglia`, { soglia_decadenza: v }),
    onSuccess: () => {
      queryClient.invalidateQueries();
      toast.success("Soglia di decadenza aggiornata");
    },
    onError: (e) => toast.error(errorMessage(e, "Soglia non valida")),
  });
  const pagate = scadenze.filter((s) => s.stato === "Pagata");
  const versato = pagate.reduce((s, x) => s + x.importo_rata, 0);
  const pct = p.importo_totale > 0 ? Math.min(100, (versato / p.importo_totale) * 100) : 0;
  const setStato = useMutation({
    mutationFn: (stato: string) => apiPatch<Pratica>(`/pratiche/${p.id}/stato`, { stato_pratica: stato }),
    onSuccess: () => {
      queryClient.invalidateQueries();
      toast.success("Stato pratica aggiornato");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <div className="rounded-lg border bg-card p-5 shadow-xs" data-testid={`pratica-card-${p.id}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-heading font-semibold text-slate-900">{p.tipo_atto}</p>
          <p className="font-mono text-xs text-muted-foreground">{p.numero_atto}</p>
        </div>
        <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-medium", STATO_TONE[p.stato_pratica])} data-testid="pratica-stato-badge">
          {p.stato_pratica}
        </span>
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-y-2 text-sm">
        <dt className="text-muted-foreground">Ente</dt>
        <dd className="text-right">{p.ente}</dd>
        <dt className="text-muted-foreground">Notifica</dt>
        <dd className="text-right font-mono">{formatData(p.data_notifica)}</dd>
        <dt className="text-muted-foreground">Piano</dt>
        <dd className="text-right">{p.numero_rate} rate · {p.cadenza_rate}</dd>
        <dt className="text-muted-foreground">Importo</dt>
        <dd className="text-right font-mono font-medium">{formatEuro(p.importo_totale)}</dd>
      </dl>
      {decadenza && (
        <div className="mt-3 rounded-md border border-rose-200 bg-rose-50/70 p-2.5 text-xs text-rose-900" data-testid="pratica-decadenza-info">
          <DecadenzaBadge d={decadenza} />
          <p className="mt-1.5">{decadenza.motivo}{decadenza.data_limite ? ` · limite ${formatData(decadenza.data_limite)}` : ""}</p>
        </div>
      )}
      {p.tipo_atto === "Cartella Esattoriale" && (
        <form
          className="mt-3 flex items-center gap-2 text-xs text-muted-foreground"
          onSubmit={(e) => {
            e.preventDefault();
            saveSoglia.mutate(soglia.trim() ? Number(soglia) : null);
          }}
        >
          <span>Decade dopo</span>
          <Input
            type="number"
            min={1}
            placeholder="regola"
            value={soglia}
            onChange={(e) => setSoglia(e.target.value)}
            className="h-7 w-20 bg-white text-xs"
            data-testid={`pratica-soglia-input-${p.id}`}
          />
          <span>rate</span>
          <Button type="submit" size="xs" variant="outline" disabled={saveSoglia.isPending} data-testid={`pratica-soglia-save-${p.id}`}>
            Salva
          </Button>
        </form>
      )}
      <div className="mt-4">
        <div className="flex justify-between text-xs text-muted-foreground">
          <span>{pagate.length}/{scadenze.length} rate pagate</span>
          <span className="font-mono">{formatEuro(versato)}</span>
        </div>
        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-100">
          <div className="h-full rounded-full bg-emerald-500 transition-[width] duration-500" style={{ width: `${pct}%` }} />
        </div>
      </div>
      <div className="mt-4">
        <FieldSelect
          testid={`pratica-stato-select-${p.id}`}
          placeholder="Stato pratica"
          value={p.stato_pratica}
          onChange={(v) => setStato.mutate(v)}
          options={STATI_PRATICA.map((s) => ({ value: s, label: `Stato: ${s}` }))}
        />
      </div>
      <CartellePratica p={p} />
      <RegistraPagamenti p={p} scadenze={scadenze} />
      <Button className="mt-2 w-full" variant="ghost" size="sm" onClick={() => scaricaPdf(`/clienti/${p.cliente_id}/piano.pdf?pratica_id=${p.id}`, "piano.pdf")} data-testid={`btn-pdf-pratica-${p.id}`}>
        <FileDown className="size-4" /> Scarica piano PDF
      </Button>
      <DocumentiPratica praticaId={p.id} />
      <ConfrontoPianoAde p={p} scadenze={scadenze} />
    </div>
  );
}

export default function ClienteDetail() {
  const { id = "" } = useParams();
  const [editing, setEditing] = useState(false);
  const q = useQuery({ queryKey: ["cliente", id], queryFn: () => apiGet<ClienteDettaglio>(`/clienti/${id}`) });
  const dec = useQuery({ queryKey: ["decadenza"], queryFn: () => apiGet<DecadenzaItem[]>("/decadenza") });
  const decByPratica = new Map((dec.isError ? [] : dec.data ?? []).map((x) => [x.pratica_id, x]));
  const riepilogo = useQuery({ queryKey: ["riepilogo"], queryFn: () => apiGet<Riepilogo>("/scadenze/riepilogo") });
  const d = q.isError ? undefined : q.data;
  const c = d?.cliente;

  return (
    <div>
      <Link to="/clienti" className="mb-4 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-slate-900" data-testid="back-to-clienti">
        <ArrowLeft className="size-4" /> Tutti i clienti
      </Link>

      <div className="mb-8 flex animate-fade-up flex-col gap-4 rounded-xl border bg-card p-6 shadow-xs md:flex-row md:items-start md:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-sky-700">Scheda cliente</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight" data-testid="cliente-detail-nome">
            {c?.ragione_sociale ?? (q.isLoading ? "Caricamento…" : "Cliente non disponibile")}
          </h1>
          {c && (
            <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted-foreground">
              <span className="font-mono text-slate-800" data-testid="cliente-detail-cf">{c.codice_fiscale_piva}</span>
              {c.email && <span className="inline-flex items-center gap-1.5"><Mail className="size-3.5" />{c.email}</span>}
              {c.referente_studio && <span className="inline-flex items-center gap-1.5"><UserRound className="size-3.5" />Ref. {c.referente_studio}</span>}
            </div>
          )}
          {c?.note && <p className="mt-3 max-w-2xl text-sm">{c.note}</p>}
          {c && <PromemoriaCliente c={c} />}
        </div>
        {c && (
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setEditing(true)} data-testid="btn-modifica-cliente">
              <Pencil className="size-4" /> Modifica
            </Button>
            <Link to={`/pratiche/nuova?cliente=${c.id}`} className={buttonVariants()} data-testid="btn-nuova-pratica-cliente">
              <FilePlus2 className="size-4" /> Nuova pratica
            </Link>
          </div>
        )}
      </div>

      {d && riepilogo.data && <SintesiAtti clienteId={d.cliente.id} pratiche={d.pratiche} scadenze={d.scadenze} oggi={riepilogo.data.oggi} />}
      {d && d.scadenze.length > 0 && riepilogo.data && <RiepilogoCliente scadenze={d.scadenze} oggi={riepilogo.data.oggi} clienteId={d.cliente.id} pratiche={d.pratiche} />}

      <h2 className="mb-3 text-xl font-semibold tracking-tight">Pratiche</h2>
      {d && d.pratiche.length === 0 && (
        <p className="mb-8 rounded-lg border border-dashed p-6 text-sm text-muted-foreground" data-testid="pratiche-empty">
          Nessuna pratica registrata per questo cliente.
        </p>
      )}
      <div className="mb-10 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {d?.pratiche.map((p) => (
          <PraticaCard key={p.id} p={p} decadenza={decByPratica.get(p.id)} scadenze={d.scadenze.filter((s) => s.pratica_id === p.id)} />
        ))}
      </div>

      <h2 className="mb-3 text-xl font-semibold tracking-tight">Storico scadenze</h2>
      <ScadenzeTable
        rows={d?.scadenze ?? []}
        loading={q.isLoading}
        error={q.isError}
        showCliente={false}
        emptyText="Nessuna rata per questo cliente."
      />
      {c && <StoricoInvii clienteId={c.id} />}
      {c && (
        <div className="mt-10">
          <h2 className="mb-3 text-xl font-semibold tracking-tight">Registro attività</h2>
          <RegistroAttivita clienteId={c.id} mostraCliente={false} />
        </div>
      )}
      {c && <ClienteFormDialog open={editing} onOpenChange={setEditing} cliente={c} />}
    </div>
  );
}
