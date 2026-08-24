"use client";

import Link from "next/link";
import { Button } from "@/components/ui/Button";
import { useCvEditor } from "@/hooks/useCvEditor";
import { SaveStatusIndicator } from "./SaveStatusIndicator";
import styles from "./ActionBar.module.css";

export function ActionBar({ onOpenAiAssistant }: { onOpenAiAssistant: () => void }) {
  const { cv, saveStatus } = useCvEditor();

  return (
    <div className={styles.bar}>
      <Link href="/dashboard" className={styles.back}>
        ← Mes CV
      </Link>
      <span className={styles.name}>{cv?.name}</span>
      <div className={styles.status}>
        <SaveStatusIndicator status={saveStatus} />
      </div>
      <Button type="button" variant="secondary" small onClick={onOpenAiAssistant}>
        <span aria-hidden="true">✨</span> Générer avec l&rsquo;IA
      </Button>
    </div>
  );
}
