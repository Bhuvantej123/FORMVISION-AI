import clsx from "clsx";
import { useEffect, useRef, type CSSProperties } from "react";

interface HeadlineProps {
  /** Each entry is one line. Lines arrive in sequence as converging exposures. */
  lines: string[];
  size?: "xl" | "l" | "m";
  className?: string;
  /** Screen changes move keyboard and screen reader focus here. */
  autoFocus?: boolean;
}

export function Headline({ lines, size = "xl", className, autoFocus = true }: HeadlineProps) {
  const ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (autoFocus) ref.current?.focus({ preventScroll: true });
  }, [autoFocus]);
  return (
    <h1 ref={ref} tabIndex={-1} className={clsx({ xl: "display-xl", l: "display-l", m: "display-m" }[size], "outline-none", className)}>
      {lines.map((line, i) => (
        <span key={line + i} className="strobe-line" style={{ "--line": i } as CSSProperties}>
          {line}
        </span>
      ))}
    </h1>
  );
}
