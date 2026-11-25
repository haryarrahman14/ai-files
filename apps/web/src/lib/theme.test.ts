// Light/dark theme: lives on <html data-theme>, follows the system at first, then remembers the user's choice.
import { beforeEach, expect, it, vi } from "vite-plus/test";
import { initTheme, toggleTheme } from "./theme";

const theme = () => document.documentElement.dataset.theme;
const systemIsDark = (dark: boolean) => vi.stubGlobal("matchMedia", () => ({ matches: dark }));

beforeEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
  systemIsDark(false);
});

it("follows the system when nothing is saved", () => {
  initTheme();
  expect(theme()).toBe("light");
  systemIsDark(true);
  initTheme();
  expect(theme()).toBe("dark");
});

it("toggle flips the theme and remembers it", () => {
  initTheme();
  toggleTheme();
  expect(theme()).toBe("dark");
  expect(localStorage.getItem("theme")).toBe("dark");
  toggleTheme();
  expect(theme()).toBe("light");
  expect(localStorage.getItem("theme")).toBe("light");
});

it("a saved choice wins over the system", () => {
  localStorage.setItem("theme", "light");
  systemIsDark(true);
  initTheme();
  expect(theme()).toBe("light");
});

it("ignores a saved value that is not a theme", () => {
  localStorage.setItem("theme", '"><script>alert(1)</script>');
  systemIsDark(true);
  initTheme();
  expect(theme()).toBe("dark");
});
