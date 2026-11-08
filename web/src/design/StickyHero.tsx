import clsx from "clsx";
import { useEffect, useRef, type ReactNode } from "react";

/**
 * A hero that the next sheet slides over as the page scrolls. If the hero is taller than the screen,
 * it only pins once its bottom is in view, so nothing in it can be hidden before it has been seen.
 */
export function StickyHero({ children, className }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLElement>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const place = () => {
      element.style.top = `${Math.min(0, window.innerHeight - element.offsetHeight)}px`;
    };
    const observer = new ResizeObserver(place);
    observer.observe(element);
    window.addEventListener("resize", place);
    place();
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", place);
    };
  }, []);

  return (
    <section ref={ref} className={clsx("sticky-hero", className)}>
      {children}
    </section>
  );
}
