import { expect, test } from "@playwright/test";

import { finishOnboarding, onboard, shot } from "./helpers";

// Two pretend cameras. They show a test pattern, so the app must also say that nobody is in view.
test.use({
  permissions: ["camera"],
  launchOptions: { args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream=device-count=2"] },
});

test("a live check works on a phone, with either camera", async ({ page }, testInfo) => {
  await onboard(page, { name: `Meera ${testInfo.project.name}` });
  await finishOnboarding(page);
  await page.goto("/check?exercise=squat");
  await page.getByRole("link", { name: /check it live/ }).click();

  const phone = (page.viewportSize()?.width ?? 0) < 600;
  const start = page.getByRole("button", { name: "Start live check" });
  const picture = page.locator("[data-camera]");
  await expect(start).toBeVisible();
  await expect(picture).toHaveAttribute("data-camera", phone ? "environment" : "user");

  if (phone) {
    await expect(start).toBeInViewport({ ratio: 1 }); // In reach without scrolling
    await expect(picture).toHaveCSS("scale", "none"); // The back camera is not mirrored
    await page.getByRole("button", { name: "Use front camera" }).click();
    await expect(picture).toHaveAttribute("data-camera", "user");
    await expect(picture).not.toHaveCSS("scale", "none");
    await page.getByRole("button", { name: "Use back camera" }).click();
    await expect(picture).toHaveAttribute("data-camera", "environment");
  }
  // The camera now chosen is really delivering pictures, not just selected.
  const playedTo = () => page.locator("video").evaluate((v: HTMLVideoElement) => (v.videoWidth > 0 ? v.currentTime : 0));
  const before = await playedTo();
  await expect.poll(playedTo).toBeGreaterThan(before + 0.3);
  await shot(page, "live-ready");

  await start.click();
  const stop = page.getByRole("button", { name: "Stop and see results" });
  await expect(stop).toBeEnabled({ timeout: 20_000 });
  await expect(stop).toBeInViewport({ ratio: 1 });
  await expect(page.getByRole("button", { name: "Use front camera" })).toHaveCount(0); // No switching mid-set
  if (phone) {
    const stage = await page.locator("[data-live-stage]").boundingBox();
    expect(stage).toEqual({ x: 0, y: 0, ...page.viewportSize() });
  }
  await expect(page.getByText("0", { exact: true }).filter({ visible: true })).toBeVisible();
  await page.waitForTimeout(4000);
  await shot(page, "live-set");

  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(start).toBeVisible();
});
