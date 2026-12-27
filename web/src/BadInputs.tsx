import { Band } from "./Band";
import type { Report } from "./data";

export function BadInputs({ checks }: { checks: Report["bad_inputs"] }) {
  const failed = checks.filter((c) => !c.passed).length;
  return (
    <section className="scene bg-fall">
      <div className="grid items-end gap-8 md:grid-cols-[1.4fr_1fr]">
        <h2>We tried to break it.</h2>
        <p className="lead">
          {checks.length === 0
            ? "These tests have not run yet. Run the attack command, then reload this page."
            : `${checks.length} bad inputs, all made with invented records. ${failed ? `${failed} got through.` : "None got through."}`}
        </p>
      </div>
      <ul className="mt-14">
        {checks.map((c) => (
          <li key={c.name} className="grid items-center gap-x-12 gap-y-4 border-t-4 border-ink py-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <Band ground="var(--color-fall)" holes={3} className="across min-w-0">
              <p className="print self-center px-6 py-5 text-[clamp(1.7rem,3.3vw,2.9rem)] wrap-anywhere">{c.sent}</p>
            </Band>
            <div>
              <h3 className="text-[1.25rem] leading-tight font-bold">{c.name}</h3>
              <p className="mt-1">{c.tried}</p>
              <p className={`mt-3 inline-block px-2.5 py-1 font-bold text-white ${c.passed ? "bg-ink" : "bg-allergy"}`}>
                {c.passed ? "" : "Got through. "}{c.response}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
