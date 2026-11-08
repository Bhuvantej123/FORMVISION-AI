import clsx from "clsx";

import type { CheckStatus } from "@/api/types";
import { STATUS_TEXT } from "@/lib/format";

const COLOUR: Record<CheckStatus, string> = {
  good: "text-good",
  borderline: "text-borderline",
  possible_issue: "text-issue",
  could_not_assess: "text-na",
};

/** Each state has its own shape, so colour is never the only signal. */
export function StatusShape({ status, size = 18, className }: { status: CheckStatus; size?: number; className?: string }) {
  return (
    <svg viewBox="0 0 20 20" width={size} height={size} aria-hidden="true" className={clsx("shrink-0", COLOUR[status], className)}>
      {status === "good" && <circle cx="10" cy="10" r="8" fill="currentColor" />}
      {status === "borderline" && (
        <>
          <circle cx="10" cy="10" r="7.2" fill="none" stroke="currentColor" strokeWidth="1.6" />
          <path d="M10 2.8a7.2 7.2 0 0 1 0 14.4Z" fill="currentColor" />
        </>
      )}
      {status === "possible_issue" && <path d="M10 1 19 10 10 19 1 10Z" fill="currentColor" />}
      {status === "could_not_assess" && (
        <>
          <rect x="2.5" y="2.5" width="15" height="15" rx="2" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <path d="M3 12 12 3M3 17 17 3M8 17 17 8" stroke="currentColor" strokeWidth="1.3" />
        </>
      )}
    </svg>
  );
}

export function StatusLabel({ status, className }: { status: CheckStatus; className?: string }) {
  return (
    <span className={clsx("label inline-flex items-center gap-2 text-ink", className)}>
      <StatusShape status={status} size={16} />
      {STATUS_TEXT[status]}
    </span>
  );
}

const STRIP_FILL: Record<CheckStatus, string> = {
  good: "bg-good",
  borderline: "bg-borderline",
  possible_issue: "bg-issue",
  could_not_assess: "hatch",
};

/** One frame per check. A summary with no invented score: you can see the count of each state. */
export function CheckStrip({ statuses, className }: { statuses: CheckStatus[]; className?: string }) {
  const counts = statuses.reduce<Partial<Record<CheckStatus, number>>>((all, status) => ({ ...all, [status]: (all[status] ?? 0) + 1 }), {});
  const description = (Object.keys(counts) as CheckStatus[]).map((status) => `${counts[status]} ${STATUS_TEXT[status].toLowerCase()}`).join(", ");
  const order: CheckStatus[] = ["possible_issue", "borderline", "good", "could_not_assess"];
  const sorted = [...statuses].sort((a, b) => order.indexOf(a) - order.indexOf(b));
  return (
    <span role="img" aria-label={`Checks: ${description}`} className={clsx("inline-flex gap-1", className)}>
      {sorted.map((status, i) => (
        <span key={i} className={clsx("frame h-7 w-2.5", STRIP_FILL[status], status === "could_not_assess" && "border border-line")} />
      ))}
    </span>
  );
}
