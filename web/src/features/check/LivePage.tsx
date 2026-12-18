import clsx from "clsx";
import { SwitchCamera, Volume2, VolumeX } from "lucide-react";
import { type CSSProperties, type SyntheticEvent, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";

import { ApiFailure } from "@/api/client";
import { useCatalog } from "@/api/hooks";
import { discardLive, discardLiveOnExit, finishLive, sendFrame, startLive } from "@/api/live";
import type { AnalysisResult, LiveCue, LiveSessionOut, PoseTrack } from "@/api/types";
import { Headline } from "@/design/Headline";
import { ErrorPanel, FullScreenLoading } from "@/design/States";
import { StatusShape } from "@/design/StatusMark";
import type { Side } from "@/features/results/replay/frames";
import { drawOverlay, readColours, type OverlayColours } from "@/features/results/replay/overlay";
import { useMe } from "@/lib/activeProfile";

import { COUNTDOWN_S, captureSize, cueText, type Facing, liveCount, liveStatus, openedCamera, otherCamera } from "./live";

type Phase = "camera" | "ready" | "countdown" | "live" | "finishing";

const sleep = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));
const isPhone = () => window.matchMedia("(pointer: coarse)").matches;
const sideOf = (side: string | null | undefined): Side | null => (side === "left" || side === "right" ? side : null);

function cameraMessage(error: unknown): string {
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError") return "Camera access was refused. Allow the camera for this site in your browser's settings, then reload the page.";
  if (name === "NotFoundError" || name === "OverconstrainedError") return "No camera was found on this device.";
  if (name === "NotReadableError") return "The camera is being used by another app. Close that app, then reload the page.";
  return "The camera could not be opened. Check it is connected, then reload the page.";
}

const messageOf = (error: unknown) => (error instanceof ApiFailure ? error.message : "Something went wrong with the live check. Please try again.");

/**
 * A form check while you exercise. Frames go to the server, which sends back the skeleton at once and,
 * about once a second, the set judged so far by the same checks as an uploaded video. Nothing is recorded.
 */
