import { describe, expect, it } from "vitest";
import { getMatchLevel } from "./jobMatch";

describe("getMatchLevel", () => {
  it.each([
    [100, "excellent"],
    [85, "excellent"],
    [84, "very-good"],
    [70, "very-good"],
    [69, "good"],
    [55, "good"],
    [54, "low"],
    [0, "low"],
  ] as const)("classe un score de %i comme %s", (score, expectedLevel) => {
    expect(getMatchLevel(score).level).toBe(expectedLevel);
  });
});
