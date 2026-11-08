import { ArrowLeft } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiFailure } from "@/api/client";
import { useCatalog, useDeleteJob, useJob, useJobResult } from "@/api/hooks";
import type { AnalysisResult, JobOut } from "@/api/types";
import { ThemeToggle } from "@/app/Shell";
import { Headline } from "@/design/Headline";
import { Wordmark } from "@/design/MotionGlyph";
import { Developing, ErrorPanel, FullScreenLoading } from "@/design/States";
import { clockTime } from "@/lib/format";
import { useToast } from "@/lib/toast";

import { FilmingTips } from "../check/FilmingTips";

import { CheckSummaryStrip, Limits, OtherChecks, TopFindings } from "./Findings";
import { resultHeadline } from "./summary";
import { type Side } from "./replay/frames";
import { drawOverlay, readColours } from "./replay/overlay";
import { isSideView, photoValues, readoutsFor, statusBySeries } from "./replay/readouts";
import { rangeSentence, RepPlates } from "./replay/RepPlates";
import { ReplayProvider } from "./replay/ReplayContext";
import { Stage } from "./replay/Stage";
import { Timeline } from "./replay/Timeline";

function TheatreBar({ title }: { title: string }) {
  return (
    <header className="flex items-center justify-between gap-4 py-4 short:py-2">
      <div className="flex items-center gap-4">
        <Link to="/check" viewTransition aria-label="Back to check my form" className="grid size-11 place-items-center rounded-full border-[1.5px] border-line hover:border-line-strong">
          <ArrowLeft size={19} aria-hidden="true" />
        </Link>
        <Link to="/" viewTransition aria-label="FORMVISION, go to today" className="hidden rounded-md py-2 sm:block">
          <Wordmark />
        </Link>
        <span className="sr-only">{title}</span>
      </div>
      <ThemeToggle />
    </header>
  );
}

function ReplayExpiry({ job }: { job: JobOut }) {
  const remove = useDeleteJob();
  const toast = useToast();
  const navigate = useNavigate();
  return (
    <section aria-labelledby="your-video" className="measure">
      <h2 id="your-video" className="title mb-3">
        Your video
      </h2>
      <p className="muted mb-4">
        {job.expires_at ? `Your replay is deleted automatically at ${clockTime(job.expires_at)}. ` : ""}
        {job.analysis_id != null ? "The measurements stay in your history, but the video won't." : "Nothing from this check is saved, because no profile was attached to it."}
      </p>
      <button
        type="button"
        className="btn btn-quiet btn-small"
        disabled={remove.isPending}
        onClick={() =>
          remove.mutate(job.id, {
            onSuccess: () => {
              toast("Your video was deleted");
              navigate(job.analysis_id != null ? `/history/checks/${job.analysis_id}` : "/check", { replace: true, viewTransition: true });
            },
            onError: (error) => toast(error instanceof ApiFailure ? error.message : "The video couldn't be deleted. Please try again."),
          })
        }
      >
        Delete my video now
      </button>
    </section>
  );
}

function HoldSummary({ result }: { result: AnalysisResult }) {
  const hold = result.hold;
  if (!hold) return null;
  const good = hold.good_form_s;
  const share = good != null && hold.duration_s > 0 ? good / hold.duration_s : null;
  return (
    <section aria-labelledby="your-hold">
      <h2 id="your-hold" className="title mb-4">
        Your hold
      </h2>
      {share != null ? (
        <>
          <p className="measure mb-4">
            You held for <span className="num font-[680]">{hold.duration_s.toFixed(1)} s</span>, with <span className="num font-[680]">{good!.toFixed(1)} s</span> inside the good hip-line range.
          </p>
          <div className="flex h-9 max-w-xl overflow-hidden rounded-md border-[1.5px] border-line" role="img" aria-label={`${Math.round(share * 100)}% of the hold in good form`}>
            <span className="h-full bg-ink" style={{ width: `${share * 100}%` }} />
          </div>
        </>
      ) : (
        <p className="measure">
          You held for <span className="num font-[680]">{hold.duration_s.toFixed(1)} s</span>.
        </p>
      )}
    </section>
  );
}

