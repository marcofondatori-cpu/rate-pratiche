import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import { formatData, formatEuro } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { PagamentoIn, Riepilogo, ScadenzaRow } from "@/lib/types";

interface Props {
  scadenza: ScadenzaRow | null;
  onClose: () => void;
}

function PayForm({ scadenza, onClose, oggi }: { scadenza: ScadenzaRow; onClose: () => void; oggi: string }) {
  const [data, setData] = useState(oggi);
  const [note, setNote] = useState("");
  const pay = useMutation({
    mutationFn: (body: PagamentoIn) => apiPost<ScadenzaRow>(`/scadenze/${scadenza.id}/paga`, body),
    onSuccess: () => {
      queryClient.invalidateQueries();
      toast.success(`Rata ${scadenza.numero_rata} di ${scadenza.ragione_sociale} segnata come pagata`);
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!data) return;
        pay.mutate({ data_pagamento: data, note_pagamento: note.trim() || null });
      }}
      className="space-y-4"
    >
      <div className="rounded-lg border bg-muted/60 p-3 text-sm" data-testid="pay-dialog-summary">
        <p className="font-medium">{scadenza.ragione_sociale}</p>
        <p className="text-muted-foreground">
          {scadenza.tipo_atto} · {scadenza.numero_atto} · Rata {scadenza.numero_rata}/{scadenza.numero_rate}
        </p>
        <p className="mt-1 font-mono">
          {formatEuro(scadenza.importo_rata)} · scadenza {formatData(scadenza.data_scadenza_effettiva)}
        </p>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="data-pagamento">Data di pagamento effettiva</Label>
        <Input
          id="data-pagamento"
          type="date"
          required
          value={data}
          onChange={(e) => setData(e.target.value)}
          data-testid="modal-data-pagamento-input"
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="note-pagamento">Note pagamento (opzionale)</Label>
        <Textarea
          id="note-pagamento"
          placeholder="Es. F24 pagato tramite home banking"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          data-testid="modal-note-pagamento-input"
        />
      </div>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose} data-testid="modal-data-pagamento-cancel">
          Annulla
        </Button>
        <Button type="submit" disabled={pay.isPending} data-testid="modal-data-pagamento-submit">
          {pay.isPending ? "Salvataggio…" : "Conferma pagamento"}
        </Button>
      </DialogFooter>
    </form>
  );
}

export default function PayDialog({ scadenza, onClose }: Props) {
  const riepilogo = useQuery({ queryKey: ["riepilogo"], queryFn: () => apiGet<Riepilogo>("/scadenze/riepilogo") });
  const oggi = riepilogo.data?.oggi ?? new Date().toISOString().slice(0, 10);
  return (
    <Dialog open={scadenza !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent data-testid="pay-dialog">
        <DialogHeader>
          <DialogTitle>Segna come pagata</DialogTitle>
          <DialogDescription>Registra la data in cui il contribuente ha effettivamente pagato la rata.</DialogDescription>
        </DialogHeader>
        {scadenza && <PayForm key={scadenza.id} scadenza={scadenza} onClose={onClose} oggi={oggi} />}
      </DialogContent>
    </Dialog>
  );
}
