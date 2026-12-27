import { type PointerEvent, useEffect, useRef, useState } from "react";
import { addDays, daysBetween, showDate } from "./calendar";
import { Drag } from "./Drag";
import { clamp } from "./motion";

const DOSE = "2015-01-10";
const TEST = "2015-06-01";
const GAP = daysBetween(DOSE, TEST);
const RANGE = 365;
const TAPE_START = "2013-01-01";
const MONTHS = Array.from({ length: 60 }, (_, i) => new Date(Date.UTC(2013, i, 1)).toISOString().slice(0, 10));
const monthName = new Intl.DateTimeFormat("en-GB", { month: "short", timeZone: "UTC" });

/** The gap is fixed to the page. The calendar slides underneath it. */
export function Dates() {
  const [shift, setShift] = useState(-118);
  const [width, setWidth] = useState(0);
  const tape = useRef<HTMLDivElement>(null);
  const grab = useRef<{ x: number; shift: number } | null>(null);

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(tape.current!);
    return () => observer.disconnect();
  }, []);

  const day = Math.min(4, (width * 0.56) / GAP); // pixels per day
  const left = (width - GAP * day) / 2;
  const moved = shift === 0 ? "Not moved" : `${Math.abs(shift)} days ${shift < 0 ? "earlier" : "later"}`;
  const slide = (e: PointerEvent) => {
    if (grab.current) setShift(Math.round(clamp(grab.current.shift - (e.clientX - grab.current.x) / day, -RANGE, RANGE)));
  };

  return (
    <section className="overflow-hidden bg-sheet py-[clamp(3rem,7vw,6.5rem)]">
      <div className="grid items-end gap-8 px-[clamp(1.1rem,5vw,5rem)] md:grid-cols-[1.4fr_1fr]">
        <h2>Every date moves. The gap stays put.</h2>
        <p className="lead">
          All of one patient's dates shift together, by up to a year. The real dates are gone, but "how long after the
          first dose" is still true. Drag the calendar.
        </p>
      </div>

      <div className="relative mt-12 md:mt-16">
        <div className="pointer-events-none relative z-10 mx-auto flex justify-between" style={{ width: GAP * day }}>
          <Stop label="First dose" date={showDate(addDays(DOSE, shift))} className="-translate-x-[12%] md:-translate-x-0" />
          <Stop label="Lab test" date={showDate(addDays(TEST, shift))} className="translate-x-[12%] text-right md:translate-x-0" />
        </div>
        <div className="pointer-events-none relative z-10 mx-auto grid h-24 place-items-center border-x-[6px] border-ink bg-scrubs md:h-36" style={{ width: GAP * day }}>
          <span className="print text-[clamp(3rem,8vw,7rem)]">{GAP} days</span>
        </div>
        <div
          ref={tape}
          className="relative h-24 cursor-grab touch-pan-y overflow-hidden border-y-4 border-ink bg-band select-none active:cursor-grabbing"
          onPointerDown={(e) => { grab.current = { x: e.clientX, shift }; e.currentTarget.setPointerCapture(e.pointerId); }}
          onPointerMove={slide}
          onPointerUp={() => { grab.current = null; }}
          onPointerCancel={() => { grab.current = null; }}
        >
          <div className="absolute inset-y-0" aria-hidden style={{ transform: `translateX(${left - daysBetween(TAPE_START, addDays(DOSE, shift)) * day}px)` }}>
            {MONTHS.map((month) => {
              const january = month.slice(5, 7) === "01";
              return (
                <div key={month} className={`absolute border-l-2 border-ink pl-1.5 ${january ? "h-full" : "h-1/2"}`} style={{ left: daysBetween(TAPE_START, month) * day }}>
                  <span className={january ? "print absolute bottom-1 text-4xl" : "text-[0.8rem]"}>
                    {january ? month.slice(0, 4) : day > 1 ? monthName.format(new Date(month)) : ""}
                  </span>
                </div>
              );
            })}
          </div>
          <div className="absolute inset-y-0 border-x-[6px] border-ink bg-scrubs/40" style={{ left, width: GAP * day }} aria-hidden />
        </div>
      </div>

      <div className="mt-6 grid items-center gap-x-10 px-[clamp(1.1rem,5vw,5rem)] md:grid-cols-[1fr_15rem]">
        <Drag label="Date shift" value={shift} min={-RANGE} max={RANGE} onChange={setShift} describe={moved} />
        <p className="print text-[2rem]">{moved}</p>
      </div>
    </section>
  );
}

function Stop({ label, date, className }: { label: string; date: string; className: string }) {
  return (
    <div className={`pb-3 whitespace-nowrap ${className}`}>
      <div className="leading-tight">{label}</div>
      <div className="print text-[clamp(1.7rem,3.6vw,3.2rem)]">{date}</div>
    </div>
  );
}
