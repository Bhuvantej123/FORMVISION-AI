import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { frameIndexAt, timeOfFrame } from "../src/features/results/replay/frames";
import { SAMPLES, waitForResults } from "./helpers";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..", "..");
const FPS = 30;
const FRAMES = 150;
const STEP = 4;
const BAR = 12;

test.skip(({ viewport }) => (viewport?.width ?? 0) < 600, "Synchronisation doesn't depend on screen size");

/**
 * Ground truth for synchronisation: every frame of this clip encodes its own number as the position
 * of a bar. The browser decodes the real standard copy from the real pipeline, and the bar it paints
 * must match the frame our mapping says is showing.
 */
test("the frame the browser paints is the frame the mapping says it is", async ({ page, request }) => {
  const python = [join(root, ".venv", "Scripts", "python.exe"), join(root, ".venv", "bin", "python")].find(existsSync)!;
  const folder = join(here, "..", ".e2e-data");
  mkdirSync(folder, { recursive: true });
  const clip = join(folder, "sync.mp4");
  execFileSync(python, [join(here, "make_sync_clip.py"), clip, String(FRAMES)]);

  const created = await request.post("/api/v1/analysis/jobs", {
    multipart: { exercise: "squat", file: { name: "sync.mp4", mimeType: "video/mp4", buffer: readFileSync(clip) } },
  });
  expect(created.status()).toBe(202);
  const jobId = (await created.json()).data.id as string;

  let job = (await (await request.get(`/api/v1/analysis/jobs/${jobId}`)).json()).data;
  for (let i = 0; i < 240 && job.status !== "completed" && job.status !== "failed"; i++) {
    await new Promise((resolve) => setTimeout(resolve, 250));
    job = (await (await request.get(`/api/v1/analysis/jobs/${jobId}`)).json()).data;
  }
  expect(job.status).toBe("completed");
  expect(job.analysis_status, "No person is in this clip, so nothing may be fabricated").toBe("could_not_assess");

  await page.goto("/welcome");

  const readings = await page.evaluate(
    async ({ url, step, bar, frames, seeks }) => {
      const video = document.createElement("video");
      video.src = url;
      video.muted = true;
      video.playsInline = true;
      document.body.append(video);
      await new Promise((resolve, reject) => {
        video.onloadeddata = resolve;
        video.onerror = () => reject(new Error(`Video failed: ${video.error?.message}`));
      });
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const ctx = canvas.getContext("2d", { willReadFrequently: true })!;

      const decode = () => {
        ctx.drawImage(video, 0, 0);
        const row = ctx.getImageData(0, canvas.height / 2, canvas.width, 1).data;
        let sum = 0;
        let weight = 0;
        for (let x = 0; x < canvas.width; x++) {
          const value = row[x * 4];
          if (value > 128) {
            sum += x * value;
            weight += value;
          }
        }
        const center = weight ? sum / weight : NaN;
        return Math.round((center - (bar - 1) / 2) / step);
      };

      // Every presented frame, during real playback.
      const playback: [number, number][] = [];
      await new Promise<void>((resolve) => {
        const onFrame = (_now: number, metadata: VideoFrameCallbackMetadata) => {
          playback.push([metadata.mediaTime, decode()]);
          if (video.ended || playback.length >= frames) resolve();
          else video.requestVideoFrameCallback(onFrame);
        };
        video.requestVideoFrameCallback(onFrame);
        video.onended = () => resolve();
        void video.play();
      });
      video.pause();

      // Exact seeks, as the Show me button and frame stepping use them.
      const seeked: [number, number][] = [];
      for (const [frame, time] of seeks) {
        await new Promise<void>((resolve) => {
          video.requestVideoFrameCallback(() => resolve());
          video.currentTime = time;
        });
        seeked.push([frame, decode()]);
      }
      const quality = video.getVideoPlaybackQuality();
      const size = [video.videoWidth, video.videoHeight];
      video.remove();
      return { playback, seeked, dropped: quality.droppedVideoFrames, total: quality.totalVideoFrames, size };
    },
    {
      url: job.media_url as string,
      step: STEP,
      bar: BAR,
      frames: FRAMES,
      seeks: [0, 1, 2, 17, 75, 76, 99, 148, 149].map((frame) => [frame, timeOfFrame(frame, FPS)] as [number, number]),
    },
  );

  expect(readings.size).toEqual([640, 120]);
  expect(readings.playback.length).toBeGreaterThan(FRAMES * 0.8);

  // Playback: the mapping must name exactly the frame that was painted, with no offset and no drift.
  for (const [mediaTime, painted] of readings.playback) {
    expect(frameIndexAt(mediaTime, FPS, FRAMES), `At ${mediaTime}s the browser painted frame ${painted}`).toBe(painted);
  }

  // Seeking: asking for a frame shows exactly that frame.
  for (const [wanted, painted] of readings.seeked) {
    expect(painted, `Seek to frame ${wanted}`).toBe(wanted);
  }
});

