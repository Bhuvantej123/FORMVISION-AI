import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { SAMPLES, shot, waitForResults } from "./helpers";

const here = dirname(fileURLToPath(import.meta.url));
const DAY = 86_400_000;
const iso = (date: Date) => {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
};

/** Someone who has trained for weeks, logged through the real API. This is a test database only. */
async function seedTrainee(page: Page, request: APIRequestContext, name = `Tester ${Date.now() % 100000}`) {
  const created = await request.post("/api/v1/profiles", {
    data: { name, age_group: "adult", level: "beginner", goal: "general_fitness", equipment: "none", days_per_week: 4, minutes_per_session: 45, acknowledged_disclaimer: true },
  });
  const id = (await created.json()).data.id as number;
  const built = await request.post(`/api/v1/profiles/${id}/plan`);
  const plan = (await built.json()).data.plan as { sessions: { items: { exercise_id: string; sets: number; low: number; high: number; unit: "reps" | "seconds" }[] }[] };
  expect(plan.sessions.length).toBeGreaterThan(0);
  const items = plan.sessions[0].items;

  const today = new Date();
  const sessions = 18;
  for (let session = 0; session < sessions; session++) {
    const daysAgo = Math.round(((sessions - session) * 46) / sessions) - 1;
    const share = session / (sessions - 1);
    const response = await request.post(`/api/v1/profiles/${id}/workouts`, {
      data: {
        performed_on: iso(new Date(today.getTime() - daysAgo * DAY)),
        entries: items.map((item, position) => {
          const amount = Math.round(item.low + (item.high - item.low) * share) + (session % 3 === 0 ? 0 : 1);
          return {
            exercise_id: item.exercise_id,
            unit: item.unit,
            amounts: Array.from({ length: item.sets }, () => amount),
            target_sets: item.sets,
            target_low: item.low,
            target_high: item.high,
            effort: position === 1 && session > sessions - 4 ? "hard" : "ok",
            pain: position === 2 && session === sessions - 1,
          };
        }),
      },
    });
    expect(response.ok(), await response.text()).toBe(true);
  }
  await page.addInitScript((value) => localStorage.setItem("formvision.profile", String(value)), id);
  return id;
}

async function realCheck(page: Page, clip: string, exercise: string) {
  await page.goto(`/check?exercise=${exercise}`);
  await page.getByTestId("file-input").setInputFiles(join(SAMPLES, clip));
  await page.getByRole("button", { name: "Check my form" }).click();
  await waitForResults(page);
}

async function settle(page: Page, path: string, wait = 1500) {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(wait);
}

async function setTheme(page: Page, theme: "light" | "dark") {
  await page.evaluate((value) => {
    localStorage.setItem("formvision.theme", value);
    document.documentElement.dataset.theme = value;
  }, theme);
}

test("a real trainee's data, in both themes, for the design review", async ({ page, request }) => {
  await seedTrainee(page, request, test.info().project.name === "desktop" ? "Meera" : "Meera P");
  await realCheck(page, "squat_frontal_raise.webm", "squat");
  await realCheck(page, "squat_frontal_raise.webm", "squat");
  await realCheck(page, "lunge_forward.webm", "lunge");

  for (const theme of ["light", "dark"] as const) {
    await settle(page, "/", 200);
    await setTheme(page, theme);
    await settle(page, "/");
    await shot(page, `30-data-today-${theme}`, { fullPage: true });
    await settle(page, "/progress", 900);
    await shot(page, `31-data-progress-${theme}`, { fullPage: true });
    await settle(page, "/history", 600);
    await shot(page, `32-data-history-${theme}`, { fullPage: true });
  }

  // The charts and their tables tell the same story as the data.
  await settle(page, "/progress", 400);
  await expect(page.getByRole("heading", { name: /18 workouts logged/ })).toBeVisible();
  const table = page.getByRole("table", { name: "Workouts per week" });
  await page.getByText("See the numbers").first().click();
  await expect(table).toBeVisible();
  const weekTotal = await table.locator("tbody tr td:last-child").allTextContents();
  expect(weekTotal.map(Number).reduce((sum, value) => sum + value, 0)).toBeGreaterThan(0);
});

