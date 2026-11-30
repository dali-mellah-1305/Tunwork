import styles from "./CoverLetter.module.css";

export interface StepDefinition {
  id: number;
  label: string;
}

interface StepperProps {
  steps: ReadonlyArray<StepDefinition>;
  current: number;
  /** Etape la plus avancee deja atteinte : les etapes jusque-la restent accessibles. */
  furthest: number;
  disabled?: boolean;
  onSelect: (stepId: number) => void;
}

export function Stepper({ steps, current, furthest, disabled = false, onSelect }: StepperProps) {
  return (
    <nav aria-label="Étapes de la lettre de motivation">
      <ol className={styles.stepper}>
        {steps.map((step) => {
          const isCurrent = step.id === current;
          const isDone = step.id < current || (step.id <= furthest && !isCurrent);
          const reachable = step.id <= furthest && !isCurrent;
          return (
            <li
              key={step.id}
              className={[styles.stepItem, isCurrent ? styles.stepCurrent : "", isDone ? styles.stepDone : ""]
                .filter(Boolean)
                .join(" ")}
            >
              <button
                type="button"
                className={styles.stepButton}
                aria-current={isCurrent ? "step" : undefined}
                disabled={disabled || !reachable}
                onClick={() => onSelect(step.id)}
              >
                <span className={styles.stepNumber} aria-hidden="true">
                  {isDone && !isCurrent ? "✓" : step.id}
                </span>
                <span className={styles.stepLabel}>
                  <span className={styles.srOnly}>{`Étape ${step.id} sur ${steps.length} : `}</span>
                  {step.label}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
