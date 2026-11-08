import clsx from "clsx";
import type { ReactNode } from "react";

import { ApiFailure } from "@/api/client";

/** Loading looks like a print still developing, rather than a grey skeleton. */
export function Developing({ lines = 3, className, label = "Loading" }: { lines?: number; className?: string; label?: string }) {
  return (
    <div role="status" aria-label={label} className={clsx("flex flex-col gap-3", className)}>
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="developing block h-4" style={{ width: `${88 - i * 17}%`, animationDelay: `${i * 120}ms` }} />
      ))}
    </div>
  );
}

export function FullScreenLoading() {
  return (
    <div className="gutter flex min-h-dvh items-end pb-28">
      <Developing lines={3} className="w-full max-w-xl" />
    </div>
  );
}

/** Errors say what happened and what to do next. */
export function ErrorPanel({ error, onRetry, className }: { error: unknown; onRetry?: () => void; className?: string }) {
  const message = error instanceof ApiFailure ? error.message : "Something went wrong on this page. Reload to try again.";
  return (
    <div role="alert" className={clsx("measure", className)}>
      <p className="subtitle mb-1">This couldn't load</p>
      <p className="muted mb-4">{message}</p>
      {onRetry && (
        <button type="button" className="btn btn-quiet btn-small" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

/** Empty screens are an invitation to act. */
export function Empty({ title, children, action, className }: { title: string; children?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={clsx("measure", className)}>
      <p className="title mb-2">{title}</p>
      {children && <p className="muted mb-5">{children}</p>}
      {action}
    </div>
  );
}
