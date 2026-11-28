import { useRef } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { ImageUp, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiDelete, apiGet, apiOpenFile, apiUpload, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { LogoInfo } from "@/lib/types";

// Logo used in the header of the PDF plans sent to clients (admin only).
export default function LogoStudio() {
  const input = useRef<HTMLInputElement>(null);
  const info = useQuery({ queryKey: ["logo"], queryFn: () => apiGet<LogoInfo>("/studio/logo-info") });
  const done = (msg: string) => {
    queryClient.invalidateQueries({ queryKey: ["logo"] });
    toast.success(msg);
  };
  const upload = useMutation({
    mutationFn: (f: File) => apiUpload<LogoInfo>("/studio/logo", f),
    onSuccess: () => done("Logo caricato: comparirà nei PDF dei piani"),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const remove = useMutation({
    mutationFn: () => apiDelete<LogoInfo>("/studio/logo"),
    onSuccess: () => done("Logo rimosso"),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const presente = info.data?.presente;
  return (
    <div className="mt-8 rounded-lg border bg-card p-5 shadow-xs" data-testid="logo-studio">
      <h2 className="font-heading text-lg font-semibold">Logo per i PDF</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Immagine PNG o JPG (max 2 MB) stampata in alto nei piani rate inviati ai clienti. Senza logo viene stampato il nome dello studio.
      </p>
      <p className="mt-3 text-sm" data-testid="logo-stato">
        {presente ? <>Logo attuale: <strong>{info.data?.filename ?? "logo"}</strong></> : "Nessun logo caricato"}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        <input
          ref={input}
          type="file"
          accept="image/png,image/jpeg"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) upload.mutate(f);
            e.target.value = "";
          }}
          data-testid="logo-file-input"
        />
        <Button variant="outline" size="sm" onClick={() => input.current?.click()} disabled={upload.isPending} data-testid="btn-carica-logo">
          <ImageUp className="size-4" /> {upload.isPending ? "Caricamento…" : presente ? "Sostituisci logo" : "Carica logo"}
        </Button>
        {presente && (
          <>
            <Button variant="ghost" size="sm" onClick={() => apiOpenFile("/studio/logo").catch((e) => toast.error(errorMessage(e)))} data-testid="btn-vedi-logo">
              Vedi
            </Button>
            <Button variant="ghost" size="sm" className="text-rose-700" onClick={() => remove.mutate()} disabled={remove.isPending} data-testid="btn-rimuovi-logo">
              <Trash2 className="size-4" /> Rimuovi
            </Button>
          </>
        )}
      </div>
    </div>
  );
}
