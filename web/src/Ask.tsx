import { type FormEvent, useState } from "react";
import { type Option, type Options, type Question, RESEARCH_QUESTION } from "./data";
import { Picker } from "./Picker";

type Props = { options: Options; busy: boolean; onAsk: (question: Question) => void };

const SEXES = [{ code: "F", label: "female patients" }, { code: "M", label: "male patients" }];
const COMPARISONS = [
  { code: ">", label: "above" },
  { code: ">=", label: "at or above" },
  { code: "<", label: "below" },
  { code: "<=", label: "at or below" },
];
const TIMINGS = [
  { code: "later_day", label: "on a later day" },
  { code: "same_day_or_later", label: "on the same day or later" },
  { code: "any", label: "at any time" },
];

// The source files use long or vague names for the two items people ask about most.
const PLAIN_NAMES: Record<string, string> = { "44054006": "type 2 diabetes", "4548-4": "HbA1c" };
const plain = (options: Option[]) => options.map((o) => ({ ...o, label: PLAIN_NAMES[o.code] ?? o.label }));

export function Ask({ options, busy, onAsk }: Props) {
  const [q, setQ] = useState(RESEARCH_QUESTION);
  const change = (part: Partial<Question>) => setQ({ ...q, ...part });
  const unit = options.labs.find((lab) => lab.code === q.lab_code)?.unit ?? "";
  const number = "bg-band px-[0.2em] [appearance:textfield] hover:bg-fall [&::-webkit-inner-spin-button]:appearance-none";

  const chooseDrug = (drug: string | null) =>
    change(drug ? { drug } : { drug, min_age_at_first_drug: null, lab_timing: "any" });
  const chooseLab = (lab_code: string | null) =>
    change(
      lab_code
        ? { lab_code, lab_comparison: q.lab_comparison ?? ">", lab_value: q.lab_value ?? 0 }
        : { lab_code, lab_comparison: null, lab_value: null, lab_timing: "any" },
    );
  const submit = (event: FormEvent) => {
    event.preventDefault();
    onAsk(q);
  };

  return (
    <form onSubmit={submit}>
      <p className="max-w-[42ch] font-display text-[clamp(2.1rem,4.1vw,3.7rem)] leading-[1.42] font-bold">
        How many <Picker label="Sex" options={SEXES} none="patients" value={q.gender} onChange={(gender) => change({ gender })} /> with{" "}
        <Picker label="Diagnosis" options={plain(options.diagnoses)} none="any diagnosis" value={q.diagnosis} onChange={(diagnosis) => change({ diagnosis })} />{" "}
        {q.drug ? "started " : "took "}
        <Picker label="Drug" options={withResearchDrug(options.drugs)} none="any drug or none" value={q.drug} onChange={chooseDrug} />
        {q.drug && (
          <>
            {" "}at age{" "}
            <input aria-label="Lowest age at first dose" type="number" min={0} max={90} value={q.min_age_at_first_drug ?? ""} placeholder="any" onChange={(e) => change({ min_age_at_first_drug: e.target.value === "" ? null : Number(e.target.value) })} className={`${number} w-[1.35em] leading-[1.18]`} />{" "}
            or over
          </>
        )}
        , and had <Picker label="Lab test" options={plain(options.labs)} none="any lab test or none" value={q.lab_code} onChange={chooseLab} />
        {q.lab_code && (
          <>
            {" "}
            <Picker label="Comparison" options={COMPARISONS} value={q.lab_comparison} onChange={(lab_comparison) => change({ lab_comparison })} />{" "}
            <input aria-label="Lab value" type="number" step="any" required value={Number.isNaN(q.lab_value) ? "" : (q.lab_value ?? "")} onChange={(e) => change({ lab_value: e.target.valueAsNumber })} className={`${number} w-[1.75em] leading-[1.18]`} />
            {unit}
            {q.drug && (
              <>
                {" "}
                <Picker label="Timing" options={TIMINGS} value={q.lab_timing} onChange={(lab_timing) => change({ lab_timing: lab_timing ?? "any" })} />
              </>
            )}
          </>
        )}
        ?
      </p>
      <div className="mt-8 flex flex-wrap items-center gap-x-8 gap-y-3">
        <button type="submit" disabled={busy} className="cursor-pointer bg-ink px-7 py-4 text-xl font-bold text-white hover:bg-fall hover:text-ink disabled:cursor-wait">
          {busy ? "Counting" : "Count patients"}
        </button>
        <button type="button" onClick={() => setQ(RESEARCH_QUESTION)} className="min-h-11 cursor-pointer underline decoration-2 underline-offset-4">
          Reset to the research question
        </button>
      </div>
    </form>
  );
}

/** "metformin" matches every product containing it, whatever the full name in the data. */
function withResearchDrug(drugs: Option[]): Option[] {
  const name = RESEARCH_QUESTION.drug!;
  return drugs.some((d) => d.code === name) ? drugs : [{ code: name, label: name }, ...drugs];
}
