import clsx from "clsx";
import type { KeyboardEvent, MouseEvent } from "react";

import type { Profile } from "@/api/types";

export const LEVEL_HELP: Record<string, string> = {
  beginner: "New to regular exercise, or coming back after a long break.",
  intermediate: "Training regularly for at least a few months.",
  advanced: "Years of consistent training.",
  veteran: "Long-time trainee who wants hard work that's kind to the joints.",
};

export const GOAL_HELP: Record<string, string> = {
  general_fitness: "Feel fitter and stronger all round.",
  strength: "Get stronger, with more demanding sets.",
  weight_management: "Move more. This covers exercise only, with no diet advice.",
  flexibility: "Loosen up, with more stretching.",
  mobility: "Move more freely, with balance work.",
};

export const EQUIPMENT_HELP: Record<string, string> = {
  none: "Just you, a chair and some floor space.",
  home: "Things like dumbbells, resistance bands or a step.",
  gym: "Full access to a gym.",
};

export const LIMITATION_HELP: Record<string, string> = {
  knee: "We'll leave out moves that load the knees heavily.",
  lower_back: "We'll leave out moves that load the lower back.",
  shoulder: "We'll leave out moves that load the shoulders heavily.",
  wrist: "We'll leave out moves that put weight through the wrists.",
  balance: "We'll leave out moves on one leg without support.",
  other: "The app can't adjust for this, so please ask a professional which exercises suit you.",
};

export interface Choice {
  value: string;
  label: string;
  help?: string;
}

interface AnswerGroupProps {
  label: string;
  choices: Choice[];
  value: string | undefined;
  onChange: (value: string, viaPointer: boolean) => void;
  large?: boolean;
}

/** A single choice as large rows. Arrow keys move between them, as in any radio group. */
export function AnswerGroup({ label, choices, value, onChange, large = true }: AnswerGroupProps) {
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!["ArrowDown", "ArrowUp", "ArrowRight", "ArrowLeft"].includes(event.key)) return;
    event.preventDefault();
    const step = event.key === "ArrowDown" || event.key === "ArrowRight" ? 1 : -1;
    const current = choices.findIndex((choice) => choice.value === value);
    const next = choices[(current + step + choices.length) % choices.length];
    onChange(next.value, false);
    const buttons = event.currentTarget.querySelectorAll<HTMLButtonElement>("[role=radio]");
    buttons[choices.indexOf(next)]?.focus();
  };
  return (
    <div role="radiogroup" aria-label={label} onKeyDown={onKeyDown} className="flex flex-col gap-2.5">
      {choices.map((choice, index) => {
        const checked = choice.value === value;
        return (
          <button
            key={choice.value}
            type="button"
            role="radio"
            aria-checked={checked}
            tabIndex={checked || (value === undefined && index === 0) ? 0 : -1}
            className="answer"
            onClick={(event: MouseEvent) => onChange(choice.value, event.detail > 0)}
          >
            <span className={clsx("block", large ? "title" : "subtitle")}>{choice.label}</span>
            {choice.help && <span className={clsx("mt-0.5 block text-[0.92rem] leading-snug", checked ? "opacity-85" : "muted")}>{choice.help}</span>}
          </button>
        );
      })}
    </div>
  );
}

interface MultiAnswerProps {
  label: string;
  choices: Choice[];
  values: string[];
  onChange: (values: string[]) => void;
}

export function MultiAnswer({ label, choices, values, onChange }: MultiAnswerProps) {
  return (
    <div role="group" aria-label={label} className="flex flex-col gap-2.5">
      {choices.map((choice) => {
        const checked = values.includes(choice.value);
        return (
          <button
            key={choice.value}
            type="button"
            role="checkbox"
            aria-checked={checked}
            className="answer"
            onClick={() => onChange(checked ? values.filter((value) => value !== choice.value) : [...values, choice.value])}
          >
            <span className="subtitle block">{choice.label}</span>
            {choice.help && <span className={clsx("mt-0.5 block text-[0.92rem] leading-snug", checked ? "opacity-85" : "muted")}>{choice.help}</span>}
          </button>
        );
      })}
    </div>
  );
}

/** Days as frames in a strip: the week you are signing up for, drawn as you choose it. */
export function DaysPicker({ value, onChange, min, max }: { value: number; onChange: (days: number) => void; min: number; max: number }) {
  const days = Array.from({ length: max - min + 1 }, (_, i) => min + i);
  return (
    <div role="radiogroup" aria-label="Days per week" className="grid grid-cols-7 gap-1 sm:gap-2.5">
      {days.map((day) => (
        <button key={day} type="button" role="radio" aria-checked={day === value} aria-label={`${day} ${day === 1 ? "day" : "days"} a week`} onClick={() => onChange(day)} className="group min-w-0 rounded-md">
          <span className={clsx("frame block h-16 w-full border-[1.5px] sm:h-20", day <= value ? "border-ink bg-ink" : "border-line-strong group-hover:bg-ink/10")} />
          <span className={clsx("num mt-2 block text-center text-[1.05rem] font-[650]", day === value ? "text-ink" : "faint")}>{day}</span>
        </button>
      ))}
    </div>
  );
}

const MINUTE_CHOICES = [10, 15, 20, 30, 45, 60, 90, 120];

export function MinutesPicker({ value, onChange }: { value: number; onChange: (minutes: number) => void }) {
  return (
    <div role="radiogroup" aria-label="Minutes per session" className="flex flex-wrap gap-2">
      {MINUTE_CHOICES.map((minutes) => (
        <button key={minutes} type="button" role="radio" aria-checked={minutes === value} aria-current={minutes === value} onClick={() => onChange(minutes)} className="chip num min-w-[3.6rem] justify-center text-[1rem]">
          {minutes}
        </button>
      ))}
    </div>
  );
}

export type DraftProfile = Partial<Profile> & Pick<Profile, "days_per_week" | "minutes_per_session" | "limitations" | "acknowledged_disclaimer" | "adult_supervision_confirmed">;

export function CheckLine({ checked, onChange, children }: { checked: boolean; onChange: (checked: boolean) => void; children: string }) {
  return (
    <button type="button" role="checkbox" aria-checked={checked} onClick={() => onChange(!checked)} className="flex w-full items-start gap-3.5 rounded-xl py-2 text-left">
      <span className={clsx("mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg border-[1.5px] transition-colors duration-150", checked ? "border-ink bg-ink text-ground" : "border-line-strong")}>
        {checked && (
          <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
            <path d="M4 10.5 8.2 14.5 16 5.5" />
          </svg>
        )}
      </span>
      <span>{children}</span>
    </button>
  );
}
