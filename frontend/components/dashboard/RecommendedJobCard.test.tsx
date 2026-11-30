import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { RecommendedJob } from "@/types/jobs";
import { RecommendedJobCard } from "./RecommendedJobCard";

const JOB: RecommendedJob = {
  job_title: "Développeur Python",
  company: "ACME",
  location: "Tunis",
  contract_type: "CDI",
  description_excerpt: "Extrait",
  required_skills: ["Python"],
  job_url: "https://www.tunijobs.com/jobs/py?ref=1&x=2",
  score: 80,
  matched_skills: ["Python"],
  missing_skills: [],
  reasons: [],
  breakdown: { skills: 1, semantic: 1, experience: 1, education: 1, location: 1, title: 1 },
};

describe("RecommendedJobCard - lettre de motivation", () => {
  it("renvoie vers le generateur avec l'offre et le CV selectionne", () => {
    render(<RecommendedJobCard job={JOB} cvId={12} />);

    const href = screen.getByRole("link", { name: /Lettre de motivation IA/ }).getAttribute("href") ?? "";
    const url = new URL(href, "http://x");

    expect(url.pathname).toBe("/dashboard/letters/new");
    expect(url.searchParams.get("jobUrl")).toBe(JOB.job_url);
    expect(url.searchParams.get("title")).toBe("Développeur Python");
    expect(url.searchParams.get("company")).toBe("ACME");
    expect(url.searchParams.get("cvId")).toBe("12");
  });

  it("n'affiche pas l'action quand l'offre n'a pas d'URL", () => {
    render(<RecommendedJobCard job={{ ...JOB, job_url: "" }} />);

    expect(screen.queryByRole("link", { name: /Lettre de motivation IA/ })).not.toBeInTheDocument();
  });
});
