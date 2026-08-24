import { WIZARD_STEPS } from "./wizardSteps";
import type { EditorSectionKey } from "./editorSections";
import styles from "./CvWizardStepper.module.css";

interface CvWizardStepperProps {
  active: EditorSectionKey;
  /** Index (dans WIZARD_STEPS) de l'etape la plus avancee deja atteinte. */
  furthestStepIndex: number;
  onSelect: (key: EditorSectionKey) => void;
}

/**
 * Stepper du parcours guide de creation de CV. Desktop : rail vertical
 * numerote (coherent avec la largeur de sidebar existante, 240px - une bande
 * horizontale n'y tiendrait pas). Mobile : "Etape X sur Y" + barre de
 * progression, puis un `<select>` natif pour sauter directement a une etape
 * (meme pattern d'accessibilite que l'ancien SectionNavSidebar).
 *
 * La navigation reste libre (aucune etape n'est desactivee au clic) : on ne
 * casse pas la possibilite historique de sauter directement a une section
 * pour corriger un detail sur un CV deja rempli. Suivant/Precedent
 * (StepNavigation) reste le parcours guide "recommande", le stepper est un
 * raccourci, pas une barriere.
 */
export function CvWizardStepper({ active, furthestStepIndex, onSelect }: CvWizardStepperProps) {
  const activeIndex = WIZARD_STEPS.findIndex((step) => step.id === active);
  const currentStepNumber = activeIndex >= 0 ? activeIndex + 1 : null;

  return (
    <>
      <nav className={styles.desktopNav} aria-label="Étapes de création du CV">
        {WIZARD_STEPS.map((step, index) => {
          const isCurrent = step.id === active;
          const isDone = !isCurrent && index <= furthestStepIndex;
          return (
            <button
              key={step.id}
              type="button"
              className={[styles.step, isCurrent ? styles.current : "", isDone ? styles.done : ""]
                .filter(Boolean)
                .join(" ")}
              onClick={() => onSelect(step.id)}
              aria-current={isCurrent ? "step" : undefined}
            >
              <span className={styles.marker} aria-hidden="true">
                {isDone ? "✓" : index + 1}
              </span>
              <span className={styles.label}>{step.label}</span>
            </button>
          );
        })}
      </nav>

      {currentStepNumber !== null ? (
        <div className={styles.mobileHeader}>
          <span className={styles.mobileStepCount}>
            Étape {currentStepNumber} sur {WIZARD_STEPS.length}
          </span>
          <span className={styles.mobileStepLabel}>{WIZARD_STEPS[activeIndex].label}</span>
          <div className={styles.progressTrack}>
            <div
              className={styles.progressFill}
              style={{ width: `${(currentStepNumber / WIZARD_STEPS.length) * 100}%` }}
            />
          </div>
        </div>
      ) : null}

      <label className={styles.mobileSelectWrapper}>
        <span className={styles.mobileSelectLabel}>Aller à une étape</span>
        <select
          className={styles.mobileSelect}
          value={active}
          onChange={(event) => onSelect(event.target.value as EditorSectionKey)}
        >
          {WIZARD_STEPS.map((step, index) => (
            <option key={step.id} value={step.id}>
              {index + 1}. {step.label}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}
