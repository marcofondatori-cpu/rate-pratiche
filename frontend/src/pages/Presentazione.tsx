import { Link } from "react-router-dom";
import { ArrowRight, BellRing, ChevronDown, CalendarCheck2, Check, FileScan, FileText, Landmark, Lock, ShieldAlert, Users } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import DemoImportazione from "@/components/DemoImportazione";
import { GIORNI_PROVA, PREZZO_MENSILE, STUDIO_NAME, salvaCodiceDaUrl } from "@/lib/studio";

const FUNZIONI = [
  { icon: FileScan, titolo: "Importi l'atto, l'app fa il resto", testo: "Avvisi bonari, cartelle, accoglimenti ADER e rottamazioni in PDF: l'intelligenza artificiale legge importi, date e cartelle; tu controlli e confermi." },
  { icon: CalendarCheck2, titolo: "Piani rateali come quelli dell'ente", testo: "Rate mensili, bimestrali e trimestrali, interessi, sospensione estiva e date spostate al primo giorno feriale, confrontabili con il piano ufficiale." },
  { icon: ShieldAlert, titolo: "Decadenza sotto controllo", testo: "Regole per tipo di atto e avviso del rischio prima che sia troppo tardi, con il registro dei pagamenti e delle ricevute pagoPA/F24." },
  { icon: BellRing, titolo: "Promemoria automatici", testo: "Ogni mattina ogni referente riceve le rate in scadenza dei suoi clienti; i clienti possono ricevere l'avviso 7 giorni prima." },
  { icon: FileText, titolo: "PDF pronti per i clienti", testo: "Piano completo, rate da pagare o situazione per tipo di atto, con il logo dello studio, da scaricare o inviare via email." },
  { icon: Users, titolo: "Il tuo team, con i permessi giusti", testo: "Inviti via email e quattro livelli: amministratore, collaboratore, collaboratore sui soli suoi clienti, sola consultazione." },
];

const FAQ = [
  { d: "Come funziona la prova gratuita?", r: `Ti registri, scrivi il nome dello studio e lo usi subito per ${GIORNI_PROVA} giorni con tutte le funzioni, senza inserire la carta. Tre giorni prima della fine ti mandiamo un'email con il pulsante per abbonarti.` },
  { d: "Cosa succede alla fine della prova se non mi abbono?", r: "Lo studio si blocca ma niente viene cancellato: clienti, pratiche, rate e documenti restano conservati e tornano disponibili appena attivi l'abbonamento." },
  { d: "Se mi abbono durante la prova pago subito?", r: "No: inserisci la carta quando vuoi, ma il primo addebito parte solo alla fine dei giorni di prova." },
  { d: "Chi può vedere i dati dei miei clienti?", r: "Solo tu e i collaboratori che inviti. Ogni studio ha uno spazio separato: nessun altro studio abbonato può vedere i tuoi clienti, le pratiche o i PDF." },
  { d: "Posso decidere cosa fa ogni collaboratore?", r: "Sì: amministratore, collaboratore, collaboratore sui soli clienti che segue come referente, oppure sola consultazione. Ogni operazione resta nel registro attività con nome, data e ora." },
  { d: "Come disdico l'abbonamento?", r: "Dalla pagina Abbonamento, in qualsiasi momento e senza penali: resti attivo fino alla fine del mese già pagato." },
  { d: "Quali atti posso importare?", r: "Avvisi bonari, cartelle esattoriali, accoglimenti di rateizzazione ADER, rottamazioni (compresa la quinquies), piani INPS e accertamenti, in PDF o in foto. Controlli sempre i dati prima di salvarli." },
];

const INCLUSO = ["Clienti, pratiche e rate illimitati", "Importazione AI degli atti", "Promemoria email e PDF con il tuo logo", "Collaboratori illimitati con ruoli", "Registro attività di ogni operazione", "Dati separati e riservati al tuo studio"];

const RIGHE = [
  { cliente: "Rossi Costruzioni srl", atto: "Cartella ADER", rata: "12/72", importo: "1.284,60 €", stato: "In scadenza", tone: "bg-amber-100 text-amber-900" },
  { cliente: "Bianchi Mario", atto: "Avviso bonario", rata: "3/20", importo: "412,18 €", stato: "Pagata", tone: "bg-emerald-100 text-emerald-900" },
  { cliente: "Verdi & C. snc", atto: "Rottamazione", rata: "5/18", importo: "2.050,00 €", stato: "Rischio decadenza", tone: "bg-rose-100 text-rose-900" },
];

