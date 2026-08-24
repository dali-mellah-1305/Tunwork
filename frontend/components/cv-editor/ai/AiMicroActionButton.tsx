"use client";

import { useState } from "react";
import { Menu } from "@/components/ui/Menu";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/hooks/useToast";
import { aiService } from "@/services/ai";
import { ApiError } from "@/types";
import type { RewriteAction } from "@/types/ai";
import styles from "./AiMicroActionButton.module.css";

const ACTIONS: { value: RewriteAction; label: string }[] = [
  { value: "reformulate", label: "Reformuler" },
  { value: "shorten", label: "Raccourcir" },
  { value: "professional", label: "Rendre plus professionnel" },
  { value: "fix_spelling", label: "Corriger l'orthographe" },
  { value: "ats_optimize", label: "Optimiser pour ATS" },
];

interface AiMicroActionButtonProps {
  text: string;
  context?: string;
  onSuggestion: (suggestion: string) => void;
  disabled?: boolean;
}

/** Menu d'actions IA contextuelles (Reformuler/Raccourcir/...) pour un champ texte. */
export function AiMicroActionButton({ text, context, onSuggestion, disabled }: AiMicroActionButtonProps) {
  const [isLoading, setIsLoading] = useState(false);
  const { showToast } = useToast();

  async function run(action: RewriteAction) {
    if (!text.trim()) {
      showToast("Renseignez d'abord un texte à améliorer.", "info");
      return;
    }
    setIsLoading(true);
    try {
      const { suggestion } = await aiService.rewrite(text, action, context);
      onSuggestion(suggestion);
    } catch (error) {
      if (error instanceof ApiError && error.status === 503) {
        showToast("Le service IA est momentanément indisponible.", "error");
      } else {
        showToast(error instanceof ApiError ? error.message : "Échec de la suggestion IA.", "error");
      }
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <Menu
      trigger={
        isLoading ? (
          <Spinner size={14} />
        ) : (
          <span className={styles.trigger}>
            <span aria-hidden="true">✨</span> Assistant IA
          </span>
        )
      }
      align="left"
      items={ACTIONS.map((action) => ({
        label: action.label,
        onClick: () => run(action.value),
        danger: false,
      }))}
    />
  );
}
