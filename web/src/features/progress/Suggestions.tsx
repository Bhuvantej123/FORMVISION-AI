import clsx from "clsx";
import { useState, type ReactNode } from "react";

import { ApiFailure } from "@/api/client";
import { useAcceptProgression, useProgression } from "@/api/hooks";
import type { Recommendation } from "@/api/types";
import { Developing, ErrorPanel } from "@/design/States";
import { StatusShape } from "@/design/StatusMark";
import { useToast } from "@/lib/toast";

const IMPORTANCE: Record<Recommendation["action"], number> = { step_back: 0, progress_variation: 1, increase_target: 2, hold: 3, not_enough_data: 4 };

export function SuggestionRow({ item, profileId, stacked }: { item: Recommendation; profileId: number; stacked?: boolean }) {
  const accept = useAcceptProgression(profileId);
  const toast = useToast();
  const warning = item.action === "step_back" || item.consult_doctor;
  return (
    <li className={clsx("flex flex-col gap-3 border-b border-line py-5 first:pt-0 last:border-0", !stacked && "sm:flex-row sm:items-center sm:justify-between sm:gap-8")}>
      <div className="min-w-0">
        <p className="subtitle flex items-center gap-2">
          {warning && <StatusShape status="possible_issue" size={14} />}
          {item.exercise_name}
        </p>
        <p className={clsx("measure mt-1", !warning && "muted")}>{item.message}</p>
      </div>
      {item.next_exercise_id && item.next_exercise_name && (
        <div className="shrink-0">
          <button
            type="button"
            className="btn btn-quiet btn-small max-w-full whitespace-normal"
            disabled={accept.isPending}
            onClick={() =>
              accept.mutate(
                { exercise_id: item.exercise_id, next_exercise_id: item.next_exercise_id! },
                {
                  onSuccess: () => toast(`Your plan now uses ${item.next_exercise_name}`),
                  onError: (error) => toast(error instanceof ApiFailure ? error.message : "That change couldn't be made."),
                },
              )
            }
          >
            Switch to {item.next_exercise_name}
          </button>
        </div>
      )}
    </li>
  );
}

/** Suggestions from the backend's rules, most important first. They are only ever applied by the person. */
export function Suggestions({ profileId, limit, emptyText, emptyAction, stacked }: { profileId: number; limit?: number; emptyText: string; emptyAction?: ReactNode; stacked?: boolean }) {
  const query = useProgression(profileId);
  const [showAll, setShowAll] = useState(false);
  if (query.isPending) return <Developing lines={2} />;
  if (query.error) {
    if (query.error instanceof ApiFailure && query.error.code === "plan_not_found") return <p className="muted measure">Build a plan first, and suggestions will follow.</p>;
    return <ErrorPanel error={query.error} onRetry={() => query.refetch()} />;
  }
  const actionable = query.data
    .filter((item) => item.action === "step_back" || item.action === "progress_variation" || item.action === "increase_target" || (item.action === "hold" && (item.sessions_used > 0 || item.consult_doctor)))
    .sort((a, b) => IMPORTANCE[a.action] - IMPORTANCE[b.action]);
  if (actionable.length === 0) {
    return (
      <>
        <p className="muted measure">{emptyText}</p>
        {emptyAction}
      </>
    );
  }
  const hidden = limit && !showAll ? actionable.length - limit : 0;
  return (
    <>
      <ul>
        {(hidden > 0 ? actionable.slice(0, limit) : actionable).map((item) => (
          <SuggestionRow key={item.exercise_id} item={item} profileId={profileId} stacked={stacked} />
        ))}
      </ul>
      {hidden > 0 && (
        <button type="button" className="link subtitle tap mt-2" onClick={() => setShowAll(true)}>
          Show {hidden} more
        </button>
      )}
    </>
  );
}
