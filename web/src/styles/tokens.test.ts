import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Contrast is measured, so an accessibility bar can't quietly regress. AA is 4.5:1 for text, 3:1 for marks.
const css = readFileSync(join(__dirname, "tokens.css"), "utf-8");

function theme(name: "dark" | "light"): Record<string, string> {
  const block = name === "dark" ? css.slice(css.indexOf(":root,"), css.indexOf('[data-theme="light"]')) : css.slice(css.indexOf('[data-theme="light"]'), css.lastIndexOf(":root {"));
  return Object.fromEntries([...block.matchAll(/(--[\w-]+):\s*(#[0-9a-f]{6})/gi)].map((match) => [match[1], match[2]]));
}

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16) / 255);
  const [r, g, b] = channels.map((value) => (value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

describe.each(["dark", "light"] as const)("%s theme", (name) => {
  const tokens = theme(name);
  const surfaces = ["--ground", "--plate"];

  it.each(surfaces)("reading text meets AA on %s", (surface) => {
    expect(contrast(tokens["--ink"], tokens[surface])).toBeGreaterThanOrEqual(7);
    expect(contrast(tokens["--ink-2"], tokens[surface])).toBeGreaterThanOrEqual(4.5);
    expect(contrast(tokens["--ink-3"], tokens[surface])).toBeGreaterThanOrEqual(4.5);
  });

  it.each(surfaces)("status marks stand out on %s", (surface) => {
    for (const status of ["--good", "--borderline", "--issue", "--na"]) {
      expect(contrast(tokens[status], tokens[surface]), status).toBeGreaterThanOrEqual(3);
    }
  });

  it.each(surfaces)("warning text in the issue colour is readable on %s", (surface) => {
    expect(contrast(tokens["--issue"], tokens[surface])).toBeGreaterThanOrEqual(4.5);
  });

  it("uses only blue and white, plus the four status colours", () => {
    const allowed = new Set(["--ground", "--ground-deep", "--plate", "--plate-2", "--ink", "--ink-2", "--ink-3", "--good", "--borderline", "--issue", "--na", "--on-accent"]);
    expect(Object.keys(tokens).filter((key) => !allowed.has(key))).toEqual([]);
  });
});

it("keeps the theatre readable in both themes, because video is always watched in the dark", () => {
  const theatre = css.match(/--theatre:\s*(#[0-9a-f]{6})/i)![1];
  const dark = theme("dark");
  expect(contrast(dark["--ink"], theatre)).toBeGreaterThanOrEqual(7);
  expect(contrast(dark["--ink-2"], theatre)).toBeGreaterThanOrEqual(4.5);
});
