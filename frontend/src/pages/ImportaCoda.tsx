import { importaDocumento } from "@/lib/importa";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { AlertCircle, CheckCircle2, FileText, Loader2, SkipForward, UploadCloud } from "lucide-react";
import { Button } from "@/components/ui/button";
import PageHeader from "@/components/PageHeader";
import PraticaWizard from "@/components/PraticaWizard";
import { errorMessage } from "@/lib/api";
import type { ImportazioneOut } from "@/lib/types";
import { cn } from "@/lib/utils";

type Stato = "in_coda" | "lettura" | "pronto" | "errore" | "salvato" | "saltato";
interface Item {
  key: string;
  nome: string;
  stato: Stato;
  result?: ImportazioneOut;
  errore?: string;
  clienteId?: string;
}

const LABEL: Record<Stato, string> = {
  in_coda: "In coda", lettura: "Lettura AI…", pronto: "Da rivedere", errore: "Errore", salvato: "Salvato", saltato: "Saltato",
};
const TONE: Record<Stato, string> = {
  in_coda: "bg-slate-100 text-slate-700", lettura: "bg-sky-100 text-sky-900", pronto: "bg-amber-100 text-amber-900",
  errore: "bg-rose-100 text-rose-900", salvato: "bg-emerald-100 text-emerald-900", saltato: "bg-slate-100 text-slate-500",
};
const ACCEPT = "application/pdf,image/jpeg,image/png,image/webp,image/heic,image/heif,.pdf,.jpg,.jpeg,.png,.webp,.heic,.heif";
const MAX_FILES = 20;
const PARALLEL = 2;

