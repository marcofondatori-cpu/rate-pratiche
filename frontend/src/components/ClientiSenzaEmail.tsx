import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { ChevronDown, MailWarning } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiPut, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { Cliente, ClienteIn, ClienteListItem } from "@/lib/types";

function Riga({ c }: { c: ClienteListItem }) {
  const [email, setEmail] = useState("");
  const salva = useMutation({
    mutationFn: () =>
      apiPut<Cliente>(`/clienti/${c.id}`, {
        ragione_sociale: c.ragione_sociale, codice_fiscale_piva: c.codice_fiscale_piva, email: email.trim(),
        referente_studio: c.referente_studio, note: c.note,
      } satisfies ClienteIn),
    onSuccess: () => {
      toast.success(`Email salvata per ${c.ragione_sociale}`);
      queryClient.invalidateQueries({ queryKey: ["clienti"] });
      queryClient.invalidateQueries({ queryKey: ["cliente", c.id] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <form
      className="flex flex-col gap-2 px-4 py-2.5 sm:flex-row sm:items-center"
      onSubmit={(e) => {
        e.preventDefault();
        if (email.trim()) salva.mutate();
      }}
      data-testid={`senza-email-riga-${c.id}`}
    >
      <span className="min-w-0 flex-1 text-sm">
        <span className="font-medium text-slate-900">{c.ragione_sociale}</span>
        <span className="ml-2 font-mono text-xs text-muted-foreground">{c.codice_fiscale_piva}</span>
        {c.pratiche_attive > 0 && <span className="ml-2 text-xs text-muted-foreground">{c.pratiche_attive} pratiche attive</span>}
      </span>
      <Input type="email" className="h-8 sm:w-72" placeholder="email@cliente.it" value={email} onChange={(e) => setEmail(e.target.value)} aria-label={`Email di ${c.ragione_sociale}`} data-testid={`senza-email-input-${c.id}`} />
      <Button type="submit" size="sm" disabled={!email.trim() || salva.isPending} data-testid={`senza-email-salva-${c.id}`}>
        {salva.isPending ? "…" : "Salva"}
      </Button>
    </form>
  );
}

/** Avviso nella pagina Clienti: clienti senza email (niente promemoria né invii), completabili in riga. */
export default function ClientiSenzaEmail({ clienti }: { clienti: ClienteListItem[] }) {
  const [open, setOpen] = useState(false);
  const mancanti = clienti.filter((c) => !c.email);
  if (mancanti.length === 0) return null;
  return (
    <div className="mb-5 overflow-hidden rounded-lg border border-amber-200 bg-amber-50/60" data-testid="clienti-senza-email">
      <button type="button" className="flex w-full items-center gap-3 px-4 py-3 text-left" onClick={() => setOpen((v) => !v)} data-testid="clienti-senza-email-toggle">
        <MailWarning className="size-4 shrink-0 text-amber-700" />
        <span className="flex-1 text-sm">
          <strong data-testid="clienti-senza-email-conteggio">{mancanti.length} {mancanti.length === 1 ? "cliente senza email" : "clienti senza email"}</strong>
          <span className="text-muted-foreground"> · non ricevono promemoria, piani né situazione. {open ? "" : "Completa in pochi clic."}</span>
        </span>
        <ChevronDown className={`size-4 text-amber-700 transition-transform duration-200 ${open ? "rotate-180" : ""}`} />
      </button>
      {open && <div className="divide-y divide-amber-200/70 border-t border-amber-200 bg-white">{mancanti.map((c) => <Riga key={c.id} c={c} />)}</div>}
    </div>
  );
}
