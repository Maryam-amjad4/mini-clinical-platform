import { type RefObject, useEffect, useState, useSyncExternalStore } from "react";

const query = "(prefers-reduced-motion: reduce)";
const listen = (notify: () => void) => {
  const media = matchMedia(query);
  media.addEventListener("change", notify);
  return () => media.removeEventListener("change", notify);
};

/** True when the visitor has asked their device for less movement. */
export const useCalm = () => useSyncExternalStore(listen, () => matchMedia(query).matches);

export const clamp = (value: number, low = 0, high = 1) => Math.min(high, Math.max(low, value));
export const ease = (t: number) => t * t * (3 - 2 * t);
/** Progress of `value` between two points, from 0 to 1. */
export const between = (value: number, from: number, to: number) => clamp((value - from) / (to - from));

/** How far a tall section has been scrolled through, from 0 to 1. Always follows the real scroll position. */
export function useScrollThrough(section: RefObject<HTMLElement | null>): number {
  const [progress, setProgress] = useState(0);
  useEffect(() => {
    let frame = 0;
    const measure = () => {
      frame = 0;
      const box = section.current?.getBoundingClientRect();
      if (!box) return;
      const room = box.height - innerHeight;
      setProgress(room > 0 ? clamp(-box.top / room) : 0);
    };
    const request = () => { frame ||= requestAnimationFrame(measure); };
    measure();
    addEventListener("scroll", request, { passive: true });
    addEventListener("resize", request);
    return () => {
      cancelAnimationFrame(frame);
      removeEventListener("scroll", request);
      removeEventListener("resize", request);
    };
  }, [section]);
  return progress;
}
