import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCheck, Paperclip, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiPost, apiUpload, errorMessage } from "@/lib/api";
import { formatData, formatEuro } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { Documento, PagamentiIn, PagamentiOut, ScadenzaRow } from "@/lib/types";

interface Riga {
  sel: boolean;
  data: string;
  file: File | null;
}

/** Rate ADER scadute e non pagate tra le righe passate (di un cliente o di tutto lo studio). */
export function rateAderScadute(scadenze: ScadenzaRow[], oggi: string): ScadenzaRow[] {
  return scadenze
    .filter((s) => s.ente === "ADER" && s.stato !== "Pagata" && s.data_scadenza_effettiva < oggi)
    .sort((a, b) => a.ragione_sociale.localeCompare(b.ragione_sociale) || a.numero_atto.localeCompare(b.numero_atto) || a.numero_rata - b.numero_rata);
}

function FileRicevuta({ r, file, onChange }: { r: ScadenzaRow; file: File | null; onChange: (f: File | null) => void }) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <input
        ref={input}
        type="file"
        accept="application/pdf,image/png,image/jpeg"
        className="hidden"
        onChange={(e) => {
          onChange(e.target.files?.[0] ?? null);
          e.target.value = "";
        }}
        data-testid={`ader-ricevuta-input-${r.id}`}
      />
      {file ? (
        <span className="inline-flex max-w-32 items-center gap-1 rounded bg-emerald-50 px-1.5 py-0.5 text-xs text-emerald-800" title={file.name} data-testid={`ader-ricevuta-nome-${r.id}`}>
          <Paperclip className="size-3 shrink-0" /> <span className="truncate">{file.name}</span>
          <button type="button" onClick={() => onChange(null)} aria-label="Togli ricevuta" data-testid={`ader-ricevuta-togli-${r.id}`}>
            <X className="size-3" />
          </button>
        </span>
      ) : (
        <Button type="button" size="xs" variant="ghost" className="text-muted-foreground" onClick={() => input.current?.click()} data-testid={`ader-ricevuta-btn-${r.id}`}>
          <Paperclip className="size-3" /> Ricevuta
        </Button>
      )}
    </>
  );
}

const SOLO_QUINQUIES = "Rottamazione quinquies";

