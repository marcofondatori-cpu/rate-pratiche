import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import PageHeader from "@/components/PageHeader";
import GoogleCalendarSync from "@/components/GoogleCalendarSync";
import ScadenzeTable from "@/components/ScadenzeTable";
import { apiGet } from "@/lib/api";
import { formatData, formatEuro } from "@/lib/format";
import type { Riepilogo, ScadenzaRow } from "@/lib/types";
import { cn } from "@/lib/utils";

const MESI = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno", "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"];
const GIORNI = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"];
const FESTIVI = new Set(["01-01", "01-06", "04-25", "05-01", "06-02", "08-15", "11-01", "12-08", "12-25", "12-26"]);
const pad = (n: number) => String(n).padStart(2, "0");
const iso = (y: number, m: number, d: number) => `${y}-${pad(m + 1)}-${pad(d)}`;

export default function Calendario() {
  const riepilogo = useQuery({ queryKey: ["riepilogo"], queryFn: () => apiGet<Riepilogo>("/scadenze/riepilogo") });
  const oggi = riepilogo.data?.oggi ?? new Date().toISOString().slice(0, 10);
  const [ym, setYm] = useState<{ y: number; m: number } | null>(null);
  const cur = ym ?? { y: Number(oggi.slice(0, 4)), m: Number(oggi.slice(5, 7)) - 1 };
  const [selected, setSelected] = useState<string | null>(null);
  const [soloAperte, setSoloAperte] = useState(true);

  const giorniMese = new Date(Date.UTC(cur.y, cur.m + 1, 0)).getUTCDate();
  const dal = iso(cur.y, cur.m, 1);
  const al = iso(cur.y, cur.m, giorniMese);
  const q = useQuery({ queryKey: ["scadenze", `dal=${dal}&al=${al}`], queryFn: () => apiGet<ScadenzaRow[]>(`/scadenze?dal=${dal}&al=${al}`) });
  const rows = useMemo(() => (q.isError ? [] : (q.data ?? []).filter((r) => !soloAperte || r.stato !== "Pagata")), [q.data, q.isError, soloAperte]);

  const byDay = useMemo(() => {
    const m = new Map<string, ScadenzaRow[]>();
    rows.forEach((r) => m.set(r.data_scadenza_effettiva, [...(m.get(r.data_scadenza_effettiva) ?? []), r]));
    return m;
  }, [rows]);
  const max = Math.max(1, ...Array.from(byDay.values()).map((v) => v.length));
  const offset = (new Date(Date.UTC(cur.y, cur.m, 1)).getUTCDay() + 6) % 7; // Monday first
  const cells: (number | null)[] = [...Array(offset).fill(null), ...Array.from({ length: giorniMese }, (_, i) => i + 1)];
  while (cells.length % 7) cells.push(null);

  const totaleMese = rows.reduce((s, r) => s + (r.stato === "Pagata" ? 0 : r.importo_rata), 0);
  const giornoTop = Array.from(byDay.entries()).sort((a, b) => b[1].length - a[1].length)[0];
  const move = (d: number) => {
    const m = cur.m + d;
    setYm({ y: cur.y + Math.floor(m / 12), m: ((m % 12) + 12) % 12 });
    setSelected(null);
  };
  const sel = selected ? byDay.get(selected) ?? [] : [];

  return (
    <div>
      <PageHeader
        eyebrow="Scadenziario"
        title="Calendario scadenze"
        description="Vista mensile: più è scuro il giorno, più rate scadono. Clicca un giorno per vederne l'elenco e segnare i pagamenti."
      />

      <div className="mb-4"><GoogleCalendarSync /></div>

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-1">
          <Button variant="outline" size="icon" onClick={() => move(-1)} data-testid="calendario-prev" aria-label="Mese precedente">
            <ChevronLeft className="size-4" />
          </Button>
          <h2 className="min-w-[190px] text-center text-xl font-semibold tracking-tight" data-testid="calendario-mese">
            {MESI[cur.m]} {cur.y}
          </h2>
          <Button variant="outline" size="icon" onClick={() => move(1)} data-testid="calendario-next" aria-label="Mese successivo">
            <ChevronRight className="size-4" />
          </Button>
        </div>
        <Button variant="ghost" size="sm" onClick={() => { setYm(null); setSelected(null); }} data-testid="calendario-oggi">
          Oggi
        </Button>
        <label className="ml-auto flex items-center gap-2 text-sm text-muted-foreground">
          <Checkbox checked={soloAperte} onCheckedChange={(v) => setSoloAperte(v === true)} data-testid="calendario-solo-aperte" />
          Solo rate da pagare
        </label>
      </div>

      <p className="mb-3 text-sm text-muted-foreground" data-testid="calendario-riepilogo">
        {q.isError ? "Dati non disponibili." : (
          <>
            {rows.length} rate nel mese · <span className="font-mono">{formatEuro(totaleMese)}</span> da pagare
            {giornoTop && <> · giorno più carico: <strong className="text-slate-900">{formatData(giornoTop[0])}</strong> ({giornoTop[1].length} rate)</>}
          </>
        )}
      </p>

      <div className="overflow-hidden rounded-xl border bg-card shadow-xs" data-testid="calendario-grid">
        <div className="grid grid-cols-7 border-b bg-slate-50">
          {GIORNI.map((g, i) => (
            <div key={g} className={cn("px-2 py-2 text-center text-xs font-semibold uppercase tracking-[0.08em]", i >= 5 ? "text-slate-400" : "text-slate-500")}>{g}</div>
          ))}
        </div>
        <div className="grid grid-cols-7">
          {cells.map((d, i) => {
            if (d === null) return <div key={`e-${i}`} className="min-h-[92px] border-r border-b bg-slate-50/40 last:border-r-0" />;
            const key = iso(cur.y, cur.m, d);
            const list = byDay.get(key) ?? [];
            const festivo = i % 7 >= 5 || FESTIVI.has(key.slice(5));
            const ritardo = list.some((r) => r.badge === "in_ritardo");
            const sette = list.some((r) => r.badge === "entro_7_giorni");
            const intensity = list.length ? 0.12 + 0.55 * (list.length / max) : 0;
            const totale = list.reduce((s, r) => s + r.importo_rata, 0);
            return (
              <button
                key={key}
                type="button"
                onClick={() => setSelected(key === selected ? null : key)}
                className={cn(
                  "relative min-h-[92px] border-r border-b p-2 text-left transition-[box-shadow,background-color] duration-150 hover:ring-2 hover:ring-sky-300 hover:ring-inset",
                  festivo && !list.length && "bg-slate-50",
                  selected === key && "ring-2 ring-[#0F2942] ring-inset",
                )}
                style={list.length ? { backgroundColor: `rgba(15, 41, 66, ${intensity})` } : undefined}
                data-testid={`calendario-giorno-${key}`}
                data-count={list.length}
              >
                <span
                  className={cn(
                    "inline-grid size-6 place-items-center rounded-full text-xs font-medium",
                    key === oggi ? "bg-sky-600 text-white" : intensity > 0.4 ? "text-white" : festivo ? "text-slate-400" : "text-slate-700",
                  )}
                >
                  {d}
                </span>
                {list.length > 0 && (
                  <div className={cn("mt-1", intensity > 0.4 ? "text-white" : "text-slate-900")}>
                    <p className="text-sm font-semibold" data-testid="calendario-giorno-count">{list.length} {list.length === 1 ? "rata" : "rate"}</p>
                    <p className="hidden font-mono text-[11px] opacity-90 sm:block">{formatEuro(totale)}</p>
                  </div>
                )}
                {(ritardo || sette) && (
                  <span className={cn("absolute top-2 right-2 size-2.5 rounded-full ring-2 ring-white", ritardo ? "bg-rose-600" : "bg-amber-400")} />
                )}
              </button>
            );
          })}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-4 text-xs text-muted-foreground">
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-rose-600" /> rate in ritardo</span>
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-amber-400" /> in scadenza entro 7 giorni</span>
        <span className="flex items-center gap-1.5"><span className="size-3 rounded-sm bg-[#0F2942]/60" /> più rate nel giorno</span>
      </div>

      {selected && (
        <div className="mt-8 animate-fade-up" data-testid="calendario-dettaglio">
          <h3 className="mb-3 text-lg font-semibold tracking-tight">Rate del {formatData(selected)}</h3>
          <ScadenzeTable rows={sel} loading={false} error={false} emptyText="Nessuna rata in questo giorno." />
        </div>
      )}
    </div>
  );
}
