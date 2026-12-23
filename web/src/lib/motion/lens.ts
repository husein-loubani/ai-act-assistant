/** The geometry of glass: what a lens shows, and how its rim bends the picture. */

interface Point {
  x: number;
  y: number;
}
interface Size {
  width: number;
  height: number;
}
export interface Pane extends Size {
  radius: number;
  /** How far the bent edge reaches inward. */
  rim: number;
}

/** Where the enlarged copy lies, so that the point under the middle of the lens stays there. */
export const copyOffset = (at: Point, lens: Size, zoom: number): Point => ({
  x: lens.width / 2 - at.x * zoom,
  y: lens.height / 2 - at.y * zoom,
});

/**
 * From which direction a pixel of the glass takes its picture, from -1 to 1 on both axes.
 *
 * The middle shows what lies behind it. In the rim each pixel looks further inward, most of all
 * at the outline, which is what makes text curve along the edge of a real lens.
 */
export function bend(x: number, y: number, { width, height, radius, rim }: Pane): [number, number] {
  const fromMiddle = { x: x - width / 2, y: y - height / 2 };
  const side = { x: Math.sign(fromMiddle.x) || 1, y: Math.sign(fromMiddle.y) || 1 };
  const overX = Math.abs(fromMiddle.x) - (width / 2 - radius);
  const overY = Math.abs(fromMiddle.y) - (height / 2 - radius);
  let outward: Point;
  let depth: number;
  if (overX > 0 && overY > 0) {
    const length = Math.hypot(overX, overY);
    outward = { x: (overX / length) * side.x, y: (overY / length) * side.y };
    depth = radius - length;
  } else if (overX > overY) {
    outward = { x: side.x, y: 0 };
    depth = radius - overX;
  } else {
    outward = { x: 0, y: side.y };
    depth = radius - overY;
  }
  if (depth >= rim) return [0, 0];
  const near = 1 - Math.max(0, depth) / rim;
  const strength = (near * near * (3 - 2 * near)) ** 1.6;
  return [-outward.x * strength, -outward.y * strength];
}
