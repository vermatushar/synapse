import clsx from "clsx";

const STATUS_STYLES: Record<string, string> = {
  success: "bg-emerald-500/10 text-emerald-400 ring-emerald-500/20",
  error: "bg-red-500/10 text-red-400 ring-red-500/20",
  running: "bg-cyan-500/10 text-cyan-400 ring-cyan-500/20",
  pending: "bg-amber-500/10 text-amber-400 ring-amber-500/20",
  cancelled: "bg-slate-500/10 text-slate-400 ring-slate-500/20",
  dead: "bg-red-500/10 text-red-400 ring-red-500/20",
  completed: "bg-emerald-500/10 text-emerald-400 ring-emerald-500/20",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-[11px] font-medium ring-1 ring-inset",
        STATUS_STYLES[status] ?? STATUS_STYLES.pending,
      )}
    >
      <span
        className={clsx(
          "w-1.5 h-1.5 rounded-full",
          status === "success" || status === "completed" ? "bg-emerald-400" :
          status === "error" || status === "dead" ? "bg-red-400" :
          status === "running" ? "bg-cyan-400" : "bg-amber-400",
        )}
      />
      {status}
    </span>
  );
}
