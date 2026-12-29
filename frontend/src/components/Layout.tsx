import { useEffect } from "react";
import { Link, Outlet, useLocation, useMatch } from "react-router";

import { useThemeSync } from "../api/theme";
import { FEATURES } from "./features";
import { Icon, type IconName } from "./icons";
import { RepositorySwitcher } from "./RepositorySwitcher";
import { ThemeSwitch } from "./ThemeSwitch";

const LINKS: [string, string, IconName][] = [
  ["/", "Home", "home"],
  ["/dashboard", "Dashboard", "dashboard"],
  ...FEATURES.map((f): [string, string, IconName] => [`/${f.path}`, f.label, f.icon]),
  ["/settings", "Settings", "settings"],
];

export function Layout() {
  useThemeSync();
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  const match = useMatch("/repositories/:repositoryId/:section?")?.params;
  // A repository page highlights the sidebar entry of the feature it shows.
  const active = match ? `/${match.section ?? "dashboard"}` : pathname;

  return (
    <div className="min-h-screen md:flex">
      <aside className="border-b border-line bg-surface/80 backdrop-blur md:sticky md:top-0 md:flex md:h-screen md:w-60 md:shrink-0 md:flex-col md:border-r md:border-b-0">
        <div className="flex items-center gap-2.5 px-5 py-4 text-lg font-semibold text-ink">
          <span className="grid size-8 place-items-center rounded-lg bg-linear-to-br from-emerald-400 to-indigo-500 font-mono text-sm text-white">
            {"</>"}
          </span>
          <span>
            CodeMind <span className="gradient-text">AI</span>
          </span>
        </div>
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col">
          {LINKS.map(([to, label, icon]) => (
            <Link
              key={to}
              to={to}
              aria-current={active === to ? "page" : undefined}
              className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm whitespace-nowrap transition ${
                active === to
                  ? "bg-accent/12 font-medium text-accent"
                  : "text-muted hover:bg-raised hover:text-ink"
              }`}
            >
              <Icon name={icon} />
              {label}
            </Link>
          ))}
        </nav>
        <div className="px-3 pb-3 md:mt-auto">
          <ThemeSwitch />
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <main className="flex-1 px-5 py-8 md:px-10">
          {match?.repositoryId && (
            <RepositorySwitcher id={match.repositoryId} section={match.section ?? ""} />
          )}
          <Outlet />
        </main>
        <footer className="border-t border-line px-5 py-5 text-center text-sm text-muted">
          Developed by <span className="font-semibold text-ink">Aman Kumar Pandit</span>
        </footer>
      </div>
    </div>
  );
}
