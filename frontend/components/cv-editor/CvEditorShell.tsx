"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Alert } from "@/components/ui/Alert";
import { Spinner } from "@/components/ui/Spinner";
import { useCvEditor } from "@/hooks/useCvEditor";
import { ActionBar } from "./ActionBar";
import { AiImprovementHub } from "./ai-hub/AiImprovementHub";
import { CompletenessWidget } from "./CompletenessWidget";
import { EDITOR_SECTIONS, type EditorSectionKey } from "./editorSections";
import { PersonalInfoSection } from "./sections/PersonalInfoSection";
import { SummarySection } from "./sections/SummarySection";
import { ExperiencesSection } from "./sections/ExperiencesSection";
import { EducationSection } from "./sections/EducationSection";
import { SkillsSection } from "./sections/SkillsSection";
import { LanguagesSection } from "./sections/LanguagesSection";
import { CertificationsSection } from "./sections/CertificationsSection";
import { ProjectsSection } from "./sections/ProjectsSection";
import { CustomSectionsSection } from "./sections/CustomSectionsSection";
import { TemplateStep } from "./template/TemplateStep";
import { CvReviewPanel } from "./CvReviewPanel";
import { ComposePanel } from "./ComposePanel";
import { DesignPanel } from "./design/DesignPanel";
import { Button } from "@/components/ui/Button";
import { CvDocument } from "@/components/cv-preview/CvDocument";
import { CvPreviewStage } from "@/components/cv-preview/CvPreviewStage";
import styles from "./CvEditorShell.module.css";

function renderSection(key: EditorSectionKey, onEditFromReview: () => void) {
  switch (key) {
    case "personal":
      return <PersonalInfoSection />;
    case "summary":
      return <SummarySection />;
    case "experiences":
      return <ExperiencesSection />;
    case "education":
      return <EducationSection />;
    case "skills":
      return <SkillsSection />;
    case "languages":
      return <LanguagesSection />;
    case "certifications":
      return <CertificationsSection />;
    case "projects":
      return <ProjectsSection />;
    case "custom":
      return <CustomSectionsSection />;
    case "template":
      return <TemplateStep />;
    case "review":
      return <CvReviewPanel onEdit={onEditFromReview} />;
    default:
      return null;
  }
}

export function CvEditorShell() {
  const { cv, isLoading, loadError, reload } = useCvEditor();
  const router = useRouter();
  const searchParams = useSearchParams();
  const requested = searchParams.get("section");
  const [activeSection, setActiveSection] = useState<EditorSectionKey>(
    EDITOR_SECTIONS.some((item) => item.key === requested) ? requested as EditorSectionKey : "personal"
  );
  const [panel, setPanel] = useState<"content" | "design">("content");
  const [view, setView] = useState<"split" | "editor" | "preview">("split");
  const [isImprovementHubOpen, setIsImprovementHubOpen] = useState(false);

  function select(key: EditorSectionKey) {
    setActiveSection(key); setPanel("content");
    router.replace(`/dashboard/${cv!.id}?section=${key}`, { scroll: false });
  }
  if (isLoading) return <div className={styles.loading}><Spinner size={28} /></div>;
  if (loadError || !cv) return <div className={styles.loadError}>
    <Alert variant="error">{loadError ?? "Ce CV est introuvable."}</Alert>
    <Button onClick={() => void reload()}>Réessayer</Button><Link href="/dashboard">Retour à Mes CV</Link>
  </div>;

  return <div className={styles.shell}>
    <ActionBar onAnalyze={() => setIsImprovementHubOpen(true)} />
    <AiImprovementHub initialView="analyze" isOpen={isImprovementHubOpen} onClose={() => setIsImprovementHubOpen(false)}
      onEditSection={(section) => { select(section); setView("split"); }} />
    <main className={styles.workspace}>
      <ComposePanel />
      <div className={styles.toolbar}>
        <div className={styles.controls} aria-label="Panneaux de l’éditeur">
          <Button small variant={panel === "content" ? "primary" : "secondary"} onClick={() => { setPanel("content"); setView("split"); }}>Contenu et sections</Button>
          <Button small variant={panel === "design" ? "primary" : "secondary"} onClick={() => { setPanel("design"); setView("split"); }}>Design</Button>
          <Button small variant="secondary" onClick={() => { select("template"); setView("editor"); }}>Modèles</Button>
          <Button small variant="secondary" onClick={() => { select("review"); setView("editor"); }}>Exporter mon CV</Button>
        </div>
        <div className={styles.controls} aria-label="Affichage">
          {([['split', 'Éditeur et aperçu'], ['editor', 'Éditeur seul'], ['preview', 'Aperçu seul']] as const).map(([key, label]) =>
            <Button key={key} small variant={view === key ? "primary" : "secondary"} onClick={() => setView(key)}>{label}</Button>)}
        </div>
      </div>
      <div className={view === "split" ? styles.split : styles.single}>
        {view !== "preview" && <div className={styles.editor}>
          {panel === "design" ? <DesignPanel onClose={() => setPanel("content")} /> : <>
            <CompletenessWidget cv={cv} />
            <nav className={styles.sections} aria-label="Sections du CV">
              {EDITOR_SECTIONS.map((item) => <button key={item.key} type="button" aria-current={activeSection === item.key ? "page" : undefined}
                onClick={() => select(item.key)}>{item.label}</button>)}
            </nav>
            {renderSection(activeSection, () => select("personal"))}
          </>}
        </div>}
        {view !== "editor" && <aside className={styles.preview} aria-label="Aperçu en direct">
          <CvPreviewStage label="Aperçu en direct" maxHeight="80vh" documentKey={cv.template_id}><CvDocument cv={cv} /></CvPreviewStage>
        </aside>}
      </div>
    </main>
  </div>;
}
