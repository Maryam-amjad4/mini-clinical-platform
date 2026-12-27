import { useEffect, useRef } from "react";
import { clamp, ease } from "./motion";

/**
 * One band per patient. As the group narrows, the others drop out and the rest move closer.
 * Positions are arbitrary: they show how many matched, never which patients.
 */
type Props = { total: number; from: number; to: number; amount: number; blank?: boolean; className?: string };

const SHAPE = 3; // width of a band compared with its height
type Placed = [x: number, y: number, w: number, h: number, seed: number];
type Grid = { columns: number; w: number; h: number };

export function Crowd({ total, from, to, amount, blank = false, className = "" }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const element = canvas.current!;
    const draw = () => paint(element, total, from, to, amount, blank);
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(element);
    return () => observer.disconnect();
  }, [total, from, to, amount, blank]);

  const label = blank ? "Blank bands, because the count was refused" : `${amount < 0.5 ? from : to} of ${total} patients`;
  return <canvas ref={canvas} className={`block w-full ${className}`} role="img" aria-label={label} />;
}

function paint(element: HTMLCanvasElement, total: number, from: number, to: number, amount: number, blank: boolean) {
  const { width, height } = element.getBoundingClientRect();
  if (!width || !total) return;
  const scale = Math.min(devicePixelRatio || 1, 2);
  if (element.width !== Math.round(width * scale) || element.height !== Math.round(height * scale)) {
    element.width = Math.round(width * scale);
    element.height = Math.round(height * scale);
  }
  const pen = element.getContext("2d")!;
  pen.setTransform(scale, 0, 0, scale, 0, 0);
  pen.clearRect(0, 0, width, height);

  const wide = Math.max(from, to);
  const narrow = Math.min(from, to);
  const progress = from >= to ? amount : 1 - amount;
  const before = fit(wide, width, height);
  const after = fit(narrow, width, height);
  const leave = clamp(progress / 0.6);
  const gather = ease(clamp((progress - 0.25) / 0.75));
  const rank = shuffled(wide);

  let slot = 0;
  const staying: Placed[] = [];
  const leaving: Placed[] = [];
  for (let i = 0; i < wide; i++) {
    const [x, y] = position(i, before);
    if (rank[i] >= narrow) {
      // Each band falls at its own moment, so the crowd thins instead of being wiped away.
      const late = ((i * 7919) % 100) / 100;
      const fall = clamp(leave * 1.6 - late * 0.6);
      if (leave < 1) leaving.push([x, y + fall * fall * height * 0.5, before.w, before.h, i]);
      continue;
    }
    const [endX, endY] = position(slot++, after);
    const mix = (a: number, b: number) => a + (b - a) * gather;
    staying.push([mix(x, endX), mix(y, endY), mix(before.w, after.w), mix(before.h, after.h), i]);
  }

  const strength = blank ? 0.35 : 1;
  drawBands(pen, leaving, strength * (1 - leave));
  drawBands(pen, staying, strength);
}

function drawBands(pen: CanvasRenderingContext2D, bands: Placed[], alpha: number) {
  if (!bands.length || alpha <= 0) return;
  pen.globalAlpha = alpha;
  pen.fillStyle = "#ffffff";
  pen.beginPath();
  for (const [x, y, w, h] of bands) box(pen, x, y, w, h);
  pen.fill();
  const width = bands[0][2];
  if (width > 26) {
    pen.fillStyle = "#14161b";
    pen.globalAlpha = alpha * clamp((width - 26) / 14);
    for (const [x, y, w, h, seed] of bands) print(pen, x, y, w, h, seed);
  }
  pen.globalAlpha = 1;
}

/** The largest grid of bands that holds everyone. */
function fit(count: number, width: number, height: number): Grid {
  let best: Grid = { columns: 1, w: 0, h: 0 };
  for (let columns = 1; columns <= Math.max(1, count); columns++) {
    const rows = Math.ceil(count / columns);
    const h = Math.min(height / rows, width / columns / SHAPE);
    if (h > best.h) best = { columns, w: h * SHAPE, h };
    else if (width / columns / SHAPE < best.h) break;
  }
  return best;
}

const position = (slot: number, grid: Grid): [number, number] => [
  (slot % grid.columns) * grid.w,
  Math.floor(slot / grid.columns) * grid.h,
];

function box(pen: CanvasRenderingContext2D, x: number, y: number, w: number, h: number) {
  const tall = h * 0.72;
  pen.roundRect(x, y, w * 0.9, tall, [tall / 2, w > 26 ? 0 : tall / 2, w > 26 ? 0 : tall / 2, tall / 2]);
}

/** Punched holes and a code, once a band is large enough to read as one. */
function print(pen: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, seed: number) {
  const tall = h * 0.72;
  pen.beginPath();
  for (let i = 0; i < 2; i++) pen.arc(x + w * (0.12 + i * 0.075), y + tall / 2, tall * 0.075, 0, Math.PI * 2);
  pen.fill();
  let at = x + w * 0.29;
  let value = seed + 1;
  while (at < x + w * 0.82) {
    value = (value * 16807) % 2147483647;
    const bar = w * (0.006 + (value % 4) * 0.005);
    pen.fillRect(at, y + tall * 0.24, bar, tall * 0.52);
    at += bar + w * (0.008 + (value % 3) * 0.005);
  }
}

const orders = new Map<number, Uint32Array>();

/** A fixed random order for each group size, so those who stay are spread through the crowd. */
function shuffled(count: number): Uint32Array {
  let order = orders.get(count);
  if (order) return order;
  order = Uint32Array.from({ length: count }, (_, i) => i);
  let seed = 20261227;
  for (let i = count - 1; i > 0; i--) {
    seed = (seed * 16807) % 2147483647;
    const j = seed % (i + 1);
    [order[i], order[j]] = [order[j], order[i]];
  }
  orders.set(count, order);
  return order;
}
