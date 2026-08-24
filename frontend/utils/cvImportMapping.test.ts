import { describe, expect, it } from "vitest";
import type { CvImportDraft } from "@/types/cvImport";
import {
  buildCertificationsFromDraft,
  buildCorePatchFromDraft,
  buildCustomSectionsFromDraft,
  buildEducationFromDraft,
  buildExperiencesFromDraft,
  buildLanguagesFromDraft,
  buildProjectsFromDraft,
  buildSkillsFromDraft,
  getImportMappingWarnings,
  normalizeImportDateWithPrecision,
} from "@/utils/cvImportMapping";

function draft(overrides: Partial<CvImportDraft> = {}): CvImportDraft {
  return {
    personal_info: {},
    professional_summary: null,
    experiences: [],
    education: [],
    skills: [],
    languages: [],
    certifications: [],
    projects: [],
    raw_text: "",
    ai_structured: true,
    warnings: [],
    ...overrides,
  };
}

describe("cvImportMapping", () => {
  it("conserve la precision des dates partielles sans presenter le jour technique comme detecte", () => {
    expect(normalizeImportDateWithPrecision("2022")).toEqual({ value: "2022-01-01", precision: "year" });
    expect(normalizeImportDateWithPrecision("2022-05")).toEqual({ value: "2022-05-01", precision: "month" });
    expect(normalizeImportDateWithPrecision("2022-05-17")).toEqual({ value: "2022-05-17", precision: "day" });
    expect(normalizeImportDateWithPrecision("2022-02-31")).toEqual({ value: null, precision: null });
    expect(normalizeImportDateWithPrecision("mai 2022")).toEqual({ value: null, precision: null });
  });

  it("mappe le profil riche et derive un nom complet de facon compatible", () => {
    const result = buildCorePatchFromDraft(draft({
      personal_info: {
        full_name: "Ada Lovelace",
        age: 36,
        region: "Grand Londres",
        nationality: "Britannique",
        driving_license: "Permis B",
        portfolio_url: "https://ada.example",
        other_links: [{ label: "GitLab", url: "https://gitlab.com/ada" }],
      },
      professional_objective: "Concevoir des systèmes fiables.",
      target_job_title: "Architecte logiciel",
      years_experience: 12,
    }));

    expect(result).toMatchObject({
      first_name: "Ada",
      last_name: "Lovelace",
      age: 36,
      region: "Grand Londres",
      nationality: "Britannique",
      driving_license: "Permis B",
      portfolio_url: "https://ada.example",
      other_links: [{ label: "GitLab", url: "https://gitlab.com/ada" }],
      professional_objective: "Concevoir des systèmes fiables.",
      target_job_title: "Architecte logiciel",
      years_experience: 12,
    });
    expect(result.visible_optional_fields).toEqual(expect.arrayContaining(["age", "nationality", "driving_license"]));

    expect(buildCorePatchFromDraft(draft({
      personal_info: { first_name: "Ada", full_name: "Ada Lovelace" },
    }))).toMatchObject({ first_name: "Ada", last_name: "Lovelace" });
  });

  it("mappe les experiences/formations riches et ignore les elements incomplets avant les PUT stricts", () => {
    const source = draft({
      experiences: [
        {
          job_title: "Développeuse",
          company: "Acme",
          city: "Paris",
          contract_type: "cdi",
          start_date: "2021-06",
          start_date_precision: "month",
          end_date: null,
          is_current: true,
          missions: ["Conception"],
          achievements: ["-30 % de latence"],
          technologies: ["TypeScript"],
        },
        { job_title: "", company: "Incomplète", is_current: false },
      ],
      education: [
        {
          degree: "Master",
          institution: "Université",
          field_of_study: "Informatique",
          start_date: "2018",
          start_date_precision: "year",
          is_current: false,
          projects: ["Compilateur"],
        },
        { degree: "Licence", institution: "" },
      ],
    });

    expect(buildExperiencesFromDraft(source)).toEqual([
      expect.objectContaining({
        job_title: "Développeuse",
        company: "Acme",
        city: "Paris",
        start_date: "2021-06-01",
        start_date_precision: "month",
        is_current: true,
        missions: ["Conception"],
      }),
    ]);
    expect(buildEducationFromDraft(source)).toEqual([
      expect.objectContaining({
        degree: "Master",
        institution: "Université",
        field_of_study: "Informatique",
        start_date: "2018-01-01",
        start_date_precision: "year",
      }),
    ]);
    expect(getImportMappingWarnings(source)).toHaveLength(2);
  });

  it("prefere les details riches sans perdre les competences historiques et ne fabrique jamais un niveau de langue", () => {
    const source = draft({
      skills: ["Ancienne compétence"],
      skill_details: [
        { name: "Python", category: "langage", level: "avance", years_experience: 5 },
        { name: "Docker", category: "devops" },
      ],
      languages: [
        { name: "Français", level: null },
        { name: "Anglais", level: "C1" },
        { name: "Espagnol", level: "niveau inconnu" },
      ],
    });

    expect(buildSkillsFromDraft(source)).toEqual([
      expect.objectContaining({ name: "Python", category: "langage", level: "avance", years_experience: 5 }),
      expect.objectContaining({ name: "Docker", category: "devops", level: null }),
      expect.objectContaining({ name: "Ancienne compétence", category: "technique", level: null }),
    ]);
    expect(buildLanguagesFromDraft(source)).toEqual([
      expect.objectContaining({ name: "Français", level: null, level_scale: "descriptive" }),
      expect.objectContaining({ name: "Anglais", level: "C1", level_scale: "cecrl" }),
      expect.objectContaining({ name: "Espagnol", level: null, level_scale: "descriptive" }),
    ]);
  });

  it("conserve les champs riches des certifications, projets et sections personnalisees", () => {
    const source = draft({
      certifications: [{
        name: "AWS",
        issuer: "Amazon",
        issue_date: "2023-04",
        issue_date_precision: "month",
        credential_id: "ABC",
        url: "https://example.com/cert",
      }],
      projects: [{
        name: "Portfolio",
        role: "Lead",
        description: "Application web",
        technologies: ["Next.js"],
        repository_url: "https://github.com/ada/portfolio",
        start_date: "2024",
        start_date_precision: "year",
        achievements: ["Accessible"],
      }],
      custom_sections: [{
        kind: "benevolat",
        title: "Bénévolat",
        entries: [{
          title: "Mentore",
          organization: "Association",
          location: "Lyon",
          start_date: "2024-03-12",
          extra: { rythme: "Mensuel" },
        }],
      }],
    });

    expect(buildCertificationsFromDraft(source)[0]).toMatchObject({
      issue_date: "2023-04-01",
      issue_date_precision: "month",
      credential_id: "ABC",
    });
    expect(buildProjectsFromDraft(source)[0]).toMatchObject({
      role: "Lead",
      repository_url: "https://github.com/ada/portfolio",
      start_date: "2024-01-01",
      start_date_precision: "year",
      achievements: ["Accessible"],
    });
    expect(buildCustomSectionsFromDraft(source)[0]).toMatchObject({
      kind: "benevolat",
      title: "Bénévolat",
      entries: [expect.objectContaining({ title: "Mentore", start_date: "2024-03-12" })],
    });
  });
});
