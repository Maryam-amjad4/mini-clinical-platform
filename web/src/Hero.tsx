import { type CSSProperties, useEffect, useRef, useState } from "react";
import { Band, Barcode, Field } from "./Band";
import { addDays, showDate } from "./calendar";
import { type Codes, encode } from "./ids";
import { between, ease, useCalm, useScrollThrough } from "./motion";
import type { Print, Wristband } from "./wristband";

const BORN = "1962-03-04";
const PERSON = { born: showDate(BORN), ssn: "000-12-3456", address: "14 Invented Road" };

const labels = (name: string, codes: Codes): Print => ({
  person: { ...PERSON, name },
  code: {
    name: "",
    patient: codes.patient,
    born: showDate(addDays(BORN, codes.shift)),
    ssn: codes.ssn.slice(0, 10),
    address: codes.address.slice(0, 10),
  },
});

/** A wristband that names a person on one side. Scrolling turns it over to the side a researcher sees. */
export function Hero({ patients }: { patients: string }) {
  const calm = useCalm();
  const section = useRef<HTMLElement>(null);
  const holder = useRef<HTMLDivElement>(null);
  const band = useRef<Wristband | null>(null);
  const [name, setName] = useState("Rosa Invented");
  const [codes, setCodes] = useState<Codes | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "flat">("loading");
  const [flipped, setFlipped] = useState(false);
  const scrolled = useScrollThrough(section);
  const turn = calm ? Number(flipped) : ease(between(scrolled, 0.12, 0.8));

  useEffect(() => {
    let current = true;
    encode(name).then((next) => { if (current) setCodes(next); });
    return () => { current = false; };
  }, [name]);

  useEffect(() => {
    let current = true;
    setState("loading");
    // The 3D code is large, so the words and the page arrive before it.
    import("./wristband")
      .then(({ createWristband }) => (current && holder.current ? createWristband(holder.current, calm) : null))
      .then((made) => {
        if (!current) return made?.dispose();
        band.current = made;
        setState(made ? "ready" : "flat");
      })
      .catch(() => { if (current) setState("flat"); });
    return () => {
      current = false;
      band.current?.dispose();
      band.current = null;
    };
  }, [calm]);

  useEffect(() => { if (codes && state === "ready") band.current?.print(labels(name, codes)); }, [name, codes, state]);
  useEffect(() => band.current?.turn(turn), [turn, state]);

  const over = turn > 0.5;
  const turnOver = () => {
    if (calm) return setFlipped(!flipped);
    const { top, height } = section.current!.getBoundingClientRect();
    scrollTo({ top: scrollY + top + (over ? 0 : (height - innerHeight) * 0.86), behavior: "smooth" });
  };

  return (
    <section ref={section} className={`relative bg-fall ${calm ? "" : "h-[300svh]"}`}>
      <div className="sticky top-0 grid h-svh min-h-[34rem] grid-rows-[auto_minmax(0,1fr)_auto] overflow-hidden px-[clamp(1.1rem,5vw,5rem)] py-[clamp(1.5rem,4.5vh,3.5rem)]">
        <h1 className="pointer-events-none relative z-10">
          <span className="block">{patients} patients.</span>
          <span className="printing block w-fit" style={{ "--printed": between(turn, 0.35, 0.95) } as CSSProperties}>Not one name.</span>
        </h1>
        <div
          ref={holder}
          aria-hidden
          className={`wristband relative -mx-[clamp(1.1rem,5vw,5rem)] min-h-0 min-w-0 transition-opacity xl:absolute xl:inset-0 xl:mx-0 duration-500 ${state === "ready" ? "" : "pointer-events-none opacity-0"}`}
        />
        {state === "flat" && codes && <FlatBand print={labels(name, codes)} over={over} />}
        <div className="relative z-10 row-start-3 grid gap-x-12 gap-y-5 sm:grid-cols-2 xl:w-full xl:max-w-[21rem] xl:grid-cols-1">
          <label className="block">
            <span className="block text-[1.05rem]">Write a made-up name on the band</span>
            <input
              value={name}
              maxLength={22}
              spellCheck={false}
              autoComplete="off"
              onChange={(e) => setName(e.target.value)}
              className="print w-full border-b-4 border-ink bg-transparent pt-1 text-[clamp(2.1rem,3.4vw,3.1rem)] !outline-none focus-visible:shadow-[inset_0_-7px_0_var(--color-ink)]"
            />
          </label>
          <div>
            <p className="min-h-[5.8em] text-[1.05rem]" aria-live="polite">
              {over
                ? "This is all a researcher gets. The same name always gives the same codes. Change one letter and they all change."
                : "Hospital records name people. Turn the band over to see what this platform keeps. Nothing you type leaves this page."}
            </p>
            <button type="button" onClick={turnOver} className="mt-2 min-h-11 cursor-pointer font-bold underline decoration-2 underline-offset-4">
              {over ? "Turn it back" : "Turn it over"}
            </button>
          </div>
        </div>
        <p className="sr-only" aria-live="polite">{codes && `Made-up patient ID: ${codes.patient}`}</p>
      </div>
    </section>
  );
}

/** Shown where 3D is not available. */
function FlatBand({ print, over }: { print: Print; over: boolean }) {
  const side = over ? print.code : print.person;
  return (
    <Band ground="var(--color-fall)" className="relative z-10 row-start-2 self-center md:-mr-[5vw] md:-rotate-1">
      <div className="flex grow flex-wrap items-end gap-x-12 gap-y-3 px-6 py-6">
        {over
          ? <div className="w-80 max-w-full"><div className="h-14"><Barcode code={print.code.patient} /></div></div>
          : <div className="print text-[clamp(2.4rem,5vw,4.5rem)]">{side.name}</div>}
        <Field label="Born">{side.born}</Field>
        <Field label="Social security">{side.ssn}</Field>
        <Field label="Address">{side.address}</Field>
      </div>
    </Band>
  );
}
