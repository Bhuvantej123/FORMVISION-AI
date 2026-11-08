import clsx from "clsx";

/** Where to put the camera, seen from above. */
function CameraDiagram({ exercise, views }: { exercise: string; views: string[] }) {
  const lying = exercise === "pushup" || exercise === "plank";
  const front = views.includes("front");
  return (
    <svg viewBox="0 0 220 150" className="h-auto w-full max-w-[17rem]" role="img" aria-label={`Seen from above: the camera sits directly to one side of you${front ? ". A second clip from straight in front also works." : "."}`}>
      <g fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        {/* Field of view from the side camera */}
        <path d="M110 128 44 26M110 128 176 26" opacity=".35" strokeDasharray="3 5" />
        {/* The person */}
        {lying ? <rect x="58" y="30" width="104" height="24" rx="12" /> : <ellipse cx="110" cy="42" rx="24" ry="13" />}
        {!lying && <path d="M134 42h20m-6-5 6 5-6 5" />}
        {/* Side camera: the one that matters most */}
        <rect x="96" y="122" width="28" height="18" rx="4" fill="currentColor" stroke="none" />
        <circle cx="110" cy="122" r="5" fill="currentColor" stroke="none" />
        {/* Front camera: optional */}
        {front && !lying && (
          <g opacity=".6" strokeDasharray="3 4">
            <rect x="188" y="30" width="18" height="26" rx="4" />
            <path d="M188 43h-8" />
          </g>
        )}
      </g>
    </svg>
  );
}

interface FilmingTipsProps {
  exercise: string;
  views: string[];
  title: string;
  headingId: string;
  /** Lay the diagram and tips side by side, for a wide space. */
  row?: boolean;
}

/** How to film a clip the app can judge. Shown before an upload, and again after a clip is refused. */
export function FilmingTips({ exercise, views, title, headingId, row }: FilmingTipsProps) {
  return (
    <section aria-labelledby={headingId}>
      <h2 id={headingId} className="title mb-4">
        {title}
      </h2>
      <div className={clsx(row && "grid gap-6 sm:grid-cols-[minmax(0,17rem)_minmax(0,1fr)] sm:items-center sm:gap-10")}>
        <div className="mb-4 text-ink sm:mb-0">
          <CameraDiagram exercise={exercise} views={views} />
        </div>
        <ul className={clsx("muted flex flex-col gap-2", !row && "sm:mt-4")}>
          <li>Keep your whole body in shot, including your feet.</li>
          <li>Prop the phone up so it stays still, with no zooming.</li>
          <li>Make sure you're the only person in frame.</li>
        </ul>
      </div>
    </section>
  );
}
