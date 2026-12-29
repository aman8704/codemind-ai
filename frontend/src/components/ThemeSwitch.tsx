import { setTheme, useTheme, type Theme } from "../api/theme";
import { Icon, type IconName } from "./icons";

const OPTIONS: [Theme, string, IconName][] = [
  ["light", "Light", "sun"],
  ["dark", "Night", "moon"],
  ["system", "System", "monitor"],
];

export function ThemeSwitch() {
  const theme = useTheme();
  return (
    <div
      role="group"
      aria-label="Theme"
      className="flex gap-1 rounded-lg border border-line bg-surface p-1"
    >
      {OPTIONS.map(([value, label, icon]) => (
        <button
          key={value}
          type="button"
          aria-pressed={theme === value}
          title={`${label} theme`}
          onClick={() => setTheme(value)}
          className={`flex flex-1 items-center justify-center gap-1 rounded-md px-2 py-1 text-xs transition ${
            theme === value ? "bg-raised font-medium text-ink" : "text-muted hover:text-ink"
          }`}
        >
          <Icon name={icon} className="size-3.5" />
          {label}
        </button>
      ))}
    </div>
  );
}
