import { describe, expect, it } from "vitest";
import { formatCvDate, formatDateRange } from "./formatDateRange";

describe("formatDateRange", () => {
  it("n'affiche pas un jour artificiel pour une precision mois ou annee", () => {
    expect(formatCvDate("2022-05-01", "month")).toMatch(/mai.*2022/i);
    expect(formatCvDate("2022-01-01", "year")).toBe("2022");
    expect(formatDateRange("2022-01-01", "2024-06-01", false, "year", "month"))
      .toMatch(/^2022.*juin.*2024$/i);
  });

  it("conserve le jour lorsqu'il est réellement connu", () => {
    expect(formatCvDate("2022-05-17", "day")).toMatch(/17.*mai.*2022/i);
  });
});
