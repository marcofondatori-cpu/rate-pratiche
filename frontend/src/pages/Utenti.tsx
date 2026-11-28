import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import FieldSelect from "@/components/FieldSelect";
import PageHeader from "@/components/PageHeader";
import LogoStudio from "@/components/LogoStudio";
import InvitaCollaboratore from "@/components/InvitaCollaboratore";
import { apiGet, apiPatch, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { Utente, UtentiOut } from "@/lib/types";
import { ROLE_HINTS, ROLE_LABELS } from "@/lib/types";
import { cn } from "@/lib/utils";

const TONE: Record<string, string> = {
  admin: "bg-[#0F2942] text-white",
  collaboratore: "bg-emerald-100 text-emerald-900",
  collaboratore_limitato: "bg-teal-100 text-teal-900",
  consultazione: "bg-sky-100 text-sky-900",
  in_attesa: "bg-amber-100 text-amber-900",
};

export default function Utenti() {
  const q = useQuery({ queryKey: ["users"], queryFn: () => apiGet<UtentiOut>("/users") });
  const setRole = useMutation({
    mutationFn: ({ id, role }: { id: string; role: string }) => apiPatch<Utente>(`/users/${id}/role`, { role }),
    onSuccess: (u) => {
      queryClient.invalidateQueries({ queryKey: ["users"] });
      toast.success(`${u.email ?? "Utente"}: ${ROLE_LABELS[u.role ?? ""] ?? u.role}`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const data = q.isError ? undefined : q.data;

  return (
    <div>
      <PageHeader
        eyebrow="Amministrazione"
        title="Collaboratori autorizzati"
        description="Invita i collaboratori e scegli cosa possono fare. Chi si registra senza invito non vede i dati dello studio finché non gli assegni un ruolo."
      />
      <InvitaCollaboratore />
      <div className="overflow-hidden rounded-lg border bg-card shadow-xs" data-testid="utenti-table">
        <Table>
          <TableHeader>
            <TableRow className="bg-slate-50 hover:bg-slate-50">
              {["Email", "Nome", "Ruolo attuale", "Cambia ruolo"].map((h) => (
                <TableHead key={h} className="text-xs font-semibold uppercase tracking-[0.08em] text-slate-500">{h}</TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {(q.isLoading || q.isError) && (
              <TableRow>
                <TableCell colSpan={4} className="py-10 text-center text-muted-foreground">
                  {q.isError ? "Impossibile caricare gli utenti." : "Caricamento…"}
                </TableCell>
              </TableRow>
            )}
            {data?.users.map((u) => (
              <TableRow key={u.user_id} data-testid={`utente-row-${u.user_id}`}>
                <TableCell className="font-medium">{u.email ?? "—"}</TableCell>
                <TableCell>{u.name ?? "—"}</TableCell>
                <TableCell>
                  <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-medium", TONE[u.role ?? "in_attesa"])} data-testid="utente-role-badge" title={ROLE_HINTS[u.role ?? ""]}>
                    {ROLE_LABELS[u.role ?? ""] ?? u.role}
                  </span>
                </TableCell>
                <TableCell className="w-56">
                  <FieldSelect
                    testid={`btn-approva-utente-${u.user_id}`}
                    placeholder="Ruolo"
                    value={u.role ?? "in_attesa"}
                    onChange={(role) => role !== u.role && setRole.mutate({ id: u.user_id, role })}
                    options={data.roles.map((r) => ({ value: r, label: ROLE_LABELS[r] ?? r }))}
                  />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <LogoStudio />
    </div>
  );
}
