import { getPasswordStrength } from "@/utils/validation";
import styles from "./PasswordStrength.module.css";

const WIDTH_BY_SCORE = [12, 40, 70, 100];
const FILL_CLASS_BY_LABEL: Record<string, string> = {
  Faible: styles.fillWeak,
  Moyen: styles.fillMedium,
  Fort: styles.fillStrong,
};
const LABEL_CLASS_BY_LABEL: Record<string, string> = {
  Faible: styles.labelWeak,
  Moyen: styles.labelMedium,
  Fort: styles.labelStrong,
};

export function PasswordStrength({ password }: { password: string }) {
  if (!password) return null;

  const { score, label } = getPasswordStrength(password);

  return (
    <div className={styles.wrapper} aria-live="polite">
      <div className={styles.track}>
        <div
          data-testid="password-strength-fill"
          className={[styles.fill, FILL_CLASS_BY_LABEL[label]].join(" ")}
          style={{ width: `${WIDTH_BY_SCORE[score]}%` }}
        />
      </div>
      <span data-testid="password-strength-label" className={[styles.label, LABEL_CLASS_BY_LABEL[label]].join(" ")}>
        {label}
      </span>
    </div>
  );
}
