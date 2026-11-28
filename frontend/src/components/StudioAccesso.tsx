import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { UserButton } from "@clerk/react";
import { toast } from "sonner";
import { Building2, CreditCard, Loader2, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { CheckoutIn, CheckoutOut, Me, StatoPagamento, StudioIn, StudioInfo } from "@/lib/types";

import { GIORNI_PROVA, PREZZO_TESTO as PREZZO, codiceSalvato } from "@/lib/studio";

function Cornice({ children, testid }: { children: React.ReactNode; testid: string }) {
  return (
    <div className="grid min-h-screen place-items-center bg-background p-6">
      <div className="w-full max-w-lg animate-fade-up rounded-xl border bg-card p-8 shadow-sm" data-testid={testid}>
        {children}
        <div className="mt-8 flex items-center gap-3 border-t pt-4">
          <UserButton />
          <span className="text-sm text-muted-foreground">Esci o cambia account</span>
        </div>
      </div>
    </div>
  );
}

export const vaiAlPagamento = async () => {
  const r = await apiPost<CheckoutOut>("/abbonamento/checkout", { origin_url: window.location.origin, codice: codiceSalvato() } satisfies CheckoutIn);
  window.location.href = r.checkout_url;
};

/** Utente registrato senza invito: crea il proprio studio vuoto e lo attiva con l'abbonamento. */
export function NuovoStudio({ me }: { me: Me }) {
  const [nome, setNome] = useState("");
  const crea = useMutation({
    mutationFn: async () => {
      const s = await apiPost<StudioInfo>("/studi", { nome: nome.trim() } satisfies StudioIn);
      toast.success(`${s.nome} è attivo: ${GIORNI_PROVA} giorni di prova gratuita. Ti abbiamo mandato un'email con i primi passi.`);
      await queryClient.invalidateQueries({ queryKey: ["me"] });
    },
    onError: (e) => {
      toast.error(errorMessage(e));
      queryClient.invalidateQueries({ queryKey: ["me"] });
    },
  });
  return (
    <Cornice testid="nuovo-studio">
      <Building2 className="mb-4 size-8 text-sky-700" />
      <h1 className="text-2xl font-bold tracking-tight">Attiva lo scadenziario per il tuo studio</h1>
      <p className="mt-3 text-sm text-muted-foreground">
        Ricevi uno spazio vuoto e riservato: clienti, pratiche e documenti del tuo studio non sono visibili a nessun altro. Prova gratuita di {GIORNI_PROVA} giorni senza carta, poi {PREZZO}. Disdici quando vuoi.
      </p>
      {codiceSalvato() && (
        <p className="mt-4 rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-900" data-testid="nuovo-studio-codice">
          Codice sconto <strong>{codiceSalvato()}</strong>: verrà applicato quando attivi l'abbonamento.
        </p>
      )}
      <form
        className="mt-6 space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (nome.trim().length < 2) return toast.error("Scrivi il nome dello studio");
          crea.mutate();
        }}
      >
        <Label htmlFor="studio-nome">Nome dello studio</Label>
        <Input id="studio-nome" placeholder="Es. Studio Rossi & Associati" value={nome} onChange={(e) => setNome(e.target.value)} data-testid="nuovo-studio-nome" />
        <Button type="submit" className="w-full" disabled={crea.isPending} data-testid="nuovo-studio-conferma">
          {crea.isPending ? <Loader2 className="size-4 animate-spin" /> : <CreditCard className="size-4" />} Inizia la prova gratuita
        </Button>
      </form>
      <p className="mt-5 rounded-md bg-slate-50 p-3 text-xs text-muted-foreground" data-testid="nuovo-studio-invito-hint">
        Lavori in uno studio che usa già lo scadenziario? Non creare un nuovo studio: chiedi all'amministratore di invitare <strong>{me.email}</strong> dalla pagina Collaboratori.
      </p>
    </Cornice>
  );
}

/** Studio creato ma non (più) pagato: pagamento, ritorno da Stripe con verifica dello stato. */
export function AbbonamentoStudio({ me }: { me: Me }) {
  const [params] = useSearchParams();
  const sessionId = params.get("session_id");
  const [tentativi, setTentativi] = useState(0);
  const stato = useQuery({
    queryKey: ["abbonamento", sessionId],
    queryFn: () => apiGet<StatoPagamento>(`/abbonamento/stato/${sessionId}`),
    enabled: !!sessionId,
    refetchInterval: (q) => (q.state.data?.studio_attivo || tentativi > 15 ? false : 2000),
  });
  useEffect(() => {
    if (stato.data && !stato.data.studio_attivo) setTentativi((n) => n + 1);
    if (stato.data?.studio_attivo) {
      toast.success("Abbonamento attivo: benvenuto!");
      window.location.replace("/");
    }
  }, [stato.data]);
  const paga = useMutation({ mutationFn: vaiAlPagamento, onError: (e) => toast.error(errorMessage(e)) });
  const admin = me.role === "admin";
  const sospeso = me.studio?.stato === "sospeso";
  const scaduta = me.studio?.stato === "prova_scaduta";
  return (
    <Cornice testid="abbonamento-studio">
      <ShieldCheck className="mb-4 size-8 text-sky-700" />
      <h1 className="text-2xl font-bold tracking-tight">{me.studio?.nome}</h1>
      {sessionId && !stato.data?.studio_attivo ? (
        <p className="mt-3 flex items-center gap-2 text-sm text-muted-foreground" data-testid="abbonamento-verifica">
          <Loader2 className="size-4 animate-spin" />
          {tentativi > 15 ? "Il pagamento non risulta ancora completato. Se hai pagato, ricarica la pagina tra qualche minuto." : "Verifica del pagamento in corso…"}
        </p>
      ) : (
        <p className="mt-3 text-sm text-muted-foreground" data-testid="abbonamento-messaggio">
          {scaduta ? `La prova gratuita di ${GIORNI_PROVA} giorni è terminata: i dati restano conservati e tornano disponibili appena attivi l'abbonamento.` : sospeso ? "L'abbonamento dello studio non è attivo (pagamento non riuscito o disdetto): i dati restano conservati e tornano disponibili appena lo riattivi." : "Lo studio è pronto ma l'abbonamento non è ancora attivo."}{" "}
          {admin ? `Costo: ${PREZZO}.` : "Chiedi all'amministratore dello studio di attivarlo."}
        </p>
      )}
      {admin && !sessionId && (
        <Button className="mt-6 w-full" onClick={() => paga.mutate()} disabled={paga.isPending} data-testid="abbonamento-paga">
          {paga.isPending ? <Loader2 className="size-4 animate-spin" /> : <CreditCard className="size-4" />} {sospeso ? "Riattiva l'abbonamento" : "Attiva l'abbonamento"}
        </Button>
      )}
      {params.get("annullato") && <p className="mt-3 text-xs text-amber-700" data-testid="abbonamento-annullato">Pagamento annullato: puoi riprovare quando vuoi.</p>}
    </Cornice>
  );
}
