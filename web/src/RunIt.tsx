import { useState } from "react";

const WAYS = [
  {
    title: "Online, with nothing to install",
    how: "Open the project in a GitHub Codespace, drag in the data zip, then run this. It opens the query page at the end.",
    command: "bash scripts/online.sh",
  },
  {
    title: "On your own computer",
    how: "Install uv, then point this at any folder with the same four files. The data stays with you.",
    command: "uv run clinical run --data your-folder --out out",
  },
];

export function RunIt() {
  return (
    <footer className="scene bg-ink text-white">
      <h2>Run it on your own folder.</h2>
      <div className="mt-12 grid gap-x-16 gap-y-12 lg:grid-cols-2">
        {WAYS.map((way) => (
          <div key={way.command} className="grid content-start gap-4 border-t-4 border-white pt-4">
            <h3 className="print text-[clamp(1.7rem,2.8vw,2.4rem)]">{way.title}</h3>
            <p className="max-w-[34rem]">{way.how}</p>
            <Command text={way.command} />
          </div>
        ))}
      </div>
      <p className="mt-16 max-w-3xl text-white/80">
        Mini Clinical Data Platform, Dumroo Hackathon 2026, by Maryam. All patients are synthetic. Data: Coherent Data Set, MITRE, CC BY 4.0.
      </p>
    </footer>
  );
}

function Command({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => navigator.clipboard.writeText(text).then(() => setCopied(true), () => setCopied(false));
  return (
    <div className="flex flex-wrap items-stretch gap-3">
      <code className="bg-white px-4 py-3 font-mono text-[0.95rem] text-ink wrap-anywhere">{text}</code>
      <button type="button" onClick={copy} className="min-w-24 cursor-pointer bg-fall px-5 py-3 font-bold text-ink hover:bg-white" aria-live="polite" aria-label={copied ? "Copied" : `Copy: ${text}`}>
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}
