import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { AlertTriangle, CalendarRange, Download, FilePlus2, RotateCcw, Timer } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import DecadenzaPanel from "@/components/DecadenzaPanel";
import FieldSelect from "@/components/FieldSelect";
import PageHeader from "@/components/PageHeader";
import ReportMensile from "@/components/ReportMensile";
import GoogleSheetsSync from "@/components/GoogleSheetsSync";
import ScadenzeTable from "@/components/ScadenzeTable";
import { apiDownload, apiGet, errorMessage } from "@/lib/api";
import { formatData, formatEuro } from "@/lib/format";
import type { ClienteListItem, DecadenzaItem, Riepilogo, ScadenzaRow } from "@/lib/types";
import { STATI_SCADENZA, TIPI_ATTO } from "@/lib/types";
import { cn } from "@/lib/utils";

const ALL = "__all";
interface Filters {
  cliente_id: string;
  tipo_atto: string;
  stato: string;
  referente: string;
  dal: string;
  al: string;
}
const EMPTY: Filters = { cliente_id: ALL, tipo_atto: ALL, stato: ALL, referente: ALL, dal: "", al: "" };

function toQuery(f: Filters): string {
  const p = new URLSearchParams();
  (Object.keys(f) as (keyof Filters)[]).forEach((k) => {
    if (f[k] && f[k] !== ALL) p.set(k, f[k]);
  });
  return p.toString();
}

function Kpi({
  label, value, sub, icon: Icon, tone, testid, delay,
}: {
  label: string; value: string; sub: string; icon: typeof Timer; tone: string; testid: string; delay: number;
}) {
  return (
    <div
      className="relative animate-fade-up overflow-hidden rounded-xl border bg-card p-5 shadow-xs transition-shadow duration-150 hover:shadow-sm"
      style={{ animationDelay: `${delay}ms` }}
      data-testid={testid}
    >
      <div className={cn("absolute inset-x-0 top-0 h-1", tone)} />
      <div className="flex items-start justify-between">
        <p className="text-xs font-semibold uppercase tracking-[0.08em] text-slate-500">{label}</p>
        <Icon className="size-4 text-slate-400" />
      </div>
      <p className="mt-3 font-mono text-[28px] font-medium tracking-tight text-slate-900" data-testid={`${testid}-value`}>
        {value}
      </p>
      <p className="mt-1 text-sm text-muted-foreground" data-testid={`${testid}-sub`}>{sub}</p>
    </div>
  );
}

