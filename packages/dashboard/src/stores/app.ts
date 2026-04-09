import { create } from "zustand";

type Theme = "dark" | "light";

interface AppState {
  sidebarOpen: boolean;
  toggleSidebar: () => void;
  theme: Theme;
  toggleTheme: () => void;
}

const stored = (typeof localStorage !== "undefined" && localStorage.getItem("synapse-theme")) as Theme | null;
const initial: Theme = stored === "light" ? "light" : "dark";

// Apply immediately so there's no flash
if (typeof document !== "undefined") {
  document.documentElement.setAttribute("data-theme", initial);
}

export const useAppStore = create<AppState>((set) => ({
  sidebarOpen: true,
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  theme: initial,
  toggleTheme: () =>
    set((s) => {
      const next = s.theme === "dark" ? "light" : "dark";
      localStorage.setItem("synapse-theme", next);
      document.documentElement.setAttribute("data-theme", next);
      return { theme: next };
    }),
}));
