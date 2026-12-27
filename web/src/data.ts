export type Answer = { answered: boolean; count: number | null; message: string };

export type Report = {
  files: { file: string; rows_in: number; rows_kept: number; rows_rejected: number }[];
  rules: { reason: string; file: string; action: string; rows: number }[];
  bad_inputs: { name: string; sent: string; tried: string; response: string; passed: boolean }[];
};

export type Option = { code: string; label: string; unit?: string };
export type Options = { diagnoses: Option[]; drugs: Option[]; labs: Option[] };

export type Question = {
  diagnosis: string | null;
  drug: string | null;
  min_age_at_first_drug: number | null;
  lab_code: string | null;
  lab_comparison: string | null;
  lab_value: number | null;
  lab_timing: string;
  gender: string | null;
};

export const RESEARCH_QUESTION: Question = {
  diagnosis: "44054006",
  drug: "metformin",
  min_age_at_first_drug: 18,
  lab_code: "4548-4",
  lab_comparison: ">",
  lab_value: 5.7,
  lab_timing: "later_day",
  gender: null,
};

export type Page =
  | { live: true; report: Report; options: Options; answer: Answer }
  | { live: false; report: Report; answer: Answer; steps: (number | null)[] };

async function getJson<T>(url: string): Promise<T | null> {
  const reply = await fetch(url).catch(() => null);
  const isJson = reply?.headers.get("content-type")?.includes("json");
  return reply?.ok && isJson ? reply.json() : null;
}

/** Uses the local query service when it is running, and the saved totals otherwise. */
export async function loadPage(): Promise<Page> {
  // The public build has no query service behind it, so it does not look for one.
  const report = import.meta.env.VITE_RESULTS_ONLY ? null : await getJson<Report>("/api/report");
  if (report) {
    const options = await getJson<Options>("/api/options");
    if (options) return { live: true, report, options, answer: await count(RESEARCH_QUESTION) };
  }
  const saved = await getJson<{ answer: Answer; report: Report; steps: (number | null)[] }>("/results.json");
  if (!saved) throw new Error("No results to show. Run the pipeline, then reload this page.");
  return { live: false, ...saved };
}

export async function count(question: Question): Promise<Answer> {
  const reply = await fetch("/api/count", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(question),
  });
  const body = await reply.json();
  if (!reply.ok) throw new Error(body.detail ?? "The question could not be answered.");
  return body;
}

export const number = new Intl.NumberFormat("en");
