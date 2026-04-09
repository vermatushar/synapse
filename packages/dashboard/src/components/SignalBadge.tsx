import clsx from "clsx";

const SENTIMENT_STYLES: Record<string, string> = {
  POSITIVE: "bg-emerald-500/10 text-emerald-400 ring-emerald-500/20",
  NEGATIVE: "bg-red-500/10 text-red-400 ring-red-500/20",
  NEUTRAL: "bg-amber-500/10 text-amber-400 ring-amber-500/20",
};

export function SignalBadge({ sentiment }: { sentiment: string | null }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium ring-1 ring-inset",
        SENTIMENT_STYLES[sentiment ?? ""] ?? "bg-slate-500/10 text-slate-400 ring-slate-500/20",
      )}
    >
      {sentiment ?? "unknown"}
    </span>
  );
}
