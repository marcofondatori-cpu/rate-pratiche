import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Award, CalendarClock, Download, ExternalLink, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { apiBlobUrl, apiDownload, apiGet, errorMessage } from "@/lib/api";
import { formatEuro } from "@/lib/format";
import type { DecadenzaItem, EventoPremio, LogoInfo, Me, Riepilogo, SocietaPremio as SocietaPremioT } from "@/lib/types";

/** data ISO + 7 giorni (stessa finestra del riepilogo lato server) */
const piu7 = (iso: string) => {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 7);
  return d.toISOString().slice(0, 10);
};

const MODELLI_PREMIO = [
  { file: "modello_dipendenti.xlsx", nome: "Dipendenti" },
  { file: "modello_ricavi.xlsx", nome: "Ricavi" },
  { file: "modello_orari_settimanali.xlsx", nome: "Orari settimanali" },
  { file: "modello_vendite.xlsx", nome: "Vendite" },
];

function ModelliPremio() {
  return (
    <div className="mt-4" data-testid="premio-modelli">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Modelli Excel di importazione</p>
      <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1">
        {MODELLI_PREMIO.map((m) => (
          <a
            key={m.file}
            href={`/modelli-premio/${m.file}`}
            download
            onClick={(e) => e.stopPropagation()}
            className="inline-flex items-center gap-1 text-xs font-medium text-sky-700 transition-colors duration-150 hover:text-sky-900 hover:underline"
            data-testid={`premio-modello-${m.file.replace(".xlsx", "")}`}
          >
            <Download className="size-3.5" /> {m.nome}
          </a>
        ))}
      </div>
    </div>
  );
}