function Form({ rate: tutteRate, mostraCliente, onClose }: { rate: ScadenzaRow[]; mostraCliente: boolean; onClose: () => void }) {
  const haQuinquies = tutteRate.some((r) => r.tipo_atto === SOLO_QUINQUIES);
  const [soloQ, setSoloQ] = useState(false);
  const rate = soloQ ? tutteRate.filter((r) => r.tipo_atto === SOLO_QUINQUIES) : tutteRate;
  const [righe, setRighe] = useState<Record<string, Riga>>(() => Object.fromEntries(tutteRate.map((r) => [r.id, { sel: true, data: r.data_scadenza_effettiva, file: null }])));
  const [nota, setNota] = useState("");
  const scelte = rate.filter((r) => righe[r.id]?.sel);
  const totale = scelte.reduce((s, r) => s + r.importo_rata, 0);
  const set = (id: string, v: Partial<Riga>) => setRighe((x) => ({ ...x, [id]: { ...x[id], ...v } }));
  const tutte = (sel: boolean) => setRighe((x) => Object.fromEntries(rate.map((r) => [r.id, { ...x[r.id], sel }])));
  const pratiche = [...new Map(rate.map((r) => [r.pratica_id, r])).values()];

  const save = useMutation({
    mutationFn: async () => {
      let n = 0;
      let ricevute = 0;
      const falliti: string[] = [];
      for (const p of pratiche) {
        const mie = scelte.filter((r) => r.pratica_id === p.pratica_id);
        if (mie.length === 0) continue;
        const body: PagamentiIn = { pagamenti: mie.map((r) => ({ scadenza_id: r.id, data_pagamento: righe[r.id].data, note_pagamento: nota.trim() || null })) };
        n += (await apiPost<PagamentiOut>(`/pratiche/${p.pratica_id}/pagamenti`, body)).aggiornate;
        for (const r of mie) {
          const f = righe[r.id].file;
          if (!f) continue;
          try {
            await apiUpload<Documento>(`/pratiche/${r.pratica_id}/documenti`, f, { scadenza_id: r.id });
            ricevute++;
          } catch {
            falliti.push(`${r.numero_atto} rata ${r.numero_rata}`);
          }
        }
      }
      return { n, ricevute, falliti };
    },
    onSuccess: ({ n, ricevute, falliti }) => {
      toast.success(`${n} ${n === 1 ? "rata ADER registrata" : "rate ADER registrate"} come pagate${ricevute ? ` · ${ricevute} ricevute allegate` : ""} · rischio decadenza ricalcolato`);
      if (falliti.length) toast.error(`Ricevuta non caricata per: ${falliti.join(", ")}. Allegala dallo storico scadenze.`);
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
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="xs" variant="outline" onClick={() => tutte(true)} data-testid="ader-sel-tutte">Seleziona tutte</Button>
        <Button type="button" size="xs" variant="outline" onClick={() => tutte(false)} data-testid="ader-sel-nessuna">Nessuna</Button>
        {haQuinquies && (
          <div className="ml-auto flex gap-1 rounded-md border bg-white p-0.5 text-xs">
            <button type="button" onClick={() => setSoloQ(false)} className={`rounded px-2.5 py-1 transition-colors duration-150 ${!soloQ ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`} data-testid="ader-filtro-tutte">Tutte le ADER</button>
            <button type="button" onClick={() => setSoloQ(true)} className={`rounded px-2.5 py-1 transition-colors duration-150 ${soloQ ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`} data-testid="ader-filtro-quinquies">Solo rottamazione quinquies</button>
          </div>
        )}
      </div>
      <div className="max-h-[50vh] overflow-y-auto rounded-md border" data-testid="ader-lista">
        {pratiche.map((p) => {
          const mie = rate.filter((r) => r.pratica_id === p.pratica_id);
          return (
            <div key={p.pratica_id}>
              <p className="sticky top-0 z-10 border-b bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700" data-testid={`ader-gruppo-${p.pratica_id}`}>
                {mostraCliente && <span className="text-slate-900">{p.ragione_sociale} · </span>}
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
                    <div className="ml-auto flex items-center gap-2">
                      {g.sel && <FileRicevuta r={r} file={g.file} onChange={(f) => set(r.id, { file: f })} />}
                      <Input
                        type="date"
                        className="h-8 w-40"
                        disabled={!g.sel}
                        value={g.data}
                        onChange={(e) => set(r.id, { data: e.target.value })}
                        aria-label={`Data pagamento rata ${r.numero_rata}`}
                        data-testid={`ader-data-${r.id}`}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          );
        })}
      </div>
      <p className="text-xs text-muted-foreground">Ricevuta pagoPA o F24 facoltativa (PDF o foto): viene allegata alla rata insieme al pagamento.</p>
      <div className="space-y-1.5">
        <Label htmlFor="ader-nota">Nota (opzionale, per tutte le rate selezionate)</Label>
        <Input id="ader-nota" placeholder="Es. pagate tramite pagoPA" value={nota} onChange={(e) => setNota(e.target.value)} data-testid="ader-nota" />
      </div>
      <DialogFooter className="items-center sm:justify-between">
        <span className="text-sm" data-testid="ader-riepilogo">
          {scelte.length} rate · <span className="font-mono">{formatEuro(totale)}</span>
          {scelte.some((r) => righe[r.id].file) && ` · ${scelte.filter((r) => righe[r.id].file).length} ricevute`}
        </span>
        <div className="flex gap-2">
          <Button type="button" variant="outline" onClick={onClose} data-testid="ader-annulla">Annulla</Button>
          <Button type="submit" disabled={save.isPending} data-testid="ader-conferma">{save.isPending ? "Salvataggio…" : "Registra pagamenti"}</Button>
        </div>
      </DialogFooter>
    </form>
  );
}

export default function RegistraRateAder({ rate, mostraCliente = false, label = "Registra rate ADER pagate" }: { rate: ScadenzaRow[]; mostraCliente?: boolean; label?: string }) {
  const [open, setOpen] = useState(false);
  if (rate.length === 0) return null;
  const clienti = new Set(rate.map((r) => r.cliente_id)).size;
  return (
    <>
      <Button size="sm" className="bg-rose-700 hover:bg-rose-800" onClick={() => setOpen(true)} data-testid="btn-registra-rate-ader">
        <CheckCheck className="size-4" /> {label} ({rate.length})
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-3xl" data-testid="ader-dialog">
          <DialogHeader>
            <DialogTitle>Registra rate ADER già pagate</DialogTitle>
            <DialogDescription>
              {mostraCliente ? `Rate scadute e non registrate di tutte le pratiche ADER dello studio (${clienti} ${clienti === 1 ? "cliente" : "clienti"}).` : "Rate scadute e non registrate di tutte le pratiche ADER del cliente."}{" "}
              Deseleziona quelle non ancora versate e correggi la data se serve.
            </DialogDescription>
          </DialogHeader>
          {open && <Form rate={rate} mostraCliente={mostraCliente} onClose={() => setOpen(false)} />}
        </DialogContent>
      </Dialog>
    </>
  );
}
