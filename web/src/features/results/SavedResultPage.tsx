import { useMemo } from "react";
import { Link, useParams } from "react-router";

import { ApiFailure } from "@/api/client";
import { useSavedAnalysis } from "@/api/hooks";
import { Headline } from "@/design/Headline";
import { Developing, ErrorPanel } from "@/design/States";
import { useMe } from "@/lib/activeProfile";
import { seconds } from "@/lib/format";

import { CheckSummaryStrip, Limits, OtherChecks, TopFindings } from "./Findings";
import { resultHeadline } from "./summary";

/** A form check from history. The video is gone by design, and the measurements remain. */
export function Component() {
  const { analysisId = "" } = useParams();
  const me = useMe();
  const query = useSavedAnalysis(me.id, Number(analysisId));
  const headline = useMemo(() => (query.data && query.data.status === "ok" ? resultHeadline(query.data) : null), [query.data]);

  if (query.isPending) {
    return (
      <div className="gutter pb-32 pt-28">
        <Developing lines={4} className="max-w-xl" />
      </div>
    );
  }
  if (query.error) {
    const gone = query.error instanceof ApiFailure && query.error.status === 404;
    return (
      <div className="gutter pb-32 pt-28">
        {gone ? (
          <>
            <Headline size="l" lines={["That check", "isn't in your history."]} className="mb-6" />
            <Link to="/history" viewTransition className="btn btn-primary">
              See my history
            </Link>
          </>
        ) : (
          <ErrorPanel error={query.error} onRetry={() => query.refetch()} />
        )}
      </div>
    );
  }

  const result = query.data;
  const reps = result.reps ?? [];
  return (
    <div className="gutter flex flex-col gap-14 pb-[calc(var(--dock-space)+2rem)] pt-24">
      <div className="grid items-start gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:gap-20">
      <div className="flex min-w-0 flex-col gap-10">
      <div>
        <Link to="/history" viewTransition className="link subtitle tap">
          Back to history
        </Link>
        <p className="muted mb-2 mt-6">Your {result.exercise_name.toLowerCase()}</p>
        <Headline size="m" lines={headline ? headline.lines : ["We couldn't", "assess this clip."]} className="mb-4" />
        {headline && <p className="measure muted mb-4">{headline.detail}</p>}
        <CheckSummaryStrip result={result} />
        <p className="measure mt-5 rounded-xl border-[1.5px] border-line p-4">The video was deleted as promised, so there's no replay. These are the measurements saved from it.</p>
      </div>

      {(result.reasons ?? []).length > 0 && (
        <ul className="measure flex flex-col gap-2">
          {(result.reasons ?? []).map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}

      {reps.length > 0 && (
        <section aria-labelledby="saved-reps">
          <h2 id="saved-reps" className="title mb-4">
            Your reps
          </h2>
          <div className="flex items-end gap-1.5 overflow-x-auto pb-2">
            {reps.map((rep) => {
              const range = rep.range_of_motion_deg;
              return (
                <div key={rep.index} className="w-14 shrink-0 text-center">
                  {range != null ? (
                    <span className="mx-auto block w-[18px] rounded-t-[4px] bg-ink" style={{ height: Math.max(8, (range / 180) * 96) }} role="img" aria-label={`Rep ${rep.index}: range of motion ${Math.round(range)} degrees`} />
                  ) : (
                    <span className="hatch mx-auto block h-12 w-[18px] rounded-t-[4px] border border-line" role="img" aria-label={`Rep ${rep.index}: range of motion not measured from this angle`} />
                  )}
                  <span className="num mt-2 block text-[0.95rem] font-[650]">{range != null ? `${Math.round(range)}°` : "n/a"}</span>
                  <span className="faint block text-[0.82rem]">{seconds(rep.duration_s)}</span>
                </div>
              );
            })}
          </div>
        </section>
      )}

      </div>
      <div className="min-w-0 lg:pt-14">
        <TopFindings result={result} />
        <div className="mt-8">
          <OtherChecks result={result} stacked />
        </div>
      </div>
      </div>
      <Limits result={result} />
    </div>
  );
}
