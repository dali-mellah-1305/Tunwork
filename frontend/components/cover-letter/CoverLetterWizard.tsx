"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/hooks/useToast";
import { coverLettersService } from "@/services/coverLetters";
import { cvService } from "@/services/cv";
import { jobOffersService } from "@/services/jobOffers";
import { ApiError } from "@/types";
import type { CvListItem } from "@/types/cv";
import type {
  CoverLetter,
  GenerateLetterPayload,
  LetterContentPayload,
  LetterExportFormat,
  LetterTone,
  RefineAction,
} from "@/types/coverLetter";
import type { AiQuota } from "@/types/cvQuota";
import {
  defaultLetterType,
  letterToPlainText,
  saveBlob,
  type NewLetterParams,
} from "@/utils/coverLetter";
import { genericErrorMessage } from "@/utils/errorMessage";
import { CustomizeStep, type LetterSettings } from "./CustomizeStep";
import { ExportStep } from "./ExportStep";
import { GenerateStep } from "./GenerateStep";
import { JobStep, type JobInfo, type ManualJob } from "./JobStep";
import { LetterEditor, type EditorBusyAction } from "./LetterEditor";
import { Stepper, type StepDefinition } from "./Stepper";
import styles from "./CoverLetter.module.css";

const STEPS: ReadonlyArray<StepDefinition> = [
  { id: 1, label: "Offre" },
  { id: 2, label: "Personnalisation" },
  { id: 3, label: "Génération" },
  { id: 4, label: "Édition" },
  { id: 5, label: "Export" },
];

const STEP_JOB = 1;
const STEP_CUSTOMIZE = 2;
const STEP_GENERATE = 3;
const STEP_EDIT = 4;
const STEP_EXPORT = 5;

type DraftErrors = Partial<Record<keyof LetterContentPayload, string>>;

interface CoverLetterWizardProps {
  /** Lettre deja enregistree : l'assistant s'ouvre directement sur l'edition. */
  initialLetter?: CoverLetter;
  /** Offre visee (parametres d'URL) pour une nouvelle lettre. */
  params?: NewLetterParams;
}

function contentOf(letter: CoverLetter): LetterContentPayload {
  return { subject: letter.subject, salutation: letter.salutation, body: letter.body, closing: letter.closing };
}

function settingsOf(letter: CoverLetter): LetterSettings {
  return {
    letterType: letter.letter_type,
    tone: letter.tone,
    language: letter.language,
    length: letter.length,
    motivation: letter.motivation ?? "",
    instructions: letter.additional_instructions ?? "",
  };
}

function jobOf(letter: CoverLetter): JobInfo {
  return {
    kind: "saved",
    title: letter.job_title,
    company: letter.company_name,
    location: letter.company_location,
    contract: null,
    skills: [],
    offerId: letter.job_offer_id,
    sourceUrl: letter.job_source_url,
    expired: false,
  };
}

function recommendedJobOf(params: NewLetterParams): JobInfo | null {
  if (!params.jobUrl) return null;
  return {
    kind: "recommended",
    title: params.title ?? "Offre sélectionnée",
    company: params.company ?? null,
    location: params.location ?? null,
    contract: params.contract ?? null,
    skills: [],
    offerId: null,
    sourceUrl: params.jobUrl,
    expired: false,
  };
}

function validateDraft(draft: LetterContentPayload): DraftErrors {
  const errors: DraftErrors = {};
  if (!draft.subject.trim()) errors.subject = "L’objet ne peut pas être vide.";
  if (!draft.salutation.trim()) errors.salutation = "La formule d’appel ne peut pas être vide.";
  if (!draft.body.trim()) errors.body = "Le corps de la lettre ne peut pas être vide.";
  if (!draft.closing.trim()) errors.closing = "La formule de politesse ne peut pas être vide.";
  return errors;
}

function isSameContent(a: LetterContentPayload, b: LetterContentPayload): boolean {
  return a.subject === b.subject && a.salutation === b.salutation && a.body === b.body && a.closing === b.closing;
}

