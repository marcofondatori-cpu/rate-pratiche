import { useQuery } from "@tanstack/react-query";
import { Bar, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiGet } from "@/lib/api";
import type { AndamentoOut } from "@/lib/types";

const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
const eur = (v: number) => v.toLocaleString("it-IT", { style: "currency", currency: "EUR" });

/** Ultimi 12 mesi: nuovi studi e abbonamenti pagati (barre) e incassi (linea). */
export default function GraficoAbbonati() {
  const q = useQuery({ queryKey: ["andamento"], queryFn: () => apiGet<AndamentoOut>("/piattaforma/andamento") });
  const dati = (q.data?.mesi ?? []).map((m) => ({ ...m, etichetta: `${MESI[Number(m.mese.slice(5)) - 1]} ${m.mese.slice(2, 4)}` }));
  const totale = dati.reduce((s, m) => s + m.incassi, 0);
  return (
    <div className="mt-10 rounded-lg border bg-card p-5 shadow-xs" data-testid="grafico-abbonati">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-heading text-lg font-semibold">Andamento degli ultimi 12 mesi</h2>
        <p className="text-sm text-muted-foreground" data-testid="grafico-totale">
          Incassi: <span className="font-mono font-semibold text-slate-900">{eur(totale)}</span> · nuovi studi: {dati.reduce((s, m) => s + m.nuovi_studi, 0)}
        </p>
      </div>
      {q.data && !q.data.incassi_disponibili && <p className="mt-2 text-xs text-amber-700">Incassi non disponibili al momento: mostrati solo i nuovi studi.</p>}
      <div className="mt-4 h-72">
        {q.isLoading ? (
          <p className="pt-20 text-center text-sm text-muted-foreground">Caricamento…</p>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={dati} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
              <XAxis dataKey="etichetta" tick={{ fontSize: 12, fill: "#64748B" }} tickLine={false} axisLine={false} />
              <YAxis yAxisId="n" allowDecimals={false} tick={{ fontSize: 12, fill: "#64748B" }} tickLine={false} axisLine={false} width={28} />
              <YAxis yAxisId="e" orientation="right" tick={{ fontSize: 12, fill: "#64748B" }} tickLine={false} axisLine={false} width={64} tickFormatter={(v: number) => `${v} €`} />
              <Tooltip formatter={(v, name) => (name === "Incassi" ? eur(Number(v)) : v)} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar yAxisId="n" dataKey="nuovi_studi" name="Nuovi studi" fill="#7DD3FC" radius={[3, 3, 0, 0]} />
              <Bar yAxisId="n" dataKey="pagamenti" name="Abbonamenti pagati" fill="#0F2942" radius={[3, 3, 0, 0]} />
              <Line yAxisId="e" type="monotone" dataKey="incassi" name="Incassi" stroke="#059669" strokeWidth={2} dot={{ r: 3 }} />
            </ComposedChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}
