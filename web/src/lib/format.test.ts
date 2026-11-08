import { describe, expect, it } from "vitest";

import { countText, doseText, friendlyDate, isoDay, listSentence, mondayIndex, parseDay, startOfWeek, timecode, usesMinutes } from "./format";

const item = (sets: number, low: number, high: number, unit: "reps" | "seconds", per_side = false) => ({ sets, low, high, unit, per_side });

describe("doseText", () => {
  it("words each kind of prescription plainly", () => {
    expect(doseText(item(3, 8, 12, "reps"))).toBe("3 sets of 8 to 12 reps");
    expect(doseText(item(1, 8, 12, "reps"))).toBe("1 set of 8 to 12 reps");
    expect(doseText(item(2, 8, 12, "reps", true))).toBe("2 sets of 8 to 12 reps each side");
    expect(doseText(item(2, 20, 30, "seconds", true))).toBe("2 sets of 20 to 30 seconds each side");
    expect(doseText(item(1, 300, 480, "seconds"))).toBe("5 to 8 minutes");
    expect(doseText(item(1, 300, 300, "seconds"))).toBe("5 minutes");
  });

  it("enters long efforts in minutes", () => {
    expect(usesMinutes(item(1, 300, 480, "seconds"))).toBe(true);
    expect(usesMinutes(item(2, 20, 30, "seconds"))).toBe(false);
    expect(usesMinutes(item(3, 8, 12, "reps"))).toBe(false);
  });
});

describe("dates", () => {
  it("treats a stored day as local, so it never shifts across time zones", () => {
    expect(isoDay(parseDay("2026-11-08"))).toBe("2026-11-08");
    expect(isoDay(parseDay("2026-01-01"))).toBe("2026-01-01");
  });

  it("numbers days from Monday, matching the plan", () => {
    expect(mondayIndex(parseDay("2026-11-09"))).toBe(0);
    expect(mondayIndex(parseDay("2026-11-08"))).toBe(6);
    expect(isoDay(startOfWeek(parseDay("2026-11-08")))).toBe("2026-11-02");
  });

  it("says today and yesterday in words", () => {
    const today = parseDay("2026-11-08");
    expect(friendlyDate("2026-11-08", today)).toBe("Today");
    expect(friendlyDate("2026-11-07", today)).toBe("Yesterday");
    expect(friendlyDate("2026-11-01", today)).toContain("Nov");
  });
});

describe("text", () => {
  it("joins lists and pluralises", () => {
    expect(listSentence(["a"])).toBe("a");
    expect(listSentence(["a", "b", "c"])).toBe("a, b and c");
    expect(listSentence([])).toBe("");
    expect(countText(1, "rep")).toBe("1 rep");
    expect(countText(2, "rep")).toBe("2 reps");
  });

  it("formats clock times", () => {
    expect(timecode(0)).toBe("0:00");
    expect(timecode(65.9)).toBe("1:05");
    expect(timecode(-1)).toBe("0:00");
  });
});
