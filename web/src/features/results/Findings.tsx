import clsx from "clsx";
import { Crosshair } from "lucide-react";

import { useCatalog } from "@/api/hooks";
import type { AnalysisResult, CheckResult } from "@/api/types";
import { CheckStrip, StatusLabel, StatusShape } from "@/design/StatusMark";

import { seriesForCheck } from "./replay/readouts";
import { useOptionalReplay } from "./replay/ReplayContext";

function Finding({ check }: { check: CheckResult }) {
  const replay = useOptionalReplay();
  const canShow = replay && check.evidence_ms != null;
  return (
    <article className="flex flex-col gap-1.5 border-t border-line py-5 first:border-t-0 first:pt-0">
      <StatusLabel status={check.status} />
      <h3 className="title">{check.title}</h3>
      <p className="measure">{check.message}</p>
      {check.cue && (
        <p className="measure mt-1">
          <strong className="font-[650]">Try this: </strong>
          {check.cue}
        </p>
      )}
      <p className="measure muted text-[0.94rem] leading-snug">{check.why}</p>
      {canShow && (
        <div className="mt-2">
          <button
            type="button"
            className="btn btn-quiet btn-small"
            onClick={() => {
              replay.seekMs(check.evidence_ms!, { pause: true });
              replay.emphasise(seriesForCheck(check.id) ?? null);
              document.querySelector("[data-replay-stage]")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
            }}
          >
            <Crosshair size={16} aria-hidden="true" />
            Show me
          </button>
        </div>
      )}
    </article>
  );
}

/** What to work on, in the order the backend ranked them. */
export function TopFindings({ result }: { result: AnalysisResult }) {
  const checks = result.checks ?? [];
  const ranked = (result.top_feedback ?? []).map((id) => checks.find((check) => check.id === id)).filter((check): check is CheckResult => !!check);
  if (ranked.length === 0) return null;
  return (
    <section aria-label="What to work on">
      {ranked.map((check) => (
        <Finding key={check.id} check={check} />
      ))}
    </section>
  );
}

export function CheckSummaryStrip({ result, className }: { result: AnalysisResult; className?: string }) {
  const statuses = (result.checks ?? []).map((check) => check.status);
  return statuses.length > 0 ? <CheckStrip statuses={statuses} className={className} /> : null;
}

/** Checks that passed, and those that could not run. Hatching always means no data. */
export function OtherChecks({ result, stacked = false }: { result: AnalysisResult; stacked?: boolean }) {
  const checks = result.checks ?? [];
  const ranked = new Set(result.top_feedback ?? []);
  const good = checks.filter((check) => check.status === "good");
  const missing = checks.filter((check) => check.status === "could_not_assess");
  const remaining = checks.filter((check) => (check.status === "possible_issue" || check.status === "borderline") && !ranked.has(check.id));

  return (
    <div className={stacked ? "flex flex-col gap-10" : "grid gap-12 lg:grid-cols-2 lg:gap-16"}>
      {(good.length > 0 || remaining.length > 0) && (
        <section aria-labelledby="went-well">
          <h2 id="went-well" className="title mb-5">
            What went well
          </h2>
          {good.length === 0 && <p className="muted">None of the checks that ran came back clear this time.</p>}
          <ul className="flex flex-col gap-4">
            {[...remaining, ...good].map((check) => (
              <li key={check.id} className="flex gap-3">
                <StatusShape status={check.status} className="mt-1" />
                <div>
                  <p className="subtitle">{check.title}</p>
                  <p className="muted measure text-[0.95rem] leading-snug">{check.message}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
      {missing.length > 0 && (
        <section aria-labelledby="not-checked">
          <h2 id="not-checked" className="title mb-5">
            What couldn't be checked
          </h2>
          <ul className="flex flex-col gap-4">
            {missing.map((check) => (
              <li key={check.id} className="flex gap-3">
                <StatusShape status={check.status} className="mt-1" />
                <div>
                  <p className="subtitle">{check.title}</p>
                  <p className="muted measure text-[0.95rem] leading-snug">{check.message}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

const COUNT_TEXT: Record<string, string> = {
  high: "Two separate counting methods agreed on the count.",
  medium: "Two counting methods differed by one, so the count could be one out.",
  low: "Two counting methods disagreed, so treat the count as approximate.",
};

/** How far to trust this result. Stated plainly, using the backend's own quality numbers. */
export function Limits({ result, className }: { result: AnalysisResult; className?: string }) {
  const catalog = useCatalog();
  const quality = result.quality;
  return (
    <div className={clsx(className)}>
      <div className="grid gap-x-16 gap-y-10 lg:grid-cols-2">
        <section aria-labelledby="how-sure">
        <h2 id="how-sure" className="title mb-5">
          How sure is this?
        </h2>
        <ul className="measure flex flex-col gap-3">
          {result.rep_count != null && result.rep_count > 0 && result.rep_count_confidence && <li>{COUNT_TEXT[result.rep_count_confidence]}</li>}
          {result.media_type === "video" && (
            <li>
              The pose model tracked you in <span className="num font-[680]">{Math.round(quality.tracked_share * 100)}%</span> of frames.
            </li>
          )}
          <li>
            On average it rated each joint's visibility <span className="num font-[680]">{quality.mean_visibility.toFixed(2)}</span> out of 1. Body parts it couldn't see clearly are dashed in the replay.
          </li>
          {result.view.kind === "side" && <li>Joint angles are measured on the picture. A slightly turned camera changes them by a few degrees.</li>}
          {result.view.kind === "oblique" && <li>This camera angle distorts joint angles, so angle checks didn't run. Reps and timing are still counted.</li>}
          {result.thresholds_status === "provisional" && <li>The limits behind these checks are still being tuned on real clips. Treat a result as a prompt to look closer, not a verdict.</li>}
        </ul>
        </section>
        <section aria-labelledby="camera-limits">
          <h2 id="camera-limits" className="title mb-5">
            What a camera can't judge
          </h2>
          <ul className="muted measure flex flex-col gap-1">
            {(catalog.data?.not_measurable ?? []).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      </div>
      <p className="faint measure mt-8 text-[0.92rem] leading-snug">{result.disclaimer}</p>
    </div>
  );
}
