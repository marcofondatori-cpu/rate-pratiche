import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { FileBarChart, Plus, Search } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import ClienteFormDialog from "@/components/ClienteFormDialog";
import PageHeader from "@/components/PageHeader";
import { apiDownload, apiGet, errorMessage } from "@/lib/api";
import RegistraRateAder, { rateAderScadute } from "@/components/RegistraRateAder";
import InviaSituazioneTutti from "@/components/InviaSituazioneTutti";
import ClientiSenzaEmail from "@/components/ClientiSenzaEmail";
import type { ClienteListItem, Me, Riepilogo, ScadenzaRow } from "@/lib/types";
import { cn } from "@/lib/utils";

export default function Clienti() {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const scaricaSintesi = async () => {
    setBusy(true);
    try {
      await apiDownload("/report/clienti.pdf", "situazione_clienti.pdf");
    } catch (e) {
      toast.error(errorMessage(e, "Report non disponibile"));
    } finally {
      setBusy(false);
    }
  };
  const term = q.trim();
  const clienti = useQuery({
    queryKey: ["clienti", term],
    queryFn: () => apiGet<ClienteListItem[]>(`/clienti?q=${encodeURIComponent(term)}`),
    placeholderData: (prev) => prev,
  });
  const rows = clienti.isError ? [] : clienti.data ?? [];
  const scadenze = useQuery({ queryKey: ["scadenze", "tutte"], queryFn: () => apiGet<ScadenzaRow[]>("/scadenze") });
  const riepilogo = useQuery({ queryKey: ["riepilogo"], queryFn: () => apiGet<Riepilogo>("/scadenze/riepilogo") });
  const ader = scadenze.data && riepilogo.data ? rateAderScadute(scadenze.data, riepilogo.data.oggi) : [];
  const me = useQuery({ queryKey: ["me-clienti"], queryFn: () => apiGet<Me>("/me") });
  const tutti = useQuery({ queryKey: ["clienti", ""], queryFn: () => apiGet<ClienteListItem[]>("/clienti?q=") });
  const ref = me.data?.referente ?? null;
  const [soloMiei, setSoloMiei] = useState<boolean | null>(null);
  const filtroMiei = ref !== null && (soloMiei ?? me.data?.role !== "admin");
  const miei = ref ? (tutti.data ?? []).filter((c) => c.referente_studio === ref) : [];
  const visibili = filtroMiei ? rows.filter((c) => c.referente_studio === ref) : rows;

  return (
    <div>
      <PageHeader
        eyebrow="Anagrafica"
        title="Clienti dello studio"
        description="Cerca per ragione sociale o codice fiscale / partita IVA. Apri un cliente per vedere pratiche e storico rate."
        actions={
          <>
          <RegistraRateAder rate={ader} mostraCliente label="Rate ADER scadute di tutti i clienti" />
          {riepilogo.data && <InviaSituazioneTutti clienti={tutti.data ?? []} oggi={riepilogo.data.oggi} />}
          <Button variant="outline" onClick={scaricaSintesi} disabled={busy} data-testid="btn-report-clienti">
            <FileBarChart className="size-4" /> {busy ? "Preparazione…" : "Situazione clienti (PDF)"}
          </Button>
          <Button onClick={() => setOpen(true)} data-testid="btn-nuovo-cliente">
            <Plus className="size-4" /> Nuovo cliente
          </Button>
          </>
        }
      />
      {ref && (
        <div className="mb-5 flex flex-col gap-3 rounded-lg border border-sky-200 bg-sky-50/70 p-4 sm:flex-row sm:items-center sm:justify-between" data-testid="miei-clienti-box">
          <div>
            <p className="font-heading text-sm font-semibold text-slate-900" data-testid="miei-clienti-titolo">
              Segui {miei.length} {miei.length === 1 ? "cliente" : "clienti"} come referente ({ref})
            </p>
            <p className="text-xs text-muted-foreground">
              {miei.reduce((s, c) => s + c.pratiche_attive, 0)} pratiche attive · {miei.reduce((s, c) => s + c.rate_da_pagare, 0)} rate aperte. I tuoi clienti sono evidenziati in azzurro.
            </p>
          </div>
          <div className="flex gap-1 rounded-md border bg-white p-0.5 text-sm">
            <button type="button" onClick={() => setSoloMiei(true)} className={cn("rounded px-3 py-1 transition-colors duration-150", filtroMiei ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100")} data-testid="filtro-miei-clienti">
              I miei clienti
            </button>
            <button type="button" onClick={() => setSoloMiei(false)} className={cn("rounded px-3 py-1 transition-colors duration-150", !filtroMiei ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100")} data-testid="filtro-tutti-clienti">
              Tutti
            </button>
          </div>
        </div>
      )}
      {me.data?.role !== "consultazione" && <ClientiSenzaEmail clienti={tutti.data ?? []} />}
      <div className="relative mb-4 max-w-md">
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
        <Input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Nome, ragione sociale o codice fiscale…"
          className="bg-white pl-9"
          data-testid="input-search-cliente"
        />
      </div>
      <div className="overflow-hidden rounded-lg border bg-card shadow-xs" data-testid="clienti-table">
        <Table>
          <TableHeader>
            <TableRow className="bg-slate-50 hover:bg-slate-50">
              {["Ragione sociale", "CF / P.IVA", "Email", "Referente", "Pratiche attive", "Rate aperte"].map((h) => (
                <TableHead key={h} className="text-xs font-semibold uppercase tracking-[0.08em] text-slate-500">
                  {h}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {clienti.isLoading && (
              <TableRow>
                <TableCell colSpan={6} className="py-10 text-center text-muted-foreground">Caricamento…</TableCell>
              </TableRow>
            )}
            {!clienti.isLoading && visibili.length === 0 && (
              <TableRow>
                <TableCell colSpan={6} className="py-10 text-center text-muted-foreground" data-testid="clienti-empty">
                  {clienti.isError ? "Impossibile caricare i clienti al momento." : "Nessun cliente trovato."}
                </TableCell>
              </TableRow>
            )}
            {visibili.map((c) => (
              <TableRow
                key={c.id}
                className={cn("cursor-pointer transition-colors duration-150", ref && c.referente_studio === ref ? "bg-sky-50/60 hover:bg-sky-100/60" : "hover:bg-slate-50")}
                onClick={() => navigate(`/clienti/${c.id}`)}
                data-testid={`cliente-row-${c.id}`}
              >
                <TableCell className="font-medium text-slate-900" data-testid="cliente-row-nome">{c.ragione_sociale}</TableCell>
                <TableCell className="font-mono text-sm">{c.codice_fiscale_piva}</TableCell>
                <TableCell className="text-sm text-muted-foreground">{c.email ?? "—"}</TableCell>
                <TableCell className="text-sm">
                  {c.referente_studio ?? "—"}
                  {ref && c.referente_studio === ref && <span className="ml-2 rounded-full bg-sky-100 px-2 py-0.5 text-xs font-medium text-sky-900" data-testid="cliente-row-mio">tuo</span>}
                </TableCell>
                <TableCell className="font-mono text-sm">{c.pratiche_attive}</TableCell>
                <TableCell className="font-mono text-sm">{c.rate_da_pagare}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <ClienteFormDialog open={open} onOpenChange={setOpen} />
    </div>
  );
}