export function CoverLetterWizard({ initialLetter, params = {} }: CoverLetterWizardProps) {
  const { showToast } = useToast();

  const [letter, setLetter] = useState<CoverLetter | null>(initialLetter ?? null);
  const [draft, setDraft] = useState<LetterContentPayload>(
    initialLetter ? contentOf(initialLetter) : { subject: "", salutation: "", body: "", closing: "" }
  );
  const [step, setStep] = useState(initialLetter ? STEP_EDIT : STEP_JOB);
  const [furthest, setFurthest] = useState(initialLetter ? STEP_EXPORT : STEP_JOB);

  const [cvs, setCvs] = useState<CvListItem[] | null>(null);
  const [cvError, setCvError] = useState<string | null>(null);
  const [cvId, setCvId] = useState<number | null>(initialLetter?.cv_id ?? params.cvId ?? null);

  const [job, setJob] = useState<JobInfo | null>(
    initialLetter ? jobOf(initialLetter) : recommendedJobOf(params)
  );
  const [isJobLoading, setIsJobLoading] = useState(!initialLetter && params.jobId !== undefined);
  const [jobNotice, setJobNotice] = useState<string | null>(null);
  const [manual, setManual] = useState<ManualJob>({ title: "", company: "", context: "" });
  const [stepErrors, setStepErrors] = useState<Record<string, string>>({});

  const [settings, setSettings] = useState<LetterSettings>(
    initialLetter
      ? settingsOf(initialLetter)
      : {
          letterType: defaultLetterType(params.contract, params.jobId !== undefined || Boolean(params.jobUrl)),
          tone: "professional",
          language: "fr",
          length: "standard",
          motivation: "",
          instructions: "",
        }
  );

  const [isGenerating, setIsGenerating] = useState(false);
  const [generateError, setGenerateError] = useState<string | null>(null);
  const [quota, setQuota] = useState<AiQuota | null>(null);

  const [busy, setBusy] = useState<EditorBusyAction>(null);
  const [refineTone, setRefineTone] = useState<LetterTone>(initialLetter?.tone ?? "professional");
  const [undoBody, setUndoBody] = useState<string | null>(null);
  const [draftErrors, setDraftErrors] = useState<DraftErrors>({});
  const [confirmRegenerate, setConfirmRegenerate] = useState(false);
  const [exporting, setExporting] = useState<LetterExportFormat | null>(null);
  const [isCopying, setIsCopying] = useState(false);

  // Verrous synchrones : un `useState` ne suffit pas contre deux clics tres rapproches (le bouton n'est
  // desactive qu'apres le re-rendu), ce qui enverrait deux requetes (et consommerait deux essais).
  const generatingRef = useRef(false);
  const busyRef = useRef(false);
  const exportingRef = useRef(false);

  const isDirty = letter !== null && !isSameContent(draft, contentOf(letter));

  // Chargement des CV (selection par defaut : celui indique par l'URL, sinon le plus recemment modifie).
  useEffect(() => {
    let cancelled = false;
    cvService
      .list()
      .then((list) => {
        if (cancelled) return;
        setCvs(list);
        setCvId((current) => {
          if (current !== null && list.some((cv) => cv.id === current)) return current;
          const mostRecent = [...list].sort(
            (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
          )[0];
          return mostRecent?.id ?? null;
        });
      })
      .catch((error) => {
        if (!cancelled) setCvError(genericErrorMessage(error));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Offre de la base : chargee par son identifiant (le backend la recharge de son cote a la generation).
  const jobId = initialLetter ? undefined : params.jobId;
  useEffect(() => {
    if (jobId === undefined) return;
    let cancelled = false;
    setIsJobLoading(true);
    jobOffersService
      .get(jobId)
      .then((offer) => {
        if (cancelled) return;
        const expiresAt = offer.expiration_date ? new Date(offer.expiration_date) : null;
        setJob({
          kind: "offer",
          title: offer.title,
          company: offer.company_name,
          location: offer.location,
          contract: offer.contract_type,
          skills: offer.skills,
          offerId: offer.id,
          sourceUrl: offer.source_url,
          expired: offer.status === "EXPIRED" || (expiresAt !== null && expiresAt.getTime() < Date.now()),
        });
        setSettings((current) => ({ ...current, letterType: defaultLetterType(offer.contract_type, true) }));
      })
      .catch((error) => {
        if (cancelled) return;
        setJobNotice(
          error instanceof ApiError && error.status === 404
            ? "Cette offre n’est plus disponible. Indiquez le poste visé pour rédiger une candidature spontanée."
            : `${genericErrorMessage(error)} Vous pouvez aussi indiquer le poste visé manuellement.`
        );
        setSettings((current) => ({ ...current, letterType: "spontaneous" }));
      })
      .finally(() => {
        if (!cancelled) setIsJobLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  // Evite de perdre des modifications par une fermeture d'onglet.
  useEffect(() => {
    if (!isDirty) return;
    function warn(event: BeforeUnloadEvent) {
      event.preventDefault();
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [isDirty]);

  const jobTitle = job?.title ?? manual.title.trim();
  const company = job ? job.company : manual.company.trim() || null;
  const cvName = cvs?.find((cv) => cv.id === cvId)?.name ?? null;

  const buildPayload = useCallback((): GenerateLetterPayload | null => {
    if (cvId === null) return null;
    const payload: GenerateLetterPayload = {
      cv_id: cvId,
      letter_type: settings.letterType,
      tone: settings.tone,
      language: settings.language,
      length: settings.length,
      motivation: settings.motivation.trim() || null,
      additional_instructions: settings.instructions.trim() || null,
      letter_id: letter?.id ?? null,
    };
    if (!job) {
      return {
        ...payload,
        job_title: manual.title.trim(),
        company_name: manual.company.trim() || null,
        job_context: manual.context.trim() || null,
      };
    }
    if (job.kind === "offer") return { ...payload, job_offer_id: job.offerId };
    return {
      ...payload,
      job_offer_id: job.offerId,
      job_url: job.sourceUrl,
      job_title: job.title,
      company_name: job.company,
    };
  }, [cvId, settings, letter, job, manual]);

  function validateJobStep(): boolean {
    const errors: Record<string, string> = {};
    if (cvId === null) errors.cv = "Choisissez le CV à utiliser.";
    if (!job && manual.title.trim().length < 2) errors.title = "Indiquez le poste visé.";
    setStepErrors(errors);
    return Object.keys(errors).length === 0;
  }

  function goTo(target: number) {
    if (target <= furthest) setStep(target);
  }

  function advance(target: number) {
    setFurthest((current) => Math.max(current, target));
    setStep(target);
  }

  async function generate(origin: "step" | "editor") {
    if (generatingRef.current) return;
    const payload = buildPayload();
    if (payload === null) {
      setStepErrors({ cv: "Choisissez le CV à utiliser." });
      setStep(STEP_JOB);
      return;
    }
    generatingRef.current = true;
    setIsGenerating(true);
    setGenerateError(null);
    if (origin === "editor") setBusy("regenerate");
    try {
      const response = await coverLettersService.generate(payload);
      setLetter(response.letter);
      setDraft(contentOf(response.letter));
      setQuota(response.quota);
      setUndoBody(null);
      setDraftErrors({});
      setRefineTone(response.letter.tone);
      showToast("Votre lettre de motivation est prête.", "success");
      advance(STEP_EDIT);
    } catch (error) {
      const message = genericErrorMessage(error);
      if (error instanceof ApiError && error.status === 429) setQuota((current) => current && { ...current, remaining: 0 });
      if (origin === "step") setGenerateError(message);
      else showToast(message, "error");
    } finally {
      generatingRef.current = false;
      setIsGenerating(false);
      if (origin === "editor") setBusy(null);
    }
  }

  function requestRegenerate() {
    if (isDirty) setConfirmRegenerate(true);
    else void generate("editor");
  }

  async function refine(action: RefineAction) {
    if (busyRef.current || letter === null) return;
    if (!draft.body.trim()) {
      setDraftErrors({ body: "Écrivez ou générez d’abord le corps de la lettre." });
      return;
    }
    busyRef.current = true;
    setBusy(action);
    const previousBody = draft.body;
    try {
      const result = await coverLettersService.refine(letter.id, {
        action,
        tone: action === "change_tone" ? refineTone : undefined,
        body: previousBody,
      });
      setDraft((current) => ({ ...current, body: result.body }));
      setUndoBody(previousBody);
      setDraftErrors({});
      showToast("Le texte a été mis à jour. Vous pouvez annuler cette retouche.", "success");
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
    } finally {
      busyRef.current = false;
      setBusy(null);
    }
  }

  function undoRefine() {
    if (undoBody === null) return;
    setDraft((current) => ({ ...current, body: undoBody }));
    setUndoBody(null);
  }

  /** Enregistre la version affichee ; false si invalide ou en echec (l'erreur est deja signalee). */
  async function persist(): Promise<boolean> {
    if (letter === null) return false;
    const errors = validateDraft(draft);
    setDraftErrors(errors);
    if (Object.keys(errors).length > 0) return false;
    try {
      const saved = await coverLettersService.update(letter.id, draft);
      setLetter(saved);
      setDraft(contentOf(saved));
      setUndoBody(null);
      return true;
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
      return false;
    }
  }

  async function save() {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy("save");
    try {
      if (await persist()) showToast("Lettre enregistrée.", "success");
    } finally {
      busyRef.current = false;
      setBusy(null);
    }
  }

  async function copyLetter() {
    if (letter === null) return;
    setIsCopying(true);
    try {
      await navigator.clipboard.writeText(letterToPlainText({ ...letter, ...draft }));
      showToast("Lettre copiée dans le presse-papiers.", "success");
    } catch {
      showToast("Copie impossible : sélectionnez le texte et copiez-le manuellement.", "error");
    } finally {
      setIsCopying(false);
    }
  }

  async function goToExport() {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy("save");
    try {
      if (isDirty && !(await persist())) return;
      advance(STEP_EXPORT);
    } finally {
      busyRef.current = false;
      setBusy(null);
    }
  }

  async function exportAs(format: LetterExportFormat) {
    if (exportingRef.current || letter === null) return;
    exportingRef.current = true;
    setExporting(format);
    try {
      // Le fichier est produit depuis la version ENREGISTREE : toute modification en attente est d'abord sauvegardee.
      if (isDirty && !(await persist())) return;
      const { blob, filename } = await coverLettersService.export(letter.id, format);
      saveBlob(blob, filename);
      showToast(`${filename} téléchargé.`, "success");
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
    } finally {
      exportingRef.current = false;
      setExporting(null);
    }
  }

  return (
    <div className={styles.wizard}>
      <Stepper steps={STEPS} current={step} furthest={furthest} disabled={isGenerating} onSelect={goTo} />

      {step === STEP_JOB ? (
        <JobStep
          cvs={cvs}
          cvError={cvError}
          cvId={cvId}
          onCvChange={setCvId}
          job={job}
          isJobLoading={isJobLoading}
          jobNotice={jobNotice}
          manual={manual}
          onManualChange={setManual}
          errors={stepErrors}
          onNext={() => validateJobStep() && advance(STEP_CUSTOMIZE)}
        />
      ) : null}

      {step === STEP_CUSTOMIZE ? (
        <CustomizeStep
          settings={settings}
          onChange={setSettings}
          onBack={() => setStep(STEP_JOB)}
          onNext={() => advance(STEP_GENERATE)}
        />
      ) : null}

      {step === STEP_GENERATE ? (
        <GenerateStep
          jobTitle={jobTitle}
          company={company}
          cvName={cvName}
          settings={settings}
          isGenerating={isGenerating}
          hasLetter={letter !== null}
          error={generateError}
          quota={quota}
          onBack={() => setStep(STEP_CUSTOMIZE)}
          onGenerate={() => (isDirty ? setConfirmRegenerate(true) : void generate("step"))}
        />
      ) : null}

      {step === STEP_EDIT && letter ? (
        <LetterEditor
          draft={draft}
          onDraftChange={setDraft}
          isDirty={isDirty}
          busy={busy}
          tone={refineTone}
          onToneChange={setRefineTone}
          canUndo={undoBody !== null}
          errors={draftErrors}
          onRefine={(action) => void refine(action)}
          onUndo={undoRefine}
          onRegenerate={requestRegenerate}
          onCopy={() => void copyLetter()}
          onSave={() => void save()}
          onBack={() => setStep(STEP_GENERATE)}
          onNext={() => void goToExport()}
        />
      ) : null}

      {step === STEP_EXPORT && letter ? (
        <ExportStep
          letter={letter}
          content={draft}
          exporting={exporting}
          isCopying={isCopying}
          onExport={(format) => void exportAs(format)}
          onCopy={() => void copyLetter()}
          onBack={() => setStep(STEP_EDIT)}
        />
      ) : null}

      {step >= STEP_EDIT && !letter ? <Alert variant="error">La lettre est introuvable. Relancez la génération.</Alert> : null}

      <Modal
        isOpen={confirmRegenerate}
        onClose={() => setConfirmRegenerate(false)}
        title="Remplacer vos modifications ?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirmRegenerate(false)}>
              Annuler
            </Button>
            <Button
              onClick={() => {
                setConfirmRegenerate(false);
                void generate(step === STEP_GENERATE ? "step" : "editor");
              }}
            >
              Régénérer quand même
            </Button>
          </>
        }
      >
        <p>
          Vous avez modifié la lettre à la main. Une régénération remplacera votre texte par une nouvelle version et
          consommera un essai de génération.
        </p>
      </Modal>
    </div>
  );
}
