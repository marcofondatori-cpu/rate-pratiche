import { Link } from "react-router-dom";
import { AlertOctagon, AlertTriangle } from "lucide-react";
import { formatData, formatEuro } from "@/lib/format";
import type { DecadenzaItem } from "@/lib/types";
import { cn } from "@/lib/utils";

export function DecadenzaBadge({ d }: { d: DecadenzaItem }) {
  const sup = d.livello === "superato";
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-semibold",
        sup ? "border-rose-300 bg-rose-100 text-rose-900" : "border-amber-300 bg-amber-100 text-amber-900",
      )}
      data-testid="decadenza-badge"
      data-livello={d.livello}
    >
      {sup ? <AlertOctagon className="size-3.5" /> : <AlertTriangle className="size-3.5" />}
      {sup ? (d.decaduta_auto ? "Decaduta in automatico" : "Limite superato") : "A rischio decadenza"}
    </span>
  );
}

export default function DecadenzaPanel({ items }: { items: DecadenzaItem[] }) {
  if (items.length === 0) return null;
  const sup = items.filter((d) => d.livello === "superato").length;
  return (
    <div className="mb-6 animate-fade-up overflow-hidden rounded-xl border border-rose-200 bg-card shadow-xs" data-testid="decadenza-panel">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-rose-100 bg-rose-50 px-5 py-3">
        <p className="flex items-center gap-2 font-heading font-semibold text-rose-950">
          <AlertOctagon className="size-4" /> Pratiche a rischio decadenza
        </p>
        <p className="text-sm text-rose-900" data-testid="decadenza-panel-count">
          {sup} decadute · {items.length - sup} a rischio
        </p>
      </div>
      <ul className="divide-y">
        {items.map((d) => (
          <li key={d.pratica_id} className="grid gap-2 px-5 py-3 text-sm md:grid-cols-[180px_1fr_1.4fr_auto] md:items-center" data-testid={`decadenza-item-${d.pratica_id}`}>
            <DecadenzaBadge d={d} />
            <div className="min-w-0">
              <Link to={`/clienti/${d.cliente_id}`} className="block truncate font-medium text-slate-900 hover:text-sky-700 hover:underline" data-testid="decadenza-cliente-link">
                {d.ragione_sociale}
              </Link>
              <p className="truncate text-xs text-muted-foreground">
                {d.tipo_atto} · <span className="font-mono">{d.numero_atto}</span>
              </p>
            </div>
            <p className="text-slate-700" data-testid="decadenza-motivo">{d.motivo}</p>
            <div className="text-right font-mono text-xs text-muted-foreground">
              {d.data_limite && <p>limite {formatData(d.data_limite)}</p>}
              <p>{d.rate_scadute} rate · {formatEuro(d.importo_scaduto)}</p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
