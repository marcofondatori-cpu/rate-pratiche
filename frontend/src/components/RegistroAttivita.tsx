import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "@/lib/api";
import type { Attivita } from "@/lib/types";
import { cn } from "@/lib/utils";

const TONE: Record<string, string> = {
  pratica_creata: "bg-sky-100 text-sky-900",
  rata_pagata: "bg-emerald-100 text-emerald-900",
  pagamento_annullato: "bg-amber-100 text-amber-900",
  ricevuta: "bg-teal-100 text-teal-900",
  documento: "bg-slate-100 text-slate-800",
  stato_pratica: "bg-violet-100 text-violet-900",
  link_revocato: "bg-rose-100 text-rose-900",
};
const LABEL: Record<string, string> = {
  pratica_creata: "Pratica caricata",
  rata_pagata: "Pagamento",
  pagamento_annullato: "Annullato",
  ricevuta: "Ricevuta",
  documento: "Documento",
  stato_pratica: "Stato",
  link_revocato: "Link revocato",
};

export function formatDataOra(iso: string): string {
  const d = new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`);
  return d.toLocaleString("it-IT", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

/** Elenco delle attività: chi ha fatto cosa e quando. */
export default function RegistroAttivita({ clienteId, utente, mostraCliente = true }: { clienteId?: string; utente?: string; mostraCliente?: boolean }) {
  const qs = new URLSearchParams();
  if (clienteId) qs.set("cliente_id", clienteId);
  if (utente) qs.set("utente", utente);
  const q = useQuery({ queryKey: ["attivita", clienteId ?? "", utente ?? ""], queryFn: () => apiGet<Attivita[]>(`/attivita?${qs}`) });
  const righe = q.isError ? [] : q.data ?? [];
  return (
    <div className="overflow-hidden rounded-lg border bg-card shadow-xs" data-testid="registro-attivita">
      {q.isLoading && <p className="p-6 text-sm text-muted-foreground">Caricamento…</p>}
      {!q.isLoading && righe.length === 0 && (
        <p className="p-6 text-sm text-muted-foreground" data-testid="registro-vuoto">
          {q.isError ? "Registro non disponibile al momento." : "Nessuna attività registrata finora."}
        </p>
      )}
      <ul className="divide-y">
        {righe.map((a, i) => (
          <li key={`${a.at}-${i}`} className="flex flex-col gap-1 px-4 py-3 text-sm sm:flex-row sm:items-center sm:gap-4" data-testid="registro-riga">
            <span className="w-36 shrink-0 font-mono text-xs text-muted-foreground" data-testid="registro-quando">{formatDataOra(a.at)}</span>
            <span className={cn("w-fit shrink-0 rounded-full px-2 py-0.5 text-xs font-medium", TONE[a.azione] ?? "bg-slate-100 text-slate-800")}>{LABEL[a.azione] ?? a.azione}</span>
            <span className="min-w-0 flex-1" data-testid="registro-descrizione">
              {mostraCliente && a.cliente_id && (
                <Link to={`/clienti/${a.cliente_id}`} className="font-medium text-slate-900 hover:underline">{a.ragione_sociale ?? "Cliente"} · </Link>
              )}
              {a.descrizione}
            </span>
            <span className="shrink-0 text-xs text-slate-600" data-testid="registro-utente">{a.nome || a.utente || "—"}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
