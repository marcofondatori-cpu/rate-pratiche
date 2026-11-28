import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { BellRing, Link2Off, Mail } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatData } from "@/lib/format";
import { Checkbox } from "@/components/ui/checkbox";
import { apiGet, apiPatch, apiPost, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { Cliente, InvioLog, PromemoriaClienteIn } from "@/lib/types";
import { cn } from "@/lib/utils";

const fmt = (iso: string) =>
  new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`).toLocaleString("it-IT", { timeZone: "Europe/Rome", dateStyle: "short", timeStyle: "short" });

// Toggle: automatic email reminder to the client 7 days before each instalment.
export function PromemoriaCliente({ c }: { c: Cliente }) {
  const set = useMutation({
    mutationFn: (attivo: boolean) => apiPatch<Cliente>(`/clienti/${c.id}/promemoria`, { attivo } satisfies PromemoriaClienteIn),
    onSuccess: (r) => {
      queryClient.invalidateQueries({ queryKey: ["cliente", c.id] });
      toast.success(r.promemoria_attivo ? "Promemoria automatici attivati" : "Promemoria automatici disattivati");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <label className={cn("mt-4 flex max-w-xl items-start gap-2.5 rounded-md border px-3 py-2 text-sm", c.promemoria_attivo ? "border-sky-200 bg-sky-50" : "bg-muted/40")} data-testid="promemoria-cliente">
      <Checkbox className="mt-0.5" checked={c.promemoria_attivo} disabled={set.isPending} onCheckedChange={(v) => set.mutate(v === true)} data-testid="promemoria-cliente-toggle" />
      <span>
        <span className="inline-flex items-center gap-1.5 font-medium"><BellRing className="size-3.5" /> Promemoria automatico al cliente</span>
        <span className="block text-xs text-muted-foreground">
          {c.email ? `Email a ${c.email} 7 giorni prima di ogni rata da pagare (alle 8:00).` : "Aggiungi l'email del cliente con Modifica per poterlo attivare."}
        </span>
      </span>
    </label>
  );
}

export default function StoricoInvii({ clienteId }: { clienteId: string }) {
  const q = useQuery({ queryKey: ["invii", clienteId], queryFn: () => apiGet<InvioLog[]>(`/clienti/${clienteId}/invii`) });
  const rows = q.data ?? [];
  const revoca = useMutation({
    mutationFn: (id: string) => apiPost<InvioLog>(`/invii/${id}/revoca`, {}),
    onSuccess: () => toast.success("Link revocato: il cliente non può più scaricare il PDF"),
    onError: (e) => toast.error(errorMessage(e)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["invii", clienteId] }),
  });
  return (
    <div className="mt-10" data-testid="storico-invii">
      <h2 className="mb-3 text-xl font-semibold tracking-tight">Email inviate al cliente</h2>
      {rows.length === 0 ? (
        <p className="rounded-lg border border-dashed p-5 text-sm text-muted-foreground" data-testid="storico-invii-vuoto">
          {q.isError ? "Storico non disponibile al momento." : "Nessuna email inviata a questo cliente."}
        </p>
      ) : (
        <ul className="divide-y rounded-lg border bg-card shadow-xs">
          {rows.map((r, i) => (
            <li key={`${r.inviato_at}-${i}`} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm" data-testid={`invio-${i}`}>
              <span className="w-32 font-mono text-xs text-muted-foreground">{fmt(r.inviato_at)}</span>
              <span className={cn("rounded-full px-2 py-0.5 text-xs font-medium", r.tipo === "promemoria" ? "bg-sky-100 text-sky-900" : "bg-slate-100 text-slate-800")}>
                {r.tipo === "promemoria" ? "Promemoria automatico" : "Invio manuale"}
              </span>
              <span className="font-medium">{r.descrizione}</span>
              <span className="inline-flex items-center gap-1 text-muted-foreground"><Mail className="size-3.5" />{r.to}</span>
              {r.link_stato && (
                <span
                  className={cn("rounded-full px-2 py-0.5 text-xs font-medium", r.link_stato === "attivo" ? "bg-emerald-100 text-emerald-900" : r.link_stato === "revocato" ? "bg-rose-100 text-rose-900" : "bg-slate-100 text-slate-600")}
                  data-testid={`invio-link-stato-${i}`}
                >
                  {r.link_stato === "attivo" ? `Link attivo fino al ${formatData(r.link_scade)}` : r.link_stato === "revocato" ? "Link revocato" : "Link scaduto"}
                </span>
              )}
              <span className="ml-auto text-xs text-muted-foreground">da {r.inviato_da ?? "—"}</span>
              {r.link_stato === "attivo" && r.id && (
                <Button
                  size="xs"
                  variant="outline"
                  className="text-rose-700"
                  disabled={revoca.isPending}
                  onClick={() => {
                    if (window.confirm(`Revocare il link PDF inviato a ${r.to}? Il cliente non potrà più scaricarlo.`)) revoca.mutate(r.id!);
                  }}
                  data-testid={`invio-revoca-${i}`}
                >
                  <Link2Off className="size-3.5" /> Revoca link
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
