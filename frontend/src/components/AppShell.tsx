import { useEffect, useRef } from "react";
import { Navigate, NavLink, Outlet, useLocation } from "react-router-dom";
import { Show, UserButton, useAuth } from "@clerk/react";
import { useQuery } from "@tanstack/react-query";
import { Building2, LayoutGrid, CalendarClock, CalendarDays, CreditCard, Eye, FilePlus2, Files, FileSpreadsheet, History, Landmark, MailCheck, Scale, ShieldCheck, Users } from "lucide-react";
import { AbbonamentoStudio, NuovoStudio } from "@/components/StudioAccesso";
import { formatData } from "@/lib/format";
import Procedure, { CHIAVE_PROCEDURA } from "@/pages/Procedure";
import { apiGet, setTokenGetter } from "@/lib/api";
import { queryClient } from "@/lib/queryClient";
import type { Me } from "@/lib/types";
import { ROLE_LABELS } from "@/lib/types";
import { cn } from "@/lib/utils";
import { STUDIO_NAME } from "@/lib/studio";

const NAV = [
  { to: "/", label: "Scadenziario", icon: CalendarClock, testid: "nav-scadenziario", end: true },
  { to: "/calendario", label: "Calendario", icon: CalendarDays, testid: "nav-calendario", end: false },
  { to: "/clienti", label: "Clienti", icon: Users, testid: "nav-clienti", end: false },
  { to: "/pratiche/nuova", label: "Nuova pratica", icon: FilePlus2, testid: "nav-nuova-pratica", end: false },
  { to: "/pratiche/importa", label: "Importa atti", icon: Files, testid: "nav-importa-atti", end: false },
  { to: "/attivita", label: "Registro attività", icon: History, testid: "nav-attivita", end: false },
  { to: "/esporta", label: "Esporta in Excel", icon: FileSpreadsheet, testid: "nav-esporta", end: false },
];

function Brand({ nome, sottotitolo = "Scadenziario rate fiscali" }: { nome?: string; sottotitolo?: string }) {
  return (
    <div className="flex items-center gap-2.5" data-testid="app-brand">
      <span className="grid size-9 place-items-center rounded-md bg-sky-600/90 text-white">
        <Landmark className="size-5" />
      </span>
      <div className="leading-tight">
        <p className="font-heading text-[15px] font-bold tracking-tight text-white" data-testid="studio-name">{nome ?? STUDIO_NAME}</p>
        <p className="text-[11px] uppercase tracking-[0.14em] text-slate-400" data-testid="brand-sottotitolo">{sottotitolo}</p>
      </div>
    </div>
  );
}

function PendingApproval({ me }: { me: Me }) {
  return (
    <div className="grid min-h-screen place-items-center bg-background p-6">
      <div className="max-w-md animate-fade-up rounded-xl border bg-card p-8 shadow-sm" data-testid="pending-approval">
        <ShieldCheck className="mb-4 size-8 text-amber-600" />
        <h1 className="text-2xl font-bold tracking-tight">Accesso in attesa di approvazione</h1>
        <p className="mt-3 text-sm text-muted-foreground">
          Il tuo account <strong className="text-foreground">{me.email}</strong> è stato registrato. Un amministratore
          dello studio deve abilitarti prima che tu possa vedere clienti e scadenze.
        </p>
        <div className="mt-6 flex items-center gap-3">
          <UserButton />
          <span className="text-sm text-muted-foreground">Esci o cambia account</span>
        </div>
      </div>
    </div>
  );
}

