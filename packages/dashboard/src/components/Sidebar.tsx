import { NavLink } from "react-router-dom";
import clsx from "clsx";
import { useAppStore } from "../stores/app";

const NAV = [
  {
    path: "/",
    label: "Overview",
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <rect x="1.5" y="1.5" width="5" height="5" rx="1" />
        <rect x="9.5" y="1.5" width="5" height="5" rx="1" />
        <rect x="1.5" y="9.5" width="5" height="5" rx="1" />
        <rect x="9.5" y="9.5" width="5" height="5" rx="1" />
      </svg>
    ),
  },
  {
    path: "/runs",
    label: "Runs",
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <polygon points="5,2.5 13,8 5,13.5" />
      </svg>
    ),
  },
  {
    path: "/signals",
    label: "Signals",
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <polyline points="1,8 4,8 6,3 8,13 10,6 12,8 15,8" />
      </svg>
    ),
  },
  {
    path: "/search",
    label: "Search",
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="7" cy="7" r="4.5" />
        <line x1="10.5" y1="10.5" x2="14" y2="14" />
      </svg>
    ),
  },
  {
    path: "/experiments",
    label: "Experiments",
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M6 1.5h4M6 1.5v5l-4 7.5h12l-4-7.5V1.5" />
      </svg>
    ),
  },
  {
    path: "/alerts",
    label: "Alerts",
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M8 1.5C5.5 1.5 3.5 4 3.5 7v2.5L2 11.5h12l-1.5-2V7c0-3-2-5.5-4.5-5.5z" />
        <path d="M6.5 12.5a1.5 1.5 0 003 0" />
      </svg>
    ),
  },
  {
    path: "/jobs",
    label: "Jobs",
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="4" width="12" height="8" rx="1.5" />
        <line x1="5" y1="4" x2="5" y2="12" />
        <line x1="11" y1="4" x2="11" y2="12" />
        <line x1="2" y1="8" x2="14" y2="8" />
      </svg>
    ),
  },
];

export function Sidebar() {
  const { theme, toggleTheme } = useAppStore();

  return (
    <aside className="w-[220px] shrink-0 bg-surface border-r border-border flex flex-col">
      {/* Logo */}
      <div className="px-5 pt-5 pb-4">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-cyan-400 to-blue-600 flex items-center justify-center">
            <span className="text-white text-xs font-bold tracking-tight">S</span>
          </div>
          <div>
            <h1 className="text-sm font-semibold text-text-primary tracking-tight leading-none">Synapse</h1>
            <span className="text-[10px] text-text-muted leading-none">Agent Monitoring</span>
          </div>
        </div>
      </div>

      {/* Divider */}
      <div className="mx-4 border-t border-border" />

      {/* Nav */}
      <nav className="flex-1 px-3 py-3 space-y-0.5">
        {NAV.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === "/"}
            className={({ isActive }) =>
              clsx(
                "group flex items-center gap-2.5 px-2.5 py-[7px] rounded-lg text-[13px] font-medium transition-all duration-150",
                isActive
                  ? "bg-accent-dim text-accent"
                  : "text-text-secondary hover:text-text-primary hover:bg-hover",
              )
            }
          >
            <span className="w-4 h-4 shrink-0 opacity-70 group-hover:opacity-100 transition-opacity">{item.icon}</span>
            {item.label}
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="px-3 py-3 border-t border-border space-y-2">
        <button
          onClick={toggleTheme}
          className="flex items-center gap-2.5 w-full px-2.5 py-[7px] rounded-lg text-[13px] font-medium text-text-secondary hover:text-text-primary hover:bg-hover transition-all duration-150"
        >
          {theme === "dark" ? (
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="opacity-70">
              <circle cx="8" cy="8" r="3.5" />
              <line x1="8" y1="1" x2="8" y2="2.5" />
              <line x1="8" y1="13.5" x2="8" y2="15" />
              <line x1="1" y1="8" x2="2.5" y2="8" />
              <line x1="13.5" y1="8" x2="15" y2="8" />
              <line x1="3.05" y1="3.05" x2="4.1" y2="4.1" />
              <line x1="11.9" y1="11.9" x2="12.95" y2="12.95" />
              <line x1="3.05" y1="12.95" x2="4.1" y2="11.9" />
              <line x1="11.9" y1="4.1" x2="12.95" y2="3.05" />
            </svg>
          ) : (
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="opacity-70">
              <path d="M14 9.5A6.5 6.5 0 016.5 2 6.5 6.5 0 1014 9.5z" />
            </svg>
          )}
          {theme === "dark" ? "Light mode" : "Dark mode"}
        </button>
        <div className="px-2.5">
          <span className="text-[10px] text-text-muted">Synapse v0.1.0</span>
        </div>
      </div>
    </aside>
  );
}
