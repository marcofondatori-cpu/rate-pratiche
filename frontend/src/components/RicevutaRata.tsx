import { useRef } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { Receipt, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiOpenFile, apiUpload, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { Documento, ScadenzaRow } from "@/lib/types";

// Receipt (pagoPA / F24) of a paid instalment: upload or open.
export default function RicevutaRata({ r }: { r: ScadenzaRow }) {
  const input = useRef<HTMLInputElement>(null);
  const up = useMutation({
    mutationFn: (f: File) => apiUpload<Documento>(`/pratiche/${r.pratica_id}/documenti`, f, { scadenza_id: r.id }),
    onSuccess: () => {
      queryClient.invalidateQueries();
      toast.success(`Ricevuta allegata alla rata ${r.numero_rata}`);
    },
    onError: (e) => toast.error(errorMessage(e, "Caricamento non riuscito")),
  });
  if (r.ricevuta_id) {
    return (
      <Button size="sm" variant="ghost" className="text-emerald-700" onClick={() => apiOpenFile(`/documenti/${r.ricevuta_id}/file`).catch((e) => toast.error(errorMessage(e)))} data-testid="btn-vedi-ricevuta">
        <Receipt className="size-3.5" /> Ricevuta
      </Button>
    );
  }
  return (
    <>
      <input
        ref={input}
        type="file"
        accept="application/pdf,image/png,image/jpeg"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) up.mutate(f);
          e.target.value = "";
        }}
        data-testid="ricevuta-file-input"
      />
      <Button size="sm" variant="ghost" className="text-muted-foreground" onClick={() => input.current?.click()} disabled={up.isPending} data-testid="btn-allega-ricevuta">
        <Upload className="size-3.5" /> {up.isPending ? "Caricamento…" : "Ricevuta"}
      </Button>
    </>
  );
}
