import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { CreditCard } from "lucide-react";
import PageHeader from "@/components/PageHeader";
import { Button } from "@/components/ui/button";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import type { CheckoutIn, CheckoutOut, Me } from "@/lib/types";
import { vaiAlPagamento } from "@/components/StudioAccesso";
import { formatData } from "@/lib/format";
import { PREZZO_TESTO } from "@/lib/studio";

/** Pagina "Abbonamento" per l'admin di uno studio abbonato (attivo): stato e portale Stripe per carta e disdetta. */
export default function GestioneAbbonamento() {
  const me = useQuery({ queryKey: ["me-abbonamento"], queryFn: () => apiGet<Me>("/me") });
  const portale = useMutation({
    mutationFn: () => apiPost<CheckoutOut>("/abbonamento/portale", { origin_url: window.location.origin } satisfies CheckoutIn),
    onSuccess: (r) => {
      window.location.href = r.checkout_url;
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const s = me.data?.studio;
  const attiva = useMutation({ mutationFn: vaiAlPagamento, onError: (e) => toast.error(errorMessage(e)) });
  return (
    <div>
      <PageHeader eyebrow="Amministrazione" title="Abbonamento" description={`${PREZZO_TESTO}. Rinnovo automatico ogni mese, disdetta in qualsiasi momento.`} />
      <div className="max-w-xl rounded-lg border bg-card p-6 shadow-xs" data-testid="gestione-abbonamento">
        <p className="text-sm">
          Studio <strong>{s?.nome}</strong>:{" "}
          <span className="font-medium text-emerald-700" data-testid="abbonamento-stato">{s?.gratuito ? "studio fondatore, nessun abbonamento" : s?.in_prova ? `prova gratuita fino al ${formatData(s.prova_fino)}` : s?.stato === "attivo" ? "abbonamento attivo" : "non attivo"}</span>
        </p>
        {s?.in_prova && (
          <div className="mt-4 space-y-3">
            <p className="text-sm text-muted-foreground">Attiva ora per non interrompere il lavoro: il primo addebito parte solo alla fine della prova.</p>
            <Button onClick={() => attiva.mutate()} disabled={attiva.isPending} data-testid="abbonamento-attiva-ora">
              <CreditCard className="size-4" /> Attiva l'abbonamento
            </Button>
          </div>
        )}
        {!s?.gratuito && !s?.in_prova && (
          <Button className="mt-5" variant="outline" onClick={() => portale.mutate()} disabled={portale.isPending} data-testid="abbonamento-portale">
            <CreditCard className="size-4" /> Cambia carta, scarica le fatture o disdici
          </Button>
        )}
      </div>
    </div>
  );
}