const ROUTES = ["/", "/plan", "/plan/log/0", "/library", "/library/pushup", "/check", "/progress", "/history", "/me"];
const SIZES = [
  { width: 320, height: 568 },
  { width: 390, height: 844 },
  { width: 768, height: 1024 },
  { width: 1366, height: 650 },
  { width: 1920, height: 1080 },
];

test("every screen fits every size: no sideways scrolling, and comfortable targets on phones", async ({ page, request }) => {
  test.skip((page.viewportSize()?.width ?? 0) < 600, "This test sets its own sizes");
  await seedTrainee(page, request);
  const problems: string[] = [];
  const small = new Map<string, string>();

  for (const size of SIZES) {
    await page.setViewportSize(size);
    for (const route of ROUTES) {
      await page.goto(route);
      await page.waitForLoadState("networkidle");
      await page.waitForTimeout(250);
      const sideways = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      if (sideways > 0) problems.push(`${route} at ${size.width}x${size.height} scrolls sideways by ${sideways}px`);

      if (size.width <= 390) {
        const targets = await page.evaluate(() => {
          const found: { name: string; width: number; height: number; inline: boolean }[] = [];
          for (const element of document.querySelectorAll<HTMLElement>('a, button, input:not([type="file"]), select, textarea, summary, [role="radio"], [role="tab"], [role="slider"]')) {
            const box = element.getBoundingClientRect();
            if (box.width === 0 || box.height === 0 || element.closest("[aria-hidden=true]") || element.tabIndex < 0) continue;
            const inline = getComputedStyle(element).display === "inline";
            found.push({ name: (element.getAttribute("aria-label") || element.textContent || element.tagName).trim().slice(0, 34), width: box.width, height: box.height, inline });
          }
          return found;
        });
        // 320 px is too narrow for seven 44 px days in a row, so there the bar is WCAG AA's 24 px.
        const floor = size.width < 360 ? 24 : 44;
        for (const target of targets) {
          if (!target.inline && (target.height < floor || target.width < floor)) small.set(`${size.width}px ${route}: ${target.name}`, `${Math.round(target.width)}x${Math.round(target.height)}`);
        }
      }
    }
    if (size.height === 650) {
      for (const route of ["/", "/plan", "/check", "/library"]) {
        await page.goto(route);
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(1200);
        await shot(page, `33-laptop-${route.replace(/\//g, "") || "today"}`);
      }
    }
  }

  expect(problems, problems.join("\n")).toEqual([]);
  expect([...small].map(([name, value]) => `${value}  ${name}`), "Targets too small on a phone").toEqual([]);
});

test("the dock stays readable over content, and doesn't block what's beside it", async ({ page, request }) => {
  await seedTrainee(page, request);
  await page.goto("/plan");
  await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
  const styles = await page.evaluate(() => {
    const nav = document.querySelector('nav[aria-label="Main"]') as HTMLElement;
    const dock = nav.querySelector("[data-dock]") as HTMLElement;
    return {
      navName: getComputedStyle(nav).viewTransitionName,
      navPointer: getComputedStyle(nav).pointerEvents,
      dockBlur: getComputedStyle(dock).backdropFilter,
    };
  });
  // A view transition name on the nav would make it a backdrop root, and the blur would see nothing.
  expect(styles.navName).toBe("none");
  expect(styles.navPointer).toBe("none");
  expect(styles.dockBlur).toContain("blur");
});

