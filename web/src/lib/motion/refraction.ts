/** Turns the geometry in lens.ts into an SVG filter that the browser runs. */

import { bend, type Pane } from "./lens";

const SVG = "http://www.w3.org/2000/svg";
/** The longest shift, as a part of the rim. */
const SHIFT = 1.2;
/** Red, green and blue bend by slightly different amounts, as in a real lens. */
const CHANNELS = [
  { name: "red", part: 1, keep: "1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" },
  { name: "green", part: 0.96, keep: "0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0" },
  { name: "blue", part: 0.92, keep: "0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0" },
];

let made = 0;

/** Red holds the shift to the side and green the shift up or down; the middle gray is none. */
function picture(pane: Pane): string {
  const canvas = document.createElement("canvas");
  canvas.width = pane.width;
  canvas.height = pane.height;
  const context = canvas.getContext("2d")!;
  const image = context.createImageData(pane.width, pane.height);
  for (let y = 0, at = 0; y < pane.height; y += 1) {
    for (let x = 0; x < pane.width; x += 1, at += 4) {
      const [across, down] = bend(x + 0.5, y + 0.5, pane);
      image.data.set([128 + across * 127, 128 + down * 127, 128, 255], at);
    }
  }
  context.putImageData(image, 0, 0);
  return canvas.toDataURL();
}

function add(parent: Element, name: string, attributes: Record<string, string | number>) {
  const node = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, String(value));
  parent.append(node);
  return node;
}

/** Adds a filter for one pane of glass to the page; returns its address and how to remove it. */
export function makeFilter(pane: Pane): { url: string; remove: () => void } {
  const id = `glass-${++made}`;
  const { width, height, rim } = pane;
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("class", "glass-filter");
  svg.setAttribute("aria-hidden", "true");
  const filter = add(svg, "filter", {
    id,
    x: 0,
    y: 0,
    width,
    height,
    filterUnits: "userSpaceOnUse",
    "color-interpolation-filters": "sRGB",
  });
  add(filter, "feImage", {
    href: picture(pane),
    x: 0,
    y: 0,
    width,
    height,
    preserveAspectRatio: "none",
    result: "sharp",
  });
  // Without this the picture pinches where the outline curves.
  add(filter, "feGaussianBlur", { in: "sharp", stdDeviation: rim / 5, result: "map" });
  for (const { name, part, keep } of CHANNELS) {
    add(filter, "feDisplacementMap", {
      in: "SourceGraphic",
      in2: "map",
      scale: rim * SHIFT * part,
      xChannelSelector: "R",
      yChannelSelector: "G",
      result: `bent-${name}`,
    });
    add(filter, "feColorMatrix", { in: `bent-${name}`, values: keep, result: name });
  }
  const sum = { operator: "arithmetic", k1: 0, k2: 1, k3: 1, k4: 0 };
  add(filter, "feComposite", { in: "red", in2: "green", ...sum, result: "two" });
  add(filter, "feComposite", { in: "two", in2: "blue", ...sum });
  document.body.append(svg);
  return { url: `url(#${id})`, remove: () => svg.remove() };
}

/** Only Chromium bends what lies behind an element. Others show the glass without the bend. */
export function canBendBackdrop(): boolean {
  const brands = (navigator as { userAgentData?: { brands: { brand: string }[] } }).userAgentData
    ?.brands;
  return (
    !!brands?.some(({ brand }) => brand === "Chromium") &&
    !matchMedia("(prefers-reduced-transparency: reduce)").matches
  );
}

/** Not tried in Safari, where a filter that fails would leave the lens empty. */
export const canBendContent = () =>
  !/^((?!chrome|android).)*safari/i.test(navigator.userAgent);
