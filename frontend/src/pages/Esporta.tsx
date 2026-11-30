import { useState } from "react";
import { Download, FileSpreadsheet, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { apiDownload, errorMessage } from "@/lib/api";

const FOGLI = [
  ["Riepilogo", "quanti atti, rate e pagamenti, totale pagato e da pagare"],
  ["Clienti", "ragione sociale, codice fiscale / P.IVA, email, referente"],
  ["Avvisi bonari", "numero, ente, notifica, importo, stato e cliente"],
  ["Cartelle esattoriali", "con le cartelle comprese e i collegamenti"],
  ["Rottamazioni", "rottamazioni e rottamazione quinquies"],
  ["Altri atti", "accertamenti e altri atti"],
  ["Piani rateali", "rate pagate, da pagare e scadute di ogni atto"],
  ["Rate", "tutte le rate con scadenza, importo e stato"],
  ["Pagamenti", "data, importo, ritardo e ricevuta di ogni pagamento"],
  ["Collegamenti", "cartelle comprese in un atto e gli altri atti che le riportano"],
];

export default function Esporta() {
  const [inCorso, setInCorso] = useState(false);
  const scarica = async () => {
    setInCorso(true);
    try {
      const oggi = new Date().toISOString().slice(0, 10);
      await apiDownload("/esporta/scadenziario", `scadenziario_rate_fiscali_${oggi}.xlsx`);
      toast.success("File Excel scaricato");
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setInCorso(false);
    }
  };
  return (
    <div className="max-w-3xl py-2" data-testid="esporta-page">
      <p className="text-xs font-semibold uppercase tracking-[0.16em] text-sky-700">Copia dei dati</p>
      <h1 className="mt-2 text-3xl font-bold tracking-tight">Esporta lo scadenziario in Excel</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        Un unico file con tutti i dati dello Scadenziario rate fiscali, un foglio per ogni tipo di dato. Ogni atto indica il cliente a cui appartiene e un ID che lo
        ritrova negli altri fogli.
      </p>
      <div className="mt-6 rounded-xl border bg-card p-6 shadow-xs">
        <div className="flex items-start gap-4">
          <span className="grid size-11 shrink-0 place-items-center rounded-lg bg-emerald-700 text-white"><FileSpreadsheet className="size-5" /></span>
          <div className="min-w-0 flex-1">
            <h2 className="font-heading text-lg font-semibold">Tutti i dati in un file</h2>
            <ul className="mt-3 grid gap-1.5 text-sm sm:grid-cols-2" data-testid="esporta-fogli">
              {FOGLI.map(([nome, desc]) => (
                <li key={nome}>
                  <span className="font-medium">{nome}</span> <span className="text-muted-foreground">· {desc}</span>
                </li>
              ))}
            </ul>
            <Button type="button" className="mt-5" onClick={scarica} disabled={inCorso} data-testid="esporta-scarica-button">
              {inCorso ? <Loader2 className="size-4 animate-spin" /> : <Download className="size-4" />}
              {inCorso ? "Preparazione del file…" : "Scarica il file Excel"}
            </Button>
            <p className="mt-3 text-xs text-muted-foreground">
              Lo stato delle rate (pagata, da pagare, scaduta) è calcolato al giorno dello scaricamento. Il file contiene dati riservati dei clienti: conservalo con cura.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