test("a search with no results says so, and offers a way back", async ({ page, request }) => {
  test.skip((page.viewportSize()?.width ?? 0) < 600, "The same logic at any size");
  await seedTrainee(page, request);
  await page.goto("/library");
  await page.getByRole("searchbox", { name: "Search exercises" }).fill("zzzz");
  await expect(page.getByText("Nothing matches that")).toBeVisible();
  await page.waitForTimeout(400);
  await shot(page, "35-library-empty");
});

test("a portrait phone clip keeps its shape, from the preview to the replay", async ({ page, request }, info) => {
  const root = join(here, "..", "..");
  const python = [join(root, ".venv", "Scripts", "python.exe"), join(root, ".venv", "bin", "python")].find(existsSync)!;
  const folder = join(here, "..", ".e2e-data");
  mkdirSync(folder, { recursive: true });
  // A different length for each screen size, so the second run can't finish too fast to see the preview.
  const seconds = info.project.name === "desktop" ? "12" : "11";
  const clip = join(folder, `portrait-${seconds}.mp4`);
  execFileSync(python, [join(here, "make_portrait_clip.py"), join(SAMPLES, "squat_frontal_raise.webm"), clip, seconds]);

  await seedTrainee(page, request);
  const viewport = page.viewportSize()!;
  await page.goto("/check?exercise=squat");
  await page.getByTestId("file-input").setInputFiles(clip);
  await page.getByRole("button", { name: "Check my form" }).click();

  // The preview takes the clip's shape, and fits the screen.
  const print = page.locator("[data-print]");
  await expect.poll(async () => {
    const box = await print.boundingBox();
    return box ? box.width / box.height : 9;
  }).toBeLessThan(0.62);
  const preview = (await print.boundingBox())!;
  expect(preview.height).toBeLessThanOrEqual(viewport.height * 0.7);
  await page.waitForTimeout(600);
  await shot(page, "36-portrait-progress");

  // The replay keeps the same shape, and the skeleton sits exactly on the picture.
  await waitForResults(page);
  const overlay = page.getByTestId("overlay");
  await expect(overlay).toBeVisible({ timeout: 30_000 });
  const video = (await page.locator("video").boundingBox())!;
  const canvas = (await overlay.boundingBox())!;
  expect(video.width / video.height).toBeGreaterThan(0.52);
  expect(video.width / video.height).toBeLessThan(0.6);
  expect(Math.abs(canvas.width - video.width)).toBeLessThanOrEqual(1);
  expect(Math.abs(canvas.height - video.height)).toBeLessThanOrEqual(1);
  expect(Math.abs(canvas.x - video.x)).toBeLessThanOrEqual(1);
  expect(Math.abs(canvas.y - video.y)).toBeLessThanOrEqual(1);
  expect(video.height).toBeLessThanOrEqual(viewport.height);
  await expect.poll(() => overlay.getAttribute("data-frame").then(Number), { timeout: 15_000 }).toBeGreaterThan(0);
  await page.waitForTimeout(1200);
  await shot(page, "36-portrait-results");
});

test("many saved people stay a short list, and nobody is hidden", async ({ page, request }) => {
  test.skip((page.viewportSize()?.width ?? 0) < 600, "The same logic at any size");
  for (let person = 0; person < 5; person++) {
    await request.post("/api/v1/profiles", {
      data: { name: `Family ${Date.now() % 100000} ${person}`, age_group: "adult", level: "beginner", goal: "general_fitness", equipment: "none", days_per_week: 3, minutes_per_session: 30, acknowledged_disclaimer: true },
    });
  }
  await page.goto("/welcome");
  const people = page.getByRole("button", { name: /^Continue as/ });
  await expect(people).toHaveCount(3);
  await page.waitForTimeout(1500);
  await shot(page, "37-welcome-many-people");
  await page.getByRole("button", { name: /^Show \d+ more$/ }).click();
  expect(await people.count()).toBeGreaterThanOrEqual(5);
});

