import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { apiPut, errorMessage } from "@/lib/api";
import { formatEuro } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { CartellaItem, CartelleIn, Pratica } from "@/lib/types";

interface Riga {
  numero: string;
  importo: string;
  anno: string;
}
const toRiga = (c: CartellaItem): Riga => ({ numero: c.numero, importo: c.importo != null ? c.importo.toFixed(2).replace(".", ",") : "", anno: c.anno ?? "" });
const num = (v: string) => Number(v.includes(",") ? v.replace(/\./g, "").replace(",", ".") : v);

// Cartelle comprese in un piano di rateizzazione ADER: elenco + modifica manuale.
export default function CartellePratica({ p }: { p: Pratica }) {
  const [open, setOpen] = useState(false);
  const [righe, setRighe] = useState<Riga[]>([]);
  const cartelle = p.cartelle ?? [];
  const save = useMutation({
    mutationFn: (body: CartelleIn) => apiPut<Pratica>(`/pratiche/${p.id}/cartelle`, body),
    onSuccess: () => {
      queryClient.invalidateQueries();
      toast.success("Elenco cartelle aggiornato");
      setOpen(false);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  if (p.tipo_atto !== "Cartella Esattoriale" && cartelle.length === 0) return null;
  const totale = cartelle.reduce((s, c) => s + (c.importo ?? 0), 0);
  const set = (i: number, v: Partial<Riga>) => setRighe((r) => r.map((x, j) => (j === i ? { ...x, ...v } : x)));

  return (
    <div className="mt-4 border-t pt-3" data-testid={`cartelle-pratica-${p.id}`}>
      <div className="flex items-center justify-between">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Cartelle comprese ({cartelle.length})</p>
        <Button size="xs" variant="ghost" onClick={() => { setRighe(cartelle.length ? cartelle.map(toRiga) : [{ numero: "", importo: "", anno: "" }]); setOpen(true); }} data-testid={`btn-modifica-cartelle-${p.id}`}>
          <Pencil className="size-3.5" /> Modifica
        </Button>
      </div>
      {cartelle.length === 0 ? (
        <p className="mt-1 text-xs text-muted-foreground">Nessuna cartella indicata.</p>
      ) : (
        <ul className="mt-2 space-y-1 text-sm" data-testid="cartelle-lista">
          {cartelle.map((c, i) => (
            <li key={`${c.numero}-${i}`} className="flex justify-between gap-2" data-testid={`cartella-${i}`}>
              <span className="truncate font-mono text-xs">{c.numero}{c.anno && <span className="ml-1 font-sans text-muted-foreground">({c.anno})</span>}</span>
              <span className="shrink-0 font-mono text-xs">{c.importo != null ? formatEuro(c.importo) : "—"}</span>
            </li>
          ))}
          {cartelle.some((c) => c.importo != null) && (
            <li className="flex justify-between border-t pt-1 text-xs font-medium" data-testid="cartelle-totale">
              <span>Totale cartelle</span>
              <span className="font-mono">{formatEuro(totale)}</span>
            </li>
          )}
        </ul>
      )}
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-xl" data-testid="cartelle-dialog">
          <DialogHeader>
            <DialogTitle>Cartelle comprese · {p.numero_atto}</DialogTitle>
            <DialogDescription>Numero della cartella, importo rateizzato e anno (facoltativo).</DialogDescription>
          </DialogHeader>
          <div className="max-h-[50vh] space-y-2 overflow-y-auto">
            {righe.map((r, i) => (
              <div key={i} className="flex gap-2" data-testid={`cartella-riga-${i}`}>
                <Input placeholder="Numero cartella" className="font-mono" value={r.numero} onChange={(e) => set(i, { numero: e.target.value })} data-testid={`cartella-numero-${i}`} />
                <Input placeholder="Importo €" inputMode="decimal" className="w-32 font-mono" value={r.importo} onChange={(e) => set(i, { importo: e.target.value })} data-testid={`cartella-importo-${i}`} />
                <Input placeholder="Anno" className="w-20" value={r.anno} onChange={(e) => set(i, { anno: e.target.value })} data-testid={`cartella-anno-${i}`} />
                <Button size="icon" variant="ghost" onClick={() => setRighe((x) => x.filter((_, j) => j !== i))} aria-label="Rimuovi cartella" data-testid={`cartella-rimuovi-${i}`}>
                  <Trash2 className="size-4" />
                </Button>
              </div>
            ))}
          </div>
          <Button variant="outline" size="sm" className="w-fit" onClick={() => setRighe((x) => [...x, { numero: "", importo: "", anno: "" }])} data-testid="cartella-aggiungi">
            <Plus className="size-4" /> Aggiungi cartella
          </Button>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)} data-testid="cartelle-annulla">Annulla</Button>
            <Button
              disabled={save.isPending}
              onClick={() => {
                const valide = righe.filter((r) => r.numero.trim());
                if (valide.some((r) => r.importo.trim() && Number.isNaN(num(r.importo)))) return toast.error("Importo non valido");
                save.mutate({ cartelle: valide.map((r) => ({ numero: r.numero.replace(/\s+/g, ""), importo: r.importo.trim() ? num(r.importo) : null, anno: r.anno.trim() || null })) });
              }}
              data-testid="cartelle-salva"
            >
              {save.isPending ? "Salvataggio…" : "Salva"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
