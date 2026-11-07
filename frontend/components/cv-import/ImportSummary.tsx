"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/hooks/useToast";
import { cvService } from "@/services/cv";
import { ApiError } from "@/types";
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
} from "@/utils/cvImportMapping";
import { buildImportFieldWarnings, storeImportFieldWarnings } from "@/utils/cvImportConfidence";
import styles from "./ImportSummary.module.css";

interface ImportSummaryProps {
  draft: CvImportDraft;
  onStartOver: () => void;
}

function photoFileFromDataUrl(dataUrl: string): File {
  const bytes = Uint8Array.from(atob(dataUrl.split(",", 2)[1]), (char) => char.charCodeAt(0));
  return new File([bytes], "photo-importee.jpg", { type: "image/jpeg" });
}

/**
 * Recap leger post-extraction : ne reimplemente pas un second editeur.
 * "Continuer vers mon CV" cree le CV reel et y applique les donnees
 * detectees via les memes endpoints que l'editeur manuel (meme modele de
 * donnees pour les deux parcours), puis redirige vers l'editeur complet a
 * l'etape "Apercu final" pour la relecture/correction.
 */
export function ImportSummary({ draft, onStartOver }: ImportSummaryProps) {
  const router = useRouter();
  const { showToast } = useToast();
  const [isCreating, setIsCreating] = useState(false);
  const [keepPhoto, setKeepPhoto] = useState(true);

  const fullName =
    [draft.personal_info.first_name, draft.personal_info.last_name].filter(Boolean).join(" ") ||
    draft.personal_info.full_name ||
    "";
  const detailedWarnings = Array.from(new Set([...(draft.warnings ?? []), ...getImportMappingWarnings(draft)]));
  const evidenceEntries = Object.entries(draft.field_evidence ?? {});
  const importedSkills = draft.skill_details?.length
    ? draft.skill_details.map((skill) => skill.name).filter(Boolean)
    : (draft.skills ?? []);
  const contactDetails = [
    draft.personal_info.email,
    draft.personal_info.phone,
    draft.personal_info.birth_date,
    draft.personal_info.age != null ? `${draft.personal_info.age} ans` : null,
    [draft.personal_info.address, draft.personal_info.postal_code, draft.personal_info.city]
      .filter(Boolean)
      .join(", "),
    draft.personal_info.region,
    draft.personal_info.country,
    draft.personal_info.nationality,
    draft.personal_info.driving_license,
    draft.personal_info.website_url,
    draft.personal_info.portfolio_url,
    draft.personal_info.linkedin_url,
    draft.personal_info.github_url,
    ...(draft.personal_info.other_links ?? []).map((link) => `${link.label} : ${link.url}`),
  ].filter(Boolean) as string[];

  async function handleContinue() {
    setIsCreating(true);
    try {
      const cv = await cvService.create();

      const experiences = buildExperiencesFromDraft(draft);
      const education = buildEducationFromDraft(draft);
      const skills = buildSkillsFromDraft(draft);
      const languages = buildLanguagesFromDraft(draft);
      const certifications = buildCertificationsFromDraft(draft);
      const projects = buildProjectsFromDraft(draft);
      const customSections = buildCustomSectionsFromDraft(draft);

      await Promise.all([
        cvService.update(cv.id, buildCorePatchFromDraft(draft)),
        experiences.length > 0 ? cvService.replaceExperiences(cv.id, experiences) : null,
        education.length > 0 ? cvService.replaceEducation(cv.id, education) : null,
        skills.length > 0 ? cvService.replaceSkills(cv.id, skills) : null,
        languages.length > 0 ? cvService.replaceLanguages(cv.id, languages) : null,
        certifications.length > 0 ? cvService.replaceCertifications(cv.id, certifications) : null,
        projects.length > 0 ? cvService.replaceProjects(cv.id, projects) : null,
        customSections.length > 0 ? cvService.replaceCustomSections(cv.id, customSections) : null,
      ]);

      storeImportFieldWarnings(
        cv.id,
        buildImportFieldWarnings(draft, { experiences, education, projects, certifications, languages })
      );

      if (draft.photo_data_url && keepPhoto) {
        try {
          await cvService.uploadPhoto(cv.id, photoFileFromDataUrl(draft.photo_data_url));
        } catch {
          // Le CV est deja cree : la photo manquante n'empeche pas de continuer.
          showToast("La photo n'a pas pu être enregistrée : ajoutez-la depuis l'éditeur.", "error");
        }
      }

      showToast("CV importé avec succès.", "success");
      router.push(`/dashboard/${cv.id}?section=review`);
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "Échec de la création du CV.", "error");
      setIsCreating(false);
    }
  }

  return (
    <div className={styles.root}>
      <Alert variant={draft.ai_structured ? "info" : "error"}>
        {draft.ai_structured
          ? "Rien n'est encore enregistré. Vous pourrez tout corriger dans l'éditeur, puis vérifier une dernière fois avant de finaliser."
          : draft.warnings?.[0] ?? "Le texte a été extrait, mais la structuration automatique n'a pas abouti."}
      </Alert>

      {draft.photo_data_url ? (
        <div className={styles.photoBlock}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={draft.photo_data_url} alt="Photo détectée dans votre CV" className={styles.photo} />
          <label className={styles.photoChoice}>
            <input type="checkbox" checked={keepPhoto} onChange={(event) => setKeepPhoto(event.target.checked)} />
            Utiliser cette photo dans mon CV
          </label>
        </div>
      ) : null}

      {!draft.ai_structured ? (
        <div className={styles.rawTextBlock}>
          <p className={styles.rawTextLabel}>Texte extrait du fichier — copiez ce qui est utile dans l&rsquo;éditeur</p>
          <pre className={styles.rawText}>{draft.raw_text}</pre>
        </div>
      ) : (
        <div className={styles.summaryCard}>
          {fullName ? <p className={styles.name}>{fullName}</p> : null}
          {draft.personal_info.headline ? <p className={styles.headline}>{draft.personal_info.headline}</p> : null}
          {draft.target_job_title ? <p className={styles.target}>Poste recherché : {draft.target_job_title}</p> : null}
          {contactDetails.length > 0 ? (
            <ul className={styles.contactList}>
              {contactDetails.map((detail, index) => (
                <li key={`${detail}-${index}`}>{detail}</li>
              ))}
            </ul>
          ) : null}
          {draft.professional_objective ? (
            <p className={styles.objective}>{draft.professional_objective}</p>
          ) : draft.professional_summary ? (
            <p className={styles.objective}>{draft.professional_summary}</p>
          ) : null}

          <div className={styles.detectedGrid}>
            <DetectedGroup
              title="Expériences"
              values={(draft.experiences ?? []).map((item) =>
                [item.job_title, item.company].filter(Boolean).join(" — ")
              )}
            />
            <DetectedGroup
              title="Formations"
              values={(draft.education ?? []).map((item) =>
                [item.degree, item.institution].filter(Boolean).join(" — ")
              )}
            />
            <DetectedGroup title="Compétences" values={importedSkills} />
            <DetectedGroup
              title="Langues"
              values={(draft.languages ?? []).map((item) =>
                [item.name, item.level].filter(Boolean).join(" — ")
              )}
            />
            <DetectedGroup
              title="Certifications"
              values={(draft.certifications ?? []).map((item) =>
                [item.name, item.issuer].filter(Boolean).join(" — ")
              )}
            />
            <DetectedGroup title="Projets" values={(draft.projects ?? []).map((item) => item.name)} />
            <DetectedGroup
              title="Autres sections"
              values={(draft.custom_sections ?? []).map((section) => section.title)}
            />
          </div>
        </div>
      )}

      {detailedWarnings.length > 0 ? (
        <ul className={styles.warningList}>
          {detailedWarnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      ) : null}

      {draft.ai_structured && evidenceEntries.length > 0 ? (
        <details className={styles.evidencePanel}>
          <summary>Voir les sources détectées ({evidenceEntries.length})</summary>
          <p className={styles.evidenceIntro}>
            Ces extraits servent uniquement à votre vérification et ne seront pas enregistrés dans le CV.
          </p>
          <div className={styles.evidenceList}>
            {evidenceEntries.map(([path, evidence]) => (
              <article
                key={path}
                className={[
                  styles.evidenceItem,
                  evidence.interpretation_confidence != null && evidence.interpretation_confidence < 0.8
                    ? styles.lowConfidence
                    : "",
                ].filter(Boolean).join(" ")}
              >
                <code>{path}</code>
                <p>{evidence.source_text}</p>
                <span>
                  {evidence.page != null ? `Page ${evidence.page}` : "Page inconnue"}
                  {evidence.block_id ? ` · Bloc ${evidence.block_id}` : ""}
                  {evidence.interpretation_confidence != null
                    ? ` · Confiance ${Math.round(evidence.interpretation_confidence * 100)} %`
                    : ""}
                  {evidence.interpretation_confidence != null && evidence.interpretation_confidence < 0.8
                    ? " · À vérifier"
                    : ""}
                </span>
              </article>
            ))}
          </div>
        </details>
      ) : null}

      <div className={styles.actions}>
        <Button type="button" variant="secondary" onClick={onStartOver} disabled={isCreating}>
          Recommencer
        </Button>
        <Button type="button" onClick={handleContinue} isLoading={isCreating}>
          Continuer vers mon CV
        </Button>
      </div>
    </div>
  );
}

function DetectedGroup({ title, values }: { title: string; values: string[] }) {
  const clean = values.map((value) => value?.trim()).filter(Boolean) as string[];
  if (clean.length === 0) return null;
  return (
    <section className={styles.detectedGroup}>
      <h3>{title} ({clean.length})</h3>
      <ul>
        {clean.map((value, index) => (
          <li key={`${value}-${index}`}>{value}</li>
        ))}
      </ul>
    </section>
  );
}
