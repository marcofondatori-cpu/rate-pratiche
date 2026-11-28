import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import FieldSelect from "@/components/FieldSelect";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import { formatData } from "@/lib/format";
import type { InvioAnteprimaOut, InvioPianoIn, InvioPianoOut, Pratica } from "@/lib/types";

function Form({ clienteId, pratiche, iniziale, onClose }: { clienteId: string; pratiche: Pratica[]; iniziale: string; onClose: () => void }) {
  const [cosa, setCosa] = useState(iniziale);
  const [testo, setTesto] = useState<string | null>(null);
  const praticaId = cosa.startsWith("p:") ? cosa.slice(2) : null;
  const solo = cosa === "da_pagare";
  const sintesi = cosa === "sintesi";
  const qs = `${praticaId ? `pratica_id=${praticaId}&` : ""}solo_da_pagare=${solo}&sintesi=${sintesi}`;
  const ant = useQuery({ queryKey: ["invio-anteprima", clienteId, qs], queryFn: () => apiGet<InvioAnteprimaOut>(`/clienti/${clienteId}/invio-anteprima?${qs}`) });
  const messaggio = testo ?? ant.data?.messaggio ?? "";
  const invia = useMutation({
    mutationFn: () => apiPost<InvioPianoOut>(`/clienti/${clienteId}/invia-piano`, { pratica_id: praticaId, solo_da_pagare: solo, sintesi, messaggio } satisfies InvioPianoIn),
    onSuccess: (r) => {
      queryClient.invalidateQueries({ queryKey: ["invii", clienteId] });
      toast.success(r.allegato ? `Email inviata a ${r.inviato_a} con il PDF allegato` : `Email inviata a ${r.inviato_a} · link valido fino al ${formatData(r.link_valido_fino)}`);
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const a = ant.data;
  return (
    <div className="space-y-4">
      <div className="space-y-1.5">
        <Label>Cosa inviare</Label>
        <FieldSelect
          testid="invio-cosa"
          placeholder="Seleziona"
          value={cosa}
          onChange={(v) => { setCosa(v); setTesto(null); }}
          options={[
            { value: "tutte", label: "Tutte le pratiche" },
            { value: "da_pagare", label: "Solo le rate da pagare" },
            { value: "sintesi", label: "Situazione per tipo di atto" },
            ...pratiche.map((p) => ({ value: `p:${p.id}`, label: `Piano ${p.tipo_atto} n. ${p.numero_atto}` })),
          ]}
        />
      </div>
      <div className="grid gap-2 rounded-lg border bg-muted/60 p-3 text-sm sm:grid-cols-2" data-testid="invio-riepilogo">
        <div className="sm:col-span-2">
          <p className="text-xs text-muted-foreground">Da</p>
          <p className="font-medium" data-testid="invio-mittente">{a ? a.mittente ?? "Email dell'app (Gmail non collegato)" : "…"}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">A</p>
          <p className="font-medium" data-testid="invio-destinatario">{a ? a.destinatario ?? "Email del cliente mancante" : "…"}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Le risposte arrivano a</p>
          <p className="font-medium" data-testid="invio-risposte-a">
            {a ? a.risposte_a ?? (a.referente ? `${a.referente} non ha un'email (vedi Referenti)` : "Nessun referente assegnato") : "…"}
          </p>
        </div>
        <div className="sm:col-span-2">
          <p className="text-xs text-muted-foreground">Oggetto</p>
          <p data-testid="invio-oggetto">{a?.oggetto ?? "…"}</p>
        </div>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="invio-testo">Messaggio</Label>
        <Textarea id="invio-testo" rows={8} maxLength={2000} value={messaggio} onChange={(e) => setTesto(e.target.value)} data-testid="invio-messaggio" />
        <p className="text-xs text-muted-foreground">{a?.mittente ? `Il PDF ${sintesi ? "della situazione" : "del piano"} viene allegato all'email.` : `Sotto il messaggio l'email contiene il pulsante "Scarica ${sintesi ? "la situazione" : "il piano"} (PDF)", valido 30 giorni.`}</p>
      </div>
      <DialogFooter>
        <Button variant="outline" onClick={onClose} data-testid="invio-annulla">Annulla</Button>
        <Button onClick={() => invia.mutate()} disabled={invia.isPending || !a?.destinatario || !messaggio.trim()} data-testid="invio-conferma">
          <Send className="size-4" /> {invia.isPending ? "Invio…" : "Invia email"}
        </Button>
      </DialogFooter>
    </div>
  );
}

export default function InviaPiano({ clienteId, pratiche, iniziale = "tutte", label = "Invia al cliente via email", testid = "btn-invia-piano", variant = "default" }: {
  clienteId: string; pratiche: Pratica[]; iniziale?: string; label?: string; testid?: string; variant?: "default" | "outline";
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button size="sm" variant={variant} onClick={() => setOpen(true)} data-testid={testid}>
        <Send className="size-4" /> {label}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-xl" data-testid="invio-dialog">
          <DialogHeader>
            <DialogTitle>Invia al cliente</DialogTitle>
            <DialogDescription>Controlla destinatario e testo: l'email parte solo quando premi Invia.</DialogDescription>
          </DialogHeader>
          {open && <Form clienteId={clienteId} pratiche={pratiche} iniziale={iniziale} onClose={() => setOpen(false)} />}
        </DialogContent>
      </Dialog>
    </>
  );
}
