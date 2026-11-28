import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { CalendarDays, MailCheck, Plus, Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import PageHeader from "@/components/PageHeader";
import { apiGet, apiPost, apiPut, errorMessage } from "@/lib/api";
import { formatData } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { EsitoPromemoria, EsitoSettimanale, Referente, ReferenteIn } from "@/lib/types";

function RigaReferente({ r }: { r: Referente }) {
  const [email, setEmail] = useState(r.email ?? "");
  const save = useMutation({
    mutationFn: (body: ReferenteIn) => apiPut<Referente>("/referenti", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["referenti-email"] });
      toast.success(`Email di ${r.nome} salvata`);
    },
    onError: (e) => toast.error(errorMessage(e, "Email non valida")),
  });
  const changed = email.trim().toLowerCase() !== (r.email ?? "");
  const slug = r.nome.replace(/[^a-zA-Z0-9]+/g, "-").toLowerCase();
  return (
    <TableRow data-testid={`referente-row-${slug}`}>
      <TableCell className="font-medium">{r.nome}</TableCell>
      <TableCell className="font-mono text-sm">{r.clienti}</TableCell>
      <TableCell>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate({ nome: r.nome, email: email.trim() || null });
          }}
        >
          <Input type="email" placeholder="nome@studio.it" value={email} onChange={(e) => setEmail(e.target.value)} className="max-w-xs bg-white" data-testid={`referente-email-input-${slug}`} />
          <Button type="submit" size="sm" variant={changed ? "default" : "outline"} disabled={!changed || save.isPending} data-testid={`referente-save-${slug}`}>
            Salva
          </Button>
        </form>
      </TableCell>
      <TableCell>
        {r.email ? (
          <span className="inline-flex items-center gap-1 text-xs text-emerald-800"><MailCheck className="size-3.5" /> Riceve il promemoria</span>
        ) : (
          <span className="text-xs text-amber-800">Nessuna email</span>
        )}
      </TableCell>
    </TableRow>
  );
}

export default function Referenti() {
  const [nuovo, setNuovo] = useState({ nome: "", email: "" });
  const refs = useQuery({ queryKey: ["referenti-email"], queryFn: () => apiGet<Referente[]>("/referenti") });
  const ultimo = useQuery({ queryKey: ["promemoria-ultimo"], queryFn: () => apiGet<EsitoPromemoria | null>("/promemoria/ultimo") });
  const add = useMutation({
    mutationFn: (body: ReferenteIn) => apiPut<Referente>("/referenti", body),
    onSuccess: (r) => {
      queryClient.invalidateQueries({ queryKey: ["referenti-email"] });
      setNuovo({ nome: "", email: "" });
      toast.success(`Referente ${r.nome} aggiunto`);
    },
    onError: (e) => toast.error(errorMessage(e, "Controlla nome ed email")),
  });
  const prova = useMutation({
    mutationFn: () => apiPost<EsitoPromemoria>("/promemoria/prova"),
    onSuccess: (r) =>
      r.errori.length ? toast.error(`Invio non riuscito: ${r.errori.join("; ")}`) : toast.success(`Email di prova inviata a ${r.inviati.join(", ")}`),
    onError: (e) => toast.error(errorMessage(e, "Invio non riuscito")),
  });
  const provaSett = useMutation({
    mutationFn: () => apiPost<EsitoSettimanale>("/promemoria/settimanale/prova"),
    onSuccess: (r) =>
      r.errori.length
        ? toast.error(`Invio non riuscito: ${r.errori.join("; ")}`)
        : toast.success(`Riepilogo della settimana inviato a ${r.inviati.join(", ")} · ${r.rate_settimana} rate, ${r.pratiche_rischio} pratiche a rischio`),
    onError: (e) => toast.error(errorMessage(e, "Invio non riuscito")),
  });
  const list = refs.isError ? [] : refs.data ?? [];
  const u = ultimo.isError ? null : ultimo.data;

  return (
    <div>
      <PageHeader
        eyebrow="Amministrazione"
        title="Referenti e promemoria"
        description="Ogni giorno alle 8:00 ogni referente riceve le rate dei suoi clienti in scadenza nei prossimi 7 giorni e quelle già in ritardo. Gli amministratori ricevono il riepilogo di tutto lo studio e, ogni lunedì alle 7:30, il riepilogo della settimana con le pratiche a rischio decadenza."
        actions={
          <>
          <Button variant="outline" onClick={() => provaSett.mutate()} disabled={provaSett.isPending} data-testid="btn-settimanale-prova">
            <CalendarDays className="size-4" /> {provaSett.isPending ? "Invio…" : "Prova il riepilogo del lunedì"}
          </Button>
          <Button variant="outline" onClick={() => prova.mutate()} disabled={prova.isPending} data-testid="btn-promemoria-prova">
            <Send className="size-4" /> {prova.isPending ? "Invio…" : "Inviami un'email di prova"}
          </Button>
          </>
        }
      />

      <div className="mb-4 rounded-lg border bg-card p-4 text-sm shadow-xs" data-testid="promemoria-ultimo">
        {u ? (
          <span>
            Ultimo invio automatico: <strong className="font-mono">{formatData(u.data)}</strong> · {u.inviati.length} email inviate
            {u.referenti_senza_email.length > 0 && <> · senza email: {u.referenti_senza_email.join(", ")}</>}
            {u.errori.length > 0 && <span className="text-rose-700"> · errori: {u.errori.join("; ")}</span>}
          </span>
        ) : (
          <span className="text-muted-foreground">Nessun invio automatico ancora effettuato: il primo partirà domani alle 8:00.</span>
        )}
      </div>

      <div className="overflow-hidden rounded-lg border bg-card shadow-xs" data-testid="referenti-table">
        <Table>
          <TableHeader>
            <TableRow className="bg-slate-50 hover:bg-slate-50">
              {["Referente", "Clienti", "Email per il promemoria", ""].map((h) => (
                <TableHead key={h} className="text-xs font-semibold uppercase tracking-[0.08em] text-slate-500">{h}</TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {(refs.isLoading || (!refs.isLoading && list.length === 0)) && (
              <TableRow>
                <TableCell colSpan={4} className="py-8 text-center text-muted-foreground">
                  {refs.isLoading ? "Caricamento…" : "Nessun referente: indicalo sui clienti o aggiungilo qui sotto."}
                </TableCell>
              </TableRow>
            )}
            {list.map((r) => <RigaReferente key={`${r.nome}-${r.email ?? ""}`} r={r} />)}
          </TableBody>
        </Table>
      </div>

      <form
        className="mt-4 flex flex-wrap items-end gap-2 rounded-lg border bg-card p-4 shadow-xs"
        onSubmit={(e) => {
          e.preventDefault();
          if (!nuovo.nome.trim()) return toast.error("Inserisci il nome del referente");
          add.mutate({ nome: nuovo.nome.trim(), email: nuovo.email.trim() || null });
        }}
        data-testid="referente-add-form"
      >
        <Input placeholder="Nome referente" value={nuovo.nome} onChange={(e) => setNuovo((n) => ({ ...n, nome: e.target.value }))} className="max-w-xs bg-white" data-testid="referente-add-nome" />
        <Input type="email" placeholder="Email" value={nuovo.email} onChange={(e) => setNuovo((n) => ({ ...n, email: e.target.value }))} className="max-w-xs bg-white" data-testid="referente-add-email" />
        <Button type="submit" disabled={add.isPending} data-testid="referente-add-submit">
          <Plus className="size-4" /> Aggiungi referente
        </Button>
      </form>
    </div>
  );
}
