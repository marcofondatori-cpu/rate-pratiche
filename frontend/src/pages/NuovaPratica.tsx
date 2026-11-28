import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Files } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import PageHeader from "@/components/PageHeader";
import PraticaWizard from "@/components/PraticaWizard";

export default function NuovaPratica() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  return (
    <div>
      <PageHeader
        eyebrow="Gestione pratiche"
        title="Nuova pratica"
        description="Inserisci l'atto ricevuto: il piano rate viene generato in automatico, con slittamento al primo giorno feriale per sabati, domeniche e festività."
        actions={
          <Link to="/pratiche/importa" className={buttonVariants({ variant: "outline" })} data-testid="btn-vai-importazione-multipla">
            <Files className="size-4" /> Importa più atti insieme
          </Link>
        }
      />
      <PraticaWizard
        allowImport
        initialClienteId={params.get("cliente") ?? ""}
        onSaved={(d) => navigate(`/clienti/${d.pratica.cliente_id}`)}
      />
    </div>
  );
}
