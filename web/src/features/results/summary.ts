// The headline facts, counted from the backend's results. There is deliberately no overall score.
import type { AnalysisResult } from "@/api/types";
import { countText, VIEW_TEXT } from "@/lib/format";

type Summarised = Pick<AnalysisResult, "checks" | "media_type" | "photo_phase" | "exercise_name" | "hold" | "rep_count" | "view">;

export function resultHeadline(result: Summarised): { lines: string[]; detail: string } {
  const checks = result.checks ?? [];
  const flagged = checks.filter((check) => check.status === "possible_issue").length;
  const borderline = checks.filter((check) => check.status === "borderline").length;
  const unassessed = checks.filter((check) => check.status === "could_not_assess").length;
  const assessed = checks.length - unassessed;

  let first: string;
  if (result.media_type === "photo") {
    first = `Your ${result.exercise_name.toLowerCase()} photo.`;
  } else if (result.hold) {
    first = `Held for ${Math.round(result.hold.duration_s)} seconds.`;
  } else {
    first = `${countText(result.rep_count ?? 0, "rep")}.`;
  }

  let second: string;
  if (flagged > 0) second = `${flagged} ${flagged === 1 ? "thing" : "things"} to work on.`;
  else if (borderline > 0) second = `${borderline} to keep an eye on.`;
  else if (assessed > 0) second = "Nothing flagged from this angle.";
  else second = "No checks could run from this angle.";

  const angle = VIEW_TEXT[result.view.kind] ?? "";
  const parts = [result.media_type === "photo" ? `Taken ${angle}.` : `Filmed ${angle}.`];
  if (assessed > 0) parts.push(`${countText(assessed, "check")} ran.`);
  if (unassessed > 0) parts.push(`${unassessed} couldn't run, and the reasons are below.`);
  return { lines: [first, second], detail: parts.join(" ") };
}