function PhotoStage({ result, src }: { result: AnalysisResult; src: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const imageRef = useRef<HTMLImageElement>(null);
  const width = result.quality.width || 4;
  const height = result.quality.height || 3;

  useEffect(() => {
    const canvas = canvasRef.current;
    const image = imageRef.current;
    if (!canvas || !image || !result.pose_track) return;
    const values = photoValues(result.checks ?? []);
    const draw = () => {
      const box = canvas.getBoundingClientRect();
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = Math.round(box.width * dpr);
      canvas.height = Math.round(box.height * dpr);
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      drawOverlay(
        ctx,
        {
          track: result.pose_track!,
          nearSide: isSideView(result) ? ((result.side as Side) ?? "left") : null,
          readouts: readoutsFor(result),
          statuses: statusBySeries(result.checks ?? []),
          valueOf: (name) => values.get(name),
          unitOf: () => "deg",
          colours: readColours(canvas),
        },
        { index: 0, playing: false, repFrames: null, emphasis: null },
        { skeleton: true, angles: true, trail: false },
        box.width,
        box.height,
      );
    };
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [result]);

  return (
    <div className={height > width ? "mx-auto w-full max-w-[min(100%,calc(68dvh*0.7))]" : "w-full"}>
      <div className="relative overflow-hidden rounded-[var(--radius-stage)] bg-video shadow-[0_30px_90px_-30px_rgb(var(--shadow)/0.8)]" style={{ aspectRatio: `${width} / ${height}` }}>
        <img ref={imageRef} src={src} alt={`Your ${result.exercise_name} photo`} className="absolute inset-0 h-full w-full object-contain" />
        <canvas ref={canvasRef} data-testid="overlay" aria-hidden="true" className="pointer-events-none absolute inset-0 h-full w-full" />
      </div>
    </div>
  );
}

/** The whole clip couldn't be judged. It gets its own honest screen, with what to do next. */
function RefusedView({ result, job }: { result: AnalysisResult; job: JobOut }) {
  const unsupported = result.status === "unsupported_movement";
  const lines = unsupported ? ["This doesn't look", `like a ${result.exercise_name.toLowerCase()}.`] : ["We couldn't assess", result.media_type === "photo" ? "this photo." : "this clip."];
  const catalog = useCatalog();
  const entry = catalog.data?.exercises.find((item) => item.id === result.exercise);
  return (
    <div data-theme="dark" className="relative min-h-dvh bg-theatre text-ink">
      <div className="gutter pb-16">
        <TheatreBar title={lines.join(" ")} />
        <div className="mt-4 grid gap-10 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:gap-16">
          <div>
            <Headline size="l" lines={lines} className="mb-6" />
            <ul className="measure mb-6 flex flex-col gap-2 text-[1.08rem]">
              {(result.reasons ?? []).map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
            {(result.guidance ?? []).map((line) => (
              <p key={line} className="measure mb-3">
                <strong className="font-[650]">Try this: </strong>
                {line}
              </p>
            ))}
            <p className="muted measure mb-7 text-[0.95rem]">Nothing was guessed. An honest "couldn't assess" is better than feedback you can't trust.</p>
            <div className="flex flex-wrap gap-3">
              <Link to={`/check?exercise=${result.exercise}`} viewTransition className="btn btn-primary">
                Try another clip
              </Link>
              <Link to="/" viewTransition className="btn btn-quiet">
                Go to today
              </Link>
            </div>
          </div>
          {job.media_url && (
            <div className="relative self-start overflow-hidden rounded-[var(--radius-stage)] bg-video" style={{ aspectRatio: `${result.quality.width || 16} / ${result.quality.height || 9}` }}>
              {result.media_type === "video" ? (
                <video src={job.media_url} muted loop playsInline controls className="absolute inset-0 h-full w-full object-contain" aria-label="Your clip" />
              ) : (
                <img src={job.media_url} alt="Your photo" className="absolute inset-0 h-full w-full object-contain" />
              )}
            </div>
          )}
        </div>
        {entry && (
          <div className="mt-14 border-t border-line pt-10">
            <FilmingTips exercise={entry.id} views={entry.views} title="How to film a clip that can be checked" headingId="film-again" row />
          </div>
        )}
      </div>
    </div>
  );
}

function Assessed({ result, job }: { result: AnalysisResult; job: JobOut }) {
  const headline = useMemo(() => resultHeadline(result), [result]);
  const isVideo = result.media_type === "video";
  const hasTrack = !!result.pose_track && !!job.media_url;
  const reps = result.reps ?? [];

  const body = (
    <>
      <div data-theme="dark" data-replay-theatre className="relative bg-theatre pb-20 text-ink">
        <div className="lights-down" aria-hidden="true" />
        <div className="gutter">
          <TheatreBar title={headline.lines.join(" ")} />
          <div className="mt-1 grid items-start gap-8 lg:grid-cols-[minmax(0,1.5fr)_minmax(21rem,1fr)] lg:gap-12">
            <div data-replay-stage className="flex min-w-0 flex-col gap-5 short:gap-2 lg:sticky lg:top-4">
              {isVideo && job.media_url ? <Stage result={result} src={job.media_url} /> : job.media_url ? <PhotoStage result={result} src={job.media_url} /> : null}
              {isVideo && result.series && <Timeline result={result} />}
            </div>
            <div className="relative min-w-0">
              <Headline size="m" lines={headline.lines} className="mb-4" />
              <p className="measure muted mb-4">{headline.detail}</p>
              <CheckSummaryStrip result={result} className="mb-7" />
              {(result.reasons ?? []).map((reason) => (
                <p key={reason} className="measure mb-4 rounded-xl border-[1.5px] border-line-strong p-4">
                  {reason}
                </p>
              ))}
              {result.media_type === "photo" && <p className="measure muted mb-6">A photo shows one moment, so only position checks for that moment can run. Film a set to count reps and measure range of motion.</p>}
              <TopFindings result={result} />
              <div className="mt-8">
                <OtherChecks result={result} stacked />
              </div>
            </div>
          </div>

          {hasTrack && reps.length > 0 && (
            <section aria-labelledby="your-reps" className="mt-16">
              <h2 id="your-reps" className="title mb-2">
                Your reps
              </h2>
              <p className="muted measure mb-6">Each plate is drawn from your own movement, with the deepest moment strongest. Select one to watch it on a loop. {rangeSentence(reps)}</p>
              <RepPlates result={result} />
            </section>
          )}
          {result.hold && (
            <div className="mt-14">
              <HoldSummary result={result} />
            </div>
          )}
        </div>
      </div>

      <div className="sheet gutter -mt-8 flex flex-col gap-16 pb-20 pt-12 sm:pt-16">
        <Limits result={result} />
        <ReplayExpiry job={job} />
        <div className="flex flex-wrap gap-3">
          <Link to={`/check?exercise=${result.exercise}`} viewTransition className="btn btn-primary">
            Check another clip
          </Link>
          <Link to="/" viewTransition className="btn btn-quiet">
            Go to today
          </Link>
        </div>
      </div>
    </>
  );

  return isVideo ? <ReplayProvider result={result}>{body}</ReplayProvider> : body;
}

export function Component() {
  const { jobId = "" } = useParams();
  const job = useJob(jobId);
  const ready = job.data?.status === "completed";
  const result = useJobResult(jobId, ready);
  const [navigated, setNavigated] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    if (!navigated && job.data && !ready && job.data.status !== "failed") {
      setNavigated(true);
      navigate(`/check/jobs/${jobId}`, { replace: true });
    }
  }, [job.data, ready, navigated, navigate, jobId]);

  if (job.error) {
    const gone = job.error instanceof ApiFailure && job.error.status === 404;
    return (
      <div data-theme="dark" className="gutter min-h-dvh bg-theatre pb-16 text-ink">
        <TheatreBar title="Replay" />
        <div className="mt-10">
          {gone ? (
            <>
              <Headline size="l" lines={["This replay", "has been deleted."]} className="mb-5" />
              <p className="measure muted mb-6">Videos are only kept for an hour after a check, and all of them are removed when the server restarts. Saved measurements stay in your history.</p>
              <div className="flex flex-wrap gap-3">
                <Link to="/history" viewTransition className="btn btn-primary">
                  See my history
                </Link>
                <Link to="/check" viewTransition className="btn btn-quiet">
                  Check my form
                </Link>
              </div>
            </>
          ) : (
            <ErrorPanel error={job.error} onRetry={() => job.refetch()} />
          )}
        </div>
      </div>
    );
  }

  if (job.isPending || (ready && result.isPending)) {
    return (
      <div data-theme="dark" className="min-h-dvh bg-theatre text-ink">
        <FullScreenLoading />
      </div>
    );
  }

  if (job.data?.status === "failed") {
    return (
      <div data-theme="dark" className="gutter min-h-dvh bg-theatre pb-16 text-ink">
        <TheatreBar title="Check failed" />
        <div className="mt-10">
          <Headline size="l" lines={["This file couldn't", "be checked."]} className="mb-5" />
          <p className="measure mb-6 text-[1.08rem]">{job.data.error?.message}</p>
          <Link to="/check" viewTransition className="btn btn-primary">
            Try another clip
          </Link>
        </div>
      </div>
    );
  }

  if (result.error) {
    return (
      <div data-theme="dark" className="gutter min-h-dvh bg-theatre pb-16 text-ink">
        <TheatreBar title="Result unavailable" />
        <ErrorPanel error={result.error} onRetry={() => result.refetch()} className="mt-10" />
      </div>
    );
  }

  if (!result.data || !job.data) {
    return (
      <div data-theme="dark" className="gutter min-h-dvh bg-theatre pt-24 text-ink">
        <Developing lines={3} className="max-w-xl" />
      </div>
    );
  }

  return result.data.status === "ok" ? <Assessed result={result.data} job={job.data} /> : <RefusedView result={result.data} job={job.data} />;
}
