import { importaDocumento } from "@/lib/importa";
import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { FileScan, Loader2, UploadCloud } from "lucide-react";
import { errorMessage } from "@/lib/api";
import type { ImportazioneOut } from "@/lib/types";
import { cn } from "@/lib/utils";

const ACCEPT = "application/pdf,image/jpeg,image/png,image/webp,image/heic,image/heif,.pdf,.jpg,.jpeg,.png,.webp,.heic,.heif";

export default function ImportaDocumento({ onEstratto }: { onEstratto: (r: ImportazioneOut) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const [nome, setNome] = useState("");
  const importa = useMutation({
    mutationFn: (f: File) => importaDocumento(f),
    onSuccess: (r) => onEstratto(r), // the review banner confirms it; a toast would cover the wizard buttons
    onError: (e) => toast.error(errorMessage(e, "Lettura del documento non riuscita")),
  });
  const pick = (f: File | undefined) => {
    if (!f) return;
    setNome(f.name);
    importa.mutate(f);
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        pick(e.dataTransfer.files[0]);
      }}
      className={cn(
        "mb-6 flex flex-col items-start gap-4 rounded-xl border-2 border-dashed p-5 transition-colors duration-150 sm:flex-row sm:items-center",
        drag ? "border-sky-500 bg-sky-50" : "border-slate-300 bg-slate-50/60",
      )}
      data-testid="importa-documento-dropzone"
    >
      <span className="grid size-11 shrink-0 place-items-center rounded-lg bg-[#0F2942] text-white">
        {importa.isPending ? <Loader2 className="size-5 animate-spin" /> : <FileScan className="size-5" />}
      </span>
      <div className="flex-1">
        <p className="font-heading font-semibold text-slate-900">Importa da documento</p>
        <p className="text-sm text-muted-foreground">
          {importa.isPending
            ? `Lettura di "${nome}" in corso… può richiedere fino a un minuto.`
            : "Carica l'avviso bonario, la cartella, il piano di rottamazione o l'accertamento (PDF, foto o scansione): l'AI precompila cliente e pratica."}
        </p>
      </div>
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        className="hidden"
        onChange={(e) => {
          pick(e.target.files?.[0]);
          e.target.value = "";
        }}
        data-testid="importa-documento-input"
      />
      <button
        type="button"
        disabled={importa.isPending}
        onClick={() => input.current?.click()}
        className="inline-flex items-center gap-2 rounded-md bg-white px-4 py-2 text-sm font-medium text-slate-900 shadow-xs ring-1 ring-slate-300 transition-colors duration-150 hover:bg-slate-100 disabled:opacity-50"
        data-testid="importa-documento-button"
      >
        <UploadCloud className="size-4" /> {importa.isPending ? "Lettura…" : "Carica documento"}
      </button>
    </div>
  );
}
