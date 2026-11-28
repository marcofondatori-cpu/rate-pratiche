import { useRef } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { FileText, Paperclip } from "lucide-react";
import { apiGet, apiOpenFile, apiUpload, errorMessage } from "@/lib/api";
import { formatData } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { Documento } from "@/lib/types";

export default function DocumentiPratica({ praticaId }: { praticaId: string }) {
  const input = useRef<HTMLInputElement>(null);
  const key = ["documenti", praticaId];
  const docs = useQuery({ queryKey: key, queryFn: () => apiGet<Documento[]>(`/pratiche/${praticaId}/documenti`) });
  const allega = useMutation({
    mutationFn: (f: File) => apiUpload<Documento>(`/pratiche/${praticaId}/documenti`, f),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: key });
      toast.success("Documento allegato");
    },
    onError: (e) => toast.error(errorMessage(e, "Caricamento non riuscito")),
  });
  const open = (d: Documento) => apiOpenFile(`/documenti/${d.id}/file`).catch((e) => toast.error(errorMessage(e, "Apertura non riuscita")));
  const list = docs.isError ? [] : docs.data ?? [];

  return (
    <div className="mt-4 border-t pt-3" data-testid={`documenti-pratica-${praticaId}`}>
      <div className="mb-2 flex items-center justify-between">
        <p className="text-xs font-semibold uppercase tracking-[0.08em] text-slate-500">Documenti</p>
        <button
          type="button"
          onClick={() => input.current?.click()}
          disabled={allega.isPending}
          className="inline-flex items-center gap-1 text-xs font-medium text-sky-700 transition-colors hover:text-sky-900 disabled:opacity-50"
          data-testid="btn-allega-documento"
        >
          <Paperclip className="size-3.5" /> {allega.isPending ? "Caricamento…" : "Allega"}
        </button>
        <input
          ref={input}
          type="file"
          className="hidden"
          accept="application/pdf,image/*,.heic,.heif"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) allega.mutate(f);
            e.target.value = "";
          }}
          data-testid="allega-documento-input"
        />
      </div>
      {list.length === 0 ? (
        <p className="text-xs text-muted-foreground">Nessun documento allegato.</p>
      ) : (
        <ul className="space-y-1">
          {list.map((d) => (
            <li key={d.id}>
              <button
                type="button"
                onClick={() => open(d)}
                className="flex w-full items-center gap-2 rounded px-1.5 py-1 text-left text-sm transition-colors hover:bg-slate-100"
                data-testid={`documento-link-${d.id}`}
              >
                <FileText className="size-4 shrink-0 text-slate-500" />
                <span className="truncate">{d.filename}</span>
                <span className="ml-auto shrink-0 font-mono text-xs text-muted-foreground">{formatData(d.uploaded_at)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