test("on a phone, a training day's main action is on the first screen", async ({ page, request }) => {
  test.skip((page.viewportSize()?.width ?? 0) >= 600, "Phone only");
  await page.clock.setFixedTime(new Date("2026-11-09T10:00:00"));
  await seedTrainee(page, request);
  await page.goto("/");
  const start = page.getByRole("link", { name: "Start this session" });
  await expect(start).toBeVisible();
  await page.waitForTimeout(1500);
  await shot(page, "34-today-training");
  const button = (await start.boundingBox())!;
  const dock = (await page.locator("[data-dock]").boundingBox())!;
  expect(button.y + button.height).toBeLessThanOrEqual(dock.y);
});

test("everything works from the keyboard, including the replay", async ({ page, request }) => {
  test.skip((page.viewportSize()?.width ?? 0) < 600, "Keyboard use is the same at any size");
  await seedTrainee(page, request);
  await page.goto("/");
  await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();

  // A new screen puts focus on its headline, so a keyboard user starts at the top of the content.
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();

  // Tab reaches each dock destination, with a visible focus ring.
  const seen = new Set<string>();
  for (let press = 0; press < 40 && seen.size < 5; press++) {
    await page.keyboard.press("Tab");
    const focus = await page.evaluate(() => {
      const element = document.activeElement as HTMLElement;
      const style = getComputedStyle(element);
      return { inDock: !!element.closest('nav[aria-label="Main"]'), text: element.textContent?.trim() ?? "", ring: parseFloat(style.outlineWidth) };
    });
    if (focus.inDock) {
      expect(focus.ring, `Focus ring on ${focus.text}`).toBeGreaterThanOrEqual(2);
      seen.add(focus.text);
    }
  }
  expect([...seen]).toEqual(["Today", "Plan", "Check", "Library", "Progress"]);

  // Enter follows a dock link, and focus lands on the new screen's headline.
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Plan" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Your week." })).toBeFocused();

  // The replay, using only keys.
  await realCheck(page, "squat_frontal_raise.webm", "squat");
  const video = page.locator("video");
  await expect(page.getByTestId("overlay")).toBeVisible({ timeout: 30_000 });
  await video.focus();
  await page.waitForTimeout(600);
  const pausedBefore = await video.evaluate((element: HTMLVideoElement) => element.paused);
  await page.keyboard.press("Space");
  await expect.poll(() => video.evaluate((element: HTMLVideoElement) => element.paused)).toBe(!pausedBefore);
  if (!(await video.evaluate((element: HTMLVideoElement) => element.paused))) await page.keyboard.press("Space");
  await expect.poll(() => video.evaluate((element: HTMLVideoElement) => element.paused)).toBe(true);

  const overlay = page.getByTestId("overlay");
  await page.waitForTimeout(300);
  const before = Number(await overlay.getAttribute("data-frame"));
  await page.keyboard.press("ArrowRight");
  await expect.poll(async () => Number(await overlay.getAttribute("data-frame"))).toBe(before + 1);
  await page.keyboard.press("ArrowLeft");
  await expect.poll(async () => Number(await overlay.getAttribute("data-frame"))).toBe(before);

  const slider = page.getByRole("slider", { name: /Replay position/ });
  await slider.focus();
  await page.keyboard.press("End");
  await expect.poll(async () => Number(await slider.getAttribute("aria-valuenow"))).toBeGreaterThan(20);
  await page.keyboard.press("Home");
  await expect.poll(async () => Number(await slider.getAttribute("aria-valuenow"))).toBeLessThan(1);

  const plate = page.getByRole("button", { name: "Rep 2: play on a loop" });
  await plate.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: /Looping rep 2/ })).toBeVisible();

  // On a short student laptop, the video, the controls and the timeline all fit on one screen.
  await page.setViewportSize({ width: 1366, height: 650 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(700);
  await shot(page, "33-laptop-results");
  const timeline = (await slider.boundingBox())!;
  expect(timeline.y + timeline.height, "The timeline should fit on the first screen").toBeLessThanOrEqual(650);
});
