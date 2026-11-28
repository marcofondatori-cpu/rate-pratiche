import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCheck, Undo2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import PayDialog from "@/components/PayDialog";
import RicevutaRata from "@/components/RicevutaRata";
import StatusBadge from "@/components/StatusBadge";
import { apiPost, errorMessage } from "@/lib/api";
import { formatData, formatEuro } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { ScadenzaRow } from "@/lib/types";
import { cn } from "@/lib/utils";

interface Props {
  rows: ScadenzaRow[];
  loading: boolean;
  error: boolean;
  showCliente?: boolean;
  emptyText?: string;
}

const ROW_TINT: Record<ScadenzaRow["badge"], string> = {
  in_ritardo: "border-l-rose-500",
  entro_7_giorni: "border-l-amber-400",
  pagata: "border-l-emerald-400",
  futura: "border-l-transparent",
};

export default function ScadenzeTable({ rows, loading, error, showCliente = true, emptyText }: Props) {
  const [paying, setPaying] = useState<ScadenzaRow | null>(null);
  const undo = useMutation({
    mutationFn: (id: string) => apiPost<ScadenzaRow>(`/scadenze/${id}/annulla-pagamento`),
    onSuccess: () => {
      queryClient.invalidateQueries();
      toast.success("Pagamento annullato");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const cols = showCliente ? 8 : 7;
  return (
    <div className="overflow-hidden rounded-lg border bg-card shadow-xs" data-testid="scadenze-table">
      <Table>
        <TableHeader>
          <TableRow className="bg-slate-50 hover:bg-slate-50">
            {["Scadenza", ...(showCliente ? ["Cliente"] : []), "Atto", "Rata", "Importo", "Stato", "Pagamento", ""].map((h) => (
              <TableHead key={h} className="text-xs font-semibold uppercase tracking-[0.08em] text-slate-500">
                {h}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {loading && (
            <TableRow>
              <TableCell colSpan={cols} className="py-10 text-center text-muted-foreground">
                Caricamento scadenze…
              </TableCell>
            </TableRow>
          )}
          {!loading && (error || rows.length === 0) && (
            <TableRow>
              <TableCell colSpan={cols} className="py-10 text-center text-muted-foreground" data-testid="scadenze-empty">
                {error ? "Impossibile caricare le scadenze al momento." : emptyText ?? "Nessuna scadenza trovata con questi filtri."}
              </TableCell>
            </TableRow>
          )}
          {!loading &&
            !error &&
            rows.map((r) => (
              <TableRow
                key={r.id}
                data-testid={`scadenza-row-${r.id}`}
                className={cn("border-l-[3px] transition-colors duration-150 hover:bg-slate-50", ROW_TINT[r.badge])}
              >
                <TableCell className="font-mono text-sm" data-testid="scadenza-data">
                  {formatData(r.data_scadenza_effettiva)}
                </TableCell>
                {showCliente && (
                  <TableCell className="max-w-[220px]">
                    <Link
                      to={`/clienti/${r.cliente_id}`}
                      className="block truncate font-medium text-slate-900 hover:text-sky-700 hover:underline"
                      data-testid="scadenza-cliente-link"
                    >
                      {r.ragione_sociale}
                    </Link>
                    {r.referente_studio && <p className="truncate text-xs text-muted-foreground">Ref. {r.referente_studio}</p>}
                  </TableCell>
                )}
                <TableCell>
                  <p className="text-sm">{r.tipo_atto}</p>
                  <p className="text-xs text-muted-foreground">
                    <span className="font-mono">{r.numero_atto}</span> · {r.ente}
                  </p>
                </TableCell>
                <TableCell className="font-mono text-sm text-slate-600">
                  {r.numero_rata}/{r.numero_rate}
                </TableCell>
                <TableCell className="font-mono text-sm font-medium" data-testid="scadenza-importo">
                  {formatEuro(r.importo_rata)}
                  {r.interessi > 0 && <p className="text-[11px] font-normal text-muted-foreground">di cui interessi {formatEuro(r.interessi)}</p>}
                </TableCell>
                <TableCell>
                  <StatusBadge badge={r.badge} testid="scadenza-badge" />
                </TableCell>
                <TableCell className="text-sm">
                  <span className="font-mono">{r.data_pagamento ? formatData(r.data_pagamento) : "—"}</span>
                  {r.pagata_in_ritardo && (
                    <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-medium text-amber-900" data-testid="badge-pagata-in-ritardo">
                      in ritardo
                    </span>
                  )}
                  {r.note_pagamento && <p className="max-w-[180px] truncate text-xs text-muted-foreground">{r.note_pagamento}</p>}
                </TableCell>
                <TableCell className="text-right">
                  {r.stato === "Pagata" ? (
                    <span className="inline-flex items-center gap-1">
                    <RicevutaRata r={r} />
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => undo.mutate(r.id)}
                      disabled={undo.isPending}
                      data-testid="btn-annulla-pagamento"
                      className="text-muted-foreground"
                    >
                      <Undo2 className="size-3.5" /> Annulla
                    </Button>
                    </span>
                  ) : (
                    <Button size="sm" variant="outline" onClick={() => setPaying(r)} data-testid="btn-segna-pagata">
                      <CheckCheck className="size-3.5" /> Segna come pagata
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            ))}
        </TableBody>
      </Table>
      <PayDialog scadenza={paying} onClose={() => setPaying(null)} />
    </div>
  );
}
