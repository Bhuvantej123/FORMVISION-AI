import clsx from "clsx";
import { useRef, useState, type DragEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";

import { ApiFailure } from "@/api/client";
import { useCatalog } from "@/api/hooks";
import type { AnalysisCatalog, Pattern } from "@/api/types";
import { rememberPreview, uploadForAnalysis, type RunningUpload } from "@/api/upload";
import { Headline } from "@/design/Headline";
import { MotionField } from "@/design/MotionField";
import { ExerciseFigure } from "@/design/ExerciseFigure";
import { isMotionName } from "@/design/motions";
import { StickyHero } from "@/design/StickyHero";
import { ErrorPanel, FullScreenLoading } from "@/design/States";
import { useMe } from "@/lib/activeProfile";
import { listSentence } from "@/lib/format";
import { useIsNarrow } from "@/lib/useMedia";

import { FilmingTips } from "./FilmingTips";

// Each analysed exercise is shown by its library figure, falling back to its movement pattern's mark.
const GLYPH_FOR: Record<string, Pattern> = { squat: "squat", pushup: "push", plank: "core", lunge: "lunge" };
const FIGURE_FOR: Record<string, string> = { squat: "bodyweight_squat", pushup: "pushup", plank: "plank", lunge: "forward_lunge" };

function ProgressFrames({ fraction, label }: { fraction: number; label: string }) {
  const count = 28;
  const filled = Math.round(fraction * count);
  return (
    <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(fraction * 100)}>
      <div className="flex gap-[3px]">
        {Array.from({ length: count }, (_, i) => (
          <span key={i} className={clsx("frame h-7 flex-1", i < filled ? "bg-ink" : "bg-line")} />
        ))}
      </div>
    </div>
  );
}

const formatSize = (bytes: number) => (bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`);

function problemWithFile(file: File, catalog: AnalysisCatalog): string | null {
  const suffix = file.name.split(".").pop()?.toLowerCase() ?? "";
  const allowed = [...catalog.video_types, ...catalog.photo_types];
  if (!allowed.includes(suffix)) return `This file type isn't supported. Please use ${listSentence(allowed)}.`;
  if (file.size > catalog.max_upload_mb * 1024 * 1024) return `This file is too large. The limit is ${catalog.max_upload_mb} MB.`;
  if (file.size === 0) return "This file is empty.";
  return null;
}

