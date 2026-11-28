import { ApiError, apiGet, apiUpload } from "@/lib/api";
import type { ImportJob, ImportazioneOut } from "@/lib/types";

// Uploads a document and waits for the background AI reading (long ADER plans take 1-3 minutes).
export async function importaDocumento(file: File): Promise<ImportazioneOut> {
  const job = await apiUpload<ImportJob>("/documenti/importa", file);
  const fine = Date.now() + 20 * 60_000;
  while (Date.now() < fine) {
    await new Promise((r) => setTimeout(r, 2500));
    let j: ImportJob;
    try {
      j = await apiGet<ImportJob>(`/documenti/importa/${job.id}`);
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) throw e;
      continue; // temporary network error: keep waiting
    }
    if (j.stato === "completato" && j.risultato) return j.risultato;
    if (j.stato === "errore") throw new Error(j.errore ?? "Lettura del documento non riuscita");
  }
  throw new Error("La lettura del documento sta impiegando troppo tempo. Riprova.");
}
