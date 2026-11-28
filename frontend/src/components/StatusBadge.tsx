import { AlertTriangle, Calendar, CheckCircle2, Clock } from "lucide-react";
import type { Badge } from "@/lib/types";
import { cn } from "@/lib/utils";

const MAP: Record<Badge, { label: string; cls: string; Icon: typeof Clock }> = {
  pagata: { label: "Pagata", cls: "bg-emerald-100 text-emerald-900 border-emerald-200", Icon: CheckCircle2 },
  entro_7_giorni: { label: "Entro 7 giorni", cls: "bg-amber-100 text-amber-900 border-amber-300 font-medium", Icon: Clock },
  in_ritardo: { label: "In ritardo", cls: "bg-rose-100 text-rose-900 border-rose-300 font-semibold", Icon: AlertTriangle },
  futura: { label: "Futura", cls: "bg-slate-100 text-slate-700 border-slate-200", Icon: Calendar },
};

export default function StatusBadge({ badge, testid }: { badge: Badge; testid?: string }) {
  const { label, cls, Icon } = MAP[badge];
  return (
    <span
      data-testid={testid}
      data-badge={badge}
      className={cn("inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs", cls)}
    >
      <Icon className="size-3.5" />
      {label}
    </span>
  );
}
