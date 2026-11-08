import clsx from "clsx";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";

import { ApiFailure } from "@/api/client";
import { useCreateProfile, useGeneratePlan, useOptions } from "@/api/hooks";
import type { Profile, ProfileCreate } from "@/api/types";
import { ThemeToggle } from "@/app/Shell";
import { Headline } from "@/design/Headline";
import { MotionField } from "@/design/MotionField";
import { Wordmark } from "@/design/MotionGlyph";
import { ErrorPanel, FullScreenLoading } from "@/design/States";
import { useActiveProfile } from "@/lib/activeProfile";
import { useIsNarrow } from "@/lib/useMedia";

import { AnswerGroup, CheckLine, DaysPicker, EQUIPMENT_HELP, GOAL_HELP, LEVEL_HELP, LIMITATION_HELP, MinutesPicker, MultiAnswer, type Choice, type DraftProfile } from "./fields";

const STEPS = ["name", "age", "level", "goal", "equipment", "time", "limits", "safety"] as const;
type Step = (typeof STEPS)[number];

const AUTO_ADVANCE_MS = 340;

const QUESTIONS: Record<Step, string[]> = {
  name: ["What should", "we call you?"],
  age: ["How old", "are you?"],
  level: ["How much", "have you trained?"],
  goal: ["What do you", "want most?"],
  equipment: ["What can you", "train with?"],
  time: ["How much time", "do you have?"],
  limits: ["Anything we", "should work around?"],
  safety: ["Before we", "build your plan."],
};

