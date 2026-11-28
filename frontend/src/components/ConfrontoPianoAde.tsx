import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { FileSearch, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableFooter, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { apiPut, apiUpload, errorMessage } from "@/lib/api";
import { formatData, formatEuro } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { ConfrontoOut, Pratica, PraticaDettaglio, ScadenzaRow } from "@/lib/types";
import { cn } from "@/lib/utils";

const diffCls = "bg-rose-50 font-semibold text-rose-800";

export default function ConfrontoPianoAde({ p, scadenze }: { p: Pratica; scadenze: ScadenzaRow[] }) {
  const input = useRef<HTMLInputElement>(null);
  const [res, setRes] = useState<ConfrontoOut | null>(null);
  const leggi = useMutation({
    mutationFn: (f: File) => apiUpload<ConfrontoOut>(`/pratiche/${p.id}/confronta`, f),
    onSuccess: (r) => {
      setRes(r);
      queryClient.invalidateQueries({ queryKey: ["documenti", p.id] });
    },
    onError: (e) => toast.error(errorMessage(e, "Lettura del piano non riuscita")),
  });
  const applica = useMutation({
    mutationFn: () => apiPut<PraticaDettaglio>(`/pratiche/${p.id}/piano`, { rate: res?.piano_documento ?? [] }),
    onSuccess: () => {
      queryClient.invalidateQueries();
      toast.success("Rate aggiornate con il piano dell'Agenzia");
      setRes(null);
    },
    onError: (e) => toast.error(errorMessage(e, "Aggiornamento non riuscito")),
  });

  const app = new Map(scadenze.map((s) => [s.numero_rata, s]));
  const doc = res?.piano_documento ?? [];
  const nums = Array.from(new Set([...scadenze.map((s) => s.numero_rata), ...doc.map((d) => d.numero_rata)])).sort((a, b) => a - b);
  const byDoc = new Map(doc.map((d) => [d.numero_rata, d]));
  const rows = nums.map((n) => {
    const a = app.get(n);
    const d = byDoc.get(n);
    const dDate = !!a && !!d?.data_scadenza && d.data_scadenza !== a.data_scadenza_effettiva;
    const dImp = !!a && d?.importo != null && Math.abs(d.importo - a.importo_rata) > 0.009;
    return { n, a, d, dDate, dImp, missing: !a || !d };
  });
  const diffs = rows.filter((r) => r.dDate || r.dImp || r.missing).length;
  const totApp = scadenze.reduce((s, x) => s + x.importo_rata, 0);
  const totDoc = doc.reduce((s, x) => s + (x.importo ?? 0), 0);
  const pagate = scadenze.some((s) => s.stato === "Pagata");

  return (
    <>
      <button
        type="button"
        onClick={() => input.current?.click()}
        disabled={leggi.isPending}
        className="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-md border border-dashed border-sky-300 px-3 py-2 text-xs font-medium text-sky-800 transition-colors hover:bg-sky-50 disabled:opacity-60"
        data-testid={`btn-confronta-piano-${p.id}`}
      >
        {leggi.isPending ? <Loader2 className="size-3.5 animate-spin" /> : <FileSearch className="size-3.5" />}
        {leggi.isPending ? "Lettura del piano…" : "Confronta con il piano dell'Agenzia"}
      </button>
      <input
        ref={input}
        type="file"
        className="hidden"
        accept="application/pdf,image/*,.heic,.heif"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) leggi.mutate(f);
          e.target.value = "";
        }}
        data-testid={`confronta-piano-input-${p.id}`}
      />
      <Dialog open={res !== null} onOpenChange={(o) => !o && setRes(null)}>
        <DialogContent className="sm:max-w-4xl" data-testid="confronto-piano-dialog">
          <DialogHeader>
            <DialogTitle>Confronto con il piano dell'Agenzia</DialogTitle>
            <DialogDescription>
              {p.tipo_atto} · {p.numero_atto} — documento: <span className="font-mono">{res?.documento.filename}</span> (allegato alla pratica)
            </DialogDescription>
          </DialogHeader>
          {res && res.avvisi.length > 0 && (
            <ul className="list-disc space-y-0.5 rounded-md border border-amber-200 bg-amber-50 py-2 pr-3 pl-7 text-sm text-amber-900" data-testid="confronto-piano-avvisi">
              {res.avvisi.map((a) => <li key={a}>{a}</li>)}
            </ul>
          )}
          <p className={cn("rounded-md px-3 py-2 text-sm", diffs ? "bg-rose-50 text-rose-900" : "bg-emerald-50 text-emerald-900")} data-testid="confronto-piano-summary">
            {doc.length === 0 ? "Nessuna rata leggibile nel documento." : diffs ? `${diffs} rate differiscono (date, importi o rate mancanti).` : "Il piano dell'app coincide con quello dell'Agenzia."}
          </p>
          <div className="max-h-[50vh] overflow-auto rounded-lg border">
            <Table>
              <TableHeader>
                <TableRow className="bg-slate-50 hover:bg-slate-50">
                  {["Rata", "App: scadenza", "App: importo", "Agenzia: scadenza", "Agenzia: interessi", "Agenzia: importo"].map((h) => (
                    <TableHead key={h} className="text-xs font-semibold uppercase tracking-[0.06em] text-slate-500">{h}</TableHead>
                  ))}
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map(({ n, a, d, dDate, dImp, missing }) => (
                  <TableRow key={n} className={cn(missing && "bg-rose-50/60")} data-testid={`confronto-piano-row-${n}`}>
                    <TableCell className="font-mono">{n}</TableCell>
                    <TableCell className="font-mono text-sm">{a ? formatData(a.data_scadenza_effettiva) : "—"}</TableCell>
                    <TableCell className="font-mono text-sm">{a ? formatEuro(a.importo_rata) : "—"}</TableCell>
                    <TableCell className={cn("font-mono text-sm", dDate && diffCls)} data-diff={dDate ? "true" : "false"}>{d?.data_scadenza ? formatData(d.data_scadenza) : "—"}</TableCell>
                    <TableCell className="font-mono text-sm text-muted-foreground">{d?.interessi != null ? formatEuro(d.interessi) : "—"}</TableCell>
                    <TableCell className={cn("font-mono text-sm", dImp && diffCls)} data-diff={dImp ? "true" : "false"}>{d?.importo != null ? formatEuro(d.importo) : "—"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
              <TableFooter>
                <TableRow>
                  <TableCell colSpan={2} className="font-medium">Totale</TableCell>
                  <TableCell className="font-mono font-semibold" data-testid="confronto-totale-app">{formatEuro(totApp)}</TableCell>
                  <TableCell colSpan={2} />
                  <TableCell className="font-mono font-semibold" data-testid="confronto-totale-agenzia">{formatEuro(totDoc)}</TableCell>
                </TableRow>
              </TableFooter>
            </Table>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRes(null)} data-testid="confronto-piano-chiudi">Chiudi</Button>
            <Button
              onClick={() => applica.mutate()}
              disabled={applica.isPending || doc.length === 0 || doc.some((d) => !d.data_scadenza || d.importo == null)}
              data-testid="confronto-piano-applica"
            >
              {applica.isPending ? "Aggiornamento…" : pagate ? "Usa il piano dell'Agenzia per le rate non pagate" : "Usa il piano dell'Agenzia"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
