import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PasswordStrength } from "./PasswordStrength";

// Regression guard for the fill/label color bug: the strength bar's fill
// (background) and its label (text color) must never share a CSS class.
// Sharing one means "background: X; color: X" applies to both -> the label
// renders as invisible text on a same-color background.
describe("PasswordStrength", () => {
  const casesByPassword: Array<[string, "Faible" | "Moyen" | "Fort"]> = [
    ["abc", "Faible"],
    ["MotDePasse1", "Moyen"],
    ["MotDePasse123!Long", "Fort"],
  ];

  it.each(casesByPassword)("fill and label share no class for password=%s (%s)", (password, expectedLabel) => {
    render(<PasswordStrength password={password} />);

    expect(screen.getByText(expectedLabel)).toBeInTheDocument();

    const fill = screen.getByTestId("password-strength-fill");
    const label = screen.getByTestId("password-strength-label");

    const fillClasses = new Set(fill.className.split(" ").filter(Boolean));
    const labelClasses = new Set(label.className.split(" ").filter(Boolean));
    const shared = [...fillClasses].filter((cls) => labelClasses.has(cls));

    expect(shared).toEqual([]);
  });
});
