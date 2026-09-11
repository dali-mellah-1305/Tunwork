import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Cv } from "@/types/cv";
import { CvDocument } from "./CvDocument";


const richCv: Cv = {
  id: 42,
  name: "CV importé",
  status: "draft",
  language: "fr",
  first_name: "Camille",
  last_name: "Exemple",
  headline: "Développeuse logiciel",
  email: "camille@example.test",
  phone: "+33102030405",
  address: "10 rue Exemple",
  postal_code: "75000",
  city: "Paris",
  region: "Île-de-France",
  country: "France",
  birth_date: "1995-06-17",
  age: 31,
  driving_license: "B",
  nationality: "Française",
  website_url: "https://example.test",
  portfolio_url: "https://portfolio.example.test",
  linkedin_url: "https://linkedin.com/in/camille-exemple",
  github_url: "https://github.com/camille-example",
  other_links: [{ label: "GitLab", url: "https://gitlab.com/camille-example" }],
  visible_optional_fields: ["birth_date", "age", "driving_license", "nationality"],
  professional_summary: "Résumé factuel issu du CV.",
  professional_objective: "Contribuer à des produits accessibles.",
  years_experience: 4,
  target_job_title: "Lead développeuse",
  design_settings: { visual_style: "default", columns: 1 },
  template_id: "europass_classic",
  sections_order: [
    "summary", "experiences", "education", "skills", "languages", "certifications", "projects", "custom",
  ],
  hidden_sections: [],
  experiences: [{
    client_id: "exp-1",
    job_title: "Développeuse",
    company: "Société Exemple",
    city: "Lyon",
    country: "France",
    start_date: "2022-05-01",
    start_date_precision: "month",
    end_date: "2024-01-01",
    end_date_precision: "year",
    is_current: false,
    missions: ["Développer le produit"],
    achievements: ["Réduire les erreurs"],
    technologies: ["Python"],
  }],
  education_entries: [{
    client_id: "edu-1",
    degree: "Master informatique",
    institution: "Université Exemple",
    field_of_study: "Génie logiciel",
    city: "Paris",
    country: "France",
    start_date: "2020-01-01",
    start_date_precision: "year",
    end_date: "2022-01-01",
    end_date_precision: "year",
    is_current: false,
    honors: "Mention bien",
    projects: ["Projet de recherche"],
  }],
  skills: [{ client_id: "skill-1", name: "Python", category: "langage", level: "avance", years_experience: 4 }],
  languages: [{ client_id: "lang-1", name: "Espagnol", level_scale: "descriptive", level: null }],
  certifications: [{
    client_id: "cert-1",
    name: "Certification Exemple",
    issuer: "Organisme Exemple",
    issue_date: "2023-04-01",
    issue_date_precision: "month",
    credential_id: "CERT-123",
    url: "https://cert.example.test/CERT-123",
  }],
  projects: [{
    client_id: "project-1",
    name: "Projet Atlas",
    role: "Mainteneuse",
    description: "Projet démonstrateur.",
    technologies: ["React"],
    repository_url: "https://github.com/camille-example/atlas",
    achievements: ["Version publique livrée"],
  }],
  custom_sections: [{
    client_id: "custom-1",
    kind: "publications",
    title: "Publications",
    is_visible: true,
    entries: [{
      client_id: "entry-1",
      title: "Article Exemple",
      organization: "Revue Exemple",
      location: "Paris",
      url: "https://publication.example.test/article",
      extra: { langue: "fr" },
    }],
  }],
  completeness_score: 100,
  created_at: "2026-08-19T10:00:00Z",
  updated_at: "2026-08-19T10:00:00Z",
};


describe("CvDocument enrichi", () => {
  it("rend les données importées sans perdre les champs riches ni inventer le jour d'une date mensuelle", () => {
    render(<CvDocument cv={richCv} />);

    expect(screen.getByText("Camille Exemple")).toBeInTheDocument();
    expect(screen.getByText(/Poste recherché : Lead développeuse/)).toBeInTheDocument();
    expect(screen.getByText(/Île-de-France/)).toBeInTheDocument();
    expect(screen.getByText(/mai.*2022.*2024/i)).toBeInTheDocument();
    expect(screen.queryByText(/1.*mai.*2022/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Master informatique/)).toBeInTheDocument();
    expect(screen.getByText(/CERT-123/)).toBeInTheDocument();
    // Libelle court et cliquable, pas l'URL brute (plan_modelcv.md §11).
    expect(screen.getByRole("link", { name: "GitHub ↗" })).toHaveAttribute(
      "href",
      "https://github.com/camille-example/atlas"
    );
    expect(screen.getByText("Publications")).toBeInTheDocument();
    expect(screen.getByText(/langue : fr/i)).toBeInTheDocument();
    expect(screen.getByText("Espagnol")).toBeInTheDocument();
  });
});

