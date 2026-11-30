import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Textarea } from "@/components/ui/Textarea";
import {
  LETTER_LIMITS,
  type LetterContentPayload,
  type LetterTone,
  type RefineAction,
} from "@/types/coverLetter";
import { LETTER_TONE_OPTIONS, wordCount } from "@/utils/coverLetter";
import styles from "./CoverLetter.module.css";

/** Action en cours dans l'editeur (une seule a la fois : tous les boutons sont desactives pendant ce temps). */
export type EditorBusyAction = RefineAction | "regenerate" | "save" | "copy" | null;

interface LetterEditorProps {
  draft: LetterContentPayload;
  onDraftChange: (draft: LetterContentPayload) => void;
  isDirty: boolean;
  busy: EditorBusyAction;
  tone: LetterTone;
  onToneChange: (tone: LetterTone) => void;
  canUndo: boolean;
  errors: Partial<Record<keyof LetterContentPayload, string>>;
  onRefine: (action: RefineAction) => void;
  onUndo: () => void;
  onRegenerate: () => void;
  onCopy: () => void;
  onSave: () => void;
  onBack: () => void;
  onNext: () => void;
}

export function LetterEditor({
  draft,
  onDraftChange,
  isDirty,
  busy,
  tone,
  onToneChange,
  canUndo,
  errors,
  onRefine,
  onUndo,
  onRegenerate,
  onCopy,
  onSave,
  onBack,
  onNext,
}: LetterEditorProps) {
  const isBusy = busy !== null;
  const words = wordCount(draft.body);

  return (
    <section className={styles.card} aria-labelledby="letter-step-editor" aria-busy={isBusy}>
      <h2 id="letter-step-editor" className={styles.cardTitle}>
        Prévisualisation et modification
      </h2>
      <p className={styles.cardIntro}>
        Relisez la lettre et corrigez-la librement : c&rsquo;est cette version qui sera exportée.
      </p>

      <div className={styles.toolbar} role="group" aria-label="Retouches avec l’IA">
        <Button small variant="secondary" onClick={() => onRefine("improve")} isLoading={busy === "improve"} disabled={isBusy}>
          Améliorer
        </Button>
        <Button small variant="secondary" onClick={() => onRefine("shorten")} isLoading={busy === "shorten"} disabled={isBusy}>
          Raccourcir
        </Button>
        <Button small variant="secondary" onClick={() => onRefine("expand")} isLoading={busy === "expand"} disabled={isBusy}>
          Développer
        </Button>
        <span className={styles.toneControl}>
          <label htmlFor="letter-refine-tone" className={styles.srOnly}>
            Ton à appliquer
          </label>
          <Select
            id="letter-refine-tone"
            className={styles.toneSelect}
            value={tone}
            disabled={isBusy}
            onChange={(event) => onToneChange(event.target.value as LetterTone)}
          >
            {LETTER_TONE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
          <Button
            small
            variant="secondary"
            onClick={() => onRefine("change_tone")}
            isLoading={busy === "change_tone"}
            disabled={isBusy}
          >
            Changer le ton
          </Button>
        </span>
        {canUndo ? (
          <Button small variant="ghost" onClick={onUndo} disabled={isBusy}>
            Annuler la dernière retouche
          </Button>
        ) : null}
      </div>

      <div className={styles.editorGrid}>
        <FormField label="Objet" htmlFor="letter-subject" error={errors.subject}>
          <Input
            id="letter-subject"
            readOnly={isBusy}
            value={draft.subject}
            maxLength={LETTER_LIMITS.subject}
            invalid={Boolean(errors.subject)}
            onChange={(event) => onDraftChange({ ...draft, subject: event.target.value })}
          />
        </FormField>
        <FormField label="Formule d’appel" htmlFor="letter-salutation" error={errors.salutation}>
          <Input
            id="letter-salutation"
            readOnly={isBusy}
            value={draft.salutation}
            maxLength={LETTER_LIMITS.salutation}
            invalid={Boolean(errors.salutation)}
            onChange={(event) => onDraftChange({ ...draft, salutation: event.target.value })}
          />
        </FormField>
        <FormField
          label="Corps de la lettre"
          htmlFor="letter-body"
          error={errors.body}
          hint="Séparez les paragraphes par une ligne vide."
        >
          <Textarea
            id="letter-body"
            readOnly={isBusy}
            className={styles.bodyArea}
            rows={16}
            value={draft.body}
            maxLength={LETTER_LIMITS.body}
            invalid={Boolean(errors.body)}
            onChange={(event) => onDraftChange({ ...draft, body: event.target.value })}
          />
        </FormField>
        <FormField label="Formule de politesse" htmlFor="letter-closing" error={errors.closing}>
          <Textarea
            id="letter-closing"
            readOnly={isBusy}
            rows={2}
            value={draft.closing}
            maxLength={LETTER_LIMITS.closing}
            invalid={Boolean(errors.closing)}
            onChange={(event) => onDraftChange({ ...draft, closing: event.target.value })}
          />
        </FormField>
        <div className={styles.editorMeta}>
          <span>{words} mots</span>
          <span role="status" aria-live="polite" className={isDirty ? styles.dirty : undefined}>
            {isDirty ? "Modifications non enregistrées" : "Version enregistrée"}
          </span>
        </div>
      </div>

      <div className={styles.actions}>
        <div className={styles.actionsGroup}>
          <Button variant="secondary" onClick={onBack} disabled={isBusy}>
            Retour
          </Button>
          <Button variant="secondary" onClick={onRegenerate} isLoading={busy === "regenerate"} disabled={isBusy}>
            Régénérer
          </Button>
          <Button variant="secondary" onClick={onCopy} disabled={isBusy}>
            Copier
          </Button>
          <Button variant="secondary" onClick={onSave} isLoading={busy === "save"} disabled={isBusy || !isDirty}>
            Enregistrer
          </Button>
        </div>
        <Button onClick={onNext} disabled={isBusy}>
          Continuer vers l&rsquo;export
        </Button>
      </div>
    </section>
  );
}
