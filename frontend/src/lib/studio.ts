// Nome dello studio mostrato in tutta l'app (intestazione, login, titolo pagina).
export const STUDIO_NAME = "Atena Consulting srl";

// Offerta per i nuovi studi (deve coincidere con il prezzo Stripe "studio_mensile" e GIORNI_PROVA nel backend).
export const PREZZO_MENSILE = "29 €";
export const PREZZO_TESTO = "29 € al mese, IVA inclusa";
export const GIORNI_PROVA = 14;

// Link sconto diretto (/sign-up?codice=XYZ): il codice resta in memoria fino al pagamento dell'abbonamento.
const CHIAVE_CODICE = "scadenziario-codice-sconto";
export function salvaCodiceDaUrl(): void {
  const c = new URLSearchParams(window.location.search).get("codice");
  if (c && /^[A-Za-z0-9_-]{3,30}$/.test(c)) localStorage.setItem(CHIAVE_CODICE, c.toUpperCase());
}
export function codiceSalvato(): string | null {
  return localStorage.getItem(CHIAVE_CODICE);
}