/** Registro riservato all'admin: primi accessi all'area del premio e download dei file riservati. */
function RegistroPremio() {
  const [open, setOpen] = useState(false);
  const reg = useQuery({ queryKey: ["premio-registro"], queryFn: () => apiGet<EventoPremio[]>("/premio/registro"), enabled: open });
  const quando = (iso: string) =>
    new Date(iso).toLocaleString("it-IT", { timeZone: "Europe/Rome", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
  return (
    <>
      <Button type="button" variant="outline" size="sm" className="mt-4" onClick={() => setOpen(true)} data-testid="premio-registro-apri">
        <ShieldCheck className="size-4" /> Registro accessi e download
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="bg-white sm:max-w-3xl" data-testid="premio-registro-dialog">
          <DialogHeader>
            <DialogTitle>Registro dell'area premio</DialogTitle>
            <DialogDescription>Chi è entrato per la prima volta e chi ha scaricato i file riservati (ultimi 500 eventi).</DialogDescription>
          </DialogHeader>
          <div className="max-h-[60vh] overflow-auto">
            {reg.isLoading ? (
              <p className="py-6 text-sm text-muted-foreground">Caricamento…</p>
            ) : !reg.data?.length ? (
              <p className="py-6 text-sm text-muted-foreground" data-testid="premio-registro-vuoto">Nessun evento registrato.</p>
            ) : (
              <Table data-testid="premio-registro-tabella">
                <TableHeader>
                  <TableRow>
                    <TableHead>Quando</TableHead>
                    <TableHead>Chi</TableHead>
                    <TableHead>Evento</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {reg.data.map((e, i) => (
                    <TableRow key={`${e.at}-${i}`} data-testid={`premio-registro-riga-${i}`}>
                      <TableCell className="whitespace-nowrap tabular-nums">{quando(e.at)}</TableCell>
                      <TableCell>
                        <span className="font-medium">{e.nome || e.email || "—"}</span>
                        {e.nome && e.email ? <span className="block text-xs text-muted-foreground">{e.email}</span> : null}
                      </TableCell>
                      <TableCell>
                        {e.tipo === "primo_accesso" ? (
                          <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-800">Primo accesso</span>
                        ) : (
                          <span className="text-xs">Download · {e.file}</span>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** Elaborazioni riservate (dati dei dipendenti): scaricabili solo dopo l'accesso, da chi vede il premio. */
function ElaborazioniPremio() {
  const qc = useQueryClient();
  const files = useQuery({ queryKey: ["premio-file"], queryFn: () => apiGet<string[]>("/premio/file") });
  if (!files.data?.length) return null;
  const scarica = async (nome: string) => {
    try {
      await apiDownload(`/premio/file/${encodeURIComponent(nome)}`, nome);
      void qc.invalidateQueries({ queryKey: ["premio-registro"] });
    } catch (e) {
      toast.error(errorMessage(e, "Download non riuscito"));
    }
  };
  return (
    <div className="mt-4" data-testid="premio-elaborazioni">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Dati elaborati (riservati)</p>
      <div className="mt-1.5 flex flex-col gap-1">
        {files.data.map((nome) => (
          <button
            key={nome}
            type="button"
            onClick={() => scarica(nome)}
            className="inline-flex items-center gap-1 text-left text-xs font-medium text-emerald-800 transition-colors duration-150 hover:text-emerald-950 hover:underline"
            data-testid={`premio-elaborazione-${nome.replace(/\W+/g, "-").toLowerCase()}`}
          >
            <Download className="size-3.5" /> {nome.replace(/_/g, " ").replace(/\.(xlsx|pdf|zip)$/, (_, ext: string) => ` (${ext.toUpperCase()})`)}
          </button>
        ))}
      </div>
    </div>
  );
}

/** Elenco società riservato: arriva dal server solo a chi è abilitato al premio. */
function SocietaPremio() {
  const societa = useQuery({ queryKey: ["premio-societa"], queryFn: () => apiGet<SocietaPremioT[]>("/premio/societa"), retry: false });
  if (!societa.data?.length) return null;
  return (
    <ul className="mt-4 flex flex-wrap gap-1.5" data-testid="premio-societa">
      {societa.data.map((s) => (
        <li
          key={s.nome}
          className={`rounded-full border px-2.5 py-0.5 text-xs ${s.attiva ? "border-emerald-200 bg-emerald-50 text-emerald-900" : "border-dashed border-slate-300 text-slate-500"}`}
          data-testid={`premio-societa-${s.nome.toLowerCase().replace(/\s+/g, "-")}`}
        >
          {s.nome}{s.attiva ? "" : " · in arrivo"}
        </li>
      ))}
    </ul>
  );
}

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
  const entra = (filtro = "") => {
    sessionStorage.setItem(CHIAVE_PROCEDURA, "scadenziario");
    navigate(`/${filtro}`, { state: { scelto: Date.now() } });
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
        <div className="rounded-xl border bg-card p-6 text-left shadow-xs transition-shadow duration-200 hover:shadow-md" data-testid="procedura-scadenziario-tessera">
          <button type="button" onClick={() => entra()} className="block w-full text-left" data-testid="procedura-scadenziario-titolo">
            <span className="grid size-11 place-items-center rounded-lg bg-[#0F2942] text-white"><CalendarClock className="size-5" /></span>
            <h2 className="mt-4 font-heading text-lg font-semibold">Scadenziario rate fiscali</h2>
            <p className="mt-1 text-sm text-muted-foreground">Clienti, avvisi bonari, cartelle, rottamazioni, piani rateali, pagamenti e decadenze.</p>
          </button>
          {staff ? (
            <div className="mt-4 grid grid-cols-2 gap-3" data-testid="procedura-scadenziario-anteprima">
              <button
                type="button"
                onClick={() => riepilogo.data && entra(`?stato=${encodeURIComponent("Da pagare")}&dal=${riepilogo.data.oggi}&al=${piu7(riepilogo.data.oggi)}`)}
                className="rounded-lg bg-sky-50 p-3 text-left ring-sky-300 transition-[box-shadow,transform] duration-200 hover:-translate-y-0.5 hover:ring-2"
                title="Apri lo scadenziario con le rate dei prossimi 7 giorni"
                data-testid="anteprima-settimana-link"
              >
                <p className="text-[11px] font-semibold uppercase tracking-wide text-sky-800">Prossimi 7 giorni</p>
                <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900" data-testid="anteprima-rate-settimana">
                  {riepilogo.data ? `${riepilogo.data.rate_7_giorni} ${riepilogo.data.rate_7_giorni === 1 ? "rata" : "rate"}` : "…"}
                </p>
                <p className="text-xs tabular-nums text-muted-foreground" data-testid="anteprima-importo-settimana">
                  {riepilogo.data ? formatEuro(riepilogo.data.totale_7_giorni) : ""}
                </p>
              </button>
              <button
                type="button"
                onClick={() => entra("?vista=rischio")}
                className={`rounded-lg p-3 text-left transition-[box-shadow,transform] duration-200 hover:-translate-y-0.5 hover:ring-2 ${rischio > 0 ? "bg-rose-50 ring-rose-300" : "bg-emerald-50 ring-emerald-300"}`}
                title="Apri lo scadenziario sulle pratiche a rischio decadenza"
                data-testid="anteprima-rischio-link"
              >
                <p className={`text-[11px] font-semibold uppercase tracking-wide ${rischio > 0 ? "text-rose-800" : "text-emerald-800"}`}>A rischio decadenza</p>
                <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900" data-testid="anteprima-pratiche-rischio">
                  {decadenze.data ? `${rischio} ${rischio === 1 ? "pratica" : "pratiche"}` : "…"}
                </p>
                <p className="text-xs text-muted-foreground">{rischio > 0 ? "da controllare subito" : "nessuna pratica"}</p>
              </button>
              <button
                type="button"
                onClick={() => entra(`?stato=${encodeURIComponent("In ritardo")}`)}
                className="col-span-2 flex items-center justify-between rounded-lg bg-amber-50 px-3 py-2.5 text-left ring-amber-300 transition-[box-shadow,transform] duration-200 hover:-translate-y-0.5 hover:ring-2"
                title="Apri lo scadenziario con le rate scadute e non pagate"
                data-testid="anteprima-ritardo-link"
              >
                <span className="text-[11px] font-semibold uppercase tracking-wide text-amber-900">Rate scadute non pagate</span>
                <span className="text-sm font-semibold tabular-nums text-slate-900" data-testid="anteprima-rate-ritardo">
                  {riepilogo.data ? `${riepilogo.data.rate_in_ritardo} · ${formatEuro(riepilogo.data.totale_in_ritardo)}` : "…"}
                </span>
              </button>
            </div>
          ) : null}
          <button type="button" onClick={() => entra()} className="group mt-4 inline-flex items-center gap-1 text-sm font-medium text-sky-700" data-testid="procedura-scadenziario">
            Entra <ArrowRight className="size-4 transition-transform duration-200 group-hover:translate-x-0.5" />
          </button>
        </div>
        {link ? (
          <a
            href={link}
            className="group rounded-xl border bg-card p-6 text-left shadow-xs transition-[transform,box-shadow] duration-200 hover:-translate-y-0.5 hover:shadow-md"
            data-testid="procedura-premio"
          >
            <span className="grid size-11 place-items-center rounded-lg bg-emerald-700 text-white"><Award className="size-5" /></span>
            <h2 className="mt-4 font-heading text-lg font-semibold">Premio di produttività · Gruppo Valiani</h2>
            <p className="mt-1 text-sm text-muted-foreground">Gestione del premio di produttività del personale del gruppo.</p>
            <SocietaPremio />
            <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-emerald-700">Apri <ExternalLink className="size-4" /></span>
          </a>
        ) : (
          <div className="rounded-xl border border-dashed bg-slate-50 p-6" data-testid="procedura-premio-preparazione">
            <span className="grid size-11 place-items-center rounded-lg bg-slate-200 text-slate-500"><Award className="size-5" /></span>
            <h2 className="mt-4 font-heading text-lg font-semibold text-slate-700">Premio di produttività · Gruppo Valiani</h2>
            <p className="mt-1 text-sm text-muted-foreground">Procedura in preparazione: comparirà qui appena l'applicazione sarà pubblicata.</p>
            <SocietaPremio />
            <ModelliPremio />
            <ElaborazioniPremio />
            {me.data?.role === "admin" ? <RegistroPremio /> : null}
            <span className="mt-4 inline-block rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-900">In preparazione</span>
          </div>
        )}
      </div>
    </div>
  );
}
