import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import type { AnalysisResult } from "@/api/types";

import { frameIndexAt, frameOfMs, repAtMs, timeOfFrame } from "./frames";

export type FrameListener = (timeSeconds: number, frameIndex: number) => void;

interface Replay {
  fps: number;
  frameCount: number;
  durationS: number;
  attachVideo: (element: HTMLVideoElement | null) => void;
  videoElement: () => HTMLVideoElement | null;
  /** Listeners run on every presented video frame, outside React, so nothing re-renders per frame. */
  subscribe: (listener: FrameListener) => () => void;
  seekMs: (ms: number, options?: { pause?: boolean }) => void;
  seekFraction: (fraction: number) => void;
  stepFrames: (delta: number) => void;
  togglePlay: () => void;
  playing: boolean;
  rate: number;
  setRate: (rate: number) => void;
  activeRep: number | null;
  loopRep: number | null;
  setLoopRep: (rep: number | null) => void;
  playRep: (rep: number) => void;
  emphasis: string | null;
  emphasise: (series: string | null) => void;
}

const ReplayContext = createContext<Replay | null>(null);

export const useReplay = (): Replay => {
  const replay = useContext(ReplayContext);
  if (!replay) throw new Error("useReplay needs a ReplayProvider");
  return replay;
};

/** For parts also shown in saved results, where there is no video to control. */
export const useOptionalReplay = () => useContext(ReplayContext);

const EMPHASIS_MS = 2600;