export default function Dashboard() {
  // filtri iniziali dall'indirizzo (es. clic sulle anteprime della pagina Procedure)
  const [params] = useSearchParams();
  const soloRischio = params.get("vista") === "rischio";
  const [f, setF] = useState<Filters>(() => ({
    ...EMPTY,
    stato: params.get("stato") ?? ALL,
    dal: params.get("dal") ?? "",
    al: params.get("al") ?? "",
  }));
  const pannelloRef = useRef<HTMLDivElement>(null);
  const tabellaRef = useRef<HTMLDivElement>(null);
  const daAnteprima = params.has("dal") || soloRischio;
  const qs = toQuery(f);
  const [exporting, setExporting] = useState(false);

  const riepilogo = useQuery({ queryKey: ["riepilogo"], queryFn: () => apiGet<Riepilogo>("/scadenze/riepilogo") });
  const decadenze = useQuery({ queryKey: ["decadenza"], queryFn: () => apiGet<DecadenzaItem[]>("/decadenza") });
  const scadenze = useQuery({ queryKey: ["scadenze", qs], queryFn: () => apiGet<ScadenzaRow[]>(`/scadenze?${qs}`) });
  const clienti = useQuery({ queryKey: ["clienti", ""], queryFn: () => apiGet<ClienteListItem[]>("/clienti") });
  const referenti = useQuery({ queryKey: ["referenti"], queryFn: () => apiGet<string[]>("/clienti/referenti") });

  const r = riepilogo.isError ? undefined : riepilogo.data;
  const rows = scadenze.data ?? [];
  const totaleFiltrato = useMemo(() => rows.reduce((s, x) => s + (x.stato === "Pagata" ? 0 : x.importo_rata), 0), [rows]);
  const set = (k: keyof Filters) => (v: string) => setF((prev) => ({ ...prev, [k]: v }));
  const hasFilters = qs.length > 0;
  const pronto = soloRischio ? decadenze.isSuccess : scadenze.isSuccess;
  useEffect(() => {
    if (daAnteprima && pronto) (soloRischio ? pannelloRef : tabellaRef).current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [daAnteprima, pronto, soloRischio]);

  const exportExcel = async () => {
    setExporting(true);
    try {
      await apiDownload(`/scadenze/export?${qs}`, "scadenziario.xlsx");
      toast.success("File Excel scaricato");
    } catch (e) {
      toast.error(errorMessage(e, "Esportazione non riuscita"));
    } finally {
      setExporting(false);
    }
  };

  return (
    <div>
      <PageHeader
        eyebrow={r ? `Oggi · ${formatData(r.oggi)}` : "Scadenziario"}
        title="Scadenziario rate"
        description="Tutte le rate di avvisi, cartelle e rottamazioni dei clienti dello studio, ordinate per scadenza più vicina."
        actions={
          <>
            <ReportMensile oggi={r?.oggi} />
            <Button variant="outline" onClick={exportExcel} disabled={exporting} data-testid="btn-esporta-excel">
              <Download className="size-4" /> {exporting ? "Esportazione…" : "Esporta Excel"}
            </Button>
            <Link to="/pratiche/nuova" className={buttonVariants()} data-testid="btn-nuova-pratica">
              <FilePlus2 className="size-4" /> Nuova pratica
            </Link>
          </>
        }
      />
      <GoogleSheetsSync />

      <div className="mb-6 grid grid-cols-1 gap-4 md:grid-cols-3">
        <Kpi
          label="Da pagare nei prossimi 7 giorni"
          value={r ? formatEuro(r.totale_7_giorni) : "—"}
          sub={r ? `${r.rate_7_giorni} rate in scadenza` : "In attesa dei dati"}
          icon={Timer}
          tone="bg-amber-400"
          testid="kpi-prossimi-7-giorni"
          delay={0}
        />
        <Kpi
          label="Da pagare nel mese corrente"
          value={r ? formatEuro(r.totale_mese) : "—"}
          sub={r ? `${r.rate_mese} rate non ancora pagate` : "In attesa dei dati"}
          icon={CalendarRange}
          tone="bg-[#0F2942]"
          testid="kpi-mese-corrente"
          delay={60}
        />
        <Kpi
          label="Rate scadute / in ritardo"
          value={r ? String(r.rate_in_ritardo) : "—"}
          sub={r ? `per un totale di ${formatEuro(r.totale_in_ritardo)}` : "In attesa dei dati"}
          icon={AlertTriangle}
          tone="bg-rose-600"
          testid="kpi-in-ritardo"
          delay={120}
        />
      </div>

      <div ref={pannelloRef} className="scroll-mt-6">
        <DecadenzaPanel
          items={(decadenze.isError ? [] : decadenze.data ?? []).filter((d) => !soloRischio || d.livello === "attenzione")}
        />
      </div>

      <div ref={tabellaRef} className="mb-4 scroll-mt-6 rounded-lg border bg-card p-4 shadow-xs" data-testid="filters-bar">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <FieldSelect
            testid="filter-cliente"
            placeholder="Tutti i clienti"
            value={f.cliente_id}
            onChange={set("cliente_id")}
            options={[{ value: ALL, label: "Tutti i clienti" }, ...(clienti.data ?? []).map((c) => ({ value: c.id, label: c.ragione_sociale }))]}
          />
          <FieldSelect
            testid="filter-tipo-atto"
            placeholder="Tutti gli atti"
            value={f.tipo_atto}
            onChange={set("tipo_atto")}
            options={[{ value: ALL, label: "Tutti gli atti" }, ...TIPI_ATTO.map((t) => ({ value: t, label: t }))]}
          />
          <FieldSelect
            testid="filter-stato"
            placeholder="Tutti gli stati"
            value={f.stato}
            onChange={set("stato")}
            options={[{ value: ALL, label: "Tutti gli stati" }, ...STATI_SCADENZA.map((t) => ({ value: t, label: t }))]}
          />
          <FieldSelect
            testid="filter-referente"
            placeholder="Tutti i referenti"
            value={f.referente}
            onChange={set("referente")}
            options={[{ value: ALL, label: "Tutti i referenti" }, ...(referenti.data ?? []).map((t) => ({ value: t, label: t }))]}
          />
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            Dal
            <Input type="date" value={f.dal} onChange={(e) => set("dal")(e.target.value)} className="bg-white" data-testid="filter-dal" />
          </label>
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            Al
            <Input type="date" value={f.al} onChange={(e) => set("al")(e.target.value)} className="bg-white" data-testid="filter-al" />
          </label>
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
          <span data-testid="filters-result-count">
            {scadenze.isError ? "—" : `${rows.length} rate · ${formatEuro(totaleFiltrato)} ancora da incassare`}
          </span>
          {hasFilters && (
            <Button variant="ghost" size="sm" onClick={() => setF(EMPTY)} data-testid="filters-reset">
              <RotateCcw className="size-3.5" /> Azzera filtri
            </Button>
          )}
        </div>
      </div>

      <ScadenzeTable rows={rows} loading={scadenze.isLoading} error={scadenze.isError} />
    </div>
  );
}
