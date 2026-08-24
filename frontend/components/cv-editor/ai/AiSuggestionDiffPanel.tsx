"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Textarea";
import styles from "./AiSuggestionDiffPanel.module.css";

interface AiSuggestionDiffPanelProps {
  suggestion: string;
  onAccept: (finalText: string) => void;
  onCancel: () => void;
}

/**
 * Suggestion IA en attente : modifiable avant acceptation (la modification
 * se fait directement dans le textarea de la suggestion), jamais appliquee
 * silencieusement — cf. regle "l'IA propose, le candidat confirme".
 */
export function AiSuggestionDiffPanel({ suggestion, onAccept, onCancel }: AiSuggestionDiffPanelProps) {
  const [editedText, setEditedText] = useState(suggestion);

  return (
    <div className={styles.panel}>
      <span className={styles.label}>
        <span aria-hidden="true">✨</span> Suggestion IA — modifiable avant d&rsquo;accepter
      </span>
      <Textarea
        value={editedText}
        rows={4}
        onChange={(event) => setEditedText(event.target.value)}
        className={styles.textarea}
      />
      <div className={styles.actions}>
        <Button type="button" variant="ghost" small onClick={onCancel}>
          Annuler
        </Button>
        <Button type="button" small onClick={() => onAccept(editedText)}>
          Accepter
        </Button>
      </div>
    </div>
  );
}
