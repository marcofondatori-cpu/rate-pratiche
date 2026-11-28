const eur = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" });

export const formatEuro = (n: number) => eur.format(n);

// ISO "YYYY-MM-DD" → "DD/MM/YYYY" without timezone conversion.
export function formatData(iso: string | null | undefined): string {
  if (!iso) return "—";
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}

const GIORNI = ["domenica", "lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato"];
export function giornoSettimana(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return GIORNI[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
}
