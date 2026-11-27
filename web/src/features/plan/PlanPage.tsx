import { useMemo } from "react";
import { Link, useSearchParams } from "react-router";

import { useGeneratePlan, usePlan, useWorkouts } from "@/api/hooks";
import { ApiFailure } from "@/api/client";
import type { Plan, PlanItem, Routine, Session } from "@/api/types";
import { Headline } from "@/design/Headline";
import { ExerciseFigure } from "@/design/ExerciseFigure";
import { Developing, Empty, ErrorPanel } from "@/design/States";
import { WeekStrip, type StripDay } from "@/design/WeekStrip";
import { useMe } from "@/lib/activeProfile";
import { DAY_NAMES, doseText, listSentence, mondayIndex, parseDay, sessionTitle, startOfWeek } from "@/lib/format";

function RoutineRow({ routine, label }: { routine: Routine; label: string }) {
  const minutes = Math.max(1, Math.round(routine.steps.reduce((sum, step) => sum + step.seconds, 0) / 60));
  return (
    <details className="group border-b border-line py-4">
      <summary className="flex list-none items-center justify-between gap-4 [&::-webkit-details-marker]:hidden">
        <span>
          <span className="subtitle block">{label}</span>
          <span className="muted text-[0.92rem]">
            {routine.name}, about {minutes} {minutes === 1 ? "minute" : "minutes"}
          </span>
        </span>
        <span className="label faint transition-transform duration-200 group-open:rotate-45" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
            <path d="M8 2v12M2 8h12" />
          </svg>
        </span>
      </summary>
      <ol className="mt-4 flex flex-col gap-3 pl-1">
        {routine.steps.map((step) => (
          <li key={step.name} className="grid grid-cols-[3.5rem_1fr] gap-3">
            <span className="num faint pt-0.5 text-[0.95rem]">{step.seconds} s</span>
            <span>
              <span className="subtitle block">{step.name}</span>
              <span className="muted text-[0.94rem] leading-snug">{step.how}</span>
            </span>
          </li>
        ))}
      </ol>
    </details>
  );
}

function ExerciseRow({ item }: { item: PlanItem }) {
  return (
    <li className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 border-b border-line py-5 sm:gap-x-6">
      <Link to={`/library/${item.exercise_id}`} viewTransition className="group mt-0.5 rounded-md" tabIndex={-1} aria-hidden="true">
        <ExerciseFigure exerciseId={item.exercise_id} pattern={item.pattern} size={46} />
      </Link>
      <div className="min-w-0">
        <h3 className="title">
          <Link to={`/library/${item.exercise_id}`} viewTransition className="link tap decoration-transparent hover:decoration-current">
            {item.name}
          </Link>
        </h3>
        <p className="subtitle mt-1">{doseText(item)}</p>
        <div className="muted measure mt-1 flex flex-col gap-1 text-[0.96rem] leading-snug">
          {item.rest_s > 0 && item.sets > 1 && <p>Rest {item.rest_s} seconds between sets.</p>}
          {item.load_guidance && <p>{item.load_guidance}</p>}
        </div>
        <div className="mt-2 flex flex-wrap items-baseline gap-x-5 gap-y-4 sm:gap-y-1">
          {item.form_check && (
            <Link to={`/check?exercise=${item.form_check}`} viewTransition className="link subtitle tap text-[0.95rem]">
              Check my form on this
            </Link>
          )}
          <details className="group/why min-w-0 basis-full sm:basis-auto">
            <summary className="label faint tap-row w-fit cursor-pointer rounded-sm hover:text-ink">Why this one</summary>
            <p className="muted measure mt-1.5 text-[0.95rem] leading-snug">{item.reason}</p>
          </details>
        </div>
      </div>
    </li>
  );
}

function SessionView({ session }: { session: Session }) {
  // The same effort advice applies to every set, so it's said once rather than on each exercise.
  const efforts = [...new Set(session.items.map((item) => item.effort).filter(Boolean))];
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-3">
        <div>
          <h2 className="display-l">{sessionTitle(session.kind)}</h2>
          <p className="muted mt-2">
            {session.day_name}, about {Math.round(session.estimated_minutes)} minutes
          </p>
          {efforts.length === 1 && <p className="measure mt-1">In each set: {efforts[0]?.charAt(0).toLowerCase()}{efforts[0]?.slice(1)}</p>}
        </div>
        <Link to={`/plan/log/${session.day}`} viewTransition className="btn btn-primary">
          Log this workout
        </Link>
      </div>
      <RoutineRow routine={session.warm_up} label="Warm-up" />
      <ul>
        {session.items.map((item) => (
          <ExerciseRow key={item.exercise_id} item={item} />
        ))}
      </ul>
      <RoutineRow routine={session.cool_down} label="Cool-down" />
    </div>
  );
}

function GuidelineBar({ label, planned, target, unit }: { label: string; planned: number; target: number; unit: string }) {
  const share = Math.min(1, target > 0 ? planned / target : 0);
  return (
    <div>
      <p className="mb-1.5 flex flex-wrap justify-between gap-x-4">
        <span className="subtitle">{label}</span>
        <span className="muted num">
          {planned} {unit}, WHO suggests {target}
        </span>
      </p>
      <div className="h-2.5 overflow-hidden rounded-full bg-line" role="img" aria-label={`${label}: ${planned} ${unit} planned, WHO suggests ${target}`}>
        <div className="h-full rounded-full bg-ink" style={{ width: `${share * 100}%` }} />
      </div>
    </div>
  );
}

