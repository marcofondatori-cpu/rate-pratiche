import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiPost, errorMessage } from "@/lib/api";
import { formatData, formatEuro } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { PagamentiIn, PagamentiOut, Pratica, ScadenzaRow } from "@/lib/types";

interface Riga {
  sel: boolean;
  data: string;
}

/** Registra in un colpo solo le rate ADER scadute e non pagate di tutte le pratiche del cliente. */
function Form({ pratiche, rate, onClose }: { pratiche: Pratica[]; rate: ScadenzaRow[]; onClose: () => void }) {
  const [righe, setRighe] = useState<Record<string, Riga>>(() => Object.fromEntries(rate.map((r) => [r.id, { sel: true, data: r.data_scadenza_effettiva }])));
  const [nota, setNota] = useState("");
  const scelte = rate.filter((r) => righe[r.id]?.sel);
  const totale = scelte.reduce((s, r) => s + r.importo_rata, 0);
  const set = (id: string, v: Partial<Riga>) => setRighe((x) => ({ ...x, [id]: { ...x[id], ...v } }));
  const tutte = (sel: boolean) => setRighe((x) => Object.fromEntries(rate.map((r) => [r.id, { ...x[r.id], sel }])));

  const save = useMutation({
    mutationFn: async () => {
      let n = 0;
      for (const p of pratiche) {
        const mie = scelte.filter((r) => r.pratica_id === p.id);
        if (mie.length === 0) continue;
        const body: PagamentiIn = { pagamenti: mie.map((r) => ({ scadenza_id: r.id, data_pagamento: righe[r.id].data, note_pagamento: nota.trim() || null })) };
        n += (await apiPost<PagamentiOut>(`/pratiche/${p.id}/pagamenti`, body)).aggiornate;
      }
      return n;
    },
    onSuccess: (n) => {
      toast.success(`${n} ${n === 1 ? "rata ADER registrata" : "rate ADER registrate"} come pagate · rischio decadenza ricalcolato`);
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
    onSettled: () => queryClient.invalidateQueries(),
  });

  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (scelte.length === 0) return toast.error("Seleziona almeno una rata");
        if (scelte.some((r) => !righe[r.id].data)) return toast.error("Inserisci la data di pagamento per ogni rata selezionata");
        save.mutate();
      }}
    >
      <div className="flex gap-2">
        <Button type="button" size="xs" variant="outline" onClick={() => tutte(true)} data-testid="ader-sel-tutte">Tutte</Button>
        <Button type="button" size="xs" variant="outline" onClick={() => tutte(false)} data-testid="ader-sel-nessuna">Nessuna</Button>
      </div>
      <div className="max-h-[50vh] overflow-y-auto rounded-md border" data-testid="ader-lista">
        {pratiche.map((p) => {
          const mie = rate.filter((r) => r.pratica_id === p.id);
          if (mie.length === 0) return null;
          return (
            <div key={p.id}>
              <p className="sticky top-0 border-b bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700" data-testid={`ader-gruppo-${p.id}`}>
                {p.tipo_atto} · <span className="font-mono">{p.numero_atto}</span> · {mie.length} rate scadute
              </p>
              {mie.map((r) => {
                const g = righe[r.id];
                return (
                  <div key={r.id} className="flex items-center gap-3 border-b px-3 py-2 text-sm last:border-b-0" data-testid={`ader-riga-${r.id}`}>
                    <Checkbox checked={g.sel} onCheckedChange={(v) => set(r.id, { sel: v === true })} data-testid={`ader-check-${r.id}`} />
                    <span className="w-12 font-mono text-slate-600">{r.numero_rata}/{r.numero_rate}</span>
                    <span className="w-24 font-mono">{formatData(r.data_scadenza_effettiva)}</span>
                    <span className="w-24 text-right font-mono">{formatEuro(r.importo_rata)}</span>
                    <Input
                      type="date"
                      className="ml-auto h-8 w-40"
                      disabled={!g.sel}
                      value={g.data}
                      onChange={(e) => set(r.id, { data: e.target.value })}
                      aria-label={`Data pagamento rata ${r.numero_rata}`}
                      data-testid={`ader-data-${r.id}`}
                    />
                  </div>
                );
              })}
            </div>
          );
        })}
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="ader-nota">Nota (opzionale, per tutte le rate selezionate)</Label>
        <Input id="ader-nota" placeholder="Es. pagate tramite pagoPA" value={nota} onChange={(e) => setNota(e.target.value)} data-testid="ader-nota" />
      </div>
      <DialogFooter className="items-center sm:justify-between">
        <span className="text-sm" data-testid="ader-riepilogo">
          {scelte.length} rate · <span className="font-mono">{formatEuro(totale)}</span>
        </span>
        <div className="flex gap-2">
          <Button type="button" variant="outline" onClick={onClose} data-testid="ader-annulla">Annulla</Button>
          <Button type="submit" disabled={save.isPending} data-testid="ader-conferma">{save.isPending ? "Salvataggio…" : "Registra pagamenti"}</Button>
        </div>
      </DialogFooter>
    </form>
  );
}

export default function RegistraRateAder({ pratiche, scadenze, oggi }: { pratiche: Pratica[]; scadenze: ScadenzaRow[]; oggi: string }) {
  const [open, setOpen] = useState(false);
  const ader = pratiche.filter((p) => p.ente === "ADER");
  const ids = new Set(ader.map((p) => p.id));
  const rate = scadenze
    .filter((s) => ids.has(s.pratica_id) && s.stato !== "Pagata" && s.data_scadenza_effettiva < oggi)
    .sort((a, b) => a.data_scadenza_effettiva.localeCompare(b.data_scadenza_effettiva));
  if (rate.length === 0) return null;
  return (
    <>
      <Button size="sm" className="bg-rose-700 hover:bg-rose-800" onClick={() => setOpen(true)} data-testid="btn-registra-rate-ader">
        <CheckCheck className="size-4" /> Registra rate ADER pagate ({rate.length})
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-2xl" data-testid="ader-dialog">
          <DialogHeader>
            <DialogTitle>Registra rate ADER già pagate</DialogTitle>
            <DialogDescription>Rate scadute e non registrate di tutte le pratiche ADER del cliente. Deseleziona quelle non ancora versate e correggi la data se serve.</DialogDescription>
          </DialogHeader>
          {open && <Form pratiche={ader} rate={rate} onClose={() => setOpen(false)} />}
        </DialogContent>
      </Dialog>
    </>
  );
}
