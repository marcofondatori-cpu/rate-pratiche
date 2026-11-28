import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { cn } from "@/lib/utils";

export interface Option {
  value: string;
  label: string;
}

interface Props {
  value: string;
  onChange: (v: string) => void;
  options: Option[];
  placeholder: string;
  testid: string;
  className?: string;
}

// Thin wrapper: base-ui's SelectValue renders the raw value, so map it back to the label.
export default function FieldSelect({ value, onChange, options, placeholder, testid, className }: Props) {
  const labels = Object.fromEntries(options.map((o) => [o.value, o.label]));
  return (
    <Select value={value} onValueChange={(v: string) => onChange(v)}>
      <SelectTrigger className={cn("w-full bg-white", className)} data-testid={testid}>
        <SelectValue placeholder={placeholder}>
          {(v) => (v ? labels[v as string] ?? placeholder : <span className="text-muted-foreground">{placeholder}</span>)}
        </SelectValue>
      </SelectTrigger>
      <SelectContent>
        {options.map((o) => (
          <SelectItem key={o.value} value={o.value} data-testid={`${testid}-option-${o.value.replace(/[^a-zA-Z0-9]+/g, "-").toLowerCase()}`}>
            {o.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
