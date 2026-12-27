import { useEffect, useState } from "react";
import { AnswerLive, AnswerStory } from "./Answer";
import { BadInputs } from "./BadInputs";
import { Compare } from "./Compare";
import { Dates } from "./Dates";
import { type Page, loadPage, number } from "./data";
import { Hero } from "./Hero";
import { Rows } from "./Rows";
import { RunIt } from "./RunIt";
import { Swap } from "./Swap";

export function App() {
  const [page, setPage] = useState<Page | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    loadPage().then(setPage, (e: Error) => setError(e.message));
  }, []);

  if (!page) return <main className="scene"><p role={error ? "alert" : "status"}>{error || "Loading results"}</p></main>;

  const total = page.report.files.find((f) => f.file === "patients.csv")?.rows_kept ?? 0;
  const hero = <Hero patients={number.format(total)} />;
  return (
    <>
      <main>
        {/* On the local service people come to ask a question, so that goes first. */}
        {page.live
          ? <><AnswerLive page={page} total={total} />{hero}</>
          : <>{hero}<AnswerStory steps={releasable(page, total)} /></>}
        <Dates />
        <Compare />
        <Rows report={page.report} />
        <Swap report={page.report} />
        <BadInputs checks={page.report.bad_inputs} />
      </main>
      <RunIt />
    </>
  );
}

/** Falls back to the first and last totals if any step in between was refused. */
function releasable(page: Extract<Page, { live: false }>, total: number): number[] {
  const steps = page.steps.filter((step) => step !== null);
  return steps.length === page.steps.length ? steps : [total, page.answer.count ?? total];
}
