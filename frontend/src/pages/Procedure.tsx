import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Award, CalendarClock, ExternalLink } from "lucide-react";
import { apiBlobUrl, apiGet } from "@/lib/api";
import { formatEuro } from "@/lib/format";
import type { DecadenzaItem, LogoInfo, Me, Riepilogo } from "@/lib/types";

const STAFF = ["admin", "collaboratore", "collaboratore_limitato", "consultazione"];

export const CHIAVE_PROCEDURA = "procedura-scelta";

/** Scelta della procedura dopo l'accesso: questo scadenziario o l'app separata del premio di produttività. */
export default function Procedure() {
  const navigate = useNavigate();
  const me = useQuery({ queryKey: ["me-procedure"], queryFn: () => apiGet<Me>("/me") });
  const link = me.data?.link_premio;
  const logo = useQuery({
    queryKey: ["logo-img"],
    queryFn: async () => ((await apiGet<LogoInfo>("/studio/logo-info")).presente ? apiBlobUrl("/studio/logo") : null),
    staleTime: Infinity,
  });
  const staff = STAFF.includes(me.data?.role ?? "");
  const riepilogo = useQuery({ queryKey: ["riepilogo"], queryFn: () => apiGet<Riepilogo>("/scadenze/riepilogo"), enabled: staff });
  const decadenze = useQuery({ queryKey: ["decadenza"], queryFn: () => apiGet<DecadenzaItem[]>("/decadenza"), enabled: staff });
  // a rischio = pratiche non ancora decadute (le decadute sono già perse)
  const rischio = (decadenze.data ?? []).filter((d) => d.livello === "attenzione").length;
  const entra = () => {
    sessionStorage.setItem(CHIAVE_PROCEDURA, "scadenziario");
    navigate("/", { state: { scelto: Date.now() } });
  };
  return (
    <div className="mx-auto max-w-4xl py-6" data-testid="procedure-page">
      {logo.data ? (
        <img src={logo.data} alt={me.data?.studio?.nome ?? "Logo dello studio"} className="mb-6 h-16 w-auto max-w-[280px] object-contain" data-testid="procedure-logo" />
      ) : null}
      <p className="text-xs font-semibold uppercase tracking-[0.16em] text-sky-700">{me.data?.studio?.nome}</p>
      <h1 className="mt-2 text-3xl font-bold tracking-tight">Scegli la procedura</h1>
      <p className="mt-2 text-sm text-muted-foreground">Ogni procedura ha i propri dati. Puoi tornare qui in qualsiasi momento dalla voce "Procedure" del menu.</p>
      <div className="mt-8 grid gap-5 sm:grid-cols-2">
        <button
          type="button"
          onClick={entra}
          className="group rounded-xl border bg-card p-6 text-left shadow-xs transition-[transform,box-shadow] duration-200 hover:-translate-y-0.5 hover:shadow-md"
          data-testid="procedura-scadenziario"
        >
          <span className="grid size-11 place-items-center rounded-lg bg-[#0F2942] text-white"><CalendarClock className="size-5" /></span>
          <h2 className="mt-4 font-heading text-lg font-semibold">Scadenziario rate fiscali</h2>
          <p className="mt-1 text-sm text-muted-foreground">Clienti, avvisi bonari, cartelle, rottamazioni, piani rateali, pagamenti e decadenze.</p>
          {staff ? (
            <div className="mt-4 grid grid-cols-2 gap-3" data-testid="procedura-scadenziario-anteprima">
              <div className="rounded-lg bg-sky-50 p-3">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-sky-800">Prossimi 7 giorni</p>
                <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900" data-testid="anteprima-rate-settimana">
                  {riepilogo.data ? `${riepilogo.data.rate_7_giorni} ${riepilogo.data.rate_7_giorni === 1 ? "rata" : "rate"}` : "…"}
                </p>
                <p className="text-xs tabular-nums text-muted-foreground" data-testid="anteprima-importo-settimana">
                  {riepilogo.data ? formatEuro(riepilogo.data.totale_7_giorni) : ""}
                </p>
              </div>
              <div className={`rounded-lg p-3 ${rischio > 0 ? "bg-rose-50" : "bg-emerald-50"}`}>
                <p className={`text-[11px] font-semibold uppercase tracking-wide ${rischio > 0 ? "text-rose-800" : "text-emerald-800"}`}>A rischio decadenza</p>
                <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900" data-testid="anteprima-pratiche-rischio">
                  {decadenze.data ? `${rischio} ${rischio === 1 ? "pratica" : "pratiche"}` : "…"}
                </p>
                <p className="text-xs tabular-nums text-muted-foreground" data-testid="anteprima-rate-ritardo">
                  {riepilogo.data ? `${riepilogo.data.rate_in_ritardo} rate in ritardo` : ""}
                </p>
              </div>
            </div>
          ) : null}
          <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-sky-700">Entra <ArrowRight className="size-4 transition-transform duration-200 group-hover:translate-x-0.5" /></span>
        </button>
        {link ? (
          <a
            href={link}
            className="group rounded-xl border bg-card p-6 text-left shadow-xs transition-[transform,box-shadow] duration-200 hover:-translate-y-0.5 hover:shadow-md"
            data-testid="procedura-premio"
          >
            <span className="grid size-11 place-items-center rounded-lg bg-emerald-700 text-white"><Award className="size-5" /></span>
            <h2 className="mt-4 font-heading text-lg font-semibold">Premio di produttività · Gruppo Valiani</h2>
            <p className="mt-1 text-sm text-muted-foreground">Gestione del premio di produttività del personale del gruppo.</p>
            <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-emerald-700">Apri <ExternalLink className="size-4" /></span>
          </a>
        ) : (
          <div className="rounded-xl border border-dashed bg-slate-50 p-6" data-testid="procedura-premio-preparazione">
            <span className="grid size-11 place-items-center rounded-lg bg-slate-200 text-slate-500"><Award className="size-5" /></span>
            <h2 className="mt-4 font-heading text-lg font-semibold text-slate-700">Premio di produttività · Gruppo Valiani</h2>
            <p className="mt-1 text-sm text-muted-foreground">Procedura in preparazione: comparirà qui appena l'applicazione sarà pubblicata.</p>
            <span className="mt-4 inline-block rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-900">In preparazione</span>
          </div>
        )}
      </div>
    </div>
  );
}