export function Component() {
  const me = useMe();
  const catalog = useCatalog();
  const navigate = useNavigate();
  const narrow = useIsNarrow();
  const [params, setParams] = useSearchParams();
  const [file, setFile] = useState<File | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const running = useRef<RunningUpload | null>(null);
  const input = useRef<HTMLInputElement>(null);

  if (catalog.isPending) return <FullScreenLoading />;
  if (catalog.error) {
    return (
      <div className="gutter flex min-h-dvh items-center pb-28">
        <ErrorPanel error={catalog.error} onRetry={() => catalog.refetch()} />
      </div>
    );
  }

  const data = catalog.data;
  const requested = params.get("exercise");
  const exercise = data.exercises.find((item) => item.id === requested) ?? data.exercises[0];
  const allTypes = [...data.video_types, ...data.photo_types];

  const choose = (next: File | undefined) => {
    if (!next) return;
    const trouble = problemWithFile(next, data);
    setProblem(trouble);
    setFile(trouble ? null : next);
  };

  const onDrop = (event: DragEvent) => {
    event.preventDefault();
    setDragging(false);
    choose(event.dataTransfer.files[0]);
  };

  const start = async () => {
    if (!file) return;
    setProblem(null);
    setProgress(0);
    const upload = uploadForAnalysis({ file, exercise: exercise.id, profileId: me.id, onProgress: setProgress });
    running.current = upload;
    try {
      const job = await upload.promise;
      rememberPreview(job.id, file);
      navigate(`/check/jobs/${job.id}`, { viewTransition: true });
    } catch (error) {
      setProgress(null);
      const failure = error instanceof ApiFailure ? error : null;
      if (failure?.code !== "cancelled") setProblem(failure?.message ?? "The upload failed. Please try again.");
    } finally {
      running.current = null;
    }
  };

  const uploading = progress !== null;

  return (
    <>
      <StickyHero>
        <div className="lamp [--lamp-x:80%] [--lamp-y:42%] [--lamp-w:48%] [--lamp-h:62%]" />
        {!narrow && <MotionField motion={isMotionName(exercise.id) ? exercise.id : "squat"} anchor={[0.86, 0.72]} heightShare={0.56} echoes={9} spacing={0.045} strength={0.9} interactive className="[mask-image:linear-gradient(to_right,transparent_42%,black_66%)]" />}

        <div className="gutter relative z-10 flex min-h-dvh flex-col justify-end pb-[calc(var(--dock-space)+0.5rem)] pt-24">
          <Headline lines={["Check your form."]} />

          <div className="mt-7 max-w-[46rem]">
            <div role="radiogroup" aria-label="Exercise" className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {data.exercises.map((item) => {
                const selected = item.id === exercise.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    disabled={uploading}
                    onClick={() => setParams({ exercise: item.id }, { replace: true })}
                    className="answer group flex items-center gap-3 !py-2.5 !pl-3 !pr-4"
                  >
                    <ExerciseFigure exerciseId={FIGURE_FOR[item.id] ?? item.id} pattern={GLYPH_FOR[item.id] ?? "squat"} size={34} />
                    <span className="subtitle">{item.name}</span>
                  </button>
                );
              })}
            </div>

            <p className="measure mt-4">{exercise.camera_guide}</p>
            <p className="mt-3">
              <Link to={`/check/live?exercise=${exercise.id}`} viewTransition className="link subtitle tap">
                Or check it live with your camera
              </Link>
            </p>

            <div
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
              className={clsx("mt-5 rounded-[1.4rem] border-[1.5px] border-dashed bg-ground/55 p-4 backdrop-blur-sm transition-colors duration-200 sm:p-5", dragging ? "border-ink bg-ink/10" : "border-line-strong")}
            >
              {uploading ? (
                <div className="flex flex-col gap-3">
                  <p className="subtitle" aria-live="polite">
                    Uploading {file?.name}
                  </p>
                  <ProgressFrames fraction={progress} label="Upload progress" />
                  <div>
                    <button type="button" className="btn btn-quiet btn-small" onClick={() => running.current?.cancel()}>
                      Cancel upload
                    </button>
                  </div>
                </div>
              ) : file ? (
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="subtitle truncate">{file.name}</p>
                    <p className="muted text-[0.92rem]">{formatSize(file.size)}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" className="btn btn-quiet" onClick={() => input.current?.click()}>
                      Choose another
                    </button>
                    <button type="button" className="btn btn-primary" onClick={() => void start()}>
                      Check my form
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="subtitle">Drop a video or photo here</p>
                    <p className="muted text-[0.92rem]">Up to {data.max_upload_mb} MB. Videos are checked up to {Math.round(data.max_duration_s / 60)} minutes long.</p>
                  </div>
                  <button type="button" className="btn btn-primary" onClick={() => input.current?.click()}>
                    Choose a file
                  </button>
                </div>
              )}
              <input
                ref={input}
                type="file"
                data-testid="file-input"
                className="sr-only"
                tabIndex={-1}
                aria-label="Choose a video or photo"
                accept={allTypes.map((type) => `.${type}`).join(",")}
                onChange={(event) => {
                  choose(event.target.files?.[0]);
                  event.target.value = "";
                }}
              />
            </div>

            {problem && (
              <p role="alert" className="mt-3 text-issue">
                {problem}
              </p>
            )}
          </div>
        </div>
      </StickyHero>

      <div className="sheet gutter pb-[calc(var(--dock-space)+2rem)] pt-12 sm:pt-16">
        <div className="grid gap-12 lg:grid-cols-3 lg:gap-16">
          <FilmingTips exercise={exercise.id} views={exercise.views} title="Where to put your phone" headingId="film" />

          <section aria-labelledby="cant-judge">
            <h2 id="cant-judge" className="title mb-4">
              What a camera can't judge
            </h2>
            <ul className="muted flex flex-col gap-2">
              {data.not_measurable.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
            <p className="muted mt-4">If the app can't judge something from your clip, it says so instead of guessing.</p>
          </section>

          <section aria-labelledby="privacy">
            <h2 id="privacy" className="title mb-4">
              What happens to your video
            </h2>
            <p className="muted mb-3">Your clip stays on this computer. The original is deleted as soon as the check ends.</p>
            <p className="muted mb-3">A copy is kept for an hour so you can replay it, and you can delete it sooner. Only the measurements are saved to your history.</p>
            <p className="faint text-[0.92rem] leading-snug">{data.disclaimer}</p>
          </section>
        </div>
        <p className="mt-12">
          <Link to="/history" viewTransition className="link subtitle tap">
            See my earlier checks
          </Link>
        </p>
      </div>
    </>
  );
}
