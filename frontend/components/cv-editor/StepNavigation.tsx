"use client";

import { Button } from "@/components/ui/Button";
import styles from "./StepNavigation.module.css";

interface StepNavigationProps {
  isFirst: boolean;
  isLastDataStep: boolean;
  isSaving?: boolean;
  onPrevious: () => void;
  onNext: () => void;
}

/** Navigation Precedent/Suivant en bas de chaque etape du wizard CV. */
export function StepNavigation({ isFirst, isLastDataStep, isSaving = false, onPrevious, onNext }: StepNavigationProps) {
  return (
    <div className={styles.nav}>
      {!isFirst ? (
        <Button type="button" variant="secondary" onClick={onPrevious} disabled={isSaving}>
          ← Précédent
        </Button>
      ) : (
        <span aria-hidden="true" />
      )}
      <Button type="button" onClick={onNext} isLoading={isSaving}>
        {isLastDataStep ? "Voir mon CV →" : "Suivant →"}
      </Button>
    </div>
  );
}
