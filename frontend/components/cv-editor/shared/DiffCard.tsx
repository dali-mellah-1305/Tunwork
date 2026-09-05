"use client";

import { useMemo } from "react";
import { valueToText, wordDiff } from "@/utils/wordDiff";
import type { CheckedProposal } from "@/types/cvVersion";
import styles from "./DiffCard.module.css";

interface DiffCardProps {
  proposal: CheckedProposal;
  selected: boolean;
  onToggle: (id: string, selected: boolean) => void;
}

/**
 * Une proposition affichée en diff mot à mot. Une proposition bloquée par le
 * validateur anti-invention reste visible avec son motif — le candidat doit
 * pouvoir constater ce que l'IA a tenté, pas seulement le résultat filtré —
 * mais ne peut pas être sélectionnée.
 */
export function DiffCard({ proposal, selected, onToggle }: DiffCardProps) {
  const tokens = useMemo(
    () => wordDiff(valueToText(proposal.before), valueToText(proposal.after)),
    [proposal.before, proposal.after]
  );

  const checkboxId = `proposal-${proposal.id}`;

  return (
    <div className={[styles.card, proposal.blocked ? styles.blocked : ""].filter(Boolean).join(" ")}>
      <div className={styles.header}>
        <div className={styles.headerText}>
          <span className={styles.section}>{proposal.section_label ?? proposal.target}</span>
          {proposal.reason ? <span className={styles.reason}>{proposal.reason}</span> : null}
        </div>
        {proposal.auto_applicable && !proposal.blocked ? (
          <span className={styles.autoBadge}>Correction sûre</span>
        ) : null}
        <label className={styles.checkboxLabel} htmlFor={checkboxId}>
          <input
            id={checkboxId}
            type="checkbox"
            checked={selected}
            disabled={proposal.blocked}
            onChange={(event) => onToggle(proposal.id, event.target.checked)}
          />
          {proposal.blocked ? "Bloquée" : "Appliquer"}
        </label>
      </div>

      <p className={styles.diff}>
        {tokens.map((token, index) => {
          if (token.op === "equal") return <span key={index}>{token.text}</span>;
          return (
            <span key={index} className={token.op === "insert" ? styles.insert : styles.delete}>
              {token.text}
            </span>
          );
        })}
      </p>

      {proposal.blocked ? (
        <div className={styles.blockedNotice} role="note">
          <span className={styles.blockedTitle}>Proposition écartée automatiquement</span>
          <ul className={styles.blockedList}>
            {proposal.blocked_reasons.map((motif, index) => (
              <li key={index}>{motif}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
