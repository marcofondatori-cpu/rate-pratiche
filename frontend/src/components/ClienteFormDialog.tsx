import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { apiPost, apiPut, errorMessage } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { Cliente, ClienteIn } from "@/lib/types";

export const EMPTY_CLIENTE: ClienteIn = {
  ragione_sociale: "",
  codice_fiscale_piva: "",
  email: "",
  referente_studio: "",
  note: "",
};

export function normalizeCliente(c: ClienteIn): ClienteIn {
  const t = (v: string | null) => (v ?? "").trim() || null;
  return {
    ragione_sociale: c.ragione_sociale.trim(),
    codice_fiscale_piva: c.codice_fiscale_piva.trim().toUpperCase(),
    email: t(c.email),
    referente_studio: t(c.referente_studio),
    note: t(c.note),
  };
}

export function ClienteFields({ value, onChange }: { value: ClienteIn; onChange: (v: ClienteIn) => void }) {
  const set = (k: keyof ClienteIn) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    onChange({ ...value, [k]: e.target.value });
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="space-y-1.5 sm:col-span-2">
        <Label htmlFor="cl-rs">Ragione sociale / Nome *</Label>
        <Input id="cl-rs" required value={value.ragione_sociale} onChange={set("ragione_sociale")} data-testid="cliente-ragione-sociale-input" />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="cl-cf">Codice fiscale / P.IVA *</Label>
        <Input id="cl-cf" required className="font-mono uppercase" value={value.codice_fiscale_piva} onChange={set("codice_fiscale_piva")} data-testid="cliente-cf-input" />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="cl-email">Email</Label>
        <Input id="cl-email" type="email" value={value.email ?? ""} onChange={set("email")} data-testid="cliente-email-input" />
      </div>
      <div className="space-y-1.5 sm:col-span-2">
        <Label htmlFor="cl-ref">Referente studio</Label>
        <Input id="cl-ref" placeholder="Es. Marco Fondatori" value={value.referente_studio ?? ""} onChange={set("referente_studio")} data-testid="cliente-referente-input" />
      </div>
      <div className="space-y-1.5 sm:col-span-2">
        <Label htmlFor="cl-note">Note</Label>
        <Textarea id="cl-note" value={value.note ?? ""} onChange={set("note")} data-testid="cliente-note-input" />
      </div>
    </div>
  );
}

interface DialogProps {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  cliente?: Cliente;
}

function ClienteForm({ cliente, onDone }: { cliente?: Cliente; onDone: () => void }) {
  const [form, setForm] = useState<ClienteIn>(cliente ? { ...cliente } : EMPTY_CLIENTE);
  const save = useMutation({
    mutationFn: (body: ClienteIn) => (cliente ? apiPut<Cliente>(`/clienti/${cliente.id}`, body) : apiPost<Cliente>("/clienti", body)),
    onSuccess: (c) => {
      queryClient.invalidateQueries();
      toast.success(cliente ? "Cliente aggiornato" : `Cliente ${c.ragione_sociale} creato`);
      onDone();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const body = normalizeCliente(form);
        if (!body.ragione_sociale || !body.codice_fiscale_piva) return toast.error("Ragione sociale e codice fiscale sono obbligatori");
        save.mutate(body);
      }}
      className="space-y-5"
    >
      <ClienteFields value={form} onChange={setForm} />
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone} data-testid="cliente-form-cancel">
          Annulla
        </Button>
        <Button type="submit" disabled={save.isPending} data-testid="cliente-form-submit">
          {save.isPending ? "Salvataggio…" : "Salva cliente"}
        </Button>
      </DialogFooter>
    </form>
  );
}

export default function ClienteFormDialog({ open, onOpenChange, cliente }: DialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg" data-testid="cliente-form-dialog">
        <DialogHeader>
          <DialogTitle>{cliente ? "Modifica cliente" : "Nuovo cliente"}</DialogTitle>
        </DialogHeader>
        {open && <ClienteForm cliente={cliente} onDone={() => onOpenChange(false)} />}
      </DialogContent>
    </Dialog>
  );
}
