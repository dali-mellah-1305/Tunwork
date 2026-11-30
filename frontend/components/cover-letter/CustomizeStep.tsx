import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Select } from "@/components/ui/Select";
import { Textarea } from "@/components/ui/Textarea";
import {
  LETTER_LIMITS,
  type LetterLanguage,
  type LetterLength,
  type LetterTone,
  type LetterType,
} from "@/types/coverLetter";
import {
  LETTER_LANGUAGE_OPTIONS,
  LETTER_LENGTH_OPTIONS,
  LETTER_TONE_OPTIONS,
  LETTER_TYPE_OPTIONS,
} from "@/utils/coverLetter";
import { ChoiceGroup } from "./ChoiceGroup";
import styles from "./CoverLetter.module.css";

export interface LetterSettings {
  letterType: LetterType;
  tone: LetterTone;
  language: LetterLanguage;
  length: LetterLength;
  motivation: string;
  instructions: string;
}

interface CustomizeStepProps {
  settings: LetterSettings;
  onChange: (settings: LetterSettings) => void;
  onBack: () => void;
  onNext: () => void;
}

export function CustomizeStep({ settings, onChange, onBack, onNext }: CustomizeStepProps) {
  return (
    <section className={styles.card} aria-labelledby="letter-step-customize">
      <h2 id="letter-step-customize" className={styles.cardTitle}>
        Personnalisation
      </h2>
      <p className={styles.cardIntro}>Choisissez le style de la lettre et dites ce qui vous motive.</p>

      <div className={styles.fieldGrid}>
        <FormField label="Type de lettre" htmlFor="letter-type">
          <Select
            id="letter-type"
            value={settings.letterType}
            onChange={(event) => onChange({ ...settings, letterType: event.target.value as LetterType })}
          >
            {LETTER_TYPE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </FormField>
        <ChoiceGroup
          legend="Langue de rédaction"
          options={LETTER_LANGUAGE_OPTIONS}
          value={settings.language}
          onChange={(language) => onChange({ ...settings, language })}
        />
        <div className={styles.fieldFull}>
          <ChoiceGroup
            legend="Ton"
            options={LETTER_TONE_OPTIONS}
            value={settings.tone}
            onChange={(tone) => onChange({ ...settings, tone })}
          />
        </div>
        <div className={styles.fieldFull}>
          <ChoiceGroup
            legend="Longueur"
            options={LETTER_LENGTH_OPTIONS}
            value={settings.length}
            onChange={(length) => onChange({ ...settings, length })}
          />
        </div>
        <div className={styles.fieldFull}>
          <FormField
            label="Vos motivations (facultatif)"
            htmlFor="letter-motivation"
            hint="Pourquoi ce poste, pourquoi cette entreprise ? L’IA ne retiendra que ce que vous écrivez ici."
          >
            <Textarea
              id="letter-motivation"
              rows={4}
              value={settings.motivation}
              maxLength={LETTER_LIMITS.freeText}
              onChange={(event) => onChange({ ...settings, motivation: event.target.value })}
            />
          </FormField>
          <span className={styles.counter}>
            {settings.motivation.length} / {LETTER_LIMITS.freeText}
          </span>
        </div>
        <div className={styles.fieldFull}>
          <FormField
            label="Informations complémentaires ou consignes (facultatif)"
            htmlFor="letter-instructions"
            hint="Ex. : mentionner ma disponibilité immédiate, insister sur mon projet de fin d’études."
          >
            <Textarea
              id="letter-instructions"
              rows={3}
              value={settings.instructions}
              maxLength={LETTER_LIMITS.freeText}
              onChange={(event) => onChange({ ...settings, instructions: event.target.value })}
            />
          </FormField>
          <span className={styles.counter}>
            {settings.instructions.length} / {LETTER_LIMITS.freeText}
          </span>
        </div>
      </div>

      <div className={styles.actions}>
        <Button variant="secondary" onClick={onBack}>
          Retour
        </Button>
        <Button onClick={onNext}>Continuer</Button>
      </div>
    </section>
  );
}
