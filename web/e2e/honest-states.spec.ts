import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { existsSync } from "node:fs";
import { join } from "node:path";

import { SAMPLES, shot, waitForResults } from "./helpers";

async function signIn(page: Page, request: import("@playwright/test").APIRequestContext, changes: Record<string, unknown> = {}) {
  const profile = await request.post("/api/v1/profiles", {
    data: { name: `Honest ${Date.now()}`, age_group: "adult", level: "beginner", goal: "general_fitness", equipment: "none", days_per_week: 3, minutes_per_session: 30, acknowledged_disclaimer: true, ...changes },
  });
  const id = (await profile.json()).data.id as number;
  await request.post(`/api/v1/profiles/${id}/plan`);
  await page.addInitScript((value) => localStorage.setItem("formvision.profile", String(value)), id);
  return id;
}

async function upload(page: Page, file: string, exercise: string) {
  await page.goto(`/check?exercise=${exercise}`);
  await page.getByTestId("file-input").setInputFiles(file);
  await page.getByRole("button", { name: "Check my form" }).click();
}

test.skip(({ viewport }) => (viewport?.width ?? 0) < 600, "These states are the same logic at any screen size");

test("wrong exercise: says so, and gives no findings", async ({ page, request }) => {
  await signIn(page, request);
  await upload(page, join(SAMPLES, "pushup_interval.webm"), "squat");
  await waitForResults(page);
  await expect(page.getByRole("heading", { name: /doesn't look like a squat/ })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/Check that you selected the right exercise/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Try another clip" })).toBeVisible();
  await expect(page.getByTestId("overlay")).toHaveCount(0);
  await page.waitForTimeout(1400);
  await shot(page, "16-refused");
});

test("in-between camera angle: counts reps, but draws no angles and hatches range of motion", async ({ page, request }) => {
  await signIn(page, request);
  await upload(page, join(SAMPLES, "squat_demo.webm"), "squat");
  await waitForResults(page);
  await expect(page.getByRole("heading", { name: /2 reps/ })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/in-between angle/).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Angles" })).toHaveCount(0);
  await expect(page.getByRole("img", { name: "Range of motion needs a side view" }).first()).toBeVisible();
  await expect(page.getByText(/wasn't measured from this angle/)).toBeVisible();
  await expect(page.getByText("Squat depth")).toBeVisible();
  await page.waitForTimeout(1600);
  await shot(page, "17-oblique");
});

test("a side-on push-up shows the body line and real angles, and Show me lands on the moment", async ({ page, request }) => {
  await signIn(page, request);
  await upload(page, join(SAMPLES, "pushup_interval.webm"), "pushup");
  await waitForResults(page);
  await expect(page.getByRole("heading", { name: /6 reps/ })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: "Angles" })).toBeVisible();
  await expect(page.getByText("Elbow", { exact: true }).first()).toBeVisible();
  await page.waitForTimeout(1800);

  // Pause inside a rep: the whole rep shows as one exposure over the video.
  const rep = await page.evaluate(() => {
    const video = document.querySelector("video") as HTMLVideoElement;
    video.pause();
    video.currentTime = 6.7;
    return video.currentTime;
  });
  expect(rep).toBeGreaterThan(0);
  await page.waitForTimeout(700);
  await shot(page, "18-pushup-paused");

  // Hovering the timeline previews the pose.
  const slider = page.getByRole("slider", { name: /Replay position/ });
  const box = (await slider.boundingBox())!;
  await page.mouse.move(box.x + box.width * 0.3, box.y + box.height / 2);
  await page.waitForTimeout(250);
  await shot(page, "18-pushup-scrub");
});

test("a corrupt file fails clearly, and an unsupported one is refused before uploading", async ({ page, request }) => {
  await signIn(page, request);
  await page.goto("/check");
  await page.getByTestId("file-input").setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hello") });
  await expect(page.getByRole("alert")).toContainText("isn't supported");
  await expect(page.getByRole("button", { name: "Check my form" })).toHaveCount(0);

  await page.getByTestId("file-input").setInputFiles({ name: "broken.mp4", mimeType: "video/mp4", buffer: Buffer.from("this is not a video") });
  await page.getByRole("button", { name: "Check my form" }).click();
  await expect(page.getByRole("heading", { name: /couldn't be checked/ })).toBeVisible({ timeout: 60_000 });
  await expect(page.getByRole("alert")).toContainText(/could not be/);
  await page.waitForTimeout(1400);
  await shot(page, "19-failed");
});

test("deleting a video removes the replay, keeps the measurements, and an old link explains itself", async ({ page, request }) => {
  await signIn(page, request);
  await upload(page, join(SAMPLES, "squat_demo.webm"), "squat");
  await waitForResults(page);
  const resultUrl = page.url();
  await page.getByRole("button", { name: "Delete my video now" }).click();
  await expect(page).toHaveURL(/\/history\/checks\/\d+/);
  await expect(page.getByText(/deleted as promised/)).toBeVisible();

  await page.goto(resultUrl);
  await expect(page.getByRole("heading", { name: /has been deleted|no longer here/ })).toBeVisible();
  await page.waitForTimeout(500);
  await shot(page, "20-replay-gone");
});

test("a photo gets position checks only, and says what a photo can't show", async ({ page, request }) => {
  const still = join(SAMPLES, "..", "..", "work", "stills", "squat_frontal_raise_2.6.jpg");
  test.skip(!existsSync(still), "Run the footage tests first to create the still");
  await signIn(page, request);
  await upload(page, still, "squat");
  await waitForResults(page);
  await expect(page.getByRole("heading", { name: /squat photo/ })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/A photo shows one moment/)).toBeVisible();
  await expect(page.getByText(/needs a video/).first()).toBeVisible();
  await page.waitForTimeout(1600);
  await shot(page, "21-photo");
});

test("teenagers can't get a plan until an adult will supervise", async ({ page }) => {
  await page.goto("/welcome/setup");
  await page.getByLabel("Your first name").fill("Teen");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("radio", { name: /Teen/ }).click();
  await expect(page.getByRole("heading", { name: /How much have you trained/ })).toBeVisible();
  await page.getByRole("radio", { name: /Beginner/ }).click();
  await expect(page.getByRole("heading", { name: /What do you want most/ })).toBeVisible();
  await page.getByRole("radio", { name: /General fitness/ }).click();
  await expect(page.getByRole("heading", { name: /What can you train with/ })).toBeVisible();
  await page.getByRole("radio", { name: /No equipment/ }).click();
  await expect(page.getByRole("heading", { name: /How much time/ })).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: /Anything we should work around/ })).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("checkbox", { name: /I've read this/ }).click();
  await expect(page.getByRole("button", { name: "Build my plan" })).toBeDisabled();
  await page.getByRole("checkbox", { name: /An adult will supervise/ }).click();
  await expect(page.getByRole("button", { name: "Build my plan" })).toBeEnabled();
});

test("on a training day, Today leads with that session, and nothing is cut off on a short screen", async ({ page, request }) => {
  await page.clock.setFixedTime(new Date("2026-11-09T10:00:00")); // A Monday, which this plan trains on.
  await signIn(page, request);
  for (const size of [{ width: 1440, height: 900 }, { width: 1280, height: 680 }]) {
    await page.setViewportSize(size);
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Monday\. Full body, about \d+ minutes\./ })).toBeVisible();
    await expect(page.getByRole("link", { name: "Start this session" })).toBeVisible();
    await page.waitForTimeout(1500);
    await shot(page, `22-today-training-${size.height}`);

    // Scroll down slowly: the week strip must be seen before the sheet slides over it.
    const strip = page.getByRole("list", { name: "This week" });
    await strip.scrollIntoViewIfNeeded();
    const box = (await strip.boundingBox())!;
    expect(box.y + box.height, "The week strip must be reachable on screen").toBeLessThanOrEqual(size.height);
  }
});

test("under reduced motion, the frieze is a still plate and nothing plays by itself", async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await signIn(page, request);
  await page.goto("/");
  await page.waitForTimeout(600);
  const painted = () =>
    page.evaluate(() => {
      const canvas = document.querySelector("canvas") as HTMLCanvasElement;
      const pixels = canvas.getContext("2d")!.getImageData(0, 0, canvas.width, canvas.height).data;
      let hash = 0;
      let inked = 0;
      for (let i = 3; i < pixels.length; i += 4) {
        if (pixels[i] > 0) {
          inked += 1;
          hash = (hash + pixels[i] * (i % 997)) % 1_000_003;
        }
      }
      return { inked, hash };
    });
  const first = await painted();
  await page.waitForTimeout(800);
  const second = await painted();
  expect(first.inked, "The plate should still be drawn").toBeGreaterThan(500);
  expect(second.hash, "A still plate must not change").toBe(first.hash);

  await upload(page, join(SAMPLES, "squat_demo.webm"), "squat");
  await waitForResults(page);
  await expect(page.getByTestId("overlay")).toBeVisible({ timeout: 30_000 });
  await page.waitForTimeout(800);
  expect(await page.locator("video").evaluate((video: HTMLVideoElement) => video.paused), "The replay must wait to be started").toBe(true);
  await expect(page.getByTestId("overlay")).toHaveAttribute("data-frame", "0");
});

