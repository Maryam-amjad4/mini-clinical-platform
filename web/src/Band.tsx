import type { CSSProperties, ReactNode } from "react";
import { bars } from "./ids";

type Props = { ground: string; className?: string; style?: CSSProperties; holes?: number; children: ReactNode };

export function Band({ ground, className = "", style, holes = 4, children }: Props) {
  return (
    <div className={`band ${className}`} style={{ "--ground": ground, ...style } as CSSProperties}>
      <div className="band-holes" aria-hidden>
        {Array.from({ length: holes }, (_, i) => <span key={i} />)}
      </div>
      {children}
    </div>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <div className="text-[0.85rem] leading-tight">{label}</div>
      <div className="print text-[clamp(1.5rem,2.6vw,2.4rem)] whitespace-nowrap">{children}</div>
    </div>
  );
}

/** Bars drawn from the ID itself, so the same patient always prints the same code. */
export function Barcode({ code }: { code: string }) {
  const marks = bars(code);
  const last = marks.at(-1);
  return (
    <svg viewBox={`0 0 ${last ? last.x + last.width : 1} 40`} preserveAspectRatio="none" className="h-full w-full" aria-hidden>
      {marks.map((bar) => <rect key={bar.x} x={bar.x} width={bar.width} height={40} />)}
    </svg>
  );
}
