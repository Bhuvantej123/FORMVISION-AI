// Small charts in custom SVG, following the dataviz skill: thin marks, one axis, text in text tokens,
// a surface gap between segments, tooltips on hover and focus, and a table view behind each chart.
import { scaleBand, scaleLinear } from "d3-scale";
import { line } from "d3-shape";
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

import { StatusShape } from "@/design/StatusMark";

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

interface Tip {
  x: number;
  y: number;
  title: string;
  rows: { value: string; label: string; key?: ReactNode }[];
}

function Tooltip({ tip, width }: { tip: Tip | null; width: number }) {
  if (!tip) return null;
  const tipWidth = 190;
  const left = Math.max(0, Math.min(width - tipWidth, tip.x - tipWidth / 2));
  return (
    <div className="pointer-events-none absolute z-10 rounded-xl bg-ink px-3.5 py-2.5 text-ground shadow-xl" style={{ left, top: Math.max(0, tip.y - 12), width: tipWidth, transform: "translateY(-100%)" }}>
      <p className="label mb-1 opacity-80">{tip.title}</p>
      {tip.rows.map((row) => (
        <p key={row.label} className="flex items-center gap-2 text-[0.9rem] leading-snug">
          {row.key}
          <span className="num font-[700]">{row.value}</span>
          <span className="opacity-80">{row.label}</span>
        </p>
      ))}
    </div>
  );
}

