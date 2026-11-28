import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import { formatData, formatEuro } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { PagamentiIn, PagamentiOut, Pratica, Riepilogo, ScadenzaRow } from "@/lib/types";

interface Riga {
  sel: boolean;
  data: string;
}

function Form({ p, rate, oggi, onClose }: { p: Pratica; rate: ScadenzaRow[]; oggi: string; onClose: () => void }) {
  // Default: rate già scadute selezionate, data di pagamento = data di scadenza.
  const [righe, setRighe] = useState<Record<string, Riga>>(() =>
    Object.fromEntries(rate.map((r) => [r.id, { sel: r.data_scadenza_effettiva < oggi, data: r.data_scadenza_effettiva }])),
  );
  const [nota, setNota] = useState("");
  const scelte = rate.filter((r) => righe[r.id]?.sel);
  const totale = scelte.reduce((s, r) => s + r.importo_rata, 0);
  const set = (id: string, v: Partial<Riga>) => setRighe((x) => ({ ...x, [id]: { ...x[id], ...v } }));
  const finoA = (n: number) => setRighe((x) => Object.fromEntries(rate.map((r) => [r.id, { ...x[r.id], sel: r.numero_rata <= n }])));

  const save = useMutation({
    mutationFn: () => {
      const body: PagamentiIn = {
        pagamenti: scelte.map((r) => ({ scadenza_id: r.id, data_pagamento: righe[r.id].data, note_pagamento: nota.trim() || null })),
      };
      return apiPost<PagamentiOut>(`/pratiche/${p.id}/pagamenti`, body);
    },
    onSuccess: (r) => {
      queryClient.invalidateQueries();
      toast.success(`${r.aggiornate} ${r.aggiornate === 1 ? "rata registrata" : "rate registrate"} come pagate · pratica ${r.stato_pratica}`);
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (scelte.length === 0) return toast.error("Seleziona almeno una rata");
        if (scelte.some((r) => !righe[r.id].data)) return toast.error("Inserisci la data di pagamento per ogni rata selezionata");
        save.mutate();
      }}
      className="space-y-4"
    >
      <div className="flex flex-wrap gap-2 text-xs">
        {[...new Set(rate.filter((r) => r.data_scadenza_effettiva < oggi).map((r) => r.numero_rata))].length > 0 && (
          <Button type="button" size="xs" variant="outline" onClick={() => setRighe((x) => Object.fromEntries(rate.map((r) => [r.id, { ...x[r.id], sel: r.data_scadenza_effettiva < oggi }])))} data-testid="pagamenti-sel-scadute">
            Tutte le scadute
          </Button>
        )}
        <Button type="button" size="xs" variant="outline" onClick={() => finoA(0)} data-testid="pagamenti-sel-nessuna">
          Nessuna
        </Button>
      </div>
      <div className="max-h-[46vh] overflow-y-auto rounded-md border" data-testid="pagamenti-lista">
        {rate.map((r) => {
          const g = righe[r.id];
          return (
            <div key={r.id} className="flex items-center gap-3 border-b px-3 py-2 text-sm last:border-b-0" data-testid={`pagamenti-riga-${r.numero_rata}`}>
              <Checkbox checked={g.sel} onCheckedChange={(v) => set(r.id, { sel: v === true })} data-testid={`pagamenti-check-${r.numero_rata}`} />
              <button type="button" className="w-12 text-left font-mono text-slate-600" onClick={() => finoA(r.numero_rata)} title="Seleziona fino a questa rata" data-testid={`pagamenti-fino-${r.numero_rata}`}>
                {r.numero_rata}/{r.numero_rate}
              </button>
              <span className="w-24 font-mono">{formatData(r.data_scadenza_effettiva)}</span>
              <span className="w-24 text-right font-mono">{formatEuro(r.importo_rata)}</span>
              <Input
                type="date"
                className="ml-auto h-8 w-40"
                disabled={!g.sel}
                value={g.data}
                onChange={(e) => set(r.id, { data: e.target.value })}
                aria-label={`Data pagamento rata ${r.numero_rata}`}
                data-testid={`pagamenti-data-${r.numero_rata}`}
              />
            </div>
          );
        })}
      </div>
      <p className="text-xs text-muted-foreground">Clic sul numero della rata per selezionare tutte le rate fino a quella.</p>
      <div className="space-y-1.5">
        <Label htmlFor="pagamenti-nota">Nota (opzionale, per tutte le rate selezionate)</Label>
        <Input id="pagamenti-nota" placeholder="Es. pagate tramite F24 home banking" value={nota} onChange={(e) => setNota(e.target.value)} data-testid="pagamenti-nota" />
      </div>
      <DialogFooter className="items-center sm:justify-between">
        <span className="text-sm" data-testid="pagamenti-riepilogo">
          {scelte.length} rate · <span className="font-mono">{formatEuro(totale)}</span>
        </span>
        <div className="flex gap-2">
          <Button type="button" variant="outline" onClick={onClose} data-testid="pagamenti-annulla">Annulla</Button>
          <Button type="submit" disabled={save.isPending} data-testid="pagamenti-conferma">
            {save.isPending ? "Salvataggio…" : "Registra pagamenti"}
          </Button>
        </div>
      </DialogFooter>
    </form>
  );
}

export default function RegistraPagamenti({ p, scadenze }: { p: Pratica; scadenze: ScadenzaRow[] }) {
  const [open, setOpen] = useState(false);
  const riepilogo = useQuery({ queryKey: ["riepilogo"], queryFn: () => apiGet<Riepilogo>("/scadenze/riepilogo") });
  const oggi = riepilogo.data?.oggi ?? new Date().toISOString().slice(0, 10);
  const daPagare = [...scadenze].filter((s) => s.stato !== "Pagata").sort((a, b) => a.numero_rata - b.numero_rata);
  if (daPagare.length === 0) return null;
  return (
    <>
      <Button className="mt-4 w-full" variant="outline" onClick={() => setOpen(true)} data-testid={`btn-registra-pagamenti-${p.id}`}>
        <CheckCheck className="size-4" /> Registra rate pagate
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-2xl" data-testid="pagamenti-dialog">
          <DialogHeader>
            <DialogTitle>Registra rate pagate · {p.numero_atto}</DialogTitle>
            <DialogDescription>Seleziona le rate già versate e indica la data di pagamento (proposta: la data di scadenza).</DialogDescription>
          </DialogHeader>
          {open && <Form p={p} rate={daPagare} oggi={oggi} onClose={() => setOpen(false)} />}
        </DialogContent>
      </Dialog>
    </>
  );
}
