import { getMatchLevel } from "@/utils/jobMatch";
import styles from "./MatchScoreBadge.module.css";

interface MatchScoreBadgeProps {
  score: number;
}

export function MatchScoreBadge({ score }: MatchScoreBadgeProps) {
  const { level, label } = getMatchLevel(score);
  return (
    <div className={[styles.badge, styles[level]].join(" ")} title={label}>
      <span className={styles.score}>{score}%</span>
      <span className={styles.label}>compatible</span>
    </div>
  );
}
