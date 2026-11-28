import { Routes, Route } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import AppShell from "@/components/AppShell";
import ClerkAuthProvider from "@/components/auth/ClerkAuthProvider";
import { SignInPage, SignUpPage } from "@/pages/AuthPages";
import ClienteDetail from "@/pages/ClienteDetail";
import Clienti from "@/pages/Clienti";
import Dashboard from "@/pages/Dashboard";
import NuovaPratica from "@/pages/NuovaPratica";
import Utenti from "@/pages/Utenti";

// One <Route> per page in src/pages; BrowserRouter already wraps this in main.tsx.
export default function App() {
  return (
    <ClerkAuthProvider>
      <Routes>
        <Route path="/sign-in/*" element={<SignInPage />} />
        <Route path="/sign-up/*" element={<SignUpPage />} />
        <Route element={<AppShell />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/clienti" element={<Clienti />} />
          <Route path="/clienti/:id" element={<ClienteDetail />} />
          <Route path="/pratiche/nuova" element={<NuovaPratica />} />
          <Route path="/utenti" element={<Utenti />} />
          <Route path="*" element={<Dashboard />} />
        </Route>
      </Routes>
      <Toaster richColors />
    </ClerkAuthProvider>
  );
}
