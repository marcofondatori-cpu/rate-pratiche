import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Link2, TicketPercent } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { CodiceSconto, CodiceScontoIn } from "@/lib/types";

/** Codici sconto sul primo anno (12 mesi) che gli studi inseriscono nella pagina di pagamento. */
export default function CodiciSconto() {
  const [codice, setCodice] = useState("");
  const [perc, setPerc] = useState("20");
  const [max, setMax] = useState("");
  const [nota, setNota] = useState("");
  const q = useQuery({ queryKey: ["codici"], queryFn: () => apiGet<CodiceSconto[]>("/piattaforma/codici") });
  const crea = useMutation({
    mutationFn: () =>
      apiPost<CodiceSconto>("/piattaforma/codici", {
        codice: codice.trim().toUpperCase(), percentuale: Number(perc.replace(",", ".")), utilizzi_max: max ? Number(max) : null, nota: nota.trim() || null,
      } satisfies CodiceScontoIn),
    onSuccess: (c) => {
      toast.success(`Codice ${c.codice} creato: -${c.percentuale}% per ${c.mesi} mesi`);
      setCodice("");
      setNota("");
      queryClient.invalidateQueries({ queryKey: ["codici"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const disattiva = useMutation({
    mutationFn: (id: string) => apiPost<CodiceSconto>(`/piattaforma/codici/${id}/disattiva`, {}),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["codici"] }),
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <div className="mt-10 rounded-lg border bg-card p-5 shadow-xs" data-testid="codici-sconto">
      <h2 className="flex items-center gap-2 font-heading text-lg font-semibold"><TicketPercent className="size-5 text-sky-700" /> Codici sconto sul primo anno</h2>
      <p className="mt-1 text-sm text-muted-foreground">Lo studio inserisce il codice nella pagina di pagamento: lo sconto vale per i primi 12 mesi di abbonamento.</p>
      <form
        className="mt-4 grid gap-3 sm:grid-cols-[1fr_110px_130px_1fr_auto] sm:items-end"
        onSubmit={(e) => {
          e.preventDefault();
          if (!/^[A-Za-z0-9_-]{3,30}$/.test(codice.trim())) return toast.error("Codice di 3-30 caratteri: lettere, numeri, - o _");
          const p = Number(perc.replace(",", "."));
          if (!(p > 0 && p <= 100)) return toast.error("Sconto tra 1 e 100%");
          crea.mutate();
        }}
      >
        <div className="space-y-1.5"><Label htmlFor="cod-codice">Codice</Label><Input id="cod-codice" placeholder="BENVENUTO20" value={codice} onChange={(e) => setCodice(e.target.value)} data-testid="codice-input" /></div>
        <div className="space-y-1.5"><Label htmlFor="cod-perc">Sconto %</Label><Input id="cod-perc" inputMode="decimal" value={perc} onChange={(e) => setPerc(e.target.value)} data-testid="codice-percentuale" /></div>
        <div className="space-y-1.5"><Label htmlFor="cod-max">Utilizzi max</Label><Input id="cod-max" inputMode="numeric" placeholder="illimitati" value={max} onChange={(e) => setMax(e.target.value.replace(/\D/g, ""))} data-testid="codice-max" /></div>
        <div className="space-y-1.5"><Label htmlFor="cod-nota">Nota (per chi)</Label><Input id="cod-nota" placeholder="Es. Studio Rossi" value={nota} onChange={(e) => setNota(e.target.value)} data-testid="codice-nota" /></div>
        <Button type="submit" disabled={crea.isPending} data-testid="codice-crea">{crea.isPending ? "Creo…" : "Crea codice"}</Button>
      </form>
      {q.isError && <p className="mt-4 text-sm text-rose-700">Elenco codici non disponibile.</p>}
      {(q.data ?? []).length > 0 && (
        <ul className="mt-4 divide-y rounded-md border text-sm" data-testid="codici-lista">
          {(q.data ?? []).map((c) => (
            <li key={c.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-3 py-2" data-testid={`codice-${c.codice}`}>
              <span className="font-mono font-semibold">{c.codice}</span>
              <span>-{c.percentuale}% per {c.mesi} mesi</span>
              <span className="text-xs text-muted-foreground">usato {c.utilizzi} {c.utilizzi === 1 ? "volta" : "volte"}{c.nota ? ` · ${c.nota}` : ""}</span>
              {c.attivo && (
                <Button
                  size="xs"
                  variant="outline"
                  onClick={() => {
                    const link = `${window.location.origin}/sign-up?codice=${encodeURIComponent(c.codice)}`;
                    navigator.clipboard?.writeText(link).then(() => toast.success("Link copiato: invialo allo studio"), () => toast.message(link));
                  }}
                  data-testid={`codice-link-${c.codice}`}
                >
                  <Link2 className="size-3.5" /> Copia link di registrazione
                </Button>
              )}
              {c.attivo ? (
                <Button size="xs" variant="ghost" className="ml-auto text-rose-700" onClick={() => disattiva.mutate(c.id)} data-testid={`codice-disattiva-${c.codice}`}>Disattiva</Button>
              ) : (
                <span className="ml-auto text-xs text-muted-foreground">disattivato</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
