import { useState } from "react";
import { toast } from "sonner";
import { FileBarChart } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { apiDownload, errorMessage } from "@/lib/api";

// Monthly studio report (collections, upcoming and overdue instalments) as PDF.
export default function ReportMensile({ oggi }: { oggi?: string }) {
  const [mese, setMese] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const valore = mese ?? (oggi ?? new Date().toISOString()).slice(0, 7);
  const scarica = async () => {
    setBusy(true);
    try {
      await apiDownload(`/report/mensile.pdf?mese=${valore}`, `report_${valore}.pdf`);
    } catch (e) {
      toast.error(errorMessage(e, "Report non disponibile"));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Popover>
      <PopoverTrigger render={<Button variant="outline" data-testid="btn-report-mensile" />}>
        <FileBarChart className="size-4" /> Report mensile
      </PopoverTrigger>
      <PopoverContent align="end" className="w-72 space-y-3" data-testid="report-mensile-popover">
        <p className="text-sm font-medium">Report PDF dello studio</p>
        <p className="text-xs text-muted-foreground">Incassi del mese, rate in scadenza nel mese e rate scadute non pagate.</p>
        <Input type="month" value={valore} onChange={(e) => setMese(e.target.value)} data-testid="report-mese" />
        <Button className="w-full" onClick={scarica} disabled={busy || !valore} data-testid="btn-scarica-report">
          {busy ? "Preparazione…" : "Scarica PDF"}
        </Button>
      </PopoverContent>
    </Popover>
  );
}
