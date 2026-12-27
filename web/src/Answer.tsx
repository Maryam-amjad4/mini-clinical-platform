import { useEffect, useRef, useState } from "react";
import { Ask } from "./Ask";
import { Band } from "./Band";
import { Crowd } from "./Crowd";
import { type Answer, type Page, type Question, count, number } from "./data";
import { clamp, ease, useCalm, useScrollThrough } from "./motion";

const CLAUSES = ["How many patients", "with type 2 diabetes", "started metformin at 18 or over,", "and had an HbA1c above 5.7% on a later day?"];
const NARROWED_TO = ["patients in the records", "have type 2 diabetes", "of them started metformin as adults", "had a high HbA1c on a later day"];
const GROUND = "var(--color-scrubs)";
const NOTE = "One band per patient. They show how many matched, never which ones.";

/** Public page: the question is read clause by clause, and the crowd narrows with it. */
export function AnswerStory({ steps }: { steps: number[] }) {
  const calm = useCalm();
  const section = useRef<HTMLElement>(null);
  const scrolled = useScrollThrough(section);
  const last = steps.length - 1;
  // With only two totals, the whole question arrives at once.
  const clauses = last === CLAUSES.length - 1 ? CLAUSES : [CLAUSES[0], CLAUSES.slice(1).join(" ")];
  const meanings = last === CLAUSES.length - 1 ? NARROWED_TO : [NARROWED_TO[0], "match the question"];
  // Each step moves for part of its scroll, then rests so the number can be read.
  const place = calm ? last : clamp(scrolled * 1.12 - 0.04) * last;
  const step = Math.min(last - 1, Math.floor(place));
  const amount = clamp((place - step - 0.2) / 0.55);
  const reached = amount > 0.45 ? step + 1 : step;

  return (
    <section ref={section} className={`relative bg-scrubs ${calm ? "" : "h-[480svh]"}`}>
      <div className="sticky top-0 grid h-svh min-h-[36rem] grid-rows-[auto_auto_1fr_auto] gap-[clamp(0.8rem,2.4vh,1.8rem)] overflow-hidden px-[clamp(1.1rem,5vw,5rem)] py-[clamp(1.5rem,5vh,3.5rem)]">
        <h2 className="max-w-[40ch] !text-[clamp(1.9rem,3.9vw,3.6rem)] !leading-[1.08] !font-bold !tracking-normal !text-wrap">
          {clauses.map((clause, i) => (
            <span key={clause} className={`transition-colors duration-300 ${i <= reached ? "text-ink" : "text-ink/35"}`}>{clause} </span>
          ))}
        </h2>
        <p className="print flex flex-wrap items-baseline gap-x-5" aria-live="polite">
          <span className="text-[clamp(5rem,13vw,11.5rem)] leading-[0.82]">{number.format(steps[reached])}</span>
          <span className="text-[clamp(1.4rem,2.7vw,2.5rem)]">{meanings[reached]}</span>
        </p>
        <Crowd total={steps[0]} from={steps[step]} to={steps[step + 1]} amount={amount} className="h-full min-h-0" />
        <p>{NOTE}</p>
      </div>
    </section>
  );
}

/** Local page: ask anything, and the crowd moves to the new answer. */
export function AnswerLive({ page, total }: { page: Extract<Page, { live: true }>; total: number }) {
  const calm = useCalm();
  const [answer, setAnswer] = useState<Answer>(page.answer);
  const [move, setMove] = useState({ from: total, to: page.answer.count ?? total });
  const [amount, setAmount] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (calm) return setAmount(1);
    let frame = 0;
    const start = performance.now();
    const run = (now: number) => {
      const t = clamp((now - start) / 1100);
      setAmount(ease(t));
      if (t < 1) frame = requestAnimationFrame(run);
    };
    frame = requestAnimationFrame(run);
    return () => cancelAnimationFrame(frame);
  }, [move, calm]);

  const ask = async (question: Question) => {
    setBusy(true);
    setError("");
    try {
      const next = await count(question);
      setAnswer(next);
      setAmount(0);
      setMove({ from: move.to, to: next.count ?? total });
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  };

  return (
    <section className="scene overflow-hidden bg-scrubs !pt-[clamp(1.5rem,4vw,3.5rem)]">
      <h2 className="sr-only">Count patients</h2>
      <Ask options={page.options} busy={busy} onAsk={ask} />
      <div className="my-9 md:-mr-[5vw]" aria-live="polite">
        {error ? (
          <Band ground={GROUND}><p className="px-7 py-10 text-xl md:pl-8">{error}</p></Band>
        ) : answer.answered ? (
          <Band ground={GROUND}>
            <p className="print flex flex-wrap items-baseline gap-x-6 px-7 py-5 md:pr-10 md:pl-8">
              <span className="text-[clamp(6rem,14vw,12rem)] leading-[0.85]">{number.format(answer.count!)}</span>
              <span className="text-[clamp(1.6rem,3.2vw,2.8rem)]">of {number.format(total)} patients</span>
            </p>
          </Band>
        ) : (
          <Band ground={GROUND} className="!bg-allergy !text-white">
            <div className="px-7 py-6 md:pr-10 md:pl-8">
              <p className="print text-[clamp(3.6rem,9vw,8rem)] leading-[0.85]">Not answered</p>
              <p className="lead mt-3">{answer.message.replace("Not answered. ", "")}</p>
            </div>
          </Band>
        )}
      </div>
      <Crowd total={total} from={move.from} to={move.to} amount={amount} blank={!answer.answered} className="h-[24rem] md:h-[30rem]" />
      <p className="mt-4">{NOTE}</p>
    </section>
  );
}