function AuthedShell() {
  const { getToken, userId } = useAuth();
  setTokenGetter(getToken); // idempotent; must be set before children's queries fire

  // Wipe cached data whenever the signed-in account changes (sign-out → sign-in as someone else).
  const prevUser = useRef(userId);
  useEffect(() => {
    if (prevUser.current !== userId) queryClient.clear();
    prevUser.current = userId;
  }, [userId]);

  const me = useQuery({ queryKey: ["me", userId], queryFn: () => apiGet<Me>("/me") });
  const loc = useLocation();
  if (me.isLoading)
    return (
      <div className="grid min-h-screen place-items-center bg-background text-sm text-muted-foreground" data-testid="shell-caricamento">
        Caricamento…
      </div>
    );
  if (me.data && !me.data.studio) return <NuovoStudio me={me.data} />;
  if (me.data?.role === "in_attesa") return <PendingApproval me={me.data} />;
  if (me.data?.studio && me.data.studio.stato !== "attivo") return <AbbonamentoStudio me={me.data} />;
  const isAdmin = me.data?.role === "admin";
  const sola = me.data?.role === "consultazione";
  const base = sola ? NAV.filter((n) => !n.to.startsWith("/pratiche")) : NAV;
  // pagina di scelta delle procedure: niente menu dello scadenziario, si sceglie prima la procedura
  const scelta = Boolean(me.data?.premio) && (loc.pathname === "/procedure" || (!sessionStorage.getItem(CHIAVE_PROCEDURA) && loc.pathname === "/"));
  const sottotitolo = scelta ? "Scelta della procedura" : undefined;
  const nav = scelta ? [] : [
    ...(me.data?.premio ? [{ to: "/procedure", label: "Procedure", icon: LayoutGrid, testid: "nav-procedure", end: false }] : []),
    ...base,
    ...(isAdmin
      ? [
          { to: "/referenti", label: "Referenti e promemoria", icon: MailCheck, testid: "nav-referenti", end: false },
          { to: "/regole", label: "Regole decadenza", icon: Scale, testid: "nav-regole", end: false },
          { to: "/utenti", label: "Collaboratori", icon: ShieldCheck, testid: "nav-utenti", end: false },
        ]
      : []),
    ...(isAdmin && me.data?.studio && !me.data.studio.gratuito
      ? [{ to: "/abbonamento", label: "Abbonamento", icon: CreditCard, testid: "nav-abbonamento", end: false }]
      : []),
    ...(me.data?.platform_admin ? [{ to: "/piattaforma", label: "Studi abbonati", icon: Building2, testid: "nav-piattaforma", end: false }] : []),
  ];

  return (
    <div className="min-h-screen bg-background lg:pl-64">
      <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r border-sidebar-border bg-sidebar px-4 py-6 lg:flex">
        <Brand nome={me.data?.studio?.nome} sottotitolo={sottotitolo} />
        <nav className="mt-10 flex flex-col gap-1">
          {nav.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              data-testid={n.testid}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm transition-colors duration-150",
                  isActive ? "bg-sidebar-accent font-medium text-white" : "text-slate-400 hover:bg-white/5 hover:text-white",
                )
              }
            >
              <n.icon className="size-4" />
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto flex items-center gap-3 rounded-lg border border-sidebar-border p-3">
          <UserButton />
          <div className="min-w-0 leading-tight">
            <p className="truncate text-sm text-white" data-testid="current-user-email">{me.data?.email ?? "—"}</p>
            <p className="text-xs text-slate-400" data-testid="current-user-role">
              {me.data?.role ? ROLE_LABELS[me.data.role] ?? me.data.role : ""}
            </p>
          </div>
        </div>
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 bg-sidebar px-4 pt-3 lg:hidden">
        <div className="flex items-center justify-between">
          <Brand nome={me.data?.studio?.nome} sottotitolo={sottotitolo} />
          <UserButton />
        </div>
        <nav className={cn("-mx-4 mt-3 flex gap-1 overflow-x-auto px-4 pb-2", scelta && "hidden")}>
          {nav.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              data-testid={`${n.testid}-mobile`}
              className={({ isActive }) =>
                cn(
                  "flex shrink-0 items-center gap-2 rounded-md px-3 py-2 text-sm transition-colors",
                  isActive ? "bg-sidebar-accent text-white" : "text-slate-400",
                )
              }
            >
              <n.icon className="size-4" />
              {n.label}
            </NavLink>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6 lg:px-10 lg:py-10">
        {me.data?.studio?.in_prova && (
          <p className="mb-6 flex flex-wrap items-center gap-2 rounded-md border border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-900" data-testid="banner-prova">
            Prova gratuita fino al {formatData(me.data.studio.prova_fino)}.
            {isAdmin && <NavLink to="/abbonamento" className="font-medium underline underline-offset-2" data-testid="banner-prova-attiva">Attiva l'abbonamento</NavLink>}
          </p>
        )}
        {sola && (
          <p className="mb-6 flex items-center gap-2 rounded-md border border-sky-200 bg-sky-50 px-4 py-2 text-sm text-sky-900" data-testid="banner-sola-consultazione">
            <Eye className="size-4" /> Accesso in sola consultazione: puoi vedere clienti, pratiche e PDF ma non modificare i dati.
          </p>
        )}
        {/* Chi ha accesso a più procedure sceglie dopo l'accesso (una volta per sessione del browser). */}
        {scelta && loc.pathname === "/" ? <Procedure /> : <Outlet context={{ isAdmin }} />}
      </main>
    </div>
  );
}

export default function AppShell() {
  return (
    <>
      <Show when="signed-in">
        <AuthedShell />
      </Show>
      <Show when="signed-out">
        <Navigate to="/benvenuto" replace />
      </Show>
    </>
  );
}