/** The table twin of a chart: every value stays reachable without hovering. */
export function ChartTable({ caption, columns, rows }: { caption: string; columns: string[]; rows: (string | number)[][] }) {
  return (
    <details className="mt-3">
      <summary className="label faint tap-row w-fit rounded-sm hover:text-ink">See the numbers</summary>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full min-w-max border-collapse text-[0.92rem]">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column} scope="col" className="label border-b border-line py-1.5 pr-5 text-left">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={index}>
                {row.map((cell, cellIndex) => (
                  <td key={cellIndex} className="num border-b border-line py-1.5 pr-5">
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

/** A column with a 4px rounded data end, square at the baseline. */
function columnPath(x: number, y: number, width: number, height: number, rounded: boolean): string {
  if (height <= 0) return "";
  const radius = rounded ? Math.min(4, width / 2, height) : 0;
  return `M${x} ${y + height}V${y + radius}Q${x} ${y} ${x + radius} ${y}H${x + width - radius}Q${x + width} ${y} ${x + width} ${y + radius}V${y + height}Z`;
}

const MARGIN = { top: 22, right: 8, bottom: 26, left: 26 };
const MAX_COLUMN = 24;

export interface WeekDatum {
  label: string;
  count: number;
  current: boolean;
}

/** Workouts per week against the plan: real counts, with the plan as one marked line. */
export function WeekColumns({ data, planned }: { data: WeekDatum[]; planned: number | null }) {
  const [ref, width] = useWidth();
  const [tip, setTip] = useState<Tip | null>(null);
  const height = width > 560 ? 240 : 190;
  const plotBottom = height - MARGIN.bottom;
  const maximum = Math.max(planned ?? 0, ...data.map((week) => week.count), 1);
  const y = scaleLinear().domain([0, maximum]).range([plotBottom, MARGIN.top]);
  const x = scaleBand<number>().domain(data.map((_, index) => index)).range([MARGIN.left, Math.max(MARGIN.left + 1, width - MARGIN.right)]).padding(0.25);
  const column = Math.min(MAX_COLUMN, x.bandwidth());
  const ticks = y.ticks(Math.min(4, maximum)).filter(Number.isInteger);
  const wide = width > 460;

  return (
    <div ref={ref} className="relative" onPointerLeave={() => setTip(null)}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={`Workouts in each of the last ${data.length} weeks${planned != null ? `, against a plan of ${planned} a week` : ""}. The numbers are in the table below.`}>
          {ticks.map((tick) => (
            <g key={tick}>
              <line x1={MARGIN.left} x2={width - MARGIN.right} y1={y(tick)} y2={y(tick)} stroke="var(--line)" />
              <text x={MARGIN.left - 8} y={y(tick)} dy="0.35em" textAnchor="end" className="num fill-ink-3 text-[13px]">
                {tick}
              </text>
            </g>
          ))}
          {planned != null && (
            <g>
              <line x1={MARGIN.left} x2={width - MARGIN.right} y1={y(planned)} y2={y(planned)} stroke="var(--ink)" strokeDasharray="6 5" opacity="0.8" />
              <text x={width - MARGIN.right} y={y(planned) - 6} textAnchor="end" className="label fill-ink-2 text-[13px]">
                Planned: {planned} a week
              </text>
            </g>
          )}
          {data.map((week, index) => {
            const band = x(index) ?? 0;
            const left = band + (x.bandwidth() - column) / 2;
            const center = left + column / 2;
            const top = y(week.count);
            const showTip = () => setTip({ x: center, y: week.count ? top : plotBottom, title: week.current ? "This week" : `Week of ${week.label}`, rows: [{ value: String(week.count), label: week.count === 1 ? "workout" : "workouts" }] });
            return (
              <g key={week.label}>
                <path d={columnPath(left, top, column, plotBottom - top, true)} fill="var(--ink)" opacity={week.current ? 1 : 0.72} className="expose" style={{ "--i": index } as CSSProperties} />
                {week.current && week.count > 0 && (
                  <text x={center} y={top - 6} textAnchor="middle" className="num fill-ink text-[14px] font-[700]">
                    {week.count}
                  </text>
                )}
                {(wide || index % 2 === data.length % 2 || week.current) && (
                  <text x={center} y={height - 8} textAnchor="middle" className="fill-ink-3 text-[12px]">
                    {week.current ? "Now" : week.label}
                  </text>
                )}
                <rect x={band} y={MARGIN.top} width={x.bandwidth()} height={plotBottom - MARGIN.top} fill="transparent" tabIndex={0} aria-label={`${week.current ? "This week" : `Week of ${week.label}`}: ${week.count} workouts`} onPointerEnter={showTip} onFocus={showTip} onBlur={() => setTip(null)} className="outline-none focus-visible:stroke-ink" />
              </g>
            );
          })}
          <line x1={MARGIN.left} x2={width - MARGIN.right} y1={plotBottom} y2={plotBottom} stroke="var(--line-strong)" />
        </svg>
      )}
      <Tooltip tip={tip} width={width} />
    </div>
  );
}

export interface TrendPoint {
  label: string;
  value: number;
  flagged?: boolean;
  note?: string;
}

/** One measurement over time, as a single line. With one point it stays a point, and says so. */
export function TrendLine({ data, unit, height = 150 }: { data: TrendPoint[]; unit: string; height?: number }) {
  const [ref, width] = useWidth();
  const [active, setActive] = useState<number | null>(null);
  const right = 52;
  const plotBottom = height - 22;
  const plotTop = 14;
  const values = data.map((point) => point.value);
  const minimum = Math.min(...values);
  const maximum = Math.max(...values);
  const padding = (maximum - minimum || Math.max(1, maximum * 0.1)) * 0.2;
  const y = scaleLinear().domain([Math.max(0, minimum - padding), maximum + padding]).range([plotBottom, plotTop]);
  const x = scaleLinear().domain([0, Math.max(1, data.length - 1)]).range([12, Math.max(13, width - right)]);
  const generator = line<TrendPoint>().x((_, index) => x(index)).y((point) => y(point.value));
  const last = data.length - 1;
  const single = data.length === 1;

  const nearest = (clientX: number, element: Element) => {
    const position = clientX - element.getBoundingClientRect().left;
    let best = 0;
    data.forEach((_, index) => {
      if (Math.abs(x(index) - position) < Math.abs(x(best) - position)) best = index;
    });
    return best;
  };

  const shown = active !== null ? data[active] : null;

  return (
    <div
      ref={ref}
      className="relative touch-pan-y"
      tabIndex={0}
      role="group"
      aria-label={`${data.length} ${data.length === 1 ? "point" : "points"}. Latest ${data[last].value} ${unit}. Use the arrow keys to read each one.`}
      onPointerMove={(event) => setActive(nearest(event.clientX, event.currentTarget))}
      onPointerLeave={() => setActive(null)}
      onFocus={() => setActive(last)}
      onBlur={() => setActive(null)}
      onKeyDown={(event) => {
        if (event.key === "ArrowLeft") setActive((index) => Math.max(0, (index ?? last) - 1));
        if (event.key === "ArrowRight") setActive((index) => Math.min(last, (index ?? last) + 1));
      }}
    >
      {width > 0 && (
        <svg width={width} height={height} aria-hidden="true" className="block overflow-visible">
          <line x1={0} x2={width - right + 12} y1={plotBottom} y2={plotBottom} stroke="var(--line)" />
          {!single && <path d={generator(data) ?? ""} fill="none" stroke="var(--ink)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />}
          {active !== null && <line x1={x(active)} x2={x(active)} y1={plotTop} y2={plotBottom} stroke="var(--line-strong)" />}
          {data.map((point, index) =>
            point.flagged ? (
              <path key={index} d="M0 -7 7 0 0 7 -7 0Z" transform={`translate(${x(index)} ${y(point.value)})`} fill="var(--issue)" stroke="var(--plate)" strokeWidth="2" />
            ) : (
              <circle key={index} cx={x(index)} cy={y(point.value)} r={index === last || active === index ? 5 : 4} fill="var(--ink)" stroke="var(--plate)" strokeWidth="2" />
            ),
          )}
          <text x={x(last) + 11} y={y(data[last].value)} dy="0.35em" className="num fill-ink text-[15px] font-[700]">
            {data[last].value}
          </text>
          <text x={x(0)} y={height - 5} textAnchor={single ? "middle" : "start"} className="fill-ink-3 text-[12px]">
            {data[0].label}
          </text>
          {!single && (
            <text x={x(last)} y={height - 5} textAnchor="end" className="fill-ink-3 text-[12px]">
              {data[last].label}
            </text>
          )}
        </svg>
      )}
      {shown && active !== null && <Tooltip width={width} tip={{ x: x(active), y: y(shown.value), title: shown.label, rows: [{ value: String(shown.value), label: unit }, ...(shown.note ? [{ value: "", label: shown.note }] : [])] }} />}
    </div>
  );
}

export interface CheckDatum {
  label: string;
  good: number;
  borderline: number;
  flagged: number;
}

export function CheckLegend() {
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1 text-[0.9rem]" aria-label="Key">
      <li className="flex items-center gap-1.5">
        <StatusShape status="possible_issue" size={13} />
        Possible issue
      </li>
      <li className="flex items-center gap-1.5">
        <StatusShape status="borderline" size={13} />
        Borderline
      </li>
      <li className="flex items-center gap-1.5">
        <StatusShape status="good" size={13} />
        Good
      </li>
    </ul>
  );
}

/** Check results for each form check, as counts. There is deliberately no combined score. */
export function CheckColumns({ data }: { data: CheckDatum[] }) {
  const [ref, width] = useWidth();
  const [tip, setTip] = useState<Tip | null>(null);
  const height = 170;
  const plotBottom = height - MARGIN.bottom;
  const maximum = Math.max(1, ...data.map((point) => point.good + point.borderline + point.flagged));
  const y = scaleLinear().domain([0, maximum]).range([plotBottom, MARGIN.top - 8]);
  const x = scaleBand<number>().domain(data.map((_, index) => index)).range([MARGIN.left, Math.max(MARGIN.left + 1, width - MARGIN.right)]).padding(0.3);
  const column = Math.min(MAX_COLUMN, x.bandwidth());
  const ticks = y.ticks(Math.min(4, maximum)).filter(Number.isInteger);
  const everyLabel = Math.max(1, Math.ceil((data.length * 52) / Math.max(1, width)));

  return (
    <div ref={ref} className="relative" onPointerLeave={() => setTip(null)}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label="Good, borderline and possible issue counts for each form check. The numbers are in the table below.">
          {ticks.map((tick) => (
            <g key={tick}>
              <line x1={MARGIN.left} x2={width - MARGIN.right} y1={y(tick)} y2={y(tick)} stroke="var(--line)" />
              <text x={MARGIN.left - 8} y={y(tick)} dy="0.35em" textAnchor="end" className="num fill-ink-3 text-[13px]">
                {tick}
              </text>
            </g>
          ))}
          {data.map((point, index) => {
            const band = x(index) ?? 0;
            const left = band + (x.bandwidth() - column) / 2;
            const parts: { count: number; fill: string }[] = [
              { count: point.good, fill: "var(--good)" },
              { count: point.borderline, fill: "var(--borderline)" },
              { count: point.flagged, fill: "var(--issue)" },
            ].filter((part) => part.count > 0);
            let cursor = plotBottom;
            const total = point.good + point.borderline + point.flagged;
            const showTip = () =>
              setTip({
                x: left + column / 2,
                y: y(total),
                title: point.label,
                rows: [
                  { value: String(point.flagged), label: "possible issues", key: <StatusShape status="possible_issue" size={11} /> },
                  { value: String(point.borderline), label: "borderline", key: <StatusShape status="borderline" size={11} /> },
                  { value: String(point.good), label: "good", key: <StatusShape status="good" size={11} /> },
                ],
              });
            return (
              <g key={index}>
                {parts.map((part, partIndex) => {
                  const segment = plotBottom - y(part.count);
                  const top = cursor - segment;
                  const isTop = partIndex === parts.length - 1;
                  const path = columnPath(left, top, column, segment - (isTop ? 0 : 2), isTop);
                  cursor = top;
                  return <path key={part.fill} d={path} fill={part.fill} />;
                })}
                {index % everyLabel === 0 && (
                  <text x={left + column / 2} y={height - 8} textAnchor="middle" className="fill-ink-3 text-[12px]">
                    {point.label}
                  </text>
                )}
                <rect x={band} y={MARGIN.top - 8} width={x.bandwidth()} height={plotBottom - MARGIN.top + 8} fill="transparent" tabIndex={0} aria-label={`${point.label}: ${point.flagged} possible issues, ${point.borderline} borderline, ${point.good} good`} onPointerEnter={showTip} onFocus={showTip} onBlur={() => setTip(null)} className="outline-none" />
              </g>
            );
          })}
          <line x1={MARGIN.left} x2={width - MARGIN.right} y1={plotBottom} y2={plotBottom} stroke="var(--line-strong)" />
        </svg>
      )}
      <Tooltip tip={tip} width={width} />
    </div>
  );
}
