export interface Filter {
  key: string;
  label: string;
  type: "text" | "select";
  options?: { label: string; value: string }[];
}

interface FilterBarProps {
  filters: Filter[];
  values: Record<string, string>;
  onChange: (key: string, value: string) => void;
}

export function FilterBar({ filters, values, onChange }: FilterBarProps) {
  return (
    <div className="flex flex-wrap items-center gap-3 mb-5">
      {filters.map((filter) => (
        <div key={filter.key} className="flex items-center gap-2">
          <label className="text-[11px] font-semibold uppercase tracking-wider text-text-muted">{filter.label}</label>
          {filter.type === "select" ? (
            <select
              value={values[filter.key] ?? ""}
              onChange={(e) => onChange(filter.key, e.target.value)}
              className="rounded-lg border border-border bg-surface px-3 py-1.5 text-sm text-text-primary outline-none transition-colors focus:border-accent-muted focus:ring-1 focus:ring-accent-dim"
            >
              <option value="">All</option>
              {filter.options?.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          ) : (
            <input
              type="text"
              value={values[filter.key] ?? ""}
              onChange={(e) => onChange(filter.key, e.target.value)}
              placeholder={`Filter...`}
              className="rounded-lg border border-border bg-surface px-3 py-1.5 text-sm text-text-primary outline-none placeholder:text-text-muted transition-colors focus:border-accent-muted focus:ring-1 focus:ring-accent-dim"
            />
          )}
        </div>
      ))}
    </div>
  );
}
