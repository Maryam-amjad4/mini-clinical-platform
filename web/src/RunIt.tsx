import { useState } from "react";

const COMMAND = "uv run clinical run --data your-folder --out out";

export function RunIt() {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(COMMAND).then(() => setCopied(true), () => setCopied(false));
  };
  return (
    <footer className="scene bg-ink text-white">
      <h2>Run it on your own folder.</h2>
      <p className="lead mt-6">Any folder with the same four files will work. The data stays on your computer.</p>
      <div className="mt-10 flex flex-wrap items-stretch gap-4">
        <code className="bg-white px-5 py-4 font-mono text-[clamp(0.9rem,1.5vw,1.2rem)] text-ink wrap-anywhere">{COMMAND}</code>
        <button type="button" onClick={copy} className="min-w-36 cursor-pointer bg-fall px-6 py-4 font-bold text-ink hover:bg-white" aria-live="polite">
          {copied ? "Copied" : "Copy command"}
        </button>
      </div>
      <p className="mt-16 max-w-3xl text-white/80">
        Mini Clinical Data Platform, Dumroo Hackathon 2026, by Maryam. All patients are synthetic. Data: Coherent Data Set, MITRE, CC BY 4.0.
      </p>
    </footer>
  );
}
