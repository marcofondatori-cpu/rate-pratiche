import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { ExternalLink, Sheet } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { StatoSheets } from "@/lib/types";

const fmt = (iso: string) =>
  new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`).toLocaleString("it-IT", { timeZone: "Europe/Rome", dateStyle: "short", timeStyle: "short" });

// Studio-wide instalments sheet in Google Sheets (rewritten on each sync, also every morning).
export default function GoogleSheetsSync() {
  const q = useQuery({
    queryKey: ["gsheets"],
    queryFn: () => apiGet<StatoSheets>("/sheets/google"),
    refetchInterval: (query) => (query.state.data?.in_corso ? 3000 : false),
  });
  const sync = useMutation({
    mutationFn: () => apiPost<StatoSheets>("/sheets/google/sincronizza"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["gsheets"] });
      toast.success("Aggiornamento del foglio Google avviato");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const s = q.data;
  if (!s?.collegato) return null;
  return (
    <div className="mb-6 flex flex-wrap items-center gap-3 rounded-lg border bg-card px-4 py-3 text-sm shadow-xs" data-testid="gsheets-sync">
      <Sheet className="size-4 text-emerald-700" />
      <span className="text-muted-foreground" data-testid="gsheets-stato">
        {s.in_corso
          ? "Aggiornamento del foglio in corso…"
          : s.errore
            ? `Ultimo aggiornamento non riuscito: ${s.errore}`
            : s.ultima_sync
              ? `Foglio «${s.titolo}» aggiornato il ${fmt(s.ultima_sync)} · ${s.righe} rate`
              : `Google Sheets collegato: il foglio «${s.titolo}» verrà creato al primo aggiornamento`}
      </span>
      {s.url && (
        <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-sky-700 hover:underline" data-testid="gsheets-apri">
          Apri il foglio <ExternalLink className="size-3.5" />
        </a>
      )}
      <Button variant="outline" size="sm" className="ml-auto" onClick={() => sync.mutate()} disabled={sync.isPending || s.in_corso} data-testid="btn-gsheets-sync">
        {s.in_corso ? "In corso…" : "Aggiorna foglio Google"}
      </Button>
    </div>
  );
}
