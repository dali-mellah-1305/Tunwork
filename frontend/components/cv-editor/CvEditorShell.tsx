"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Alert } from "@/components/ui/Alert";
import { Spinner } from "@/components/ui/Spinner";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { getPersonalStepErrors, type PersonalStepErrors } from "@/utils/cvStepValidation";
import { ActionBar } from "./ActionBar";
import { AiAssistantModal } from "./AiAssistantModal";
import { AiImprovementHub } from "./ai-hub/AiImprovementHub";
import { CompletenessWidget } from "./CompletenessWidget";
import { CvWizardStepper } from "./CvWizardStepper";
import { StepNavigation } from "./StepNavigation";
import { EDITOR_SECTIONS, type EditorSectionKey } from "./editorSections";
import { WIZARD_STEPS, wizardStepIndex } from "./wizardSteps";
import { PersonalInfoSection } from "./sections/PersonalInfoSection";
import { SummarySection } from "./sections/SummarySection";
import { ExperiencesSection } from "./sections/ExperiencesSection";
import { EducationSection } from "./sections/EducationSection";
import { SkillsSection } from "./sections/SkillsSection";
import { LanguagesSection } from "./sections/LanguagesSection";
import { CertificationsSection } from "./sections/CertificationsSection";
import { ProjectsSection } from "./sections/ProjectsSection";
import { CustomSectionsSection } from "./sections/CustomSectionsSection";
import { TemplateStep } from "./template/TemplateStep";
import { CvReviewPanel } from "./CvReviewPanel";
import styles from "./CvEditorShell.module.css";

function renderSection(key: EditorSectionKey, personalErrors: PersonalStepErrors, onEditFromReview: () => void) {
  switch (key) {
    case "personal":
      return <PersonalInfoSection errors={personalErrors} />;
    case "summary":
      return <SummarySection />;
    case "experiences":
      return <ExperiencesSection />;
    case "education":
      return <EducationSection />;
    case "skills":
      return <SkillsSection />;
    case "languages":
      return <LanguagesSection />;
    case "certifications":
      return <CertificationsSection />;
    case "projects":
      return <ProjectsSection />;
    case "custom":
      return <CustomSectionsSection />;
    case "template":
      return <TemplateStep />;
    case "review":
      return <CvReviewPanel onEdit={onEditFromReview} />;
    default:
      return null;
  }
}

// Derive plutot que dupliquer a la main la liste des sections valides (elle
// devait auparavant etre tenue a jour manuellement en plus de EDITOR_SECTIONS).
const VALID_SECTION_PARAMS: EditorSectionKey[] = EDITOR_SECTIONS.map((section) => section.key);

