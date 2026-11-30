import { describe, expect, it } from "vitest";
import {
  defaultLetterType,
  letterLoginHref,
  letterReturn,
  letterToPlainText,
  newLetterHref,
  paragraphsOf,
  readNewLetterParams,
  wordCount,
} from "./coverLetter";

describe("newLetterHref / readNewLetterParams", () => {
  it("construit puis relit les parametres d'une offre de la base", () => {
    const href = newLetterHref({ jobId: 42, cvId: 7 });

    expect(href).toBe("/dashboard/letters/new?jobId=42&cvId=7");
    expect(readNewLetterParams(new URL(href, "http://x").searchParams)).toMatchObject({ jobId: 42, cvId: 7 });
  });

  it("encode et relit une offre recommandee", () => {
    const href = newLetterHref({ jobUrl: "https://www.tunijobs.com/a?b=1&c=2", title: "Dév. C#", company: "A&B" });
    const params = readNewLetterParams(new URL(href, "http://x").searchParams);

    expect(params).toMatchObject({ jobUrl: "https://www.tunijobs.com/a?b=1&c=2", title: "Dév. C#", company: "A&B" });
  });

  it("ignore les valeurs invalides ou dangereuses", () => {
    const params = readNewLetterParams(
      new URLSearchParams({ jobId: "-3", cvId: "abc", jobUrl: "javascript:alert(1)", title: "x".repeat(500) })
    );

    expect(params.jobId).toBeUndefined();
    expect(params.cvId).toBeUndefined();
    expect(params.jobUrl).toBeUndefined();
    expect(params.title).toHaveLength(200);
  });

  it("sans parametre : la page du generateur seule", () => {
    expect(newLetterHref()).toBe("/dashboard/letters/new");
  });
});

describe("letterReturn / letterLoginHref", () => {
  it("accepte uniquement la page du generateur", () => {
    expect(letterReturn("/dashboard/letters/new?jobId=3")).toBe("/dashboard/letters/new?jobId=3");
    expect(letterReturn("/dashboard/letters/new")).toBe("/dashboard/letters/new");
  });

  it("refuse toute autre destination (pas de redirection ouverte)", () => {
    expect(letterReturn(null)).toBeNull();
    expect(letterReturn("https://evil.example/dashboard/letters/new")).toBeNull();
    expect(letterReturn("//evil.example")).toBeNull();
    expect(letterReturn("/dashboard/letters/newer")).toBeNull();
    expect(letterReturn("/admin")).toBeNull();
    expect(letterReturn("/dashboard/letters/new\\..\\x")).toBeNull();
  });

  it("redirige un visiteur vers la connexion avec retour au generateur", () => {
    const target = newLetterHref({ jobId: 9 });

    expect(letterLoginHref(target, true)).toBe(target);
    expect(letterLoginHref(target, false)).toBe(`/login?next=${encodeURIComponent(target)}`);
  });
});

describe("defaultLetterType", () => {
  it("deduit le type du contrat de l'offre", () => {
    expect(defaultLetterType("Stage PFE", true)).toBe("internship");
    expect(defaultLetterType("Alternance", true)).toBe("apprenticeship");
    expect(defaultLetterType("CDI", true)).toBe("classic");
    expect(defaultLetterType(null, true)).toBe("classic");
  });

  it("propose la candidature spontanee sans offre", () => {
    expect(defaultLetterType("CDI", false)).toBe("spontaneous");
  });
});

describe("texte de la lettre", () => {
  it("decoupe le corps en paragraphes et compte les mots", () => {
    expect(paragraphsOf("Un.\n\n  Deux lignes\nici.\n\n\nTrois.")).toEqual(["Un.", "Deux lignes\nici.", "Trois."]);
    expect(wordCount("  un deux   trois ")).toBe(3);
    expect(wordCount("   ")).toBe(0);
  });

  it("assemble le texte copie avec objet, formules et signature", () => {
    const text = letterToPlainText({
      language: "fr",
      subject: "Candidature",
      salutation: "Madame, Monsieur,",
      body: "Corps.\n\nSuite.",
      closing: "Cordialement,",
      sender: { full_name: "Camille Moreau" },
    });

    expect(text).toBe("Objet : Candidature\n\nMadame, Monsieur,\n\nCorps.\n\nSuite.\n\nCordialement,\n\nCamille Moreau");
  });
});
