import { useState } from "react";
import { useNavigate } from "react-router";

import { ApiFailure } from "@/api/client";
import { useDeleteProfile, useGeneratePlan, useOptions, useUpdateProfile } from "@/api/hooks";
import type { Profile } from "@/api/types";
import { Headline } from "@/design/Headline";
import { Developing, ErrorPanel } from "@/design/States";
import { useActiveProfile, useMe } from "@/lib/activeProfile";
import { useToast } from "@/lib/toast";

import { AnswerGroup, CheckLine, DaysPicker, EQUIPMENT_HELP, GOAL_HELP, LEVEL_HELP, LIMITATION_HELP, MinutesPicker, MultiAnswer, type Choice } from "../onboarding/fields";

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="title mb-4">{title}</h2>
      {children}
    </section>
  );
}

export function Component() {
  const me = useMe();
  const options = useOptions();
  const update = useUpdateProfile(me.id);
  const rebuild = useGeneratePlan();
  const removal = useDeleteProfile();
  const { setId } = useActiveProfile();
  const navigate = useNavigate();
  const toast = useToast();
  const [draft, setDraft] = useState<Profile>(me.profile);
  const [problem, setProblem] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  if (options.isPending) {
    return (
      <div className="gutter pb-32 pt-28">
        <Developing lines={5} className="max-w-xl" />
      </div>
    );
  }
  if (options.error) {
    return (
      <div className="gutter pb-32 pt-28">
        <ErrorPanel error={options.error} onRetry={() => options.refetch()} />
      </div>
    );
  }

  const choices = options.data;
  const change = (changes: Partial<Profile>) => setDraft((current) => ({ ...current, ...changes }));
  const withHelp = (items: { value: string; label: string }[], help: Record<string, string>): Choice[] => items.map((item) => ({ ...item, help: help[item.value] }));
  const dirty = JSON.stringify(draft) !== JSON.stringify(me.profile);
  const busy = update.isPending || rebuild.isPending;

  const save = async () => {
    setProblem(null);
    try {
      await update.mutateAsync(draft);
      await rebuild.mutateAsync(me.id);
      toast("Saved, and your plan was rebuilt");
      navigate("/plan", { viewTransition: true });
    } catch (error) {
      setProblem(error instanceof ApiFailure ? error.message : "Your changes couldn't be saved. Please try again.");
    }
  };

  return (
    <div className="gutter pb-[calc(var(--dock-space)+2rem)] pt-24">
      <Headline lines={[me.name + "."]} className="mb-3" />
      <p className="muted measure mb-12">Change anything here, and your plan will be rebuilt to match.</p>

      <div className="flex max-w-[46rem] flex-col gap-12">
        <Group title="Age group">
          <AnswerGroup large={false} label="Age group" choices={choices.age_groups} value={draft.age_group} onChange={(value) => change({ age_group: value as Profile["age_group"] })} />
        </Group>
        <Group title="Experience">
          <AnswerGroup large={false} label="Experience" choices={withHelp(choices.levels, LEVEL_HELP)} value={draft.level} onChange={(value) => change({ level: value as Profile["level"] })} />
        </Group>
        <Group title="Goal">
          <AnswerGroup large={false} label="Goal" choices={withHelp(choices.goals, GOAL_HELP)} value={draft.goal} onChange={(value) => change({ goal: value as Profile["goal"] })} />
        </Group>
        <Group title="Equipment">
          <AnswerGroup large={false} label="Equipment" choices={withHelp(choices.equipment, EQUIPMENT_HELP)} value={draft.equipment} onChange={(value) => change({ equipment: value as Profile["equipment"] })} />
        </Group>
        <Group title="Time">
          <p className="subtitle mb-3">Days a week</p>
          <DaysPicker value={draft.days_per_week} min={choices.days_per_week[0]} max={choices.days_per_week[1]} onChange={(days_per_week) => change({ days_per_week })} />
          <p className="subtitle mb-3 mt-7">Minutes each time</p>
          <MinutesPicker value={draft.minutes_per_session} onChange={(minutes_per_session) => change({ minutes_per_session })} />
        </Group>
        <Group title="Things to work around">
          <MultiAnswer label="Limitations" choices={withHelp(choices.limitations, LIMITATION_HELP)} values={draft.limitations ?? []} onChange={(limitations) => change({ limitations: limitations as Profile["limitations"] })} />
        </Group>
        <Group title="Safety">
          <p className="measure mb-4">{choices.disclaimer}</p>
          <CheckLine checked={draft.acknowledged_disclaimer ?? false} onChange={(acknowledged_disclaimer) => change({ acknowledged_disclaimer })}>
            I've read this and I accept it
          </CheckLine>
          {draft.age_group === "teen" && (
            <CheckLine checked={draft.adult_supervision_confirmed ?? false} onChange={(adult_supervision_confirmed) => change({ adult_supervision_confirmed })}>
              An adult will supervise my exercise
            </CheckLine>
          )}
        </Group>

        {problem && (
          <p role="alert" className="text-issue">
            {problem}
          </p>
        )}
        <div className="flex flex-wrap gap-3">
          <button type="button" className="btn btn-primary" disabled={!dirty || busy} onClick={() => void save()}>
            {busy ? "Saving" : "Save and rebuild my plan"}
          </button>
        </div>

        <section className="border-t border-line pt-10">
          <h2 className="title mb-3">Someone else training?</h2>
          <p className="muted measure mb-4">Each person has their own plan and history on this computer.</p>
          <button
            type="button"
            className="btn btn-quiet"
            onClick={() => {
              setId(null);
              navigate("/welcome", { viewTransition: true });
            }}
          >
            Switch person
          </button>
        </section>

        <section className="border-t border-line pt-10">
          <h2 className="title mb-3">Delete your data</h2>
          <p className="muted measure mb-4">This removes your profile, plan, workouts and saved form checks from this computer. It can't be undone.</p>
          {confirmDelete ? (
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                className="btn btn-danger"
                disabled={removal.isPending}
                onClick={() =>
                  removal.mutate(me.id, {
                    onSuccess: () => {
                      setId(null);
                      toast("Your data was deleted");
                      navigate("/welcome", { replace: true, viewTransition: true });
                    },
                    onError: (error) => setProblem(error instanceof ApiFailure ? error.message : "Your data couldn't be deleted. Please try again."),
                  })
                }
              >
                Delete everything
              </button>
              <button type="button" className="btn btn-quiet" onClick={() => setConfirmDelete(false)}>
                Keep my data
              </button>
            </div>
          ) : (
            <button type="button" className="btn btn-quiet" onClick={() => setConfirmDelete(true)}>
              Delete my data
            </button>
          )}
        </section>

        <section className="border-t border-line pt-10">
          <h2 className="title mb-3">Credits</h2>
          <p className="faint measure text-[0.92rem] leading-snug">
            The background figures are joint data extracted from "Squat and Frontal Raise" and "Interval Push-ups" by Taco Fleur, and "Forward lunge training" by Skhulile Mthiyane, on Wikimedia Commons under CC BY-SA 4.0. They are decoration, never anyone's results.
          </p>
        </section>
      </div>
    </div>
  );
}
