import { type ReactNode, useState } from "react";
import { Drag } from "./Drag";

const FIRST = 50;
const MIN_GROUP = 10;
const MOST = 20;

/** Subtraction is the whole attack, so the subtraction is the picture. */
export function Compare() {
  const [extra, setExtra] = useState(4);
  const refused = extra > 0 && extra < MIN_GROUP;
  const people = extra === 1 ? "person" : "people";
  const digits = "text-[min(25vw,27rem)] leading-[0.8]";

  return (
    <section className={`scene text-white transition-colors duration-300 ${refused ? "bg-allergy" : "bg-ink"}`}>
      <div className="grid items-end gap-8 md:grid-cols-[1.4fr_1fr]">
        <h2>Two safe answers can still point at someone.</h2>
        <p className="lead">
          Ask a question, then ask it again with one small change. Neither count is small, but take one from the other
          and you have described a handful of people.
        </p>
      </div>

      <div className="print my-14 flex flex-wrap items-start gap-x-[0.22em] gap-y-6 md:my-20" aria-live="polite">
        <Figure note="second answer"><span className={`${digits} relative ${refused ? "opacity-45" : ""}`}>{FIRST + extra}{refused && <Strike />}</span></Figure>
        <span className={digits} aria-label="minus">&minus;</span>
        <Figure note="first answer"><span className={digits}>{FIRST}</span></Figure>
        <span className={digits} aria-label="equals">=</span>
        <Figure note={people}><span className={`${digits} text-fall`}>{extra}</span></Figure>
      </div>

      <div className="grid items-center gap-x-16 gap-y-6 md:grid-cols-[1fr_1fr]">
        <div>
          <Drag label="Extra people in the second group" value={extra} min={0} max={MOST} onChange={setExtra} describe={`${extra} more ${people}`} />
          <p>Drag to change how many extra people the second group has</p>
        </div>
        <p className="lead min-h-[4.2em] !text-[1.35rem]">
          {refused
            ? `The second question is refused. Its gap would single out ${extra} ${people}, so anything from 1 to 9 is blocked.`
            : extra === 0
              ? "Answered. It is the same group, so nothing new is revealed."
              : `Answered. A gap of ${extra} is a large enough group to hide in.`}
        </p>
      </div>
    </section>
  );
}

function Figure({ note, children }: { note: string; children: ReactNode }) {
  return (
    <span className="inline-flex flex-col">
      {children}
      <span className="mt-4 w-0 min-w-full font-sans text-[1.05rem] leading-tight font-normal">{note}</span>
    </span>
  );
}

const Strike = () => <span aria-hidden className="absolute inset-x-[-4%] top-1/2 h-[0.07em] -rotate-6 bg-white" />;