function PlanNotes({ plan }: { plan: Plan }) {
  const guide = plan.guideline;
  return (
    <div className="flex flex-col gap-12">
      <section aria-labelledby="who">
        <h2 id="who" className="title mb-2">
          How this week compares with WHO guidance
        </h2>
        <p className="muted measure mb-6">Guidance for your age group: {guide.guideline}.</p>
        <div className="flex max-w-xl flex-col gap-5">
          <GuidelineBar label="Planned cardio" planned={guide.planned_aerobic_minutes} target={guide.target_aerobic_minutes} unit="minutes" />
          <GuidelineBar label="Strength days" planned={guide.planned_strength_days} target={guide.target_strength_days} unit="days" />
          {guide.target_balance_days != null && <GuidelineBar label="Balance days" planned={guide.planned_balance_days} target={guide.target_balance_days} unit="days" />}
        </div>
        {(guide.notes ?? []).length > 0 && (
          <ul className="muted measure mt-6 flex flex-col gap-2">
            {(guide.notes ?? []).map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        )}
        {(plan.unfilled ?? []).length > 0 && <p className="measure mt-5">No suitable exercise was available for {listSentence(plan.unfilled ?? [])} work with your details, so we left it out instead of guessing. A qualified trainer can suggest alternatives.</p>}
      </section>
      <section aria-labelledby="safety">
        <h2 id="safety" className="title mb-4">
          Please keep in mind
        </h2>
        <ul className="measure flex flex-col gap-3">
          {plan.notices.map((notice) => (
            <li key={notice}>{notice}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}

export function Component() {
  const me = useMe();
  const plan = usePlan(me.id);
  const workouts = useWorkouts(me.id);
  const rebuild = useGeneratePlan();
  const [params, setParams] = useSearchParams();
  const now = useMemo(() => new Date(), []);
  const today = mondayIndex(now);

  if (plan.isPending) {
    return (
      <div className="gutter pb-32 pt-28">
        <Developing lines={4} className="max-w-xl" />
      </div>
    );
  }
  if (plan.error) {
    const noPlan = plan.error instanceof ApiFailure && plan.error.code === "plan_not_found";
    return (
      <div className="gutter pb-32 pt-28">
        {noPlan ? (
          <Empty
            title="You don't have a plan yet"
            action={
              <button type="button" className="btn btn-primary" disabled={rebuild.isPending} onClick={() => rebuild.mutate(me.id)}>
                Build my plan
              </button>
            }
          >
            It takes a moment, and uses the details you gave us.
          </Empty>
        ) : (
          <ErrorPanel error={plan.error} onRetry={() => plan.refetch()} />
        )}
        {rebuild.error && <ErrorPanel error={rebuild.error} className="mt-6" />}
      </div>
    );
  }

  const current = plan.data.plan;
  const logged = new Set(
    (workouts.data?.pages.flatMap((page) => page.data) ?? [])
      .map((workout) => parseDay(workout.performed_on))
      .filter((date) => date.getTime() >= startOfWeek(now).getTime())
      .map(mondayIndex),
  );
  const days: StripDay[] = DAY_NAMES.map((_, day) => {
    const session = current.sessions.find((item) => item.day === day);
    return { planned: !!session, done: logged.has(day), today: day === today, title: session ? sessionTitle(session.kind) : undefined };
  });

  const requested = Number(params.get("day"));
  const fallback = current.sessions.find((session) => session.day >= today)?.day ?? current.sessions[0]?.day ?? today;
  const selected = params.has("day") && requested >= 0 && requested <= 6 ? requested : fallback;
  const session = current.sessions.find((item) => item.day === selected);
  const next = current.sessions.find((item) => item.day > selected) ?? current.sessions[0];

  return (
    <>
      <div className="relative overflow-hidden">
        <div className="lamp [--lamp-x:85%] [--lamp-y:0%] [--lamp-w:60%] [--lamp-h:90%]" />
        <div className="gutter relative pb-10 pt-24">
          <Headline lines={["Your week."]} className="mb-7" />
          <div className="max-w-[46rem]">
            <WeekStrip days={days} selected={selected} onSelect={(day) => setParams({ day: String(day) }, { replace: true })} />
          </div>
        </div>
      </div>

      <div className="sheet gutter pb-[calc(var(--dock-space)+2rem)] pt-10 sm:pt-14">
        {!plan.data.up_to_date && (
          <div className="mb-10 flex flex-col gap-3 rounded-2xl border-[1.5px] border-line-strong p-5 sm:flex-row sm:items-center sm:justify-between">
            <p className="measure">You changed your details since this plan was built. Rebuild it to apply them.</p>
            <button type="button" className="btn btn-primary btn-small shrink-0" disabled={rebuild.isPending} onClick={() => rebuild.mutate(me.id)}>
              Rebuild my plan
            </button>
          </div>
        )}

        <div className="grid gap-14 lg:grid-cols-[minmax(0,1.75fr)_minmax(19rem,1fr)] lg:gap-20">
          <div key={selected} className="day-swap min-w-0">
            {session ? (
              <SessionView session={session} />
            ) : (
              <div className="py-6">
                <h2 className="display-l mb-3">Rest day</h2>
                <p className="muted measure">Recovery is part of the plan. {next ? `Your next session is on ${next.day_name}.` : ""}</p>
              </div>
            )}
          </div>
          <aside className="min-w-0">
            <PlanNotes plan={current} />
          </aside>
        </div>
      </div>
    </>
  );
}
