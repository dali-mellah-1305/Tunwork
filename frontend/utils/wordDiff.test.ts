import { describe, expect, it } from "vitest";
import { valueToText, wordDiff } from "./wordDiff";

function rendered(tokens: ReturnType<typeof wordDiff>, op: "insert" | "delete" | "equal"): string {
  return tokens
    .filter((token) => token.op === op)
    .map((token) => token.text)
    .join("");
}

/** Le texte d'origine se relit en ignorant les ajouts. */
function reconstructBefore(tokens: ReturnType<typeof wordDiff>): string {
  return tokens
    .filter((token) => token.op !== "insert")
    .map((token) => token.text)
    .join("");
}

/** Le texte final se relit en ignorant les suppressions. */
function reconstructAfter(tokens: ReturnType<typeof wordDiff>): string {
  return tokens
    .filter((token) => token.op !== "delete")
    .map((token) => token.text)
    .join("");
}

describe("wordDiff", () => {
  it("ne marque rien quand les deux textes sont identiques", () => {
    const tokens = wordDiff("Texte inchangé.", "Texte inchangé.");

    expect(tokens).toEqual([{ op: "equal", text: "Texte inchangé." }]);
  });

  it("isole le mot remplacé sans toucher au reste de la phrase", () => {
    const tokens = wordDiff(
      "Participation au développement de l'API.",
      "Conception au développement de l'API."
    );

    expect(rendered(tokens, "delete")).toBe("Participation");
    expect(rendered(tokens, "insert")).toBe("Conception");
    expect(rendered(tokens, "equal")).toContain("développement");
  });

  it("permet de reconstruire exactement les deux textes", () => {
    const before = "Gestion de la facturation et du suivi client.";
    const after = "Piloté la facturation ainsi que le suivi client.";
    const tokens = wordDiff(before, after);

    expect(reconstructBefore(tokens)).toBe(before);
    expect(reconstructAfter(tokens)).toBe(after);
  });

  it("traite un texte vide au départ comme un ajout complet", () => {
    expect(wordDiff("", "Nouveau résumé.")).toEqual([{ op: "insert", text: "Nouveau résumé." }]);
  });

  it("traite un texte vidé comme une suppression complète", () => {
    expect(wordDiff("Ancien résumé.", "")).toEqual([{ op: "delete", text: "Ancien résumé." }]);
  });

  it("bascule sur un remplacement de bloc au-delà de la limite de taille", () => {
    const before = Array.from({ length: 1400 }, (_, i) => `mot${i}`).join(" ");
    const after = `${before} et une fin`;

    const tokens = wordDiff(before, after);

    expect(tokens).toHaveLength(2);
    expect(tokens[0].op).toBe("delete");
    expect(tokens[1].op).toBe("insert");
  });

  it("ne signale pas un espace isolé entre deux mots inchangés", () => {
    const tokens = wordDiff("un deux trois", "un deux trois");

    expect(tokens.every((token) => token.op === "equal")).toBe(true);
  });
});

describe("valueToText", () => {
  it("rend une liste de puces sur plusieurs lignes", () => {
    expect(valueToText(["Conçu l'API", "Déployé le service"])).toBe("• Conçu l'API\n• Déployé le service");
  });

  it("rend un objet de mise en forme clé par clé, en ignorant les valeurs vides", () => {
    expect(valueToText({ columns: 2, primary_color: "#1E3A5F", font: null })).toBe(
      "columns : 2\nprimary_color : #1E3A5F"
    );
  });

  it("rend null et undefined comme une chaîne vide", () => {
    expect(valueToText(null)).toBe("");
    expect(valueToText(undefined)).toBe("");
  });
});
