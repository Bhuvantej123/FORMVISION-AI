import { expect, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
export const SAMPLES = join(here, "..", "..", "data", "samples", "commons");
const SHOTS = join(here, "..", "..", "data", "qa", "frontend");

/** Evidence for design reviews. Kept out of Git, because captures can show real video frames. */
export async function shot(page: Page, name: string, options: { fullPage?: boolean } = {}) {
  mkdirSync(SHOTS, { recursive: true });
  const viewport = page.viewportSize();
  const device = viewport && viewport.width < 600 ? "phone" : "desktop";
  await page.screenshot({ path: join(SHOTS, `${device}-${name}.png`), fullPage: options.fullPage ?? false, animations: "disabled" });
}

export interface PersonOptions {
  name: string;
  age?: RegExp;
  level?: RegExp;
  goal?: RegExp;
  equipment?: RegExp;
}

/** The real onboarding journey, by the labels a person sees. */
export async function onboard(page: Page, { name, age = /Adult/, level = /Beginner/, goal = /General fitness/, equipment = /No equipment/ }: PersonOptions) {
  await page.goto("/");
  await expect(page).toHaveURL(/\/welcome/);
  await page.getByRole("link", { name: "Get started" }).click();

  await page.getByLabel("Your first name").fill(name);
  await page.getByRole("button", { name: "Continue" }).click();

  await page.getByRole("radio", { name: age }).click();
  await expect(page.getByRole("heading", { name: /How much have you trained/ })).toBeVisible();
  await page.getByRole("radio", { name: level }).click();
  await expect(page.getByRole("heading", { name: /What do you want most/ })).toBeVisible();
  await page.getByRole("radio", { name: goal }).click();
  await expect(page.getByRole("heading", { name: /What can you train with/ })).toBeVisible();
  await page.getByRole("radio", { name: equipment }).click();
  await expect(page.getByRole("heading", { name: /How much time/ })).toBeVisible();
}

export async function finishOnboarding(page: Page) {
  await page.getByRole("radio", { name: "4 days a week" }).click();
  await page.getByRole("radio", { name: "45", exact: true }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: /Anything we should work around/ })).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: /Before we build your plan/ })).toBeVisible();
  await expect(page.getByText(/not a substitute/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Build my plan" })).toBeDisabled();
  await page.getByRole("checkbox", { name: /I've read this/ }).click();
  await page.getByRole("button", { name: "Build my plan" }).click();
  await expect(page).toHaveURL(/\/$/);
}

/** Wait for a real analysis to finish, however long the pose model takes. */
export async function waitForResults(page: Page) {
  await expect(page).toHaveURL(/\/check\/jobs\/[0-9a-f]+\/result/, { timeout: 200_000 });
}
