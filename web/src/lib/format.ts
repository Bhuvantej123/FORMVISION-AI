// Display text only. Numbers come from the API and are never estimated here.
import type { CheckStatus, PlanItem, Session } from "@/api/types";

export const DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export const humanize = (text: string) => {
  const spaced = text.replace(/_/g, " ");
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
};

/** Monday is 0, matching the API's session days. */
export const mondayIndex = (date: Date) => (date.getDay() + 6) % 7;

/** Parse YYYY-MM-DD as a local date, so it never shifts a day across time zones. */
export function parseDay(iso: string): Date {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day);
}

export function isoDay(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export function startOfWeek(date: Date): Date {
  const start = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  start.setDate(start.getDate() - mondayIndex(start));
  return start;
}

export function friendlyDate(iso: string, today = new Date()): string {
  const date = parseDay(iso);
  const days = Math.round((parseDay(isoDay(today)).getTime() - date.getTime()) / 86_400_000);
  if (days === 0) return "Today";
  if (days === 1) return "Yesterday";
  const sameYear = date.getFullYear() === today.getFullYear();
  return date.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", year: sameYear ? undefined : "numeric" });
}

export const monthHeading = (iso: string) => parseDay(iso).toLocaleDateString("en-GB", { month: "long", year: "numeric" });

export function sessionTitle(kind: Session["kind"]): string {
  return { full_body: "Full body", upper: "Upper body", lower: "Lower body", movement: "Easy movement" }[kind];
}

const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? "" : "s"}`;

function minutes(seconds: number): string {
  const value = Math.round((seconds / 60) * 2) / 2;
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

/** "3 sets of 8 to 12 reps", "2 sets of 20 to 30 seconds each side", "5 to 8 minutes". */
export function doseText(item: Pick<PlanItem, "sets" | "low" | "high" | "unit" | "per_side">): string {
  const side = item.per_side ? " each side" : "";
  if (item.unit === "seconds" && item.sets === 1 && item.low >= 120) {
    return item.low === item.high ? `${minutes(item.low)} minutes` : `${minutes(item.low)} to ${minutes(item.high)} minutes`;
  }
  const unit = item.unit === "reps" ? "reps" : "seconds";
  return `${plural(item.sets, "set")} of ${item.low} to ${item.high} ${unit}${side}`;
}

/** True when the planned amount is better entered in minutes. */
export const usesMinutes = (item: Pick<PlanItem, "unit" | "sets" | "low">) => item.unit === "seconds" && item.sets === 1 && item.low >= 120;

export function listSentence(items: string[]): string {
  if (items.length <= 1) return items[0] ?? "";
  return `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

export function clockTime(iso: string): string {
  return new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
}

export function seconds(value: number): string {
  return `${value.toFixed(value < 10 ? 1 : 0)} s`;
}

export function timecode(totalSeconds: number): string {
  const whole = Math.max(0, Math.floor(totalSeconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

export const STATUS_TEXT: Record<CheckStatus, string> = {
  good: "Good",
  borderline: "Borderline",
  possible_issue: "Possible issue",
  could_not_assess: "Couldn't assess",
};

export const VIEW_TEXT: Record<string, string> = {
  side: "from the side",
  front: "from the front or back",
  oblique: "from an in-between angle",
  unknown: "from an unknown angle",
};

export const EXERCISE_NAMES: Record<string, string> = { squat: "Squat", pushup: "Push-up", plank: "Plank", lunge: "Lunge" };

export const countText = plural;
