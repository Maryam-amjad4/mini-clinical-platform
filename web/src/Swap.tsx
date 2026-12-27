import { useState } from "react";
import { type Report, number } from "./data";

/** Shown only when the run converted any values, because that is the evidence. */
export function Swap({ report }: { report: Report }) {
  const [fixed, setFixed] = useState(false);
  const converted = report.rules.filter((r) => r.reason === "UNIT_CONVERTED").reduce((n, r) => n + r.rows, 0);
  if (!converted) return null;

  return (
    <section className="scene bg-ink text-white">
      <div className="grid items-end gap-8 md:grid-cols-[1.4fr_1fr]">
        <h2>Two labels were on the wrong tubes.</h2>
        <p className="lead">
          A normal protein result is about 6 to 8 g/dL, so 68.6 cannot be right. The globulin beside it had the opposite
          problem. Their units had been swapped, {number.format(converted)} times.
        </p>
      </div>
      <div className="mt-14 grid gap-x-10 gap-y-12 md:grid-cols-2">
        <Result test="Total protein" value={fixed ? "6.9" : "68.6"} fixed={fixed} side="left" note={fixed ? "68.6 g/L, written as 6.9 g/dL" : "Ten times too high"} />
        <Result test="Globulin" value="2.7" fixed={fixed} side="right" note={fixed ? "The number was right all along" : "Ten times too low"} />
      </div>
      <button type="button" onClick={() => setFixed(!fixed)} className="mt-12 cursor-pointer bg-fall px-7 py-4 text-xl font-bold text-ink hover:bg-white">
        {fixed ? "Put the wrong labels back" : "Swap the labels"}
      </button>
    </section>
  );
}

type ResultProps = { test: string; value: string; fixed: boolean; side: "left" | "right"; note: string };

function Result({ test, value, fixed, side, note }: ResultProps) {
  // Both results end up in g/dL. The label that arrives comes from the other tube.
  const wrong = side === "left" ? "g/dL" : "g/L";
  return (
    <div className="border-t-4 border-white pt-4">
      <p className="text-[1.15rem]">{test}</p>
      <p className="print mt-3 flex items-end gap-5">
        <span className="text-[clamp(5rem,12vw,11rem)] leading-[0.8]">{value}</span>
        <span
          key={String(fixed)}
          className={`tube-label ${side} inline-block px-4 py-2 text-[clamp(1.9rem,4vw,3.6rem)] text-ink ${fixed ? "bg-white" : "bg-allergy !text-white"}`}
        >
          {fixed ? "g/dL" : wrong}
        </span>
      </p>
      <p className="mt-5 text-[1.15rem]">{note}</p>
    </div>
  );
}
