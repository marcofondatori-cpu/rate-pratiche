import { useState } from "react";
import { toast } from "sonner";
import { Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { apiPost, errorMessage } from "@/lib/api";
import { formatData } from "@/lib/format";
import { queryClient } from "@/lib/queryClient";
import type { ClienteListItem, InvioPianoIn, InvioPianoOut } from "@/lib/types";

const TESTO = (oggi: string) =>
  `Gentile {cliente},\n\ncome d'accordo le inviamo la situazione aggiornata delle sue pratiche, suddivisa per tipo di atto, con il residuo ancora da pagare, aggiornata al ${formatData(oggi)}.\n\nPer qualsiasi chiarimento può rispondere direttamente a questa email.\n\nCordiali saluti`;

type Esito = { stato: "ok" | "errore"; msg: string };

function Form({ clienti, oggi, onClose }: { clienti: ClienteListItem[]; oggi: string; onClose: () => void }) {
  const [sel, setSel] = useState<Record<string, boolean>>(() => Object.fromEntries(clienti.map((c) => [c.id, true])));
  const [testo, setTesto] = useState(TESTO(oggi));
  const [esiti, setEsiti] = useState<Record<string, Esito>>({});
  const [busy, setBusy] = useState(false);
  const scelti = clienti.filter((c) => sel[c.id]);
  const finito = Object.keys(esiti).length > 0 && !busy;

  const invia = async () => {
    setBusy(true);
    setEsiti({});
    let ok = 0;
    for (const c of scelti) {
      try {
        const body: InvioPianoIn = { pratica_id: null, solo_da_pagare: false, sintesi: true, messaggio: testo.replaceAll("{cliente}", c.ragione_sociale) };
        const r = await apiPost<InvioPianoOut>(`/clienti/${c.id}/invia-piano`, body);
        ok++;
        setEsiti((x) => ({ ...x, [c.id]: { stato: "ok", msg: `inviata a ${r.inviato_a}` } }));
      } catch (e) {
        setEsiti((x) => ({ ...x, [c.id]: { stato: "errore", msg: errorMessage(e) } }));
      }
    }
    setBusy(false);
    queryClient.invalidateQueries({ queryKey: ["invii"] });
    if (ok === scelti.length) toast.success(`Situazione inviata a ${ok} ${ok === 1 ? "cliente" : "clienti"}`);
    else toast.error(`Inviate ${ok} su ${scelti.length}: controlla gli errori nell'elenco`);
  };

  return (
    <div className="space-y-4">
      <div className="max-h-[34vh] overflow-y-auto rounded-md border" data-testid="invio-tutti-lista">
        {clienti.map((c) => {
          const e = esiti[c.id];
          return (
            <label key={c.id} className="flex cursor-pointer items-center gap-3 border-b px-3 py-2 text-sm last:border-b-0" data-testid={`invio-tutti-riga-${c.id}`}>
              <Checkbox checked={!!sel[c.id]} disabled={busy} onCheckedChange={(v) => setSel((x) => ({ ...x, [c.id]: v === true }))} data-testid={`invio-tutti-check-${c.id}`} />
              <span className="min-w-0 flex-1">
                <span className="font-medium text-slate-900">{c.ragione_sociale}</span>
                <span className="ml-2 text-xs text-muted-foreground">{c.email}</span>
              </span>
              {e && (
                <span className={e.stato === "ok" ? "text-xs text-emerald-700" : "text-xs text-rose-700"} data-testid={`invio-tutti-esito-${c.id}`}>
                  {e.stato === "ok" ? "✓ " : "✗ "}{e.msg}
                </span>
              )}
            </label>
          );
        })}
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="invio-tutti-testo">Messaggio (uguale per tutti)</Label>
        <Textarea id="invio-tutti-testo" rows={7} maxLength={1900} value={testo} disabled={busy} onChange={(e) => setTesto(e.target.value)} data-testid="invio-tutti-messaggio" />
        <p className="text-xs text-muted-foreground">
          {"{cliente}"} viene sostituito con la ragione sociale. A ogni cliente arriva il PDF della sua situazione (dal Gmail dello studio se collegato) e le risposte vanno al suo referente.
        </p>
      </div>
      <DialogFooter className="items-center sm:justify-between">
        <span className="text-sm" data-testid="invio-tutti-conteggio">
          {busy ? `Invio ${Object.keys(esiti).length + 1} di ${scelti.length}…` : `${scelti.length} clienti selezionati`}
        </span>
        <div className="flex gap-2">
          <Button variant="outline" onClick={onClose} disabled={busy} data-testid="invio-tutti-chiudi">{finito ? "Chiudi" : "Annulla"}</Button>
          {!finito && (
            <Button onClick={invia} disabled={busy || scelti.length === 0 || !testo.trim()} data-testid="invio-tutti-conferma">
              <Send className="size-4" /> {busy ? "Invio in corso…" : `Invia a ${scelti.length} clienti`}
            </Button>
          )}
        </div>
      </DialogFooter>
    </div>
  );
}

/** Invio in un colpo solo della situazione per tipo di atto a tutti i clienti con email e almeno una pratica. */
export default function InviaSituazioneTutti({ clienti, oggi }: { clienti: ClienteListItem[]; oggi: string }) {
  const [open, setOpen] = useState(false);
  const destinatari = clienti.filter((c) => c.email && c.email.includes("@") && (c.pratiche_attive > 0 || c.rate_da_pagare > 0));
  const senzaEmail = clienti.filter((c) => !c.email && (c.pratiche_attive > 0 || c.rate_da_pagare > 0)).length;
  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)} data-testid="btn-invia-situazione-tutti">
        <Send className="size-4" /> Invia situazione a tutti
      </Button>
      <Dialog open={open} onOpenChange={(v) => setOpen(v)}>
        <DialogContent className="sm:max-w-2xl" data-testid="invio-tutti-dialog">
          <DialogHeader>
            <DialogTitle>Invia la situazione a tutti i clienti</DialogTitle>
            <DialogDescription>
              Clienti con email e pratiche aperte. {senzaEmail > 0 && `${senzaEmail} ${senzaEmail === 1 ? "cliente non ha" : "clienti non hanno"} l'email in anagrafica e ${senzaEmail === 1 ? "è escluso" : "sono esclusi"}.`} Le email partono solo quando premi Invia.
            </DialogDescription>
          </DialogHeader>
          {open && (destinatari.length > 0 ? (
            <Form clienti={destinatari} oggi={oggi} onClose={() => setOpen(false)} />
          ) : (
            <p className="rounded-md border border-dashed p-6 text-sm text-muted-foreground" data-testid="invio-tutti-vuoto">
              Nessun cliente con email e pratiche aperte. Aggiungi l'email dalla scheda del cliente con Modifica.
            </p>
          ))}
        </DialogContent>
      </Dialog>
    </>
  );
}
