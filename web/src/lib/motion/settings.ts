import { gsap } from "gsap";
import { CustomEase } from "gsap/CustomEase";

gsap.registerPlugin(CustomEase);

/** Starts fast and lands softly, for things that travel. The same curve as --ease-move. */
export const MOVE = CustomEase.create("move", "0.32,0.72,0,1");

/** True also where nothing can be asked, as in the tests: then nothing moves. */
export const reducedMotion = () =>
  typeof matchMedia !== "function" || matchMedia("(prefers-reduced-motion: reduce)").matches;
