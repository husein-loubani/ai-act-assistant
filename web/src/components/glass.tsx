"use client";

import { type RefObject, useEffect, useRef } from "react";
import { type DropState, type Mood, startDrop } from "@/lib/motion/drop";
import { canBendBackdrop, makeFilter } from "@/lib/motion/refraction";

/** A size that still changes is not worth a new filter. */
const SETTLED_MS = 120;
const RIM = { smallest: 8, largest: 18 };

/** Makes the rim of a pane with the class "glass" bend what passes behind it. */
export function useGlass<T extends HTMLElement>(): RefObject<T | null> {
  const ref = useRef<T>(null);
  useEffect(() => {
    const element = ref.current;
    if (!element || !canBendBackdrop()) return;
    let filter: ReturnType<typeof makeFilter> | undefined;
    let timer: ReturnType<typeof setTimeout>;
    const clear = () => {
      element.style.removeProperty("--bend");
      filter?.remove();
      filter = undefined;
    };
    const measure = () => {
      const width = element.offsetWidth;
      const height = element.offsetHeight;
      if (!width || !height) return;
      const corner = parseFloat(getComputedStyle(element).borderTopLeftRadius) || 0;
      const radius = Math.min(corner, width / 2, height / 2);
      const rim = Math.min(Math.max(radius * 0.6, RIM.smallest), RIM.largest, height / 3);
      filter = makeFilter({ width, height, radius, rim });
      element.style.setProperty("--bend", filter.url);
    };
    const observer = new ResizeObserver(() => {
      clear();
      clearTimeout(timer);
      timer = setTimeout(measure, SETTLED_MS);
    });
    observer.observe(element);
    return () => {
      observer.disconnect();
      clearTimeout(timer);
      clear();
    };
  }, []);
  return ref;
}

/** The assistant itself; see lib/motion/drop.ts. */
export function Drop({ mood = "calm", level }: { mood?: Mood; level?: RefObject<number> }) {
  const host = useRef<HTMLSpanElement>(null);
  const state = useRef<DropState>({ mood, level: 0 });
  useEffect(() => {
    state.current.mood = mood;
  }, [mood]);
  useEffect(
    () => startDrop(host.current!, () => ({ ...state.current, level: level?.current ?? 0 })),
    [level],
  );
  return <span ref={host} className="drop" aria-hidden />;
}
