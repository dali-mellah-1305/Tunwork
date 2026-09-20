"use client";

import Link from "next/link";
import { Button } from "@/components/ui/Button";
import { useCvEditor } from "@/hooks/useCvEditor";
import { SaveStatusIndicator } from "./SaveStatusIndicator";
import { UndoRedoControls } from "./shared/UndoRedoControls";
import styles from "./ActionBar.module.css";

interface ActionBarProps {
  onAnalyze: () => void;
}

export function ActionBar({ onAnalyze }: ActionBarProps) {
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
      <Button type="button" small onClick={onAnalyze}>
        <span aria-hidden="true">📊</span> Analyser mon CV
      </Button>
    </div>
  );
}
