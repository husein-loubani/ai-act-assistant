/**
 * Things that travel from where they were to where they belong.
 *
 * What leaves says where it stood, and what arrives starts from there. Both are different
 * elements, so React can put each where it wants and nothing waits for an animation.
 */

import { gsap } from "gsap";
import { MOVE, reducedMotion } from "./settings";

type Traveler = "question" | "drop";

/** After this time the two no longer belong together. */
const FRESH_MS = 900;
const places = new Map<Traveler, { box: DOMRect; at: number }>();

export function takeOff(name: Traveler, element: Element | null | undefined) {
  if (element) places.set(name, { box: element.getBoundingClientRect(), at: performance.now() });
}

/** Moves the element in from the place where its traveler took off. */
export function land(name: Traveler, element: Element | null | undefined) {
  const start = places.get(name);
  places.delete(name);
  if (!start || !element || performance.now() - start.at > FRESH_MS || reducedMotion()) return;
  const { box } = start;
  const end = element.getBoundingClientRect();
  if (name === "question") {
    gsap.from(element, {
      x: box.left - end.left,
      y: box.top - end.top,
      scale: 0.62,
      transformOrigin: "0 0",
      duration: 0.62,
      ease: MOVE,
      clearProps: "transform",
    });
    return;
  }
  gsap.from(element, {
    x: box.left + box.width / 2 - end.left - end.width / 2,
    y: box.top + box.height / 2 - end.top - end.height / 2,
    scale: Math.max(0.6, box.height / end.height),
    duration: 0.7,
    ease: MOVE,
    clearProps: "transform",
  });
}

/** Lets a copy fade where the element stood, so the page can already use its place. */
export function leave(element: HTMLElement | null, to: gsap.TweenVars = {}) {
  if (!element || reducedMotion()) return;
  const { left, top, width, height } = element.getBoundingClientRect();
  const copy = element.cloneNode(true) as HTMLElement;
  copy.inert = true;
  copy.setAttribute("aria-hidden", "true");
  copy.querySelectorAll("[id]").forEach((node) => node.removeAttribute("id"));
  copy.removeAttribute("id");
  Object.assign(copy.style, {
    position: "fixed",
    inset: "auto",
    left: `${left}px`,
    top: `${top}px`,
    width: `${width}px`,
    height: `${height}px`,
    margin: "0",
    animation: "none",
    pointerEvents: "none",
  });
  document.body.append(copy);
  gsap.to(copy, {
    opacity: 0,
    duration: 0.16,
    ease: "power2.out",
    ...to,
    onComplete: () => copy.remove(),
  });
}

/** One pane of glass that grows from a small thing into a large one, or back, and melts away. */
function pane(from: DOMRect, to: DOMRect, duration: number, name = "") {
  const glass = document.createElement("div");
  glass.className = "flight";
  glass.setAttribute("aria-hidden", "true");
  glass.textContent = name;
  document.body.append(glass);
  const round = (box: DOMRect) => (box.height < 60 ? box.height / 2 : 28);
  const at = (box: DOMRect) => ({
    x: box.left,
    y: box.top,
    width: box.width,
    height: box.height,
    borderRadius: round(box),
  });
  gsap
    .timeline({ onComplete: () => glass.remove() })
    .fromTo(glass, at(from), { ...at(to), duration, ease: MOVE })
    .to(glass, { opacity: 0, duration: duration * 0.6, ease: "power2.out" }, duration * 0.6);
}

/** The name of a source grows into the page that it names. */
export function openInto(source: Element | null, page: HTMLElement) {
  if (reducedMotion() || !source?.isConnected) return;
  pane(source.getBoundingClientRect(), page.getBoundingClientRect(), 0.55, source.textContent ?? "");
}

/** The page goes back into the name it came from, when that is still in sight. */
export function closeInto(page: DOMRect, source: Element | null) {
  if (reducedMotion() || !source?.isConnected) return;
  const back = source.getBoundingClientRect();
  if (back.bottom < 0 || back.top > innerHeight) return;
  pane(page, back, 0.34);
}
