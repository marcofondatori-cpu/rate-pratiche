import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { CalendarSync } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { StatoCalendario } from "@/lib/types";

const fmt = (iso: string) =>
  new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`).toLocaleString("it-IT", { timeZone: "Europe/Rome", dateStyle: "short", timeStyle: "short" });

// Sync of instalments to the studio's Google Calendar (dedicated calendar, all-day events).
export default function GoogleCalendarSync() {
  const q = useQuery({
    queryKey: ["gcal"],
    queryFn: () => apiGet<StatoCalendario>("/calendario/google"),
    refetchInterval: (query) => (query.state.data?.in_corso ? 3000 : false),
  });
  const sync = useMutation({
    mutationFn: () => apiPost<StatoCalendario>("/calendario/google/sincronizza"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["gcal"] });
      toast.success("Sincronizzazione con Google Calendar avviata");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const s = q.data;
  if (!s?.collegato) return null;
  return (
    <div className="flex flex-wrap items-center gap-3" data-testid="gcal-sync">
      <span className="text-xs text-muted-foreground" data-testid="gcal-stato">
        {s.in_corso
          ? "Sincronizzazione in corso…"
          : s.ultima_sync
            ? `Google Calendar «${s.calendario}» aggiornato il ${fmt(s.ultima_sync)} (${s.creati} nuove, ${s.aggiornati} aggiornate${s.errori ? `, ${s.errori} errori` : ""})`
            : `Google Calendar collegato: «${s.calendario}»`}
      </span>
      <Button variant="outline" size="sm" onClick={() => sync.mutate()} disabled={sync.isPending || s.in_corso} data-testid="btn-gcal-sync">
        <CalendarSync className="size-4" /> {s.in_corso ? "In corso…" : "Aggiorna Google Calendar"}
      </Button>
    </div>
  );
}
