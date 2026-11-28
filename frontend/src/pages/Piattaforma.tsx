import { useQuery } from "@tanstack/react-query";
import PageHeader from "@/components/PageHeader";
import CodiciSconto from "@/components/CodiciSconto";
import GraficoAbbonati from "@/components/GraficoAbbonati";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { apiGet } from "@/lib/api";
import { formatData } from "@/lib/format";
import type { StudioPiattaforma } from "@/lib/types";
import { cn } from "@/lib/utils";

const STATO: Record<string, string> = { attivo: "Attivo", in_attesa_pagamento: "In attesa di pagamento", sospeso: "Sospeso" };

export default function Piattaforma() {
  const q = useQuery({ queryKey: ["piattaforma"], queryFn: () => apiGet<StudioPiattaforma[]>("/piattaforma/studi") });
  const rows = q.data ?? [];
  const paganti = rows.filter((s) => !s.gratuito && s.stato === "attivo").length;
  return (
    <div>
      <PageHeader eyebrow="Piattaforma" title="Studi abbonati" description={`Studi che usano lo scadenziario, ognuno con i propri dati separati. Abbonamenti attivi: ${paganti}.`} />
      <div className="overflow-hidden rounded-lg border bg-card shadow-xs" data-testid="piattaforma-table">
        <Table>
          <TableHeader>
            <TableRow className="bg-slate-50 hover:bg-slate-50">
              {["Studio", "Stato", "Utenti", "Clienti", "Dal"].map((h) => (
                <TableHead key={h} className="text-xs font-semibold uppercase tracking-[0.08em] text-slate-500">{h}</TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {(q.isLoading || q.isError) && (
              <TableRow>
                <TableCell colSpan={5} className="py-10 text-center text-muted-foreground">{q.isError ? "Elenco non disponibile." : "Caricamento…"}</TableCell>
              </TableRow>
            )}
            {rows.map((s) => (
              <TableRow key={s.id} data-testid={`piattaforma-studio-${s.id}`}>
                <TableCell className="font-medium">{s.nome}{s.gratuito && <span className="ml-2 text-xs text-muted-foreground">(studio fondatore)</span>}</TableCell>
                <TableCell>
                  <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-medium", s.stato === "attivo" ? "bg-emerald-100 text-emerald-900" : "bg-amber-100 text-amber-900")}>
                    {STATO[s.stato] ?? s.stato}
                  </span>
                </TableCell>
                <TableCell className="font-mono">{s.utenti}</TableCell>
                <TableCell className="font-mono">{s.clienti}</TableCell>
                <TableCell className="font-mono text-sm">{s.created_at ? formatData(s.created_at) : "—"}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <GraficoAbbonati />
      <CodiciSconto />
    </div>
  );
}
