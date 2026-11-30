import { Routes, Route } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import AppShell from "@/components/AppShell";
import ClerkAuthProvider from "@/components/auth/ClerkAuthProvider";
import { SignInPage, SignUpPage } from "@/pages/AuthPages";
import RegistroAttivitaPage from "@/pages/RegistroAttivita";
import Piattaforma from "@/pages/Piattaforma";
import Procedure from "@/pages/Procedure";
import Esporta from "@/pages/Esporta";
import Presentazione from "@/pages/Presentazione";
import Benvenuto from "@/pages/Benvenuto";
import GestioneAbbonamento from "@/pages/GestioneAbbonamento";
import ClienteDetail from "@/pages/ClienteDetail";
import Clienti from "@/pages/Clienti";
import Dashboard from "@/pages/Dashboard";
import NuovaPratica from "@/pages/NuovaPratica";
import ImportaCoda from "@/pages/ImportaCoda";
import Referenti from "@/pages/Referenti";
import Calendario from "@/pages/Calendario";
import RegoleDecadenza from "@/pages/RegoleDecadenza";
import Utenti from "@/pages/Utenti";

// One <Route> per page in src/pages; BrowserRouter already wraps this in main.tsx.
export default function App() {
  return (
    <ClerkAuthProvider>
      <Routes>
        <Route path="/sign-in/*" element={<SignInPage />} />
        <Route path="/sign-up/*" element={<SignUpPage />} />
        <Route path="/presentazione" element={<Presentazione />} />
        <Route path="/benvenuto" element={<Benvenuto />} />
        <Route element={<AppShell />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/clienti" element={<Clienti />} />
          <Route path="/clienti/:id" element={<ClienteDetail />} />
          <Route path="/pratiche/nuova" element={<NuovaPratica />} />
          <Route path="/pratiche/importa" element={<ImportaCoda />} />
          <Route path="/referenti" element={<Referenti />} />
          <Route path="/calendario" element={<Calendario />} />
          <Route path="/regole" element={<RegoleDecadenza />} />
          <Route path="/utenti" element={<Utenti />} />
          <Route path="/attivita" element={<RegistroAttivitaPage />} />
          <Route path="/abbonamento" element={<GestioneAbbonamento />} />
          <Route path="/piattaforma" element={<Piattaforma />} />
          <Route path="/procedure" element={<Procedure />} />
          <Route path="/esporta" element={<Esporta />} />
          <Route path="*" element={<Dashboard />} />
        </Route>
      </Routes>
      <Toaster richColors />
    </ClerkAuthProvider>
  );
}
