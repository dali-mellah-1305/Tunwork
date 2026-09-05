"use client";

import Link from "next/link";
import { Button } from "@/components/ui/Button";
import { useCvEditor } from "@/hooks/useCvEditor";
import { SaveStatusIndicator } from "./SaveStatusIndicator";
import { UndoRedoControls } from "./shared/UndoRedoControls";
import styles from "./ActionBar.module.css";

interface ActionBarProps {
  onOpenImprovementHub: () => void;
  /** L'amelioration IA n'a de sens qu'une fois le CV complet : reservee a l'etape "Apercu final". */
  showImprovementAction: boolean;
}

export function ActionBar({ onOpenImprovementHub, showImprovementAction }: ActionBarProps) {
  const { cv, saveStatus } = useCvEditor();

  return (
    <div className={styles.bar}>
      <Link href="/dashboard" className={styles.back}>
        ← Mes CV
      </Link>
      <span className={styles.name}>{cv?.name}</span>
      <UndoRedoControls />
      <div className={styles.status}>
        <SaveStatusIndicator status={saveStatus} />
      </div>
      {showImprovementAction ? (
        <Button type="button" small onClick={onOpenImprovementHub}>
          <span aria-hidden="true">🤖</span> Améliorer avec l&rsquo;IA
        </Button>
      ) : null}
    </div>
  );
}
