import clsx from "clsx";

import { DAY_NAMES } from "@/lib/format";

export interface StripDay {
  planned: boolean;
  done: boolean;
  today: boolean;
  title?: string;
}

interface WeekStripProps {
  days: StripDay[];
  selected?: number;
  onSelect?: (day: number) => void;
  className?: string;
}

/** The week as exposures: tall frames are training days, filled once logged. Rest days stay low stubs. */
export function WeekStrip({ days, selected, onSelect, className }: WeekStripProps) {
  return (
    <div role={onSelect ? "tablist" : "list"} aria-label="This week" className={clsx("grid grid-cols-7 gap-1 sm:gap-2.5", className)}>
      {days.map((day, index) => {
        const state = day.done ? "logged" : day.planned ? "planned" : "rest day";
        const details = `: ${day.title ?? state}${day.done && day.title ? ", logged" : ""}${day.today ? ", today" : ""}`;
        const word = DAY_NAMES[index];
        const tall = day.done || day.planned;
        const chosen = selected === index;
        const body = (
          <>
            <span className="relative block h-14 w-full sm:h-20 short:h-14">
              <span
                className={clsx(
                  "frame absolute inset-x-0 bottom-0 block",
                  tall ? "top-0" : "h-2.5",
                  day.done && "bg-ink",
                  !day.done && day.planned && (chosen ? "border-[1.5px] border-ink bg-[color-mix(in_oklab,var(--ink)_20%,var(--ground))]" : clsx("border-[1.5px] bg-[color-mix(in_oklab,var(--ink)_5%,var(--ground))]", day.today ? "border-ink" : "border-line-strong")),
                  !tall && (chosen ? "bg-ink/70" : "bg-line-strong/70"),
                )}
              />
            </span>
            <span className={clsx("label relative mt-2.5 block pb-2.5 text-center", day.today || chosen ? "text-ink" : "faint")}>
              {/* The spoken name is built from the visible letters, so voice control can find it. */}
              <span className="sm:hidden">
                {word[0]}
                <span className="sr-only">{word.slice(1)}</span>
              </span>
              <span className="hidden sm:inline">
                {word.slice(0, 3)}
                <span className="sr-only">{word.slice(3)}</span>
              </span>
              <span className="sr-only">{details}</span>
              {day.today && <span className="absolute bottom-0 left-1/2 block size-1.5 -translate-x-1/2 rounded-full bg-ink" />}
            </span>
          </>
        );
        return onSelect ? (
          <button key={index} type="button" role="tab" aria-selected={chosen} onClick={() => onSelect(index)} className="group min-w-0 rounded-md">
            {body}
          </button>
        ) : (
          <div key={index} role="listitem" className="min-w-0">
            {body}
          </div>
        );
      })}
    </div>
  );
}