describe("CvDocument — dispatch du modele choisi", () => {
  it("le modèle Canadien ATS n'affiche jamais de photo, même si photo_url est renseigné", () => {
    const { container } = render(
      <CvDocument cv={{ ...richCv, template_id: "ats_canadian_classic", photo_url: "https://example.test/photo.jpg" }} />
    );

    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("aside")).toBeNull();
    expect(screen.getByText("Camille Exemple")).toBeInTheDocument();
  });

  it("le modèle Exécutif Moderne rend une colonne latérale (compétences, langues, certifications)", () => {
    const { container } = render(<CvDocument cv={{ ...richCv, template_id: "executive_modern" }} />);

    const sidebar = container.querySelector("aside");
    expect(sidebar).not.toBeNull();
    expect(sidebar).toHaveTextContent("Python");
    expect(sidebar).toHaveTextContent("Espagnol");
  });

  it("un template_id inconnu retombe sur un rendu par défaut sans erreur", () => {
    render(<CvDocument cv={{ ...richCv, template_id: "modele-jamais-publie" }} />);

    expect(screen.getByText("Camille Exemple")).toBeInTheDocument();
  });
});

describe("CvDocument — show_photo (M06)", () => {
  const withPhoto = { ...richCv, photo_url: "https://example.test/photo.jpg" };

  it("show_photo=false masque la photo sur Executive, sans effacer photo_url", () => {
    const { container } = render(
      <CvDocument
        cv={{ ...withPhoto, template_id: "executive_modern", design_settings: { ...withPhoto.design_settings, show_photo: false } }}
      />
    );

    expect(container.querySelector("img")).toBeNull();
    // La donnee elle-meme n'est jamais touchee : seul CE rendu l'ignore.
    expect(withPhoto.photo_url).toBe("https://example.test/photo.jpg");
  });

  it("show_photo=false masque la photo sur Europass", () => {
    const { container } = render(
      <CvDocument
        cv={{ ...withPhoto, template_id: "europass_modern", design_settings: { ...withPhoto.design_settings, show_photo: false } }}
      />
    );

    expect(container.querySelector("img")).toBeNull();
  });

  it("show_photo absent (reglage jamais defini) conserve le comportement historique : la photo reste visible", () => {
    const { container } = render(<CvDocument cv={{ ...withPhoto, template_id: "executive_modern" }} />);

    expect(container.querySelector("img")).not.toBeNull();
  });

  it("show_photo=true n'a aucun effet sur ATS : la photo y reste toujours absente", () => {
    const { container } = render(
      <CvDocument
        cv={{ ...withPhoto, template_id: "ats_canadian_classic", design_settings: { ...withPhoto.design_settings, show_photo: true } }}
      />
    );

    expect(container.querySelector("img")).toBeNull();
  });
});

describe("CvDocument — en-tete et liens courts (plan_modelcv.md §5/§6/§11)", () => {
  it("separe coordonnees essentielles et liens externes, avec de vrais <a href> plutot que des URLs brutes", () => {
    render(<CvDocument cv={richCv} />);

    // Les liens portent un libelle court et cliquable, jamais l'URL entiere.
    expect(screen.getByRole("link", { name: "LinkedIn" })).toHaveAttribute(
      "href",
      "https://linkedin.com/in/camille-exemple"
    );
    expect(screen.getByRole("link", { name: "GitHub" })).toHaveAttribute(
      "href",
      "https://github.com/camille-example"
    );
    // Les coordonnees essentielles (email/telephone/ville) restent du texte
    // simple, jamais des liens.
    expect(screen.getByText(/camille@example\.test/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /camille@example\.test/ })).not.toBeInTheDocument();
  });

  it('ne duplique plus "Objectif" entre le poste recherché (en-tete) et le profil', () => {
    render(
      <CvDocument
        cv={{ ...richCv, professional_summary: null, professional_objective: "Contribuer à des produits accessibles." }}
      />
    );

    // Le poste recherche (target_job_title) porte son propre libelle.
    expect(screen.getByText(/Poste recherché : Lead développeuse/)).toBeInTheDocument();
    // Le mot "Objectif" n'apparait plus qu'une fois dans tout le document
    // (le contenu du profil lui-meme, sans prefixe "Objectif :" duplique).
    expect(screen.queryByText(/^Objectif\s*:/)).not.toBeInTheDocument();
    expect(screen.getByText("Contribuer à des produits accessibles.")).toBeInTheDocument();
  });
});

describe("CvDocument — ordre des sections en ATS (M24)", () => {
  it("suit sections_order (formation avant experiences), au lieu d'un ordre canonique fige", () => {
    const { container } = render(
      <CvDocument
        cv={{
          ...richCv,
          template_id: "ats_canadian_minimal",
          sections_order: [
            "education", "projects", "summary", "experiences", "skills", "languages", "certifications", "custom",
          ],
        }}
      />
    );

    const html = container.innerHTML;
    expect(html.indexOf("Master informatique")).toBeLessThan(html.indexOf("Développer le produit"));
    expect(html.indexOf("Projet Atlas")).toBeLessThan(html.indexOf("Développer le produit"));
  });

  it("respecte hidden_sections independamment de l'ordre choisi", () => {
    render(
      <CvDocument
        cv={{ ...richCv, template_id: "ats_canadian_classic", hidden_sections: ["experiences"] }}
      />
    );

    expect(screen.queryByText("Développer le produit")).not.toBeInTheDocument();
    expect(screen.getByText(/Master informatique/)).toBeInTheDocument();
  });
});
