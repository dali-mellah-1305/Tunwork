"use client";

import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { DiffCard } from "./DiffCard";
import type { CheckedProposal } from "@/types/cvVersion";
import styles from "./ProposalList.module.css";

interface ProposalListProps {
  proposals: CheckedProposal[];
  isApplying?: boolean;
  onApply: (proposalIds: string[]) => void;
  onRegenerate?: () => void;
  onCancel: () => void;
}

/**
 * Écran de propositions commun aux boutons Contenu, Forme et Erreurs
 * éliminatoires. Les propositions sont regroupées par section, sélectionnables
 * une par une, et fusionnées en une seule version à l'application.
 *
 * Les corrections marquées sûres (passe déterministe) sont pré-cochées ; les
 * reformulations issues du modèle ne le sont pas — le candidat doit les lire
 * avant de les accepter.
 */
export function ProposalList({
  proposals,
  isApplying = false,
  onApply,
  onRegenerate,
  onCancel,
}: ProposalListProps) {
  const applicable = useMemo(() => proposals.filter((item) => !item.blocked), [proposals]);
  const blockedCount = proposals.length - applicable.length;

  const [selected, setSelected] = useState<Set<string>>(new Set());

  useEffect(() => {
    setSelected(new Set(applicable.filter((item) => item.auto_applicable).map((item) => item.id)));
  }, [applicable]);

  const groups = useMemo(() => {
    const bySection = new Map<string, CheckedProposal[]>();
    for (const proposal of proposals) {
      const key = proposal.section_label ?? proposal.target;
      const bucket = bySection.get(key);
      if (bucket) {
        bucket.push(proposal);
      } else {
        bySection.set(key, [proposal]);
      }
    }
    return Array.from(bySection.entries());
  }, [proposals]);

  function toggle(id: string, isSelected: boolean) {
    setSelected((current) => {
      const next = new Set(current);
      if (isSelected) {
        next.add(id);
      } else {
        next.delete(id);
      }
      return next;
    });
  }

  if (proposals.length === 0) {
    return (
      <div className={styles.root}>
        <p className={styles.empty}>
          Aucune amélioration pertinente trouvée sur les critères sélectionnés.
        </p>
        <div className={styles.actions}>
          <div className={styles.spacer} />
          {onRegenerate ? (
            <Button type="button" variant="secondary" onClick={onRegenerate}>
              Régénérer
            </Button>
          ) : null}
          <Button type="button" onClick={onCancel}>
            Fermer
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className={styles.root}>
      <div className={styles.summary}>
        <span className={styles.count}>
          {applicable.length} amélioration{applicable.length > 1 ? "s" : ""} proposée
          {applicable.length > 1 ? "s" : ""} sur {groups.length} section{groups.length > 1 ? "s" : ""}
        </span>
        {blockedCount > 0 ? (
          <span className={styles.blockedCount}>
            · {blockedCount} écartée{blockedCount > 1 ? "s" : ""} automatiquement
          </span>
        ) : null}
      </div>

      {groups.map(([section, items]) => (
        <div key={section} className={styles.group}>
          <h4 className={styles.groupTitle}>{section}</h4>
          <div className={styles.cards}>
            {items.map((proposal) => (
              <DiffCard
                key={proposal.id}
                proposal={proposal}
                selected={selected.has(proposal.id)}
                onToggle={toggle}
              />
            ))}
          </div>
        </div>
      ))}

      <div className={styles.actions}>
        <div className={styles.selectionLinks}>
          <button
            type="button"
            className={styles.linkButton}
            onClick={() => setSelected(new Set(applicable.map((item) => item.id)))}
            disabled={isApplying || selected.size === applicable.length}
          >
            Tout sélectionner
          </button>
          <button
            type="button"
            className={styles.linkButton}
            onClick={() => setSelected(new Set())}
            disabled={isApplying || selected.size === 0}
          >
            Tout décocher
          </button>
        </div>

        <div className={styles.spacer} />

        <Button type="button" variant="ghost" onClick={onCancel} disabled={isApplying}>
          Ignorer
        </Button>
        {onRegenerate ? (
          <Button type="button" variant="secondary" onClick={onRegenerate} disabled={isApplying}>
            Régénérer
          </Button>
        ) : null}
        <Button
          type="button"
          onClick={() => onApply(Array.from(selected))}
          isLoading={isApplying}
          disabled={selected.size === 0}
        >
          Appliquer{selected.size > 0 ? ` (${selected.size})` : ""}
        </Button>
      </div>
    </div>
  );
}
