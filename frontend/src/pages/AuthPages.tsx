import { SignIn, SignUp } from "@clerk/react";
import { salvaCodiceDaUrl } from "@/lib/studio";
import { STUDIO_NAME } from "@/lib/studio";
import { CalendarCheck2, Landmark, ShieldCheck } from "lucide-react";

function BrandPanel() {
  return (
    <div className="relative hidden flex-col justify-between overflow-hidden bg-[#0B1928] p-12 text-white lg:flex">
      <div
        className="pointer-events-none absolute inset-0 opacity-[0.07]"
        style={{ backgroundImage: "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)", backgroundSize: "44px 44px" }}
      />
      <div className="relative flex items-center gap-3">
        <span className="grid size-10 place-items-center rounded-md bg-sky-600"><Landmark className="size-5" /></span>
        <span className="font-heading text-lg font-bold tracking-tight" data-testid="auth-studio-name">{STUDIO_NAME}</span>
      </div>
      <div className="relative max-w-md">
        <h1 className="font-heading text-[44px] font-bold leading-[1.05] tracking-tight">
          Ogni rata, <span className="text-sky-400">al giorno giusto.</span>
        </h1>
        <p className="mt-5 text-slate-300">
          Avvisi bonari, cartelle, rottamazioni e accertamenti dei clienti in un solo scadenziario, con le date già
          spostate al primo giorno feriale utile.
        </p>
        <ul className="mt-8 space-y-3 text-sm text-slate-300">
          <li className="flex items-center gap-2"><CalendarCheck2 className="size-4 text-sky-400" /> Piano rate generato in automatico</li>
          <li className="flex items-center gap-2"><ShieldCheck className="size-4 text-sky-400" /> Accesso riservato ai collaboratori autorizzati</li>
        </ul>
      </div>
      <p className="relative text-xs text-slate-500">Area riservata · {STUDIO_NAME}</p>
    </div>
  );
}

function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-[1.1fr_1fr]">
      <BrandPanel />
      <div className="flex items-center justify-center px-4 py-10" data-testid="auth-container">{children}</div>
    </div>
  );
}

export function SignInPage() {
  return (
    <AuthLayout>
      <SignIn routing="path" path="/sign-in" signUpUrl="/sign-up" withSignUp />
    </AuthLayout>
  );
}

export function SignUpPage() {
  salvaCodiceDaUrl();
  return (
    <AuthLayout>
      <SignUp routing="path" path="/sign-up" signInUrl="/sign-in" />
    </AuthLayout>
  );
}
