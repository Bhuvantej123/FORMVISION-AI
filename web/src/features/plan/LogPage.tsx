import clsx from "clsx";
import { Minus, Plus } from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiFailure } from "@/api/client";
import { useLogWorkout, usePlan } from "@/api/hooks";
import type { PlanItem, WorkoutEntry } from "@/api/types";
import { Headline } from "@/design/Headline";
import { ExerciseFigure } from "@/design/ExerciseFigure";
import { Developing, ErrorPanel } from "@/design/States";
import { useMe } from "@/lib/activeProfile";
import { doseText, isoDay, sessionTitle, usesMinutes } from "@/lib/format";
import { useToast } from "@/lib/toast";

type Effort = WorkoutEntry["effort"];

interface Row {
  sets: string[];
  effort: Effort | null;
  pain: boolean;
}

const EFFORTS: { value: Effort; label: string }[] = [
  { value: "easy", label: "Easy" },
  { value: "ok", label: "About right" },
  { value: "hard", label: "Hard" },
];

const unitWord = (item: PlanItem) => (usesMinutes(item) ? "minutes" : item.unit === "reps" ? "reps" : "seconds");

function ExerciseLog({ item, row, onChange }: { item: PlanItem; row: Row; onChange: (row: Row) => void }) {
  const setValue = (index: number, value: string) => onChange({ ...row, sets: row.sets.map((current, i) => (i === index ? value : current)) });
  const started = row.sets.some((value) => Number(value) > 0);
  return (
    <fieldset className="border-b border-line py-7">
      <legend className="sr-only">{item.name}</legend>
      <div className="mb-4 flex items-start gap-4">
        <ExerciseFigure exerciseId={item.exercise_id} pattern={item.pattern} size={42} />
        <div className="min-w-0">
          <p className="title">{item.name}</p>
          <p className="muted">Target: {doseText(item)}</p>
        </div>
      </div>

      <div className="flex flex-wrap items-end gap-2.5">
        {row.sets.map((value, index) => (
          <label key={index} className="w-[5.2rem]">
            <span className="label faint mb-1 block">{row.sets.length === 1 ? unitWord(item) : `Set ${index + 1}`}</span>
            <input
              inputMode="decimal"
              type="number"
              min={0}
              max={usesMinutes(item) ? 120 : 7200}
              step={usesMinutes(item) ? 0.5 : 1}
              className="field num !min-h-[3.25rem] !px-2 text-center text-[1.3rem] font-[680]"
              value={value}
              aria-label={`${item.name}, set ${index + 1}, ${unitWord(item)}`}
              onChange={(event) => setValue(index, event.target.value)}
            />
          </label>
        ))}
        {!usesMinutes(item) && (
          <div className="flex gap-1.5 pb-1">
            <button type="button" aria-label={`Add a set of ${item.name}`} className="grid size-11 place-items-center rounded-full border-[1.5px] border-line hover:border-line-strong disabled:opacity-40" disabled={row.sets.length >= 20} onClick={() => onChange({ ...row, sets: [...row.sets, ""] })}>
              <Plus size={18} aria-hidden="true" />
            </button>
            <button type="button" aria-label={`Remove a set of ${item.name}`} className="grid size-11 place-items-center rounded-full border-[1.5px] border-line hover:border-line-strong disabled:opacity-40" disabled={row.sets.length <= 1} onClick={() => onChange({ ...row, sets: row.sets.slice(0, -1) })}>
              <Minus size={18} aria-hidden="true" />
            </button>
          </div>
        )}
      </div>

      {started && (
        <div className="rise mt-5 flex flex-wrap items-center gap-x-8 gap-y-4 [--delay:0ms]">
          <div role="radiogroup" aria-label={`How ${item.name} felt`} className="flex flex-wrap items-center gap-1.5">
            <span className="subtitle mr-2 w-full sm:w-auto">How it felt</span>
            {EFFORTS.map((effort) => (
              <button key={effort.value} type="button" role="radio" aria-checked={row.effort === effort.value} aria-pressed={row.effort === effort.value} className="chip" onClick={() => onChange({ ...row, effort: effort.value })}>
                {effort.label}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="subtitle mr-2 w-full sm:w-auto" id={`pain-${item.exercise_id}`}>
              Any pain?
            </span>
            <button type="button" role="radio" aria-checked={!row.pain} aria-pressed={!row.pain} className="chip" onClick={() => onChange({ ...row, pain: false })}>
              No
            </button>
            <button type="button" role="radio" aria-checked={row.pain} aria-pressed={row.pain} className="chip" onClick={() => onChange({ ...row, pain: true })}>
              Yes
            </button>
          </div>
          {row.pain && <p className="measure basis-full text-issue">Stop any exercise that hurts. If the pain continues, speak to a doctor or physiotherapist.</p>}
        </div>
      )}
    </fieldset>
  );
}

export function Component() {
  const { day = "" } = useParams();
  const me = useMe();
  const plan = usePlan(me.id);
  const log = useLogWorkout(me.id);
  const navigate = useNavigate();
  const toast = useToast();
  const today = useMemo(() => isoDay(new Date()), []);
  const [performedOn, setPerformedOn] = useState(today);
  const [notes, setNotes] = useState("");
  const [rows, setRows] = useState<Record<string, Row>>({});
  const [problem, setProblem] = useState<string | null>(null);

  if (plan.isPending) {
    return (
      <div className="gutter pb-32 pt-28">
        <Developing lines={4} className="max-w-xl" />
      </div>
    );
  }
  if (plan.error) {
    return (
      <div className="gutter pb-32 pt-28">
        <ErrorPanel error={plan.error} onRetry={() => plan.refetch()} />
      </div>
    );
  }

  const session = plan.data.plan.sessions.find((item) => item.day === Number(day));
  if (!session) {
    return (
      <div className="gutter pb-32 pt-28">
        <p className="title mb-4">There's no session planned for that day</p>
        <Link to="/plan" viewTransition className="btn btn-primary">
          See my week
        </Link>
      </div>
    );
  }

  const rowFor = (item: PlanItem): Row => rows[item.exercise_id] ?? { sets: Array.from({ length: usesMinutes(item) ? 1 : item.sets }, () => ""), effort: null, pain: false };

  const filled = session.items.filter((item) => rowFor(item).sets.some((value) => Number(value) > 0));
  const missingEffort = filled.filter((item) => !rowFor(item).effort);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setProblem(null);
    if (filled.length === 0) {
      setProblem("Enter what you did for at least one exercise.");
      return;
    }
    if (missingEffort.length > 0) {
      setProblem(`Say how ${missingEffort[0].name} felt, so suggestions can use it.`);
      return;
    }
    const entries: WorkoutEntry[] = filled.map((item) => {
      const row = rowFor(item);
      const amounts = row.sets.map(Number).filter((value) => value > 0);
      return {
        exercise_id: item.exercise_id,
        unit: item.unit,
        amounts: usesMinutes(item) ? amounts.map((minutes) => minutes * 60) : amounts,
        target_sets: item.sets,
        target_low: item.low,
        target_high: item.high,
        effort: row.effort as Effort,
        pain: row.pain,
      };
    });
    log.mutate(
      { performed_on: performedOn, entries, notes },
      {
        onSuccess: () => {
          toast("Workout logged");
          navigate("/", { viewTransition: true });
        },
        onError: (error) => {
          if (error instanceof ApiFailure && error.details.length > 0) setProblem(error.details[0].message ?? error.message);
          else setProblem(error instanceof Error ? error.message : "The workout couldn't be logged. Please try again.");
        },
      },
    );
  };

  return (
    <div className="gutter pb-[calc(var(--dock-space)+2rem)] pt-24">
      <Link to={`/plan?day=${session.day}`} viewTransition className="link subtitle tap">
        Back to {session.day_name}
      </Link>
      <Headline size="l" lines={["Log this workout."]} className="mb-2 mt-5" />
      <p className="muted measure mb-8">
        {sessionTitle(session.kind)}. Enter what you really did, and leave blank anything you skipped. This is what your suggestions are based on.
      </p>

      <form onSubmit={submit} className="max-w-[46rem]" noValidate>
        <label className="mb-2 block max-w-[15rem]">
          <span className="subtitle mb-1.5 block">Date</span>
          <input type="date" className="field" value={performedOn} max={today} onChange={(event) => setPerformedOn(event.target.value)} />
        </label>

        {session.items.map((item) => (
          <ExerciseLog key={item.exercise_id} item={item} row={rowFor(item)} onChange={(row) => setRows((current) => ({ ...current, [item.exercise_id]: row }))} />
        ))}

        <label className="mt-7 block">
          <span className="subtitle mb-1.5 block">Notes (optional)</span>
          <textarea className="field min-h-24" maxLength={1000} value={notes} onChange={(event) => setNotes(event.target.value)} />
        </label>

        {problem && (
          <p role="alert" className="mt-5 text-issue">
            {problem}
          </p>
        )}

        <div className={clsx("mt-7 flex flex-wrap gap-3")}>
          <button type="submit" className="btn btn-primary" disabled={log.isPending}>
            {log.isPending ? "Logging" : "Log this workout"}
          </button>
          <Link to={`/plan?day=${session.day}`} viewTransition className="btn btn-quiet">
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
