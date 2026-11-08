import { expect, test } from "@playwright/test";
import { join } from "node:path";

import { finishOnboarding, onboard, SAMPLES, shot, waitForResults } from "./helpers";

// One person's whole journey, against the real API, the real pose model and a real clip.
test("complete journey: setup, plan, form check, replay, logging, history and progress", async ({ page }, info) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" && !message.text().includes("404")) errors.push(message.text());
  });

  const name = `Asha ${info.project.name}`;

  await page.goto("/welcome");
  await expect(page.getByRole("heading", { name: /how you move/ })).toBeVisible();
  await page.waitForTimeout(1500);
  await shot(page, "01-welcome");

  await onboard(page, { name });
  await shot(page, "02-setup-time");
  await finishOnboarding(page);

  // Today
  await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
  await page.waitForTimeout(1800);
  await shot(page, "03-today");
  await expect(page.getByText("You haven't checked your form yet")).toBeAttached();
  await shot(page, "03-today-full", { fullPage: true });

  // Plan
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Plan" }).click();
  await expect(page.getByRole("heading", { name: "Your week." })).toBeVisible();
  await expect(page.getByText(/not a substitute/)).toBeAttached();
  await expect(page.getByRole("tab")).toHaveCount(7);
  await page.waitForTimeout(600);
  await shot(page, "04-plan");
  await shot(page, "04-plan-full", { fullPage: true });

  // Library and a detail page
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Library" }).click();
  await expect(page.getByRole("heading", { name: "Exercises." })).toBeVisible();
  await page.getByRole("searchbox", { name: "Search exercises" }).fill("glutes");
  await expect(page.getByRole("link", { name: /Glute bridge/ })).toBeVisible();
  await page.waitForTimeout(400);
  await shot(page, "05-library");
  await page.getByRole("searchbox", { name: "Search exercises" }).fill("");
  await page.getByRole("link", { name: /^Push-up/ }).click();
  await expect(page.getByRole("heading", { name: "How to do it" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Easier and harder" })).toBeVisible();
  await page.waitForTimeout(500);
  await shot(page, "06-exercise");
  await shot(page, "06-exercise-full", { fullPage: true });

  // Check my form: upload a real clip
  await page.goto("/check?exercise=squat");
  await expect(page.getByRole("heading", { name: /your form/ })).toBeVisible();
  await page.waitForTimeout(1500);
  await shot(page, "07-check");
  await page.getByTestId("file-input").setInputFiles(join(SAMPLES, "squat_frontal_raise.webm"));
  await page.getByRole("button", { name: "Check my form" }).click();
  await expect(page).toHaveURL(/\/check\/jobs\/[0-9a-f]+/);
  await expect(page.getByRole("progressbar", { name: "Check progress" })).toBeVisible();
  await page.waitForTimeout(3500);
  await shot(page, "08-progress");

  // Results
  await waitForResults(page);
  await expect(page.getByRole("heading", { name: /6 reps/ })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("slider", { name: /Replay position/ })).toBeVisible();
  const overlay = page.getByTestId("overlay");
  await expect(overlay).toBeVisible();
  await expect.poll(() => overlay.getAttribute("data-frame").then(Number), { timeout: 15_000 }).toBeGreaterThan(0);

  // The video really plays in the browser.
  const playable = await page.locator("video").evaluate((video: HTMLVideoElement) => ({ width: video.videoWidth, error: video.error?.message ?? null }));
  expect(playable.error).toBeNull();
  expect(playable.width).toBeGreaterThan(0);

  await page.waitForTimeout(2200);
  await shot(page, "09-results");
  await shot(page, "09-results-full", { fullPage: true });

  // Honest states and limits
  await expect(page.getByRole("heading", { name: "What couldn't be checked" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "How sure is this?" })).toBeVisible();
  await expect(page.getByText("Lower-back rounding").first()).toBeVisible();
  await expect(page.getByText(/still being tuned/)).toBeVisible();

  // A rep plate loops that rep.
  await page.getByRole("button", { name: "Rep 2: play on a loop" }).scrollIntoViewIfNeeded();
  await page.getByRole("button", { name: "Rep 2: play on a loop" }).click();
  await expect(page.getByRole("button", { name: /Looping rep 2/ })).toBeVisible();

  // Log what was really done, with an entry that reports pain.
  await page.goto("/plan");
  await expect(page.getByRole("heading", { name: "Your week." })).toBeVisible();
  const planned = page.locator("[role=tab]").filter({ hasNot: page.locator(".bg-line\\/40") });
  await planned.first().click();
  await page.getByRole("link", { name: "Log this workout" }).click();
  await expect(page.getByRole("heading", { name: "Log this workout." })).toBeVisible();
  await page.getByRole("button", { name: "Log this workout" }).click();
  await expect(page.getByRole("alert")).toContainText("at least one exercise");

  const firstSet = page.locator('input[type="number"]').first();
  await firstSet.fill("10");
  await page.getByRole("radio", { name: "About right" }).first().click();
  await page.waitForTimeout(400);
  await shot(page, "10-log");
  await page.getByRole("button", { name: "Log this workout" }).click();
  await expect(page).toHaveURL(/\/$/);

  // History shows both the workout and the saved check.
  await page.goto("/history");
  await expect(page.getByRole("heading", { name: "Your history." })).toBeVisible();
  await expect(page.getByText(/Workout: Bodyweight squat/)).toBeVisible();
  await expect(page.getByText(/Form check, squat/)).toBeVisible();
  await page.waitForTimeout(500);
  await shot(page, "11-history");

  // A saved check says plainly that the video is gone.
  await page.getByRole("link", { name: /Form check, squat/ }).click();
  await expect(page.getByText(/deleted as promised/)).toBeVisible();
  await page.waitForTimeout(400);
  await shot(page, "12-saved-check");

  // Progress uses only real data.
  await page.goto("/progress");
  await expect(page.getByRole("heading", { name: /1 workout logged/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Workouts each week" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Your form checks" })).toBeVisible();
  await page.waitForTimeout(600);
  await shot(page, "13-progress");
  await shot(page, "13-progress-full", { fullPage: true });

  // Theme flips, and survives a reload.
  const before = await page.locator("html").getAttribute("data-theme");
  await page.goto("/me");
  await page.getByRole("button", { name: /Switch to (light|dark) mode/ }).click();
  await expect.poll(() => page.locator("html").getAttribute("data-theme")).not.toBe(before);
  await page.waitForTimeout(800);
  await page.goto("/");
  await page.waitForTimeout(1800);
  await shot(page, "14-today-other-theme");
  await page.goto("/plan");
  await page.waitForTimeout(800);
  await shot(page, "15-plan-other-theme");

  // Real data in the second theme, for the design review.
  await page.goto("/");
  await page.waitForTimeout(1800);
  await shot(page, "14-today-other-theme-full", { fullPage: true });
  await page.goto("/progress");
  await page.waitForTimeout(800);
  await shot(page, "16-progress-other-theme-full", { fullPage: true });
  await page.goto("/library");
  await page.waitForTimeout(800);
  await shot(page, "17-library-other-theme");

  // Delete everything, and end up back at the start.
  await page.goto("/me");
  await page.getByRole("button", { name: "Delete my data" }).click();
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page).toHaveURL(/\/welcome/);

  expect(errors, `Browser errors:\n${errors.join("\n")}`).toEqual([]);
});
