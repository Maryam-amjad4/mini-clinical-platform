import { type Report, number } from "./data";

const RULES: Record<string, string> = {
  DUPLICATE_ROW: "Exact repeat of another row, one copy kept",
  CONFLICTING_PATIENT: "Same patient ID with different details",
  UNKNOWN_PATIENT: "Patient not in patients.csv",
  MISSING_REQUIRED: "Patient, date, code or value is blank",
  IMPOSSIBLE_DATE: "Date does not exist, is before birth or is in the future",
  AFTER_DEATH: "Dated after death, flagged",
  STOP_BEFORE_START: "Stops before it starts, stop date blanked",
  BAD_NUMBER: "Numeric result that is not a number",
  UNIT_RELABELLED: "Unit label standardised, value unchanged",
  UNIT_CONVERTED: "Value converted to the standard unit",
  UNKNOWN_UNIT: "Unit does not belong to that test",
  UNLISTED_TEST: "Test not on the unit list, kept as written",
  IMPLAUSIBLE_VALUE: "Result outside the possible range",
  LONG_TEXT: "Raw heart traces and other long text",
};

export function Rows({ report }: { report: Report }) {
  const sum = (part: (file: Report["files"][number]) => number) => report.files.reduce((n, f) => n + part(f), 0);
  const removed = sum((f) => f.rows_rejected);

  return (
    <section className="scene bg-band">
      <h2 className="max-w-[14ch]">{number.format(sum((f) => f.rows_in))} rows in. None lost quietly.</h2>
      <p className="lead mt-6">
        {number.format(removed)} rows were removed. Each one is in the log with its reason, and so is every row that was changed.
      </p>
      <TrueScale read={sum((f) => f.rows_in)} removed={removed} />
      <div className="mt-12 grid gap-14 lg:grid-cols-[1fr_1.25fr]">
        <table className="h-fit w-full tabular-nums">
          <thead>
            <tr className="border-b-4 border-ink text-right"><th className="py-2 text-left font-normal">File</th><th className="font-normal">Read</th><th className="font-normal">Removed</th></tr>
          </thead>
          <tbody>
            {report.files.map((f) => (
              <tr key={f.file} className="border-b border-ink/25 text-right">
                <th scope="row" className="py-3 text-left font-normal">{f.file}</th>
                <td className="print text-[1.7rem]">{number.format(f.rows_in)}</td>
                <td className="print text-[1.7rem]">{number.format(f.rows_rejected)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="grid h-fit gap-10">
          <Reasons title="Removed" rules={report.rules.filter((r) => r.action === "rejected")} />
          <Reasons title="Kept, with a change or a flag" rules={report.rules.filter((r) => r.action === "changed")} />
        </div>
      </div>
    </section>
  );
}

/** Every row on one line, drawn to scale. */
function TrueScale({ read, removed }: { read: number; removed: number }) {
  const share = (removed / read) * 100;
  return (
    <figure className="mt-12">
      <div className="flex h-24 bg-scrubs md:h-32">
        <div className="ml-auto min-w-[2px] bg-allergy" style={{ width: `${share}%` }} />
      </div>
      <figcaption className="mt-3 flex flex-wrap justify-between gap-x-8">
        <span>Every row, drawn to scale</span>
        <span>The red line at the end is everything removed, {share.toFixed(2)}%</span>
      </figcaption>
    </figure>
  );
}

function Reasons({ title, rules }: { title: string; rules: Report["rules"] }) {
  if (!rules.length) return null;
  return (
    <table className="w-full tabular-nums">
      <thead>
        <tr className="border-b-4 border-ink"><th className="py-2 text-left font-bold">{title}</th><th className="text-right font-normal">Rows</th></tr>
      </thead>
      <tbody>
        {rules.map((r) => (
          <tr key={r.reason + r.file} className="border-b border-ink/25">
            <th scope="row" className="py-3 pr-4 text-left leading-tight font-normal">
              {RULES[r.reason] ?? r.reason}
              <span className="block text-[0.85rem] text-[#555b66]">{r.file}</span>
            </th>
            <td className="print text-right text-[1.7rem]">{number.format(r.rows)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
