import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import FieldSelect from "@/components/FieldSelect";
import PageHeader from "@/components/PageHeader";
import { apiGet, apiPut, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { RegolaDecadenza, RegolaDecadenzaIn, TipoRegola } from "@/lib/types";

const TIPI: { value: TipoRegola; label: string }[] = [
  { value: "n_rate", label: "Numero di rate non pagate" },
  { value: "rata_successiva", label: "Rata non pagata entro la successiva" },
  { value: "tolleranza", label: "Ritardo oltre la tolleranza" },
  { value: "nessuna", label: "Nessun controllo" },
];

function spiega(r: RegolaDecadenzaIn): string {
  switch (r.tipo_regola) {
    case "n_rate":
      return `Decade con ${r.soglia_rate} rate scadute e non pagate, anche non consecutive${r.tolleranza_giorni ? ` (conteggiate dopo ${r.tolleranza_giorni} giorni)` : ""}. La soglia si può cambiare sulla singola pratica.`;
    case "rata_successiva":
      return `Decade se la prima (o l'ultima) rata non è pagata entro ${r.tolleranza_giorni} giorni, o se una rata intermedia non è pagata entro la scadenza della rata successiva.`;
    case "tolleranza":
      return `Decade se una qualsiasi rata non è pagata entro ${r.tolleranza_giorni} giorni dalla scadenza.`;
    default:
      return "Nessuna segnalazione di decadenza per questo tipo di atto.";
  }
}

function RegolaCard({ r }: { r: RegolaDecadenza }) {
  const [form, setForm] = useState<RegolaDecadenzaIn>({ tipo_regola: r.tipo_regola, soglia_rate: r.soglia_rate, tolleranza_giorni: r.tolleranza_giorni });
  const slug = r.tipo_atto.replace(/[^a-zA-Z0-9]+/g, "-").toLowerCase();
  const save = useMutation({
    mutationFn: () => apiPut<RegolaDecadenza>(`/regole-decadenza/${encodeURIComponent(r.tipo_atto)}`, form),
    onSuccess: () => {
      queryClient.invalidateQueries();
      toast.success(`Regola per ${r.tipo_atto} salvata`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const changed = form.tipo_regola !== r.tipo_regola || form.soglia_rate !== r.soglia_rate || form.tolleranza_giorni !== r.tolleranza_giorni;
  return (
    <div className="rounded-xl border bg-card p-5 shadow-xs" data-testid={`regola-card-${slug}`}>
      <p className="font-heading text-lg font-semibold">{r.tipo_atto}</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-[1.6fr_1fr_1fr_auto] sm:items-end">
        <div className="space-y-1">
          <p className="text-xs text-muted-foreground">Regola</p>
          <FieldSelect testid={`regola-tipo-${slug}`} placeholder="Regola" value={form.tipo_regola} onChange={(v) => setForm((f) => ({ ...f, tipo_regola: v as TipoRegola }))} options={TIPI} />
        </div>
        <label className="space-y-1">
          <span className="text-xs text-muted-foreground">Rate non pagate</span>
          <Input type="number" min={1} disabled={form.tipo_regola !== "n_rate"} value={form.soglia_rate} onChange={(e) => setForm((f) => ({ ...f, soglia_rate: Number(e.target.value) }))} data-testid={`regola-soglia-${slug}`} />
        </label>
        <label className="space-y-1">
          <span className="text-xs text-muted-foreground">Tolleranza (giorni)</span>
          <Input type="number" min={0} disabled={form.tipo_regola === "nessuna"} value={form.tolleranza_giorni} onChange={(e) => setForm((f) => ({ ...f, tolleranza_giorni: Number(e.target.value) }))} data-testid={`regola-tolleranza-${slug}`} />
        </label>
        <Button onClick={() => save.mutate()} disabled={!changed || save.isPending} data-testid={`regola-save-${slug}`}>Salva</Button>
      </div>
      <p className="mt-3 text-sm text-muted-foreground" data-testid={`regola-spiegazione-${slug}`}>{spiega(form)}</p>
    </div>
  );
}

export default function RegoleDecadenza() {
  const q = useQuery({ queryKey: ["regole-decadenza"], queryFn: () => apiGet<RegolaDecadenza[]>("/regole-decadenza") });
  const list = q.isError ? [] : q.data ?? [];
  return (
    <div>
      <PageHeader
        eyebrow="Amministrazione"
        title="Regole di decadenza"
        description="Quando una pratica attiva supera il limite diventa Decaduta in automatico e compare nello scadenziario e nell'email del mattino. Se la riporti ad Attiva a mano, non verrà più fatta decadere in automatico."
      />
      {q.isLoading && <p className="text-sm text-muted-foreground">Caricamento…</p>}
      {q.isError && <p className="text-sm text-muted-foreground">Regole non disponibili al momento.</p>}
      <div className="grid gap-4">
        {list.map((r) => <RegolaCard key={`${r.tipo_atto}-${r.tipo_regola}-${r.soglia_rate}-${r.tolleranza_giorni}`} r={r} />)}
      </div>
    </div>
  );
}
