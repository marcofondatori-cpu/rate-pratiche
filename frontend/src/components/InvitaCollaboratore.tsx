import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { MailPlus, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import FieldSelect from "@/components/FieldSelect";
import { apiDelete, apiGet, apiPost, errorMessage } from "@/lib/api";
import { formatDataOra } from "@/components/RegistroAttivita";
import { queryClient } from "@/lib/queryClient";
import type { Invito, InvitoIn, RuoloInvito } from "@/lib/types";
import { ROLE_HINTS, ROLE_LABELS } from "@/lib/types";

const RUOLI: RuoloInvito[] = ["collaboratore", "collaboratore_limitato", "consultazione", "admin"];

export default function InvitaCollaboratore() {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<RuoloInvito>("collaboratore");
  const inviti = useQuery({ queryKey: ["inviti"], queryFn: () => apiGet<Invito[]>("/inviti") });
  const invia = useMutation({
    mutationFn: () => apiPost<Invito>("/inviti", { email: email.trim(), role, origin_url: window.location.origin } satisfies InvitoIn),
    onSuccess: (i) => {
      toast.success(i.stato === "accettato" ? `${i.email} era già registrato: accesso attivato` : `Invito inviato a ${i.email}${i.inviato_con === "gmail" ? " dal Gmail dello studio" : ""}`);
      setEmail("");
      queryClient.invalidateQueries({ queryKey: ["inviti"] });
      queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const annulla = useMutation({
    mutationFn: (e: string) => apiDelete<Invito>(`/inviti/${encodeURIComponent(e)}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["inviti"] }),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const aperti = (inviti.data ?? []).filter((i) => i.stato !== "annullato");

  return (
    <div className="mb-8 rounded-lg border bg-card p-5 shadow-xs" data-testid="invita-collaboratore">
      <h2 className="font-heading text-lg font-semibold">Invita un collaboratore</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Riceve un'email con il link per registrarsi. Appena conferma il suo indirizzo entra nello studio con il ruolo scelto, senza dover essere approvato.
      </p>
      <form
        className="mt-4 grid gap-3 sm:grid-cols-[1fr_260px_auto] sm:items-end"
        onSubmit={(e) => {
          e.preventDefault();
          if (!/^\S+@\S+\.\S+$/.test(email.trim())) return toast.error("Scrivi un'email valida");
          invia.mutate();
        }}
      >
        <div className="space-y-1.5">
          <Label htmlFor="invito-email">Email del collaboratore</Label>
          <Input id="invito-email" type="email" placeholder="nome@studioatenaconsulting.it" value={email} onChange={(e) => setEmail(e.target.value)} data-testid="invito-email" />
        </div>
        <div className="space-y-1.5">
          <Label>Ruolo</Label>
          <FieldSelect testid="invito-ruolo" placeholder="Ruolo" value={role} onChange={(v) => setRole(v as RuoloInvito)} options={RUOLI.map((r) => ({ value: r, label: ROLE_LABELS[r] }))} />
        </div>
        <Button type="submit" disabled={invia.isPending} data-testid="invito-invia">
          <MailPlus className="size-4" /> {invia.isPending ? "Invio…" : "Invia invito"}
        </Button>
      </form>
      <p className="mt-2 text-xs text-muted-foreground" data-testid="invito-ruolo-hint">{ROLE_HINTS[role]}</p>
      {aperti.length > 0 && (
        <ul className="mt-4 divide-y rounded-md border text-sm" data-testid="inviti-lista">
          {aperti.map((i) => (
            <li key={i.email} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-3 py-2" data-testid={`invito-${i.email}`}>
              <span className="font-medium">{i.email}</span>
              <span className="text-xs text-muted-foreground">{ROLE_LABELS[i.role] ?? i.role}</span>
              <span className={i.stato === "accettato" ? "text-xs text-emerald-700" : "text-xs text-amber-700"}>
                {i.stato === "accettato" ? "Registrato" : `In attesa di registrazione · inviato il ${formatDataOra(i.creato_at)}`}
              </span>
              {i.stato === "inviato" && (
                <Button size="xs" variant="ghost" className="ml-auto text-muted-foreground" onClick={() => annulla.mutate(i.email)} data-testid={`invito-annulla-${i.email}`}>
                  <X className="size-3.5" /> Annulla
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
