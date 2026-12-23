"use client";

import { useGSAP } from "@gsap/react";
import { gsap } from "gsap";
import { useEffect, useRef, useState } from "react";
import { copyOffset } from "@/lib/motion/lens";
import { canBendContent, makeFilter } from "@/lib/motion/refraction";
import { MOVE, reducedMotion } from "@/lib/motion/settings";
import type { Example } from "@/lib/types";

const ZOOM = 1.55;
/** How far down on the wall a passage is read, as a part of its height. */
const PLACE = 0.6;
const RIM = 20;
/** Seconds: one visit to each passage after the page opens, below five seconds together. */
const VISIT = { move: 0.75, stay: 0.3 };

/** The passages in a row, with others before and after them, so the wall has no empty edge. */
function Passages({ examples, current }: { examples: Example[]; current: number }) {
  const first = examples[0]!;
  const last = examples.at(-1)!;
  return (
    <>
      {last.text}{" "}
      {examples.map(({ label, text }, index) => (
        <span key={label} className={index === current ? "passage current" : "passage"}>
          <b>{label}</b> {text}{" "}
        </span>
      ))}
      {first.text} {last.text}
    </>
  );
}

/**
 * The passages behind the example questions, with a lens on them.
 *
 * The lens follows the pointer, and pointing at an example sends it to the passage that decides
 * the question. It is a picture: everything in it can be read in "Read the law".
 */
export function LawWall({ examples, pointed }: { examples: Example[]; pointed: number | null }) {
  const wall = useRef<HTMLDivElement>(null);
  const text = useRef<HTMLParagraphElement>(null);
  const lens = useRef<HTMLDivElement>(null);
  const copy = useRef<HTMLParagraphElement>(null);
  const [current, setCurrent] = useState(0);
  const go = useRef<(index: number) => void>(() => undefined);

  useGSAP(
    (_, contextSafe) => {
      const glass = lens.current!;
      const size = { width: glass.offsetWidth, height: glass.offsetHeight };
      // The middle of the lens on the wall, and how far the text is pushed up behind it.
      const at = { x: size.width / 2, y: size.height / 2, up: 0 };
      const still = reducedMotion();
      let before = { ...at };

      const place = () => {
        const step = { x: at.x - before.x, y: at.y - before.y };
        before = { ...at };
        // A drop that moves fast is drawn out in the direction it moves.
        const pull = still ? 0 : (Math.abs(step.x) - Math.abs(step.y)) * 0.006;
        const stretch = gsap.utils.clamp(-0.12, 0.12, pull);
        const offset = copyOffset({ x: at.x, y: at.y + at.up }, size, ZOOM);
        gsap.set(text.current, { y: -at.up });
        gsap.set(glass, {
          x: at.x - size.width / 2,
          y: at.y - size.height / 2,
          scaleX: 1 + stretch,
          scaleY: 1 - stretch,
        });
        gsap.set(copy.current, { ...offset, scale: ZOOM, transformOrigin: "0 0" });
      };
      const spot = (index: number) => {
        const passage = text.current!.children[index]!.getClientRects()[0]!;
        const page = text.current!.getBoundingClientRect();
        const { offsetWidth: width, offsetHeight: height } = wall.current!;
        const half = size.width / 2;
        const line = passage.top - page.top + passage.height * 1.4;
        const up = gsap.utils.clamp(0, page.height - height, line - height * PLACE);
        return {
          x: gsap.utils.clamp(half, width - half, passage.left - page.left + half / ZOOM),
          y: line - up,
          up,
        };
      };
      const move = (to: Partial<typeof at>, duration: number, ease: string | gsap.EaseFunction) =>
        gsap.to(at, { ...to, duration: still ? 0 : duration, ease, overwrite: true, onUpdate: place });

      const visits = gsap.timeline({ delay: 0.35 });
      go.current = contextSafe!((index: number) => {
        visits.kill();
        setCurrent(index);
        move(spot(index), 0.6, MOVE);
      });
      const follow = contextSafe!((event: PointerEvent) => {
        visits.kill();
        const box = wall.current!.getBoundingClientRect();
        move({ x: event.clientX - box.left, y: event.clientY - box.top }, 0.45, "power3.out");
      });
      const widen = () => {
        copy.current!.style.width = `${text.current!.offsetWidth}px`;
        place();
      };

      widen();
      Object.assign(at, spot(0));
      place();
      gsap.set(glass, { visibility: "visible" });
      if (!still) {
        gsap.from(glass, { opacity: 0, duration: 0.5, ease: "power2.out" });
        examples.slice(1).forEach((_example, index) => {
          visits.call(() => setCurrent(index + 1), [], `+=${VISIT.stay}`);
          visits.to(at, {
            x: () => spot(index + 1).x,
            y: () => spot(index + 1).y,
            up: () => spot(index + 1).up,
            duration: VISIT.move,
            ease: "power3.inOut",
            onUpdate: place,
          });
        });
      }
      const area = wall.current!;
      area.addEventListener("pointermove", follow);
      const observer = new ResizeObserver(widen);
      observer.observe(text.current!);
      const filter = canBendContent()
        ? makeFilter({ ...size, radius: size.height / 2, rim: RIM })
        : undefined;
      if (filter) glass.style.setProperty("--bend", filter.url);
      return () => {
        area.removeEventListener("pointermove", follow);
        observer.disconnect();
        filter?.remove();
      };
    },
    { dependencies: [examples] },
  );

  useEffect(() => {
    if (pointed !== null) go.current(pointed);
  }, [pointed]);

  return (
    <div className="wall" ref={wall} aria-hidden>
      <div className="wall-view">
        <p className="wall-text" ref={text}>
          <Passages examples={examples} current={current} />
        </p>
      </div>
      <div className="lens" ref={lens}>
        <div className="lens-view">
          <div className="lens-bend">
            <p className="wall-text" ref={copy}>
              <Passages examples={examples} current={current} />
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
