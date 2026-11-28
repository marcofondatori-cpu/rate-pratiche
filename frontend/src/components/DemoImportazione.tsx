import { useEffect, useState } from "react";
import { CheckCircle2, FileText, Loader2, Sparkles } from "lucide-react";

const PASSI = ["Carichi il PDF dell'atto", "L'app legge i dati", "Controlli e confermi", "Piano e promemoria pronti"];
const CAMPI = [
  ["Contribuente", "Rossi Costruzioni srl"],
  ["Tipo di atto", "Rottamazione quinquies"],
  ["Ente", "ADER"],
  ["Da pagare", "37.753,28 €"],
  ["Rate", "54 bimestrali dal 31/07/2026"],
];
const RATE = [
  ["1/54", "31/07/2026", "787,17 €"],
  ["2/54", "30/09/2026", "791,20 €"],
  ["3/54", "30/11/2026", "791,20 €"],
];

/** Dimostrazione animata (in loop) dell'importazione di un atto: nessun video da caricare, solo HTML e CSS. */
export default function DemoImportazione() {
  const [passo, setPasso] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setPasso((p) => (p + 1) % PASSI.length), 2600);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="grid gap-8 lg:grid-cols-[260px_1fr]" data-testid="demo-importazione">
      <ol className="space-y-2">
        {PASSI.map((p, i) => (
          <li key={p}>
            <button
              type="button"
              onClick={() => setPasso(i)}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm transition-colors duration-200 ${i === passo ? "bg-[#0F2942] text-white" : "text-slate-600 hover:bg-slate-100"}`}
              data-testid={`demo-passo-${i}`}
            >
              <span className={`grid size-6 shrink-0 place-items-center rounded-full text-xs font-semibold ${i === passo ? "bg-sky-400 text-[#0F2942]" : i < passo ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-600"}`}>{i < passo ? "✓" : i + 1}</span>
              {p}
            </button>
          </li>
        ))}
      </ol>
      <div className="relative min-h-[300px] overflow-hidden rounded-xl border bg-white p-6 shadow-sm" aria-live="polite">
        <div key={passo} className="animate-fade-up">
          {passo === 0 && (
            <div className="grid h-[250px] place-items-center rounded-lg border-2 border-dashed border-sky-300 bg-sky-50/60">
              <div className="text-center">
                <FileText className="mx-auto size-12 animate-[demo-drop_1.2s_ease-out] text-sky-700" />
                <p className="mt-3 font-medium">Comunicazione somme dovute.pdf</p>
                <p className="text-xs text-muted-foreground">trascinato nell'area di importazione · 12 pagine</p>
              </div>
            </div>
          )}
          {passo === 1 && (
            <div className="space-y-3">
              <p className="flex items-center gap-2 text-sm font-medium text-sky-800"><Loader2 className="size-4 animate-spin" /> Lettura dell'atto in corso…</p>
              {CAMPI.map(([k], i) => (
                <div key={k} className="flex items-center gap-3">
                  <span className="w-28 text-xs text-muted-foreground">{k}</span>
                  <span className="h-3 flex-1 animate-pulse rounded bg-slate-200" style={{ animationDelay: `${i * 120}ms`, maxWidth: `${60 + i * 7}%` }} />
                </div>
              ))}
            </div>
          )}
          {passo === 2 && (
            <div>
              <p className="mb-3 flex items-center gap-2 text-sm font-medium text-emerald-800"><Sparkles className="size-4" /> Dati letti: controlla e conferma</p>
              <dl className="divide-y rounded-lg border text-sm">
                {CAMPI.map(([k, v], i) => (
                  <div key={k} className="flex animate-fade-up justify-between gap-4 px-3 py-2" style={{ animationDelay: `${i * 90}ms` }}>
                    <dt className="text-muted-foreground">{k}</dt>
                    <dd className="font-medium">{v}</dd>
                  </div>
                ))}
              </dl>
            </div>
          )}
          {passo === 3 && (
            <div>
              <p className="mb-3 flex items-center gap-2 text-sm font-medium text-emerald-800"><CheckCircle2 className="size-4" /> Pratica creata con il piano ufficiale</p>
              <ul className="divide-y rounded-lg border text-sm">
                {RATE.map(([n, d, imp], i) => (
                  <li key={n} className="flex animate-fade-up items-center justify-between px-3 py-2 font-mono" style={{ animationDelay: `${i * 110}ms` }}>
                    <span>{n}</span><span>{d}</span><span>{imp}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-4 rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900">Promemoria al referente 7 giorni prima di ogni rata · controllo decadenza attivo</p>
            </div>
          )}
        </div>
        <div className="absolute inset-x-0 bottom-0 h-1 bg-slate-100">
          <div key={`bar-${passo}`} className="h-full origin-left animate-[demo-bar_2.6s_linear] bg-sky-500" />
        </div>
      </div>
    </div>
  );
}
