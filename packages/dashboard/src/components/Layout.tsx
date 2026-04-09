import { Outlet, useLocation } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { useSSE } from "../api/sse";

export function Layout() {
  useSSE();
  const location = useLocation();

  return (
    <div className="noise flex h-screen bg-base text-text-primary">
      <Sidebar />
      <main className="flex-1 overflow-auto">
        <div key={location.pathname} className="animate-page p-8">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
