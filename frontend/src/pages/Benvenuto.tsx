import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Award, CalendarClock, Landmark, Lock } from "lucide-react";
import { STUDIO_NAME } from "@/lib/studio";
import { CHIAVE_PROCEDURA } from "@/pages/Procedure";

/** Prima videata pubblica (prima dell'accesso): le procedure senza alcun dato. I dati si vedono solo dopo l'accesso con email. */
export default function Benvenuto() {
  const navigate = useNavigate();
  const accedi = () => {
    sessionStorage.setItem(CHIAVE_PROCEDURA, "scadenziario"); // dopo l'accesso va dritto allo scadenziario
    navigate("/sign-in");
  };
  return (
    <div className="min-h-screen bg-background" data-testid="benvenuto-page">
      <header className="border-b bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-5 py-4">
          <div className="flex items-center gap-2.5" data-testid="benvenuto-brand">
            <span className="grid size-9 place-items-center rounded-md bg-[#0F2942] text-white"><Landmark className="size-5" /></span>
            <span className="leading-tight">
              <span className="block font-heading text-[15px] font-bold tracking-tight">{STUDIO_NAME}</span>
              <span className="block text-[11px] uppercase tracking-[0.14em] text-slate-500">Procedure dello studio</span>
            </span>
          </div>
          <Link to="/sign-in" className="text-sm font-medium text-sky-700 hover:underline" data-testid="benvenuto-accedi">Accedi</Link>
        </div>
      </header>
      <main className="mx-auto max-w-4xl px-5 py-12">
        <h1 className="text-3xl font-bold tracking-tight">Scegli la procedura</h1>
        <p className="mt-2 flex items-center gap-1.5 text-sm text-muted-foreground">
          <Lock className="size-4" /> I dati si vedono solo dopo l'accesso con la tua email.
        </p>
        <div className="mt-8 grid gap-5 sm:grid-cols-2">
          <button
            type="button"
            onClick={accedi}
            className="group rounded-xl border bg-card p-6 text-left shadow-xs transition-[transform,box-shadow] duration-200 hover:-translate-y-0.5 hover:shadow-md"
            data-testid="benvenuto-scadenziario"
          >
            <span className="grid size-11 place-items-center rounded-lg bg-[#0F2942] text-white"><CalendarClock className="size-5" /></span>
            <h2 className="mt-4 font-heading text-lg font-semibold">Scadenziario rate fiscali</h2>
            <p className="mt-1 text-sm text-muted-foreground">Clienti, avvisi bonari, cartelle, rottamazioni, piani rateali, pagamenti e decadenze.</p>
            <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-sky-700">
              Accedi con la tua email <ArrowRight className="size-4 transition-transform duration-200 group-hover:translate-x-0.5" />
            </span>
          </button>
          <div className="rounded-xl border border-dashed bg-slate-50 p-6" data-testid="benvenuto-premio">
            <span className="grid size-11 place-items-center rounded-lg bg-slate-200 text-slate-500"><Award className="size-5" /></span>
            <h2 className="mt-4 font-heading text-lg font-semibold text-slate-700">Premio di produttività</h2>
            <p className="mt-1 text-sm text-muted-foreground">Procedura in preparazione, con accesso separato.</p>
            <span className="mt-4 inline-block rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-900">In preparazione</span>
          </div>
        </div>
        <p className="mt-10 text-sm text-muted-foreground">
          Sei uno studio e vuoi usare lo scadenziario?{" "}
          <Link to="/presentazione" className="font-medium text-sky-700 hover:underline" data-testid="benvenuto-presentazione">Scopri come funziona</Link>
        </p>
      </main>
    </div>
  );
}
