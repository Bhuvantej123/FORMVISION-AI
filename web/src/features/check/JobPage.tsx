import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiFailure } from "@/api/client";
import { useCatalog, useDeleteJob, useJob } from "@/api/hooks";
import { clearPreview, previewFor } from "@/api/upload";
import { Headline } from "@/design/Headline";
import { MotionField } from "@/design/MotionField";
import { isMotionName } from "@/design/motions";
import { ErrorPanel, FullScreenLoading } from "@/design/States";
import { listSentence } from "@/lib/format";
import { useToast } from "@/lib/toast";
import { useMedia } from "@/lib/useMedia";

/**
 * Your clip develops like a print in the tray: a blue wash clears from left to right, driven by the
 * job's real progress. If the browser can't show the file, the frieze takes its place.
 */
function DevelopingPrint({ jobId, progress, motion }: { jobId: string; progress: number; motion: string }) {
  const preview = previewFor(jobId);
  const [broken, setBroken] = useState(false);
  // The box takes the clip's own shape, so a portrait phone clip isn't tiny inside a wide frame.
  const [ratio, setRatio] = useState(16 / 9);
  const still = useMedia("(prefers-reduced-motion: reduce)");
  const percent = Math.round(progress * 100);

  if (!preview || broken) {
    return (
      <div className="relative h-[42dvh] w-full overflow-hidden rounded-[var(--radius-stage)] border-[1.5px] border-line lg:h-[62dvh]">
        <MotionField motion={isMotionName(motion) ? motion : "squat"} anchor={[0.78, 0.82]} heightShare={0.62} echoes={9} spacing={0.075} />
      </div>
    );
  }
  return (
    <div
      data-print
      className="relative mx-auto overflow-hidden rounded-[var(--radius-stage)] bg-video shadow-[0_30px_90px_-30px_rgb(var(--shadow)/0.9)] [--print-h:44dvh] lg:[--print-h:66dvh]"
      style={{ aspectRatio: String(ratio), width: `min(100%, calc(var(--print-h) * ${ratio.toFixed(4)}))` }}
    >
      {preview.isVideo ? (
        <video
          src={preview.url}
          muted
          loop
          autoPlay={!still}
          playsInline
          onLoadedMetadata={(event) => {
            const { videoWidth, videoHeight } = event.currentTarget;
            if (videoWidth > 0 && videoHeight > 0) setRatio(videoWidth / videoHeight);
          }}
          onError={() => setBroken(true)}
          aria-hidden="true"
          className="absolute inset-0 h-full w-full object-contain"
        />
      ) : (
        <img
          src={preview.url}
          alt=""
          onLoad={(event) => {
            const { naturalWidth, naturalHeight } = event.currentTarget;
            if (naturalWidth > 0 && naturalHeight > 0) setRatio(naturalWidth / naturalHeight);
          }}
          onError={() => setBroken(true)}
          className="absolute inset-0 h-full w-full object-contain"
        />
      )}
      {/* The undeveloped part of the print. It retreats to the right as the job really progresses. */}
      <div className="absolute inset-0 bg-print-wash mix-blend-color transition-[clip-path] duration-700 ease-linear" style={{ clipPath: `inset(0 0 0 ${percent}%)` }} />
      <div className="absolute inset-0 bg-print-shade transition-[clip-path] duration-700 ease-linear" style={{ clipPath: `inset(0 0 0 ${percent}%)` }} />
      <div className="absolute inset-y-0 w-0.5 bg-print-edge transition-[left] duration-700 ease-linear" style={{ left: `${percent}%`, boxShadow: "0 0 18px 2px color-mix(in oklab, var(--print-edge) 70%, transparent)" }} />
    </div>
  );
}

export function Component() {
  const { jobId = "" } = useParams();
  const job = useJob(jobId);
  const catalog = useCatalog();
  const remove = useDeleteJob();
  const navigate = useNavigate();
  const toast = useToast();
  const status = job.data?.status;

  useEffect(() => {
    if (status === "completed") {
      navigate(`/check/jobs/${jobId}/result`, { replace: true, viewTransition: true });
    }
  }, [status, jobId, navigate]);

  useEffect(
    () => () => {
      // Keep the preview only while this screen is showing.
      if (!window.location.pathname.startsWith(`/check/jobs/${jobId}`)) clearPreview();
    },
    [jobId],
  );

  if (job.isPending) return <FullScreenLoading />;

  if (job.error) {
    const gone = job.error instanceof ApiFailure && job.error.status === 404;
    return (
      <div className="gutter flex min-h-dvh flex-col justify-center gap-6 pb-28">
        {gone ? (
          <>
            <Headline size="l" lines={["This check", "is no longer here."]} />
            <p className="muted measure">Checks are removed after an hour, and when the server restarts. Anything saved to your profile is still in your history.</p>
            <div className="flex flex-wrap gap-3">
              <Link to="/check" viewTransition className="btn btn-primary">
                Check my form
              </Link>
              <Link to="/history" viewTransition className="btn btn-quiet">
                See my history
              </Link>
            </div>
          </>
        ) : (
          <ErrorPanel error={job.error} onRetry={() => job.refetch()} />
        )}
      </div>
    );
  }

  const current = job.data;

  if (current.status === "failed") {
    return (
      <div className="gutter flex min-h-dvh flex-col justify-center gap-6 pb-28">
        <Headline size="l" lines={["This file couldn't", "be checked."]} />
        <p role="alert" className="measure text-[1.08rem]">
          {current.error?.message}
        </p>
        {catalog.data && (
          <p className="muted measure">
            This app reads {listSentence(catalog.data.video_types)} videos, and {listSentence(catalog.data.photo_types)} photos.
          </p>
        )}
        <div>
          <Link to={`/check?exercise=${current.exercise}`} viewTransition className="btn btn-primary">
            Try another clip
          </Link>
        </div>
      </div>
    );
  }

  const percent = Math.round(current.progress * 100);

  return (
    <div className="gutter flex min-h-dvh flex-col justify-center gap-7 pb-[calc(var(--dock-space)+1rem)] pt-24 lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] lg:items-center lg:gap-14">
      <div className="order-2 lg:order-1">
        <div aria-live="polite">
          <Headline size="l" lines={[current.stage + "."]} autoFocus={false} className="mb-4" key={current.stage} />
        </div>
        <div className="mb-5 flex items-baseline gap-3">
          <span className="num text-[2.6rem] font-[760] leading-none" role="progressbar" aria-label="Check progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
            {percent}%
          </span>
        </div>
        <p className="muted measure mb-6">You can leave this page. The check keeps running, and it will be here when you come back.</p>
        <div className="flex flex-wrap gap-3">
          <Link to="/" viewTransition className="btn btn-quiet">
            Go to today
          </Link>
          {current.status === "queued" && (
            <button
              type="button"
              className="btn btn-quiet"
              disabled={remove.isPending}
              onClick={() =>
                remove.mutate(jobId, {
                  onSuccess: () => {
                    toast("Check cancelled, and your video was deleted");
                    navigate("/check", { replace: true, viewTransition: true });
                  },
                  onError: (error) => toast(error instanceof ApiFailure ? error.message : "The check couldn't be cancelled."),
                })
              }
            >
              Cancel this check
            </button>
          )}
        </div>
      </div>
      <div className="order-1 min-w-0 lg:order-2">
        <DevelopingPrint jobId={jobId} progress={current.progress} motion={current.exercise} />
      </div>
    </div>
  );
}
