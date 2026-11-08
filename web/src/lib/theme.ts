export type Theme = "dark" | "light";

const STORAGE_KEY = "formvision.theme";

export const currentTheme = (): Theme => (document.documentElement.dataset.theme === "light" ? "light" : "dark");

function apply(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", getComputedStyle(document.documentElement).getPropertyValue("--ground").trim());
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // Private windows can block storage. The theme still applies for this visit.
  }
}

/** Dark and light are the negative and positive of the same print, so flipping wipes from the button. */
export function flipTheme(originX: number, originY: number): Theme {
  const next: Theme = currentTheme() === "dark" ? "light" : "dark";
  const root = document.documentElement;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!document.startViewTransition || reduced) {
    apply(next);
    return next;
  }
  root.classList.add("theme-flipping");
  const transition = document.startViewTransition(() => apply(next));
  transition.ready
    .then(() => {
      const radius = Math.hypot(Math.max(originX, innerWidth - originX), Math.max(originY, innerHeight - originY));
      root.animate(
        { clipPath: [`circle(0px at ${originX}px ${originY}px)`, `circle(${radius}px at ${originX}px ${originY}px)`] },
        { duration: 620, easing: "cubic-bezier(0.16, 1, 0.3, 1)", pseudoElement: "::view-transition-new(root)" },
      );
    })
    .catch(() => undefined);
  transition.finished.finally(() => root.classList.remove("theme-flipping"));
  return next;
}
