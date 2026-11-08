import { describe, expect, it } from "vitest";

import { frameIndexAt, frameOfMs, jointIndex, LM, pointAt, repAtMs, sideOf, timeOfFrame } from "./frames";

describe("frameIndexAt", () => {
  it.each([24, 25, 30, 60])("maps every frame's presentation time back to that frame at %i fps", (fps) => {
    const count = fps * 300; // Five minutes: long enough to expose any accumulated drift.
    for (let frame = 0; frame < count; frame++) {
      expect(frameIndexAt(frame / fps, fps, count)).toBe(frame);
    }
  });

  it("survives the microsecond rounding browsers apply to a frame's time", () => {
    const fps = 30;
    for (let frame = 1; frame < 3000; frame++) {
      const truncated = Math.floor((frame / fps) * 1e6) / 1e6;
      expect(frameIndexAt(truncated, fps, 3000)).toBe(frame);
    }
  });

  it("stays on a frame until the next one is due", () => {
    expect(frameIndexAt(0.5 / 30, 30, 100)).toBe(0);
    expect(frameIndexAt(0.9 / 30, 30, 100)).toBe(0);
    expect(frameIndexAt(1.0 / 30, 30, 100)).toBe(1);
  });

  it("never leaves the track", () => {
    expect(frameIndexAt(-1, 30, 100)).toBe(0);
    expect(frameIndexAt(999, 30, 100)).toBe(99);
    expect(frameIndexAt(1, 30, 0)).toBe(0);
    expect(frameIndexAt(1, 0, 100)).toBe(0);
  });
});

describe("seeking", () => {
  it("lands on the frame it asked for, at any frame rate", () => {
    for (const fps of [24, 25, 30, 60]) {
      for (let frame = 0; frame < 900; frame += 7) {
        expect(frameIndexAt(timeOfFrame(frame, fps), fps, 900)).toBe(frame);
      }
    }
  });

  it("converts milliseconds to the nearest frame, clamped to the clip", () => {
    expect(frameOfMs(1000, 30, 100)).toBe(30);
    expect(frameOfMs(1016, 30, 100)).toBe(30);
    expect(frameOfMs(1017, 30, 100)).toBe(31);
    expect(frameOfMs(99_999, 30, 100)).toBe(99);
    expect(frameOfMs(-5, 30, 100)).toBe(0);
  });
});

describe("landmarks", () => {
  it("knows each side and reads a flat frame", () => {
    expect(sideOf(LM.leftKnee)).toBe("left");
    expect(sideOf(LM.rightKnee)).toBe("right");
    expect(sideOf(LM.nose)).toBeNull();
    expect(jointIndex("knee", "right")).toBe(26);
    const frame = new Array(99).fill(0);
    frame[25 * 3] = 0.1;
    frame[25 * 3 + 1] = 0.2;
    frame[25 * 3 + 2] = 0.3;
    expect(pointAt(frame, 25)).toEqual({ x: 0.1, y: 0.2, visibility: 0.3 });
  });
});

describe("repAtMs", () => {
  const reps = [
    { start_ms: 1000, end_ms: 2000 },
    { start_ms: 3000, end_ms: 4000 },
  ];
  it("finds the rep containing a moment, or none", () => {
    expect(repAtMs(reps, 500)).toBeNull();
    expect(repAtMs(reps, 1500)).toBe(0);
    expect(repAtMs(reps, 2500)).toBeNull();
    expect(repAtMs(reps, 4000)).toBe(1);
    expect(repAtMs([], 100)).toBeNull();
  });
});