export function CvEditorShell() {
  const { cv, isLoading, loadError, reload, flushPending } = useCvEditor();
  const router = useRouter();
  const { showToast } = useToast();
  const [activeSection, setActiveSectionState] = useState<EditorSectionKey>("personal");
  const [furthestStepIndex, setFurthestStepIndex] = useState(0);
  const [personalErrors, setPersonalErrors] = useState<PersonalStepErrors>({});
  const [isAiModalOpen, setIsAiModalOpen] = useState(false);
  const [isImprovementHubOpen, setIsImprovementHubOpen] = useState(false);
  const [isAdvancing, setIsAdvancing] = useState(false);
  // Verrou synchrone anti double-clic : `isAdvancing` seul ne suffit pas,
  // deux clics rapproches peuvent tous les deux s'executer avant que React
  // n'ait re-rendu le bouton `disabled` (meme pattern que
  // `pendingCvActionsRef` sur le tableau de bord).
  const isAdvancingRef = useRef(false);
  const searchParams = useSearchParams();

  function goToSection(key: EditorSectionKey) {
    setActiveSectionState(key);
    if (cv) {
      router.replace(`/dashboard/${cv.id}?section=${key}`, { scroll: false });
    }
  }

  useEffect(() => {
    if (searchParams.get("ai") === "1") {
      setIsAiModalOpen(true);
    }
    const sectionParam = searchParams.get("section");
    if (sectionParam && (VALID_SECTION_PARAMS as string[]).includes(sectionParam)) {
      setActiveSectionState(sectionParam as EditorSectionKey);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Reprise d'un CV deja partiellement rempli : place le curseur sur la
  // premiere etape incomplete plutot que de toujours redemarrer a "personal",
  // et marque les etapes deja renseignees comme atteintes dans le stepper.
  // Ne s'execute qu'une fois, au chargement du CV (cv?.id stable entre deux
  // frappes, contrairement a l'objet cv qui change de reference a chaque
  // modification).
  useEffect(() => {
    if (!cv) return;
    let furthest = 0;
    for (let i = 0; i < WIZARD_STEPS.length - 1; i += 1) {
      if (WIZARD_STEPS[i].isComplete(cv)) {
        furthest = i + 1;
      } else {
        break;
      }
    }
    setFurthestStepIndex(furthest);
    if (!searchParams.get("section") && furthest > 0 && furthest < WIZARD_STEPS.length) {
      setActiveSectionState(WIZARD_STEPS[furthest].id);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cv?.id]);

  if (isLoading) {
    return (
      <div className={styles.loading}>
        <Spinner size={28} />
      </div>
    );
  }

  if (loadError || !cv) {
    return (
      <div className={styles.loadError}>
        <Alert variant="error">{loadError ?? "Ce CV est introuvable."}</Alert>
        <div className={styles.loadErrorActions}>
          <button type="button" className={styles.retry} onClick={reload}>
            Réessayer
          </button>
          <Link href="/dashboard" className={styles.backLink}>
            ← Retour à Mes CV
          </Link>
        </div>
      </div>
    );
  }

  const currentStepIndex = wizardStepIndex(activeSection);
  const isWizardStep = currentStepIndex >= 0;

  async function handleNext() {
    if (isAdvancingRef.current) return;
    if (activeSection === "personal") {
      const errors = getPersonalStepErrors(cv!);
      if (Object.keys(errors).length > 0) {
        setPersonalErrors(errors);
        return;
      }
    }
    setPersonalErrors({});

    // La progression doit persister les donnees, pas seulement changer
    // l'etape affichee : on force la sauvegarde de tout ce qui est en
    // attente et on n'avance qu'une fois la confirmation obtenue.
    isAdvancingRef.current = true;
    setIsAdvancing(true);
    const saved = await flushPending();
    isAdvancingRef.current = false;
    setIsAdvancing(false);

    if (!saved) {
      showToast(
        "La sauvegarde a échoué. Vérifiez votre connexion puis réessayez.",
        "error"
      );
      return;
    }

    const nextIndex = currentStepIndex + 1;
    if (nextIndex < WIZARD_STEPS.length) {
      setFurthestStepIndex((current) => Math.max(current, nextIndex));
      goToSection(WIZARD_STEPS[nextIndex].id);
    }
  }

  function handlePrevious() {
    setPersonalErrors({});
    const previousIndex = currentStepIndex - 1;
    if (previousIndex >= 0) {
      goToSection(WIZARD_STEPS[previousIndex].id);
    }
  }

  function handleSelectStep(key: EditorSectionKey) {
    if (key !== "personal") {
      setPersonalErrors({});
    }
    goToSection(key);
  }

  return (
    <div className={styles.shell}>
      <ActionBar
        onOpenImprovementHub={() => setIsImprovementHubOpen(true)}
        showImprovementAction={activeSection === "review"}
      />
      <AiAssistantModal isOpen={isAiModalOpen} onClose={() => setIsAiModalOpen(false)} />
      <AiImprovementHub isOpen={isImprovementHubOpen} onClose={() => setIsImprovementHubOpen(false)} />

      <div className={styles.body}>
        <aside className={styles.sidebar}>
          <CompletenessWidget cv={cv} />
          <CvWizardStepper active={activeSection} furthestStepIndex={furthestStepIndex} onSelect={handleSelectStep} />
        </aside>
        <main className={styles.editor}>
          {renderSection(activeSection, personalErrors, handlePrevious)}
          {isWizardStep && activeSection !== "review" ? (
            <StepNavigation
              isFirst={currentStepIndex === 0}
              isLastDataStep={currentStepIndex === WIZARD_STEPS.length - 2}
              isSaving={isAdvancing}
              onPrevious={handlePrevious}
              onNext={handleNext}
            />
          ) : null}
        </main>
      </div>
    </div>
  );
}