export function Component() {
  const me = useMe();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const catalog = useCatalog();

  const video = useRef<HTMLVideoElement>(null);
  const picture = useRef<HTMLCanvasElement>(null); // The exact frame that was analysed
  const canvas = useRef<HTMLCanvasElement>(null); // Its skeleton
  const session = useRef<LiveSessionOut | null>(null);
  const running = useRef(false);
  const loopDone = useRef<Promise<void> | null>(null);
  const speakRef = useRef(false);
  const colours = useRef<OverlayColours | null>(null);

  const [phase, setPhase] = useState<Phase>("camera");
  const [cameraProblem, setCameraProblem] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [countdown, setCountdown] = useState(COUNTDOWN_S);
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [cues, setCues] = useState<LiveCue[]>([]);
  const [speak, setSpeak] = useState(false);
  const [aspect, setAspect] = useState(16 / 9);
  // On a phone, start with the back camera: it sees more of the room, and a helper can hold the phone.
  // An object, so asking again for a camera the phone didn't give last time still opens one.
  const [wanted, setWanted] = useState<{ facing: Facing }>(() => ({ facing: isPhone() ? "environment" : "user" }));
  const [facing, setFacing] = useState<Facing>(wanted.facing); // The camera that really opened
  const [canFlip, setCanFlip] = useState(false);

  // Open the chosen camera, and release it before opening another: phones allow only one at a time.
  useEffect(() => {
    let media: MediaStream | null = null;
    let cancelled = false;
    const open = async () => {
      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraProblem(
          "This page can't open a camera, because its address isn't secure. On a phone, start FORMVISION with --lan and open the https address it shows. On this computer, use localhost.",
        );
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: wanted.facing }, width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        media = stream;
        const reported = stream.getVideoTracks()[0]?.getSettings().facingMode;
        setFacing(openedCamera(reported, wanted.facing, isPhone()));
        if (video.current) {
          video.current.srcObject = stream;
          void video.current.play().catch(() => undefined);
        }
        setPhase("ready");
        // Only a phone has a front and a back. Cameras can be listed once access is allowed.
        const devices = await navigator.mediaDevices.enumerateDevices();
        if (!cancelled) setCanFlip((reported !== undefined || isPhone()) && devices.filter((d) => d.kind === "videoinput").length > 1);
      } catch (error) {
        if (!cancelled) setCameraProblem(cameraMessage(error));
      }
    };
    void open();
    return () => {
      cancelled = true;
      media?.getTracks().forEach((track) => track.stop());
    };
  }, [wanted]);

  // Leaving the page ends any unfinished session.
  useEffect(
    () => () => {
      running.current = false;
      if (session.current) discardLiveOnExit(session.current.id);
      session.current = null;
      window.speechSynthesis?.cancel();
    },
    [],
  );

  // Nobody touches the phone during a set, so stop its screen, and with it the camera, from switching off.
  const active = phase === "countdown" || phase === "live";
  useEffect(() => {
    if (!active || !("wakeLock" in navigator)) return;
    let lock: WakeLockSentinel | null = null;
    let over = false;
    const hold = () => {
      if (document.visibilityState !== "visible") return;
      navigator.wakeLock
        .request("screen")
        .then((sentinel) => {
          if (over) void sentinel.release();
          else lock = sentinel;
        })
        .catch(() => undefined); // Battery saver can refuse. The check still works.
    };
    hold();
    document.addEventListener("visibilitychange", hold); // The lock is lost whenever the page is hidden
    return () => {
      over = true;
      document.removeEventListener("visibilitychange", hold);
      void lock?.release();
    };
  }, [active]);

  useEffect(() => {
    speakRef.current = speak;
    if (!speak) window.speechSynthesis?.cancel();
  }, [speak]);

  if (catalog.isPending) return <FullScreenLoading />;
  if (catalog.error) {
    return (
      <div className="gutter flex min-h-dvh items-center pb-28">
        <ErrorPanel error={catalog.error} onRetry={() => catalog.refetch()} />
      </div>
    );
  }
  const exercise = catalog.data.exercises.find((item) => item.id === params.get("exercise")) ?? catalog.data.exercises[0];
  const mode = exercise.mode === "hold" ? "hold" : "reps";

  // Clearing the picture layer lets the live camera show through again.
  const clearSkeleton = () => {
    for (const c of [picture.current, canvas.current]) c?.getContext("2d")?.clearRect(0, 0, c.width, c.height);
  };

  /** Size both layers to the analysed frame, so the picture and its skeleton can never drift apart. */
  const sizeLayers = (w: number, h: number) => {
    for (const c of [picture.current, canvas.current]) {
      if (c && (c.width !== w || c.height !== h)) {
        c.width = w;
        c.height = h;
      }
    }
    setAspect(w / h);
  };

  const draw = (landmarks: number[] | null | undefined, side: Side | null, live: LiveSessionOut) => {
    const c = canvas.current;
    const ctx = c?.getContext("2d");
    if (!c || !ctx) return;
    if (!landmarks) {
      ctx.clearRect(0, 0, c.width, c.height);
      return;
    }
    colours.current ??= readColours(c);
    const track: PoseTrack = { edges: live.edges, fps: live.frame_rate, frames: [landmarks] };
    drawOverlay(
      ctx,
      { track, nearSide: side, readouts: [], statuses: new Map(), valueOf: () => null, unitOf: () => undefined, colours: colours.current },
      { index: 0, playing: true, repFrames: null, emphasis: null },
      { skeleton: true, angles: false, trail: false },
      c.width,
      c.height,
    );
  };

  // Before and after a set the live camera shows; keep the stage the camera's shape.
  const followCamera = (event: SyntheticEvent<HTMLVideoElement>) => {
    const v = event.currentTarget;
    if (v.videoWidth && v.videoHeight && !running.current) setAspect(v.videoWidth / v.videoHeight);
  };

  const say = (cue: LiveCue) => {
    if (!speakRef.current || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(cue.cue));
  };

  const fail = (error: unknown) => {
    running.current = false;
    const live = session.current;
    session.current = null;
    if (live) void discardLive(live.id).catch(() => undefined);
    setProblem(messageOf(error));
    setPhase("ready");
  };

  const flip = () => {
    clearSkeleton();
    setResult(null);
    setElapsed(0);
    setProblem(null);
    setCameraProblem(null);
    setPhase("camera");
    setWanted({ facing: otherCamera(facing) });
  };

  const toggleSpeak = () => {
    const next = !speak;
    setSpeak(next);
    // Phones only let a page talk after it has spoken in answer to a tap.
    if (next && "speechSynthesis" in window) window.speechSynthesis.speak(new SpeechSynthesisUtterance("Tips on."));
  };

  const loop = async (live: LiveSessionOut) => {
    const v = video.current;
    // Some cameras take a moment to deliver their first picture.
    for (let waited = 0; v && v.videoWidth === 0 && waited < 3000; waited += 100) {
      void v.play().catch(() => undefined);
      await sleep(100);
    }
    let size = v ? captureSize(v.videoWidth, v.videoHeight) : { w: 0, h: 0 };
    const frame = document.createElement("canvas");
    frame.width = size.w;
    frame.height = size.h;
    const fctx = frame.getContext("2d");
    if (!v || !fctx || size.w === 0) {
      fail(new ApiFailure(0, "camera", "The camera stopped sending pictures. Reload the page and try again."));
      return;
    }
    const period = 1000 / live.frame_rate;
    const t0 = performance.now();
    let side: Side | null = null;
    sizeLayers(size.w, size.h);
    while (running.current && session.current === live) {
      const began = performance.now();
      // Webcams sometimes switch resolution after starting. Follow it, or the picture would be squashed.
      const now = captureSize(v.videoWidth, v.videoHeight);
      if (now.w > 0 && (now.w !== size.w || now.h !== size.h)) {
        size = now;
        frame.width = size.w;
        frame.height = size.h;
        sizeLayers(size.w, size.h);
      }
      fctx.drawImage(v, 0, 0, size.w, size.h);
      const blob = await new Promise<Blob | null>((resolve) => frame.toBlob(resolve, "image/jpeg", 0.7));
      if (!blob) continue;
      try {
        const update = await sendFrame(live.id, blob, began - t0);
        if (!running.current) break;
        setElapsed(update.elapsed_s);
        if (update.result) {
          setResult(update.result);
          side = sideOf(update.result.side);
        }
        // Show the very frame this skeleton belongs to, so they are in sync and in register.
        picture.current?.getContext("2d")?.drawImage(frame, 0, 0, size.w, size.h);
        draw(update.landmarks, side, live);
        if (update.cues.length > 0) {
          setCues((previous) => [...[...update.cues].reverse(), ...previous].slice(0, 4));
          say(update.cues[update.cues.length - 1]);
        }
        if (update.limit_reached) {
          running.current = false;
          void stop();
          break;
        }
      } catch (error) {
        if (running.current) fail(error);
        break;
      }
      const wait = period - (performance.now() - began);
      if (wait > 0) await sleep(wait);
    }
  };

  const start = async () => {
    setProblem(null);
    setResult(null);
    setCues([]);
    setElapsed(0);
    clearSkeleton();
    let live: LiveSessionOut;
    try {
      live = await startLive(exercise.id, me.id);
    } catch (error) {
      setProblem(messageOf(error));
      return;
    }
    session.current = live;
    setPhase("countdown");
    for (let n = COUNTDOWN_S; n > 0; n--) {
      setCountdown(n);
      await sleep(1000);
      if (session.current !== live) return; // Cancelled during the countdown
    }
    setPhase("live");
    running.current = true;
    loopDone.current = loop(live);
  };

  const stop = async () => {
    const live = session.current;
    if (!live) return;
    running.current = false;
    setPhase("finishing");
    await loopDone.current; // Let the frame in flight land before judging the whole set
    try {
      const done = await finishLive(live.id);
      session.current = null;
      if (done.analysis_id != null) {
        navigate(`/history/checks/${done.analysis_id}`, { viewTransition: true });
        return;
      }
      const count = liveCount(done.result, mode);
      setResult(done.result);
      setProblem(`Checked ${count.value} ${count.unit}. It wasn't saved, because no profile was attached.`);
      setPhase("ready");
    } catch (error) {
      session.current = null;
      setProblem(messageOf(error));
      setPhase("ready");
    }
  };

  const cancel = () => {
    const live = session.current;
    running.current = false;
    session.current = null;
    if (live) void discardLive(live.id).catch(() => undefined);
    window.speechSynthesis?.cancel();
    setPhase("ready");
    setResult(null);
    setCues([]);
    setElapsed(0);
    clearSkeleton();
  };

  const status = liveStatus(result, elapsed);
  const count = liveCount(result, mode);
  const onStage = active || phase === "finishing"; // On a phone, the camera then fills the screen
  const statusLine = phase === "countdown" ? "Get into position. Checking starts when the count ends." : status.line;

  return (
    <div className="gutter pb-[calc(var(--dock-space)+2rem)] pt-20 sm:pt-24">
      <Link to={`/check?exercise=${exercise.id}`} viewTransition className="link subtitle tap">
        Back to form check
      </Link>
      <Headline lines={[`Live ${exercise.name.toLowerCase()}.`]} size="l" className="mt-6" />

      <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1.6fr)_minmax(18rem,1fr)] lg:gap-12">
        <div
          data-theme="dark"
          data-live-stage={onStage ? "on" : "off"}
          className="live-stage overflow-hidden bg-theatre text-ink"
          style={{ "--aspect": aspect } as CSSProperties}
        >
          {/* The front camera shows like a mirror, with its skeleton, so both stay on the body. The back camera doesn't. */}
          <div data-camera={facing} className={clsx("live-picture absolute inset-0", facing === "user" && "-scale-x-100")}>
            <video
              ref={video}
              muted
              playsInline
              aria-label="Your camera"
              className="h-full w-full object-contain"
              onLoadedMetadata={followCamera}
              onResize={followCamera}
            />
            <canvas ref={picture} className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden="true" />
            <canvas ref={canvas} className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden="true" />
          </div>
          {phase === "ready" && canFlip && !cameraProblem && (
            <button type="button" className="btn btn-small absolute right-3 top-3 min-h-12 bg-theatre/80" onClick={flip}>
              <SwitchCamera size={20} aria-hidden="true" />
              Use {facing === "user" ? "back" : "front"} camera
            </button>
          )}
          {/* On a phone Start sits on the picture, so framing the shot and starting need no scrolling. */}
          {phase === "ready" && !cameraProblem && (
            <button type="button" className="btn btn-primary absolute bottom-4 left-1/2 -translate-x-1/2 lg:hidden" onClick={() => void start()}>
              Start live check
            </button>
          )}
          {phase === "countdown" && (
            <div className="absolute inset-0 grid place-items-center bg-theatre/40">
              <p className="display-xl num max-lg:text-[9rem]" aria-live="assertive">
                {countdown}
              </p>
            </div>
          )}
          {(phase === "camera" || cameraProblem) && (
            <div className="absolute inset-0 grid place-items-center p-6 text-center">
              <p className="subtitle measure" role={cameraProblem ? "alert" : undefined}>
                {cameraProblem ?? "Opening your camera…"}
              </p>
            </div>
          )}

          {/* On a phone: everything needed during a set, over the picture and readable from across the room. */}
          {onStage && (
            <div className="live-hud lg:hidden">
              <div className="flex items-start justify-between gap-3 bg-theatre/80 p-4 landscape:w-fit landscape:max-w-72 landscape:rounded-br-[24px] pt-[max(1rem,env(safe-area-inset-top))]">
                <div aria-live="polite">
                  <p className="flex items-baseline gap-3">
                    <span className="display-l num live-count">{count.value}</span>
                    <span className="subtitle">{count.unit}</span>
                  </p>
                  <p className="mt-1">{phase === "finishing" ? "Checking the whole set…" : statusLine}</p>
                </div>
                <button type="button" className="btn btn-quiet size-12 shrink-0 p-0" aria-label="Say each tip out loud" aria-pressed={speak} onClick={toggleSpeak}>
                  {speak ? <Volume2 size={22} aria-hidden="true" /> : <VolumeX size={22} aria-hidden="true" />}
                </button>
              </div>
              <div className="flex flex-col gap-3 bg-theatre/80 p-4 landscape:w-fit landscape:max-w-96 landscape:self-end landscape:rounded-tl-[24px] pb-[max(1rem,env(safe-area-inset-bottom))]">
                <div aria-live="polite">
                  {cues.length > 0 && (
                    <p className="flex gap-3">
                      <StatusShape status="possible_issue" className="mt-1" />
                      <span>
                        <span className="title-s block">{cues[0].title}</span>
                        {cueText(cues[0])}
                      </span>
                    </p>
                  )}
                </div>
                {active && (
                  <div className="flex gap-2">
                    <button type="button" className="btn btn-primary flex-1" onClick={() => void stop()} disabled={phase === "countdown"}>
                      Stop and see results
                    </button>
                    <button type="button" className="btn btn-quiet" onClick={cancel}>
                      Cancel
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        <aside className={clsx("flex flex-col gap-6", onStage && "max-lg:hidden")}>
          {/* Before a set there is nothing to count, and on a phone the Start button should be in reach. */}
          <div aria-live="polite" className={clsx(!result && "max-lg:hidden")}>
            <p className="display-xl num leading-none">{count.value}</p>
            <p className="subtitle mt-1">{count.unit}</p>
            {active && <p className="measure mt-4">{statusLine}</p>}
          </div>

          {active && (
            <section aria-label="Possible issues so far" aria-live="polite">
              {cues.length > 0 ? (
                <ul className="flex flex-col gap-3">
                  {cues.map((cue, i) => (
                    <li key={`${cue.check_id}-${cue.rep ?? "hold"}-${i}`} className="flex gap-3">
                      <StatusShape status="possible_issue" className="mt-1" />
                      <span>
                        <span className="title block">{cue.title}</span>
                        <span className="muted">{cueText(cue)}</span>
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                status.judging && <p className="muted">No possible issues so far, among the checks this angle allows.</p>
              )}
            </section>
          )}

          {problem && (
            <p role="alert" ref={(element) => element?.scrollIntoView({ block: "center" })} className="measure rounded-xl border-[1.5px] border-line-strong p-4">
              {problem}
            </p>
          )}

          <div className="flex flex-wrap gap-2">
            {phase === "ready" && (
              <button type="button" className="btn btn-primary max-lg:hidden" onClick={() => void start()}>
                Start live check
              </button>
            )}
            {active && (
              <>
                <button type="button" className="btn btn-primary" onClick={() => void stop()} disabled={phase === "countdown"}>
                  Stop and see results
                </button>
                <button type="button" className="btn btn-quiet" onClick={cancel}>
                  Cancel
                </button>
              </>
            )}
            {phase === "finishing" && <p className="subtitle" aria-live="polite">Checking the whole set…</p>}
          </div>

          <label className="flex items-center gap-3">
            <input type="checkbox" className="h-5 w-5 accent-current" checked={speak} onChange={toggleSpeak} />
            <span>Say each tip out loud</span>
          </label>

          <div className="muted flex flex-col gap-2 text-[0.95rem]">
            <p>{exercise.camera_guide}</p>
            <p>No video is recorded. Only the measurements are saved to your history.</p>
            <p>{catalog.data.disclaimer}</p>
          </div>
        </aside>
      </div>
    </div>
  );
}
