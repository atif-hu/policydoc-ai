import { useTheme } from "../hooks/useTheme";

const OPTIONS = [
  { value: "system", label: "System", icon: "◐" },
  { value: "light", label: "Light", icon: "☀" },
  { value: "dark", label: "Dark", icon: "☾" },
];

export default function ThemeToggle() {
  const { theme, setTheme } = useTheme();

  return (
    <div className="theme-toggle" role="group" aria-label="Color theme">
      {OPTIONS.map(({ value, label, icon }) => (
        <button
          key={value}
          type="button"
          className={`theme-toggle-btn ${theme === value ? "active" : ""}`}
          onClick={() => setTheme(value)}
          aria-pressed={theme === value}
          title={`${label} theme`}
        >
          <span className="theme-toggle-icon" aria-hidden="true">
            {icon}
          </span>
          <span className="theme-toggle-label">{label}</span>
        </button>
      ))}
    </div>
  );
}
