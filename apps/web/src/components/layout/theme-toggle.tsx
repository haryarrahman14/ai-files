import { Moon, Sun } from "lucide-react";
import { toggleTheme } from "@/lib/theme";

// Flip the theme in one step. Colour transitions are off while the new colours are applied: with them on, every
// nested element restarted its own fade and the text in the rooms list flickered.
function switchTheme() {
  const root = document.documentElement;
  root.classList.add("switching");
  toggleTheme();
  void root.offsetHeight; // apply the new colours now, while transitions are still off
  root.classList.remove("switching");
}

export function ThemeToggle({ className }: { className?: string }) {
  return (
    <button className={className} aria-label="Toggle light or dark mode" onClick={switchTheme}>
      <Moon className="icon dark:hidden" />
      <Sun className="icon hidden dark:block" />
    </button>
  );
}
