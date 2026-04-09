import { useState } from "react";
import { useAlerts, useAlertEvents } from "../api/hooks";
import type { AlertRule, AlertEvent } from "../api/types";
import { StatusBadge } from "../components/StatusBadge";
import clsx from "clsx";

export function Alerts() {
  const { data, isLoading } = useAlerts();
  const rules = data?.rules ?? [];
  const [selectedRuleId, setSelectedRuleId] = useState<string | null>(null);
  const [enabledOverrides, setEnabledOverrides] = useState<Record<string, boolean>>({});

  const selectedRule = rules.find((r) => r.id === selectedRuleId) ?? null;

  function toggleEnabled(ruleId: string, current: boolean) {
    setEnabledOverrides((prev) => ({ ...prev, [ruleId]: !current }));
  }

  function isEnabled(rule: AlertRule): boolean {
    return enabledOverrides[rule.id] ?? rule.enabled;
  }

  return (
    <div>
      <h2 className="text-2xl font-bold tracking-tight mb-8">Alerts</h2>

      <section className="rounded-xl border border-border bg-surface mb-6">
        <div className="px-5 py-4 border-b border-border">
          <h3 className="text-sm font-semibold tracking-tight text-text-primary">Alert Rules</h3>
        </div>

        {isLoading ? (
          <div className="p-12 text-center text-text-muted text-sm">Loading alert rules...</div>
        ) : rules.length === 0 ? (
          <div className="p-12 text-center text-text-muted text-sm">No alert rules configured</div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left border-b border-border">
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Name</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Signal</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Mode</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Enabled</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Created</th>
              </tr>
            </thead>
            <tbody>
              {rules.map((rule) => {
                const enabled = isEnabled(rule);
                const isSelected = selectedRuleId === rule.id;
                return (
                  <tr
                    key={rule.id}
                    onClick={() => setSelectedRuleId(isSelected ? null : rule.id)}
                    className={clsx(
                      "border-b border-border/50 cursor-pointer transition-colors",
                      isSelected ? "bg-elevated" : "hover:bg-hover",
                    )}
                  >
                    <td className="px-4 py-3 font-mono text-xs text-text-primary">{rule.name}</td>
                    <td className="px-4 py-3 text-text-secondary text-xs">{rule.signal_name}</td>
                    <td className="px-4 py-3"><ModeBadge mode={rule.mode} /></td>
                    <td className="px-4 py-3">
                      <button
                        onClick={(e) => { e.stopPropagation(); toggleEnabled(rule.id, enabled); }}
                        className={clsx(
                          "relative inline-flex h-5 w-9 items-center rounded-full transition-colors",
                          enabled ? "bg-accent" : "bg-elevated",
                        )}
                      >
                        <span className={clsx(
                          "inline-block h-3.5 w-3.5 rounded-full bg-white transition-transform shadow-sm",
                          enabled ? "translate-x-4.5" : "translate-x-1",
                        )} />
                      </button>
                    </td>
                    <td className="px-4 py-3 text-text-muted text-xs">{new Date(rule.created_at).toLocaleDateString()}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </section>

      {selectedRule && <AlertEventsPanel rule={selectedRule} />}
    </div>
  );
}

function ModeBadge({ mode }: { mode: string }) {
  const colors: Record<string, string> = {
    threshold: "bg-violet-500/10 text-violet-400 ring-violet-500/20",
    match: "bg-cyan-500/10 text-cyan-400 ring-cyan-500/20",
  };
  return (
    <span className={clsx("inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium ring-1 ring-inset", colors[mode] ?? "bg-slate-500/10 text-slate-400 ring-slate-500/20")}>
      {mode}
    </span>
  );
}

function AlertEventsPanel({ rule }: { rule: AlertRule }) {
  const { data, isLoading } = useAlertEvents(rule.id);
  const events = data?.events ?? [];

  return (
    <section className="rounded-xl border border-border bg-surface">
      <div className="px-5 py-4 border-b border-border">
        <h3 className="text-sm font-semibold tracking-tight text-text-primary">
          Events for <span className="font-mono text-text-secondary">{rule.name}</span>
        </h3>
      </div>

      {isLoading ? (
        <div className="p-12 text-center text-text-muted text-sm">Loading events...</div>
      ) : events.length === 0 ? (
        <div className="p-12 text-center text-text-muted text-sm">No events for this rule</div>
      ) : (
        <ul className="divide-y divide-border/50">
          {events.map((event) => (
            <AlertEventRow key={event.id} event={event} />
          ))}
        </ul>
      )}
    </section>
  );
}

function AlertEventRow({ event }: { event: AlertEvent }) {
  const dataPreview = Object.keys(event.data).length > 0
    ? JSON.stringify(event.data, null, 2).slice(0, 200)
    : null;

  return (
    <li className="px-5 py-4 flex flex-col gap-2">
      <div className="flex items-center gap-4 text-sm">
        <span className="text-text-muted text-xs">{new Date(event.triggered_at).toLocaleString()}</span>
        <span className="text-text-secondary text-xs">
          {event.matched_run_ids.length} matched run{event.matched_run_ids.length !== 1 ? "s" : ""}
        </span>
        <StatusBadge status={event.notification_status} />
      </div>
      {dataPreview && (
        <pre className="text-xs text-text-muted bg-base rounded-lg p-3 overflow-x-auto font-mono border border-border">
          {dataPreview}
        </pre>
      )}
    </li>
  );
}
