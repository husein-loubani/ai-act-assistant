import { expect, test } from "vitest";
import { isCited, linkedNumber, linkNumbers, referenceLabel, shortLabel } from "./citations";

test.each([
  ["Article 50(1)", "Art. 50(1)"],
  ["Article 5(1), points (c) to (e)", "Art. 5(1), (c) to (e)"],
  ["Annex III, point 4", "Annex III, 4"],
  ["Guidelines on transparency, paragraph 45", "Guidelines, para. 45"],
  ["Draft guidelines on high-risk systems, paragraph 9", "Draft guidelines, para. 9"],
])("%s is shortened to %s", (label, short) => {
  expect(shortLabel(label)).toBe(short);
});

test.each([
  ["ai_act/art_99.3", "Art. 99(3)"],
  ["ai_act/art_5.1.ba", "Art. 5(1)(ba)"],
  ["ai_act/anx_III.4", "Annex III, 4"],
])("the key %s reads %s", (key, label) => {
  expect(referenceLabel(key)).toBe(label);
});

test("numbers become links, and only those links are ours", () => {
  expect(linkNumbers("Yes [1][2].")).toBe("Yes [1](#source-1)[2](#source-2).");
  expect(linkedNumber("#source-12")).toBe(12);
  expect(linkedNumber("https://evil.example/#source-1")).toBeUndefined();
});

test("a cited paragraph includes its points but not its neighbors", () => {
  expect(isCited("ai_act/art_5.1.a", ["ai_act/art_5.1"])).toBe(true);
  expect(isCited("ai_act/art_5.10", ["ai_act/art_5.1"])).toBe(false);
  expect(isCited("ai_act/art_5.1.f", ["ai_act/art_5.1.c", "ai_act/art_5.1.d"])).toBe(false);
});