export function Component() {
  const options = useOptions();
  const createProfile = useCreateProfile();
  const generatePlan = useGeneratePlan();
  const { setId } = useActiveProfile();
  const navigate = useNavigate();
  const narrow = useIsNarrow();

  const [stepIndex, setStepIndex] = useState(0);
  const [direction, setDirection] = useState(1);
  const [name, setName] = useState("");
  const [draft, setDraft] = useState<DraftProfile>({ days_per_week: 3, minutes_per_session: 30, limitations: [], acknowledged_disclaimer: false, adult_supervision_confirmed: false });
  const [problem, setProblem] = useState<string | null>(null);
  const advanceTimer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(advanceTimer.current), []);

  const step = STEPS[stepIndex];
  const update = (changes: Partial<DraftProfile>) => setDraft((current) => ({ ...current, ...changes }));

  const go = (delta: number) => {
    window.clearTimeout(advanceTimer.current);
    setDirection(delta);
    setProblem(null);
    setStepIndex((index) => Math.min(STEPS.length - 1, Math.max(0, index + delta)));
  };

  const pick = (changes: Partial<DraftProfile>, viaPointer: boolean) => {
    update(changes);
    if (viaPointer) {
      window.clearTimeout(advanceTimer.current);
      advanceTimer.current = window.setTimeout(() => go(1), AUTO_ADVANCE_MS);
    }
  };

  const ready: Record<Step, boolean> = {
    name: name.trim().length > 0,
    age: !!draft.age_group,
    level: !!draft.level,
    goal: !!draft.goal,
    equipment: !!draft.equipment,
    time: true,
    limits: true,
    safety: draft.acknowledged_disclaimer && (draft.age_group !== "teen" || draft.adult_supervision_confirmed),
  };

  const busy = createProfile.isPending || generatePlan.isPending;

  const submit = async () => {
    setProblem(null);
    const profile = draft as Profile;
    const body: ProfileCreate = { ...profile, name: name.trim() };
    try {
      const created = await createProfile.mutateAsync(body);
      await generatePlan.mutateAsync(created.id);
      setId(created.id);
      navigate("/", { replace: true, viewTransition: true });
    } catch (error) {
      if (error instanceof ApiFailure && error.code === "duplicate_profile") {
        setDirection(-1);
        setStepIndex(0);
      }
      setProblem(error instanceof Error ? error.message : "Your plan could not be built. Please try again.");
    }
  };

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!ready[step] || busy) return;
    if (step === "safety") void submit();
    else go(1);
  };

  if (options.isPending) return <FullScreenLoading />;
  if (options.error) {
    return (
      <div className="gutter flex min-h-dvh items-center">
        <ErrorPanel error={options.error} onRetry={() => options.refetch()} />
      </div>
    );
  }
  const choices = options.data;

  const withHelp = (items: { value: string; label: string }[], help: Record<string, string>): Choice[] => items.map((item) => ({ ...item, help: help[item.value] }));

  return (
    <div className="relative min-h-dvh overflow-hidden">
      {!narrow && (
        <>
          <div className="lamp [--lamp-x:86%] [--lamp-y:55%] [--lamp-w:42%]" />
          <MotionField motion={draft.goal === "flexibility" || draft.goal === "mobility" ? "lunge" : draft.goal === "strength" ? "pushup" : "squat"} anchor={[0.9, 0.84]} heightShare={0.62} echoes={7} spacing={0.048} strength={0.8} className="[mask-image:linear-gradient(to_right,transparent_48%,black_72%)]" />
        </>
      )}

      <header className="gutter absolute inset-x-0 top-0 z-10 flex items-center justify-between py-4">
        <Link to="/welcome" viewTransition aria-label="Back to the start" className="rounded-md py-2">
          <Wordmark />
        </Link>
        <ThemeToggle />
      </header>

      <main className="gutter relative z-10 flex min-h-dvh flex-col pb-8 pt-24">
        <div role="img" aria-label={`Step ${stepIndex + 1} of ${STEPS.length}`} className="mb-9 flex max-w-[34rem] gap-1.5">
          {STEPS.map((item, index) => (
            <span key={item} className={clsx("frame h-2 flex-1", index <= stepIndex ? "bg-ink" : "bg-line")} />
          ))}
        </div>

        <form onSubmit={onSubmit} className="flex max-w-[44rem] flex-1 flex-col">
          <AnimatePresence mode="wait" custom={direction} initial={false}>
            <motion.div
              key={step}
              custom={direction}
              initial={{ opacity: 0, x: direction * 28 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: direction * -20 }}
              transition={{ duration: 0.28, ease: [0.16, 1, 0.3, 1] }}
              className="flex-1"
            >
              <Headline size="l" lines={QUESTIONS[step]} className="mb-7" />

              {step === "name" && (
                <div className="max-w-md">
                  <label htmlFor="name" className="subtitle mb-2 block">
                    Your first name
                  </label>
                  <input id="name" className="field text-[1.2rem]" autoComplete="given-name" maxLength={60} value={name} onChange={(event) => setName(event.target.value)} autoFocus />
                  <p className="faint mt-3 text-[0.92rem]">Your details stay on this computer.</p>
                </div>
              )}

              {step === "age" && (
                <>
                  <AnswerGroup label="Age group" choices={choices.age_groups} value={draft.age_group} onChange={(value, pointer) => pick({ age_group: value as Profile["age_group"] }, pointer)} />
                  <p className="faint mt-4 text-[0.92rem]">FORMVISION isn't suitable for children under 13.</p>
                </>
              )}

              {step === "level" && <AnswerGroup label="Training experience" choices={withHelp(choices.levels, LEVEL_HELP)} value={draft.level} onChange={(value, pointer) => pick({ level: value as Profile["level"] }, pointer)} />}

              {step === "goal" && <AnswerGroup label="Main goal" choices={withHelp(choices.goals, GOAL_HELP)} value={draft.goal} onChange={(value, pointer) => pick({ goal: value as Profile["goal"] }, pointer)} />}

              {step === "equipment" && <AnswerGroup label="Equipment" choices={withHelp(choices.equipment, EQUIPMENT_HELP)} value={draft.equipment} onChange={(value, pointer) => pick({ equipment: value as Profile["equipment"] }, pointer)} />}

              {step === "time" && (
                <div className="flex flex-col gap-8">
                  <div>
                    <p className="subtitle mb-3">Days a week</p>
                    <DaysPicker value={draft.days_per_week} min={choices.days_per_week[0]} max={choices.days_per_week[1]} onChange={(days_per_week) => update({ days_per_week })} />
                  </div>
                  <div>
                    <p className="subtitle mb-3">Minutes each time</p>
                    <MinutesPicker value={draft.minutes_per_session} onChange={(minutes_per_session) => update({ minutes_per_session })} />
                  </div>
                </div>
              )}

              {step === "limits" && (
                <>
                  <p className="muted measure mb-5">
                    Choose any that apply, or continue if there's nothing. This shapes which exercises you get, but it isn't medical advice.
                  </p>
                  <MultiAnswer label="Limitations" choices={withHelp(choices.limitations, LIMITATION_HELP)} values={draft.limitations ?? []} onChange={(limitations) => update({ limitations: limitations as Profile["limitations"] })} />
                </>
              )}

              {step === "safety" && (
                <div className="flex max-w-xl flex-col gap-5">
                  <p className="text-[1.08rem]">{choices.disclaimer}</p>
                  {draft.age_group === "senior" && <p>Please speak to your doctor before beginning a new exercise routine.</p>}
                  <p className="muted">Stop any exercise that causes pain, dizziness or unusual shortness of breath.</p>
                  <div className="flex flex-col gap-1">
                    <CheckLine checked={draft.acknowledged_disclaimer} onChange={(acknowledged_disclaimer) => update({ acknowledged_disclaimer })}>
                      I've read this and I accept it
                    </CheckLine>
                    {draft.age_group === "teen" && (
                      <CheckLine checked={draft.adult_supervision_confirmed} onChange={(adult_supervision_confirmed) => update({ adult_supervision_confirmed })}>
                        An adult will supervise my exercise
                      </CheckLine>
                    )}
                  </div>
                </div>
              )}
            </motion.div>
          </AnimatePresence>

          {problem && (
            <p role="alert" className="mt-5 text-issue">
              {problem}
            </p>
          )}

          <div className="mt-8 flex items-center gap-3">
            {stepIndex > 0 && (
              <button type="button" className="btn btn-quiet" onClick={() => go(-1)}>
                Back
              </button>
            )}
            <button type="submit" className="btn btn-primary" disabled={!ready[step] || busy}>
              {step === "safety" ? (busy ? "Building your plan" : "Build my plan") : "Continue"}
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}
