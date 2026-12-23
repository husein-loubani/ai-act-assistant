import { expect, test } from "vitest";
import { bend, copyOffset } from "./lens";

test("the enlarged text shows what lies under the middle of the lens", () => {
  const zoom = 1.5;
  const at = copyOffset({ x: 400, y: 120 }, { width: 300, height: 130 }, zoom);

  // The point (400, 120) of the text, enlarged and moved, stands in the middle again.
  expect(400 * zoom + at.x).toBe(150);
  expect(120 * zoom + at.y).toBe(65);
});

const PILL = { width: 300, height: 100, radius: 50, rim: 16 };

test("the middle of the glass does not bend", () => {
  expect(bend(150, 50, PILL)).toEqual([0, 0]);
  expect(bend(150, 20, PILL)).toEqual([0, 0]);
});

test("at the rim the picture comes from further inside", () => {
  const [left, down] = bend(0.5, 50, PILL);
  expect(left).toBeGreaterThan(0.8);
  expect(down).toBeCloseTo(0);

  const [across, up] = bend(150, 99.5, PILL);
  expect(across).toBeCloseTo(0);
  expect(up).toBeLessThan(-0.8);
});

test("round ends bend along their curve", () => {
  const angle = Math.PI / 4;
  const [x, y] = bend(50 - 49 * Math.cos(angle), 50 - 49 * Math.sin(angle), PILL);
  expect(x).toBeCloseTo(y);
  expect(x).toBeGreaterThan(0);
});
