import { useEffect, useState, type CSSProperties } from "react";
import { Link, useNavigate } from "react-router";

import { useProfiles } from "@/api/hooks";
import { ThemeToggle } from "@/app/Shell";
import { Headline } from "@/design/Headline";
import { MotionField } from "@/design/MotionField";
import { Wordmark } from "@/design/MotionGlyph";
import type { MotionName } from "@/design/motions";
import { useActiveProfile } from "@/lib/activeProfile";
import { useIsNarrow } from "@/lib/useMedia";

const SHOWREEL: MotionName[] = ["squat", "lunge", "pushup"];
const SHOWREEL_MS = 9000;
const FIRST_PEOPLE = 3;

export function Component() {
  const profiles = useProfiles();
  const { setId } = useActiveProfile();
  const navigate = useNavigate();
  const narrow = useIsNarrow();
  const [reel, setReel] = useState(0);
  const [showEveryone, setShowEveryone] = useState(false);

  useEffect(() => {
    const timer = window.setInterval(() => setReel((value) => (value + 1) % SHOWREEL.length), SHOWREEL_MS);
    return () => window.clearInterval(timer);
  }, []);

  // Newest first, and only a few at a time, so the people list never buries the figure.
  const people = [...(profiles.data ?? [])].reverse();
  const shown = showEveryone ? people : people.slice(0, FIRST_PEOPLE);

  return (
    <div className="relative min-h-dvh overflow-hidden">
      <div className="lamp" style={(narrow ? { "--lamp-x": "60%", "--lamp-y": "30%", "--lamp-w": "90%", "--lamp-h": "50%" } : {}) as CSSProperties} />
      {!narrow && <MotionField motion={SHOWREEL[reel]} interactive anchor={[0.8, 0.82]} heightShare={0.68} spacing={0.055} echoes={13} className="[mask-image:linear-gradient(to_right,transparent_26%,black_62%)]" />}

      <header className="gutter absolute inset-x-0 top-0 z-10 flex items-center justify-between py-4">
        <Wordmark />
        <ThemeToggle />
      </header>

      <main className="gutter relative z-10 flex min-h-dvh flex-col justify-end pb-10 pt-24 sm:pb-14">
        {/* On a phone the figure gets its own space, standing on a floor above the headline. */}
        {narrow && (
          <div className="relative mx-[calc(var(--gutter)*-1)] -mt-14 mb-5 min-h-[10rem] flex-1">
            <MotionField motion={SHOWREEL[reel]} interactive anchor={[0.74, 0.9]} heightShare={0.78} spacing={0.09} echoes={7} />
          </div>
        )}
        <Headline lines={["Let's see", "how you move."]} />
        <p className="rise measure mt-5 text-[1.12rem] [--delay:420ms] sm:mt-7 sm:text-[1.25rem] lg:max-w-[46ch]">
          Film a set with your phone. FORMVISION tracks your joints, counts your reps and tells you what to work on, along with anything it can't judge from that angle.
        </p>
        <div className="rise mt-7 flex max-w-[46rem] flex-wrap items-center gap-3 [--delay:560ms]">
          <Link to="/welcome/setup" viewTransition className="btn btn-primary">
            Get started
          </Link>
          {shown.map((person) => (
            <button
              key={person.id}
              type="button"
              className="btn btn-quiet max-w-full bg-ground/70 backdrop-blur-sm"
              onClick={() => {
                setId(person.id);
                navigate("/", { viewTransition: true });
              }}
            >
              <span className="truncate">Continue as {person.name}</span>
            </button>
          ))}
          {people.length > shown.length && (
            <button type="button" className="link subtitle tap ml-1" onClick={() => setShowEveryone(true)}>
              Show {people.length - shown.length} more
            </button>
          )}
        </div>
        <p className="rise faint mt-6 max-w-[58ch] text-[0.88rem] leading-snug [--delay:680ms]">
          General fitness guidance, not medical advice. Videos stay on this computer and are deleted soon after each check.
        </p>
      </main>
    </div>
  );
}