export function ReplayProvider({ result, children }: { result: AnalysisResult; children: ReactNode }) {
  const fps = result.quality.fps || 30;
  const frameCount = result.quality.frame_count;
  const durationS = frameCount / fps;
  const reps = result.reps ?? [];

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const listeners = useRef(new Set<FrameListener>());
  const [element, setElement] = useState<HTMLVideoElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [rate, setRateState] = useState(1);
  const [activeRep, setActiveRep] = useState<number | null>(null);
  const [loopRep, setLoopRepState] = useState<number | null>(null);
  const [emphasis, setEmphasis] = useState<string | null>(null);
  const loopRef = useRef<number | null>(null);
  const activeRef = useRef<number | null>(null);
  const emphasisTimer = useRef<number | undefined>(undefined);

  const attachVideo = useCallback((next: HTMLVideoElement | null) => {
    videoRef.current = next;
    setElement(next);
  }, []);

  const emit = useCallback(
    (time: number) => {
      const index = frameIndexAt(time, fps, frameCount);
      const ms = (index / fps) * 1000;
      const rep = repAtMs(reps, ms);
      if (rep !== activeRef.current) {
        activeRef.current = rep;
        setActiveRep(rep);
      }
      const looping = loopRef.current;
      const video = videoRef.current;
      if (looping !== null && video && !video.paused) {
        const target = reps[looping];
        if (target && (ms >= target.end_ms || ms < target.start_ms - 400)) {
          video.currentTime = timeOfFrame(frameOfMs(target.start_ms, fps, frameCount), fps);
        }
      }
      for (const listener of listeners.current) listener(time, index);
    },
    [fps, frameCount, reps],
  );

  // Everything is driven by the frame the browser actually presented, so the overlay can't drift.
  useEffect(() => {
    const video = element;
    if (!video) return;
    let stopped = false;
    let handle = 0;
    const hasFrameCallback = "requestVideoFrameCallback" in HTMLVideoElement.prototype;

    const onFrame = (_now: number, metadata: VideoFrameCallbackMetadata) => {
      if (stopped) return;
      emit(metadata.mediaTime);
      handle = video.requestVideoFrameCallback(onFrame);
    };
    const onAnimation = () => {
      if (stopped) return;
      emit(video.currentTime);
      handle = requestAnimationFrame(onAnimation);
    };
    if (hasFrameCallback) handle = video.requestVideoFrameCallback(onFrame);
    else handle = requestAnimationFrame(onAnimation);

    const emitNow = () => emit(video.currentTime);
    const onPlay = () => setPlaying(true);
    const onPause = () => setPlaying(false);
    video.addEventListener("seeked", emitNow);
    video.addEventListener("loadeddata", emitNow);
    video.addEventListener("play", onPlay);
    video.addEventListener("pause", onPause);
    return () => {
      stopped = true;
      if (hasFrameCallback) video.cancelVideoFrameCallback(handle);
      else cancelAnimationFrame(handle);
      video.removeEventListener("seeked", emitNow);
      video.removeEventListener("loadeddata", emitNow);
      video.removeEventListener("play", onPlay);
      video.removeEventListener("pause", onPause);
    };
  }, [element, emit]);

  const subscribe = useCallback((listener: FrameListener) => {
    listeners.current.add(listener);
    return () => {
      listeners.current.delete(listener);
    };
  }, []);

  const setLoopRep = useCallback((rep: number | null) => {
    loopRef.current = rep;
    setLoopRepState(rep);
  }, []);

  const seekMs = useCallback(
    (ms: number, options?: { pause?: boolean }) => {
      const video = videoRef.current;
      if (!video) return;
      if (options?.pause) {
        video.pause();
        setLoopRep(null);
      }
      video.currentTime = timeOfFrame(frameOfMs(ms, fps, frameCount), fps);
    },
    [fps, frameCount, setLoopRep],
  );

  const seekFraction = useCallback(
    (fraction: number) => {
      const video = videoRef.current;
      if (video) video.currentTime = timeOfFrame(Math.round(Math.min(1, Math.max(0, fraction)) * (frameCount - 1)), fps);
    },
    [fps, frameCount],
  );

  const stepFrames = useCallback(
    (delta: number) => {
      const video = videoRef.current;
      if (!video) return;
      video.pause();
      const current = frameIndexAt(video.currentTime, fps, frameCount);
      video.currentTime = timeOfFrame(Math.min(frameCount - 1, Math.max(0, current + delta)), fps);
    },
    [fps, frameCount],
  );

  const togglePlay = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) void video.play().catch(() => undefined);
    else video.pause();
  }, []);

  const setRate = useCallback((next: number) => {
    setRateState(next);
    if (videoRef.current) videoRef.current.playbackRate = next;
  }, []);

  const playRep = useCallback(
    (rep: number) => {
      const video = videoRef.current;
      const target = reps[rep];
      if (!video || !target) return;
      if (loopRef.current === rep) {
        setLoopRep(null);
        return;
      }
      setLoopRep(rep);
      video.currentTime = timeOfFrame(frameOfMs(target.start_ms, fps, frameCount), fps);
      void video.play().catch(() => undefined);
    },
    [fps, frameCount, reps, setLoopRep],
  );

  const emphasise = useCallback((series: string | null) => {
    window.clearTimeout(emphasisTimer.current);
    setEmphasis(series);
    if (series) emphasisTimer.current = window.setTimeout(() => setEmphasis(null), EMPHASIS_MS);
  }, []);

  useEffect(() => () => window.clearTimeout(emphasisTimer.current), []);

  const value = useMemo<Replay>(
    () => ({
      fps,
      frameCount,
      durationS,
      attachVideo,
      videoElement: () => videoRef.current,
      subscribe,
      seekMs,
      seekFraction,
      stepFrames,
      togglePlay,
      playing,
      rate,
      setRate,
      activeRep,
      loopRep,
      setLoopRep,
      playRep,
      emphasis,
      emphasise,
    }),
    [fps, frameCount, durationS, attachVideo, subscribe, seekMs, seekFraction, stepFrames, togglePlay, playing, rate, setRate, activeRep, loopRep, setLoopRep, playRep, emphasis, emphasise],
  );

  return <ReplayContext.Provider value={value}>{children}</ReplayContext.Provider>;
}
