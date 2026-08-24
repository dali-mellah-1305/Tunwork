"use client";

import { Button } from "@/components/ui/Button";
import styles from "./StepNavigation.module.css";

interface StepNavigationProps {
  isFirst: boolean;
  isLastDataStep: boolean;
  onPrevious: () => void;
  onNext: () => void;
}

/** Navigation Precedent/Suivant en bas de chaque etape du wizard CV. */
export function StepNavigation({ isFirst, isLastDataStep, onPrevious, onNext }: StepNavigationProps) {
  return (
    <div className={styles.nav}>
      {!isFirst ? (
        <Button type="button" variant="secondary" onClick={onPrevious}>
          ← Précédent
        </Button>
      ) : (
        <span aria-hidden="true" />
      )}
      <Button type="button" onClick={onNext}>
        {isLastDataStep ? "Voir mon CV →" : "Suivant →"}
      </Button>
    </div>
  );
}
