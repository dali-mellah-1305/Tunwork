"use client";

import { useState } from "react";
import { Modal } from "@/components/ui/Modal";
import { DesignPanel } from "@/components/cv-editor/design/DesignPanel";
import { ImprovePanel } from "@/components/cv-editor/improve/ImprovePanel";
import { AnalyzePanel } from "./AnalyzePanel";
import { CustomizePanel } from "./CustomizePanel";
import { JobFitPanel } from "./JobFitPanel";
import { QuickImprovePanel } from "./QuickImprovePanel";
import styles from "./AiImprovementHub.module.css";

type View = "hub" | "improve" | "improve-advanced" | "job-fit" | "analyze" | "customize" | "design";

interface ImproveScope {
  sections: string[];
  experienceIndexes?: number[] | null;
}

const TITLES: Record<View, string> = {
  hub: "Améliorer mon CV avec l'IA",
  improve: "✨ Améliorer avec l'IA",
  "improve-advanced": "✨ Améliorer avec l'IA — options avancées",
  "job-fit": "🎯 Adapter à une offre d'emploi",
  analyze: "📊 Analyser mon CV",
  customize: "🛠 Personnaliser avec l'IA",
  design: "Mise en forme",
};

const CARDS: { view: View; icon: string; label: string; hint: string }[] = [
  { view: "improve", icon: "✨", label: "Améliorer avec l'IA", hint: "Un meilleur CV en un clic, sans réfléchir aux détails." },
  { view: "job-fit", icon: "🎯", label: "Adapter à une offre", hint: "Optimiser ce CV pour une candidature précise." },
  { view: "analyze", icon: "📊", label: "Analyser mon CV", hint: "Un diagnostic avant de modifier quoi que ce soit." },
  { view: "customize", icon: "🛠", label: "Personnaliser avec l'IA", hint: "Donner une instruction précise à l'IA." },
];

/**
 * Analyse et actions d'amélioration dans une même modale.
 * L'éditeur peut ouvrir directement le diagnostic via initialView.
 */
export function AiImprovementHub({ isOpen, onClose, onEditSection, initialView = "hub" }: {
  isOpen: boolean; onClose: () => void; initialView?: "hub" | "analyze";
  onEditSection?: (section: "personal" | "experiences") => void;
}) {
  const [view, setView] = useState<View>(initialView);
  const [improveScope, setImproveScope] = useState<ImproveScope | null>(null);

  function handleClose() {
    setView(initialView);
    setImproveScope(null);
    onClose();
  }

  function handleBackToHub() {
    setView("hub");
    setImproveScope(null);
  }

  function openScopedImprove(scope: ImproveScope) {
    setImproveScope(scope);
    setView("improve-advanced");
  }

  return (
    <Modal isOpen={isOpen} onClose={handleClose} title={TITLES[view]} size="lg">
      {view === "hub" ? (
        <div className={styles.grid}>
          {CARDS.map((card) => (
            <button key={card.view} type="button" className={styles.card} onClick={() => setView(card.view)}>
              <span className={styles.cardIcon} aria-hidden="true">
                {card.icon}
              </span>
              <span className={styles.cardLabel}>{card.label}</span>
              <span className={styles.cardHint}>{card.hint}</span>
            </button>
          ))}
          <button type="button" className={styles.designLink} onClick={() => setView("design")}>
            Modifier la mise en forme (couleurs, police, mise en page) →
          </button>
        </div>
      ) : null}

      {view === "improve" ? (
        <QuickImprovePanel onClose={handleBackToHub} onAdvanced={() => setView("improve-advanced")} />
      ) : null}

      {view === "improve-advanced" ? (
        <ImprovePanel
          kind="content"
          onClose={handleBackToHub}
          initialSections={improveScope?.sections}
          initialExperienceIndexes={improveScope?.experienceIndexes}
        />
      ) : null}

      {view === "job-fit" ? <JobFitPanel onClose={handleBackToHub} /> : null}

      {view === "analyze" ? (
        <AnalyzePanel onClose={handleClose} onOpenDesign={() => setView("design")} onImprove={openScopedImprove}
          onEditSection={onEditSection ? (section) => { handleClose(); onEditSection(section); } : undefined} />
      ) : null}

      {view === "customize" ? <CustomizePanel onClose={handleBackToHub} /> : null}

      {view === "design" ? <DesignPanel onClose={handleBackToHub} /> : null}
    </Modal>
  );
}