test("the overlay and timeline follow the real replay, frame by frame", async ({ page, request }) => {
  const created = await request.post("/api/v1/analysis/jobs", {
    multipart: { exercise: "pushup", file: { name: "pushups.webm", mimeType: "video/webm", buffer: readFileSync(join(SAMPLES, "pushup_interval.webm")) } },
  });
  const jobId = (await created.json()).data.id as string;

  // Seeing it on a page also needs a profile in the browser.
  const profile = await request.post("/api/v1/profiles", {
    data: { name: `Sync ${Date.now()}`, age_group: "adult", level: "beginner", goal: "general_fitness", equipment: "none", days_per_week: 3, minutes_per_session: 30, acknowledged_disclaimer: true },
  });
  const profileId = (await profile.json()).data.id as number;
  await page.addInitScript((id) => localStorage.setItem("formvision.profile", String(id)), profileId);

  await page.goto(`/check/jobs/${jobId}`);
  await waitForResults(page);
  const overlay = page.getByTestId("overlay");
  await expect(overlay).toBeVisible();
  await expect.poll(() => overlay.getAttribute("data-frame").then(Number)).toBeGreaterThan(0);

  const fps = await page.evaluate(() => 30);

  // During playback at each speed, the overlay must already show the presented frame.
  for (const speed of [1, 0.5, 0.25]) {
    const samples = await page.evaluate(async (rate) => {
      const video = document.querySelector("video") as HTMLVideoElement;
      const canvas = document.querySelector('[data-testid="overlay"]') as HTMLCanvasElement;
      video.playbackRate = rate;
      if (video.paused) await video.play();
      const collected: [number, number][] = [];
      await new Promise<void>((resolve) => {
        const onFrame = (_now: number, metadata: VideoFrameCallbackMetadata) => {
          // The app registered its callback first, so its overlay is already drawn for this frame.
          collected.push([metadata.mediaTime, Number(canvas.dataset.frame)]);
          if (collected.length >= 45) resolve();
          else video.requestVideoFrameCallback(onFrame);
        };
        video.requestVideoFrameCallback(onFrame);
      });
      return collected;
    }, speed);

    let offByOne = 0;
    for (const [mediaTime, drawn] of samples) {
      const expected = Math.floor(mediaTime * fps + 0.05);
      const difference = Math.abs(drawn - expected);
      expect(difference, `At ${speed}x speed and ${mediaTime}s, the overlay drew frame ${drawn}`).toBeLessThanOrEqual(1);
      if (difference === 1) offByOne += 1;
    }
    expect(offByOne, `Frames where the overlay lagged at ${speed}x speed`).toBeLessThanOrEqual(2);
  }

  // Frame stepping moves exactly one frame, forward and back.
  await page.getByRole("button", { name: "Pause" }).click();
  await page.waitForTimeout(250);
  const start = Number(await overlay.getAttribute("data-frame"));
  await page.getByRole("button", { name: "Forward one frame" }).click();
  await expect.poll(() => overlay.getAttribute("data-frame").then(Number)).toBe(start + 1);
  await page.getByRole("button", { name: "Forward one frame" }).click();
  await expect.poll(() => overlay.getAttribute("data-frame").then(Number)).toBe(start + 2);
  await page.getByRole("button", { name: "Back one frame" }).click();
  await expect.poll(() => overlay.getAttribute("data-frame").then(Number)).toBe(start + 1);

  // The timeline's playhead sits where the video is.
  const placement = await page.evaluate(() => {
    const slider = document.querySelector('[role="slider"]') as HTMLElement;
    const video = document.querySelector("video") as HTMLVideoElement;
    const head = slider.querySelector(".will-change-transform") as HTMLElement;
    const shift = new DOMMatrix(getComputedStyle(head).transform).m41;
    return { shift, width: slider.getBoundingClientRect().width, time: video.currentTime, duration: video.duration };
  });
  expect(placement.shift / placement.width).toBeCloseTo(placement.time / placement.duration, 1);

  // Dragging on the timeline moves the video there.
  const slider = page.getByRole("slider", { name: /Replay position/ });
  const box = (await slider.boundingBox())!;
  await page.mouse.click(box.x + box.width * 0.5, box.y + box.height / 2);
  await expect.poll(() => page.evaluate(() => (document.querySelector("video") as HTMLVideoElement).currentTime / (document.querySelector("video") as HTMLVideoElement).duration)).toBeCloseTo(0.5, 1);

  // Video playback is smooth enough to trust: few dropped frames with the overlay drawing.
  const quality = await page.evaluate(() => {
    const stats = (document.querySelector("video") as HTMLVideoElement).getVideoPlaybackQuality();
    return { dropped: stats.droppedVideoFrames, total: stats.totalVideoFrames };
  });
  expect(quality.total).toBeGreaterThan(50);
  expect(quality.dropped / quality.total, `${quality.dropped} of ${quality.total} frames dropped`).toBeLessThan(0.1);
});