export default function ImportaCoda() {
  const [items, setItems] = useState<Item[]>([]);
  const [currentKey, setCurrentKey] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const patch = (key: string, p: Partial<Item>) => setItems((xs) => xs.map((x) => (x.key === key ? { ...x, ...p } : x)));

  const aggiungi = async (files: File[]) => {
    if (!files.length) return;
    const slice = files.slice(0, MAX_FILES);
    if (files.length > MAX_FILES) toast.warning(`Massimo ${MAX_FILES} documenti alla volta: caricati i primi ${MAX_FILES}`);
    const nuovi: { item: Item; file: File }[] = slice.map((f) => ({
      file: f,
      item: { key: `${Date.now()}-${Math.random().toString(36).slice(2)}`, nome: f.name, stato: "in_coda" },
    }));
    setItems((xs) => [...xs, ...nuovi.map((n) => n.item)]);
    const queue = [...nuovi];
    const worker = async () => {
      for (let n = queue.shift(); n; n = queue.shift()) {
        patch(n.item.key, { stato: "lettura" });
        try {
          const r = await importaDocumento(n.file);
          patch(n.item.key, { stato: "pronto", result: r });
        } catch (e) {
          patch(n.item.key, { stato: "errore", errore: errorMessage(e, "Lettura non riuscita") });
        }
      }
    };
    await Promise.all(Array.from({ length: PARALLEL }, worker));
  };

  const pronti = items.filter((i) => i.stato === "pronto");
  const current = items.find((i) => i.key === currentKey && i.stato === "pronto") ?? pronti[0];
  const inCorso = items.some((i) => i.stato === "in_coda" || i.stato === "lettura");
  const done = items.filter((i) => i.stato === "salvato").length;

  return (
    <div>
      <PageHeader
        eyebrow="Gestione pratiche"
        title="Importazione multipla"
        description="Carica più atti insieme: l'AI li legge in sequenza e tu li rivedi uno alla volta prima di salvarli. Il piano rate viene sempre ricalcolato con la regola dello studio."
      />

      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          aggiungi(Array.from(e.dataTransfer.files));
        }}
        className="mb-6 flex flex-col items-start gap-4 rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/60 p-5 sm:flex-row sm:items-center"
        data-testid="coda-dropzone"
      >
        <UploadCloud className="size-8 text-slate-500" />
        <p className="flex-1 text-sm text-muted-foreground">
          Trascina qui fino a {MAX_FILES} PDF, foto o scansioni (avvisi bonari, cartelle, rottamazioni, accertamenti), oppure selezionali.
        </p>
        <input
          ref={input}
          type="file"
          multiple
          accept={ACCEPT}
          className="hidden"
          onChange={(e) => {
            aggiungi(Array.from(e.target.files ?? []));
            e.target.value = "";
          }}
          data-testid="coda-input"
        />
        <Button onClick={() => input.current?.click()} data-testid="coda-seleziona-button">
          <UploadCloud className="size-4" /> Seleziona documenti
        </Button>
      </div>

      {items.length === 0 ? (
        <p className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground" data-testid="coda-vuota">
          Nessun documento in coda.
        </p>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[300px_1fr]">
          <aside className="h-fit rounded-xl border bg-card p-3 shadow-xs lg:sticky lg:top-6" data-testid="coda-lista">
            <p className="px-2 pb-2 text-xs font-semibold uppercase tracking-[0.08em] text-slate-500" data-testid="coda-progress">
              {done}/{items.length} salvati · {pronti.length} da rivedere
            </p>
            <ul className="space-y-1">
              {items.map((i) => (
                <li key={i.key}>
                  <button
                    type="button"
                    disabled={i.stato !== "pronto" && i.stato !== "salvato"}
                    onClick={() => i.stato === "pronto" && setCurrentKey(i.key)}
                    className={cn(
                      "flex w-full items-center gap-2 rounded-md px-2 py-2 text-left text-sm transition-colors duration-150",
                      current?.key === i.key ? "bg-sky-50 ring-1 ring-sky-300" : "hover:bg-slate-50",
                    )}
                    data-testid={`coda-item-${i.stato}`}
                  >
                    {i.stato === "lettura" ? <Loader2 className="size-4 shrink-0 animate-spin text-sky-600" />
                      : i.stato === "salvato" ? <CheckCircle2 className="size-4 shrink-0 text-emerald-600" />
                      : i.stato === "errore" ? <AlertCircle className="size-4 shrink-0 text-rose-600" />
                      : <FileText className="size-4 shrink-0 text-slate-500" />}
                    <span className="min-w-0 flex-1">
                      <span className="block truncate">{i.nome}</span>
                      {i.errore && <span className="block truncate text-xs text-rose-700">{i.errore}</span>}
                      {i.stato === "salvato" && i.clienteId && (
                        <Link to={`/clienti/${i.clienteId}`} className="text-xs text-sky-700 hover:underline">Apri cliente</Link>
                      )}
                    </span>
                    <span className={cn("shrink-0 rounded-full px-2 py-0.5 text-[11px]", TONE[i.stato])}>{LABEL[i.stato]}</span>
                  </button>
                </li>
              ))}
            </ul>
          </aside>

          <section>
            {current?.result ? (
              <PraticaWizard
                key={current.key}
                initialImport={current.result}
                onSaved={(d) => {
                  patch(current.key, { stato: "salvato", clienteId: d.pratica.cliente_id });
                  setCurrentKey(null);
                }}
                footerExtra={
                  <Button
                    variant="ghost"
                    onClick={() => {
                      patch(current.key, { stato: "saltato" });
                      setCurrentKey(null);
                    }}
                    data-testid="coda-salta"
                  >
                    <SkipForward className="size-4" /> Salta
                  </Button>
                }
              />
            ) : (
              <div className="grid min-h-[240px] place-items-center rounded-xl border bg-card p-8 text-center text-sm text-muted-foreground" data-testid="coda-attesa">
                {inCorso ? (
                  <span className="flex items-center gap-2"><Loader2 className="size-4 animate-spin" /> Lettura dei documenti in corso…</span>
                ) : (
                  <span data-testid="coda-completata">Revisione completata: {done} pratiche salvate.</span>
                )}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