test("measured smoothness: the frieze and the replay keep their frame rate", async ({ page, request }) => {
  await signIn(page, request);
  const measure = () =>
    page.evaluate(
      () =>
        new Promise<{ fps: number; long: number; worst: number }>((resolve) => {
          const gaps: number[] = [];
          let long = 0;
          const observer = new PerformanceObserver((list) => {
            long += list.getEntries().length;
          });
          observer.observe({ entryTypes: ["longtask"] });
          let last = performance.now();
          const started = last;
          const tick = (now: number) => {
            gaps.push(now - last);
            last = now;
            if (now - started < 3000) requestAnimationFrame(tick);
            else {
              observer.disconnect();
              resolve({ fps: 1000 / (gaps.reduce((a, b) => a + b, 0) / gaps.length), long, worst: Math.max(...gaps) });
            }
          };
          requestAnimationFrame(tick);
        }),
    );

  await page.goto("/");
  await page.waitForTimeout(1500);
  const frieze = await measure();
  console.log(`Frieze: ${frieze.fps.toFixed(0)} fps, ${frieze.long} long tasks, worst gap ${frieze.worst.toFixed(0)} ms`);
  expect(frieze.fps).toBeGreaterThan(45);
  expect(frieze.long).toBeLessThanOrEqual(1);

  await upload(page, join(SAMPLES, "squat_frontal_raise.webm"), "squat");
  await waitForResults(page);
  await expect(page.getByTestId("overlay")).toBeVisible({ timeout: 30_000 });
  await page.waitForTimeout(2500);
  const replay = await measure();
  const quality = await page.evaluate(() => {
    const stats = (document.querySelector("video") as HTMLVideoElement).getVideoPlaybackQuality();
    return { dropped: stats.droppedVideoFrames, total: stats.totalVideoFrames };
  });
  console.log(`Replay: ${replay.fps.toFixed(0)} fps, ${replay.long} long tasks, worst gap ${replay.worst.toFixed(0)} ms, ${quality.dropped} of ${quality.total} video frames dropped`);
  expect(replay.fps).toBeGreaterThan(45);
  expect(replay.long).toBeLessThanOrEqual(2);
  expect(quality.dropped / quality.total).toBeLessThan(0.05);
});

test("automated accessibility scan finds no serious problems, in either theme", async ({ page, request }) => {
  await signIn(page, request);
  const routes = ["/", "/plan", "/library", "/library/pushup", "/check", "/history", "/progress", "/me"];
  const problems: string[] = [];
  for (const theme of ["dark", "light"]) {
    await page.addInitScript((value) => localStorage.setItem("formvision.theme", value), theme);
    for (const route of routes) {
      await page.goto(route);
      await page.waitForLoadState("networkidle");
      await page.waitForTimeout(1500);
      const scan = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      for (const violation of scan.violations.filter((item) => item.impact === "serious" || item.impact === "critical")) {
        problems.push(`${theme} ${route}: ${violation.id} (${violation.nodes.length}): ${violation.nodes[0]?.target.join(" ")} ${violation.nodes[0]?.failureSummary?.split("\n")[1] ?? ""}`);
      }
    }
  }
  expect(problems, problems.join("\n")).toEqual([]);
});
