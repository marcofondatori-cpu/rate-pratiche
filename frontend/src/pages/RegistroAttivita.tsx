import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import PageHeader from "@/components/PageHeader";
import FieldSelect from "@/components/FieldSelect";
import RegistroAttivita from "@/components/RegistroAttivita";
import { apiGet } from "@/lib/api";

export default function RegistroAttivitaPage() {
  const [utente, setUtente] = useState("tutti");
  const utenti = useQuery({ queryKey: ["attivita-utenti"], queryFn: () => apiGet<string[]>("/attivita/utenti") });
  return (
    <div>
      <PageHeader
        eyebrow="Controllo"
        title="Registro attività"
        description="Chi ha caricato una pratica, segnato una rata come pagata, allegato una ricevuta o cambiato lo stato, con data e ora. Ultime 200 operazioni."
      />
      <div className="mb-4 max-w-xs">
        <FieldSelect
          testid="registro-filtro-utente"
          placeholder="Utente"
          value={utente}
          onChange={setUtente}
          options={[{ value: "tutti", label: "Tutti gli utenti" }, ...(utenti.data ?? []).map((u) => ({ value: u, label: u }))]}
        />
      </div>
      <RegistroAttivita utente={utente === "tutti" ? undefined : utente} />
    </div>
  );
}