export default function Presentazione() {
  salvaCodiceDaUrl();
  return (
    <div className="min-h-screen bg-background text-slate-900" data-testid="presentazione-page">
      <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3">
          <div className="flex items-center gap-2.5" data-testid="presentazione-brand">
            <span className="grid size-9 place-items-center rounded-md bg-[#0F2942] text-white"><Landmark className="size-5" /></span>
            <span className="leading-tight">
              <span className="block font-heading text-[15px] font-bold tracking-tight">Scadenziario rate fiscali</span>
              <span className="block text-[11px] uppercase tracking-[0.14em] text-slate-500">di {STUDIO_NAME}</span>
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Link to="/sign-in" data-testid="presentazione-accedi" className={buttonVariants({ variant: "ghost", size: "sm" })}>Accedi</Link>
            <Link to="/sign-up" data-testid="presentazione-registrati-top" className={buttonVariants({ size: "sm" })}>Registrati</Link>
          </div>
        </div>
      </header>

      <section className="relative overflow-hidden bg-[#0B1928] text-white">
        <div className="pointer-events-none absolute inset-0 opacity-[0.07]" style={{ backgroundImage: "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)", backgroundSize: "44px 44px" }} />
        <div className="relative mx-auto grid max-w-6xl gap-12 px-5 py-20 lg:grid-cols-[1.1fr_1fr] lg:py-28">
          <div className="animate-fade-up">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-sky-400">Per studi commercialisti e CAF</p>
            <h1 className="mt-4 font-heading text-[42px] font-bold leading-[1.05] tracking-tight sm:text-[56px]" data-testid="presentazione-titolo">
              Ogni rata dei tuoi clienti, <span className="text-sky-400">al giorno giusto.</span>
            </h1>
            <p className="mt-6 max-w-xl text-lg text-slate-300">
              Avvisi bonari, cartelle esattoriali, rottamazioni e piani INPS in un solo scadenziario: importi gli atti in PDF, l'app calcola le rate, avvisa i referenti e tiene d'occhio la decadenza.
            </p>
            <div className="mt-9 flex flex-wrap items-center gap-3">
              <Link to="/sign-up" data-testid="presentazione-registrati" className={buttonVariants({ size: "lg" }) + " bg-sky-500 text-white hover:bg-sky-400"}>Prova gratis per {GIORNI_PROVA} giorni <ArrowRight className="size-4" /></Link>
              <span className="text-sm text-slate-400">Nessuna carta richiesta · poi {PREZZO_MENSILE}/mese IVA inclusa</span>
            </div>
          </div>
          <div className="relative animate-fade-up [animation-delay:120ms]" aria-hidden>
            <div className="rounded-xl border border-white/10 bg-white/95 p-4 text-slate-900 shadow-2xl shadow-black/40">
              <div className="flex items-center justify-between border-b pb-3">
                <span className="font-heading text-sm font-semibold">Scadenziario · questa settimana</span>
                <span className="rounded-full bg-rose-100 px-2 py-0.5 text-xs font-medium text-rose-900">1 a rischio</span>
              </div>
              <ul className="divide-y">
                {RIGHE.map((r) => (
                  <li key={r.cliente} className="grid grid-cols-[1fr_auto] gap-1 py-3 text-sm">
                    <span className="font-medium">{r.cliente}</span>
                    <span className="text-right font-mono">{r.importo}</span>
                    <span className="text-xs text-slate-500">{r.atto} · rata {r.rata}</span>
                    <span className={`justify-self-end rounded-full px-2 py-0.5 text-xs font-medium ${r.tone}`}>{r.stato}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="absolute -bottom-6 -left-6 hidden rounded-lg border border-white/10 bg-[#13283D] px-4 py-3 text-sm text-slate-200 shadow-xl sm:block">
              <BellRing className="mb-1 size-4 text-sky-400" /> Promemoria inviato a 3 referenti alle 8:00
            </div>
          </div>
        </div>
      </section>

      <section className="border-b bg-slate-50" data-testid="presentazione-demo">
        <div className="mx-auto max-w-6xl px-5 py-20">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-sky-700">Come funziona</p>
          <h2 className="mt-2 max-w-2xl font-heading text-3xl font-bold tracking-tight">Dal PDF dell'Agenzia al piano rateale in meno di un minuto.</h2>
          <div className="mt-10"><DemoImportazione /></div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 py-20" data-testid="presentazione-funzioni">
        <h2 className="max-w-2xl font-heading text-3xl font-bold tracking-tight">Tutto quello che serve per seguire le rate fiscali dei clienti, senza fogli Excel.</h2>
        <div className="mt-12 grid gap-x-10 gap-y-12 sm:grid-cols-2 lg:grid-cols-3">
          {FUNZIONI.map((f) => (
            <div key={f.titolo} className="group">
              <span className="grid size-10 place-items-center rounded-md bg-sky-50 text-sky-700 transition-transform duration-200 group-hover:-translate-y-0.5"><f.icon className="size-5" /></span>
              <h3 className="mt-4 font-heading text-lg font-semibold">{f.titolo}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{f.testo}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="border-y bg-slate-50" data-testid="presentazione-prezzo">
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 py-20 lg:grid-cols-[1fr_420px]">
          <div>
            <h2 className="font-heading text-3xl font-bold tracking-tight">Un solo prezzo, tutto incluso.</h2>
            <p className="mt-4 max-w-xl text-slate-600">
              Il tuo studio riceve uno spazio vuoto e riservato: clienti, pratiche e documenti sono visibili solo a te e ai collaboratori che inviti. Prova gratis {GIORNI_PROVA} giorni, poi decidi.
            </p>
            <p className="mt-6 flex items-center gap-2 text-sm text-slate-600"><Lock className="size-4 text-sky-700" /> Pagamento sicuro con carta tramite Stripe, disdetta in qualsiasi momento.</p>
          </div>
          <div className="rounded-xl border bg-white p-7 shadow-sm" data-testid="presentazione-piano">
            <p className="text-sm font-semibold uppercase tracking-[0.14em] text-sky-700">Abbonamento studio</p>
            <p className="mt-3 flex items-baseline gap-1">
              <span className="font-heading text-5xl font-bold tracking-tight" data-testid="presentazione-prezzo-valore">{PREZZO_MENSILE}</span>
              <span className="text-slate-500">/mese, IVA inclusa</span>
            </p>
            <p className="mt-1 text-sm text-emerald-700">I primi {GIORNI_PROVA} giorni sono gratis, senza carta</p>
            <ul className="mt-6 space-y-2.5 text-sm">
              {INCLUSO.map((i) => (
                <li key={i} className="flex gap-2"><Check className="mt-0.5 size-4 shrink-0 text-sky-700" />{i}</li>
              ))}
            </ul>
            <Link to="/sign-up" data-testid="presentazione-registrati-piano" className={buttonVariants({ size: "lg" }) + " mt-7 w-full"}>Registrati e inizia la prova</Link>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-4xl px-5 py-20" data-testid="presentazione-faq">
        <h2 className="font-heading text-3xl font-bold tracking-tight">Domande frequenti</h2>
        <div className="mt-8 divide-y rounded-xl border bg-white">
          {FAQ.map((f, i) => (
            <details key={f.d} className="group px-5 py-4 [&_summary::-webkit-details-marker]:hidden" data-testid={`faq-${i}`}>
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium">
                {f.d}
                <ChevronDown className="size-4 shrink-0 text-slate-400 transition-transform duration-200 group-open:rotate-180" />
              </summary>
              <p className="mt-3 text-sm leading-relaxed text-slate-600">{f.r}</p>
            </details>
          ))}
        </div>
      </section>

      <footer className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-8 text-sm text-slate-500">
        <span>© {new Date().getFullYear()} {STUDIO_NAME}</span>
        <span>Lavori già con uno studio abbonato? Chiedi l'invito al tuo amministratore, poi <Link to="/sign-in" className="font-medium text-slate-900 underline underline-offset-2" data-testid="presentazione-accedi-footer">accedi</Link>.</span>
      </footer>
    </div>
  );
}
