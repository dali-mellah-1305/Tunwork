"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { useCvEditor } from "@/hooks/useCvEditor";
import { isValidEmail } from "@/utils/validation";
import { isValidOptionalUrl } from "@/utils/cvValidation";
import type { PersonalStepErrors } from "@/utils/cvStepValidation";
import type { OtherLink } from "@/types/cv";
import { DebouncedTextField } from "../fields/DebouncedTextField";
import { PhotoUploadField } from "./PhotoUploadField";
import styles from "./PersonalInfoSection.module.css";

const OPTIONAL_FIELDS: { key: string; label: string }[] = [
  { key: "birth_date", label: "Date de naissance" },
  { key: "age", label: "Âge" },
  { key: "driving_license", label: "Permis de conduire" },
  { key: "nationality", label: "Nationalité" },
];

interface PersonalInfoSectionProps {
  /**
   * Erreurs "champ requis pour avancer" declenchees par le wizard (bouton
   * Suivant), en plus des verifications de format deja faites localement
   * ci-dessous. Absent (ou vide) hors du parcours guide, ex. acces direct
   * via ?section=personal - le comportement reste alors identique a avant.
   */
  errors?: PersonalStepErrors;
}

const IMPORT_WARNING_HINT = "⚠ Extrait automatiquement de votre CV importé — vérifiez cette valeur.";

export function PersonalInfoSection({ errors }: PersonalInfoSectionProps = {}) {
  const { cv, updateCore, setPhotoUrl, importFieldWarnings } = useCvEditor();
  const [newLink, setNewLink] = useState({ label: "", url: "" });

  if (!cv) return null;

  const visibleOptional = cv.visible_optional_fields ?? [];

  function importHint(field: string): string | undefined {
    return importFieldWarnings?.personal.includes(field) ? IMPORT_WARNING_HINT : undefined;
  }

  function showOptionalField(key: string) {
    updateCore({ visible_optional_fields: [...visibleOptional, key] });
  }

  function hideOptionalField(key: string) {
    updateCore({ visible_optional_fields: visibleOptional.filter((field) => field !== key) });
  }

  function updateLinks(links: OtherLink[]) {
    updateCore({ other_links: links });
  }

  function addLink() {
    if (!newLink.label.trim() || !isValidOptionalUrl(newLink.url) || !newLink.url.trim()) return;
    updateLinks([...cv!.other_links, { label: newLink.label.trim(), url: newLink.url.trim() }]);
    setNewLink({ label: "", url: "" });
  }

  function removeLink(index: number) {
    updateLinks(cv!.other_links.filter((_, i) => i !== index));
  }

  return (
    <div className={styles.root}>
      <h2 className={styles.title}>Informations personnelles</h2>

      <PhotoUploadField cvId={cv.id} photoUrl={cv.photo_url ?? null} onChange={setPhotoUrl} />

      <div className={styles.grid}>
        <DebouncedTextField
          id="pi-first-name"
          label="Prénom"
          value={cv.first_name ?? ""}
          error={errors?.first_name}
          hint={importHint("first_name")}
          onCommit={(value) => updateCore({ first_name: value || null })}
        />
        <DebouncedTextField
          id="pi-last-name"
          label="Nom"
          value={cv.last_name ?? ""}
          error={errors?.last_name}
          hint={importHint("last_name")}
          onCommit={(value) => updateCore({ last_name: value || null })}
        />
        <div className={styles.spanTwo}>
          <DebouncedTextField
            id="pi-headline"
            label="Titre professionnel"
            placeholder="Ex. Développeuse Full Stack"
            value={cv.headline ?? ""}
            hint={importHint("headline")}
            onCommit={(value) => updateCore({ headline: value || null })}
          />
        </div>
        <DebouncedTextField
          id="pi-email"
          label="Email"
          type="email"
          value={cv.email ?? ""}
          error={errors?.email ?? (cv.email && !isValidEmail(cv.email) ? "Adresse email invalide." : undefined)}
          hint={importHint("email")}
          onCommit={(value) => updateCore({ email: value || null })}
        />
        <DebouncedTextField
          id="pi-phone"
          label="Téléphone"
          type="tel"
          value={cv.phone ?? ""}
          hint={importHint("phone")}
          onCommit={(value) => updateCore({ phone: value || null })}
        />
        <div className={styles.spanTwo}>
          <DebouncedTextField
            id="pi-address"
            label="Adresse"
            value={cv.address ?? ""}
            hint={importHint("address")}
            onCommit={(value) => updateCore({ address: value || null })}
          />
        </div>
        <DebouncedTextField
          id="pi-city"
          label="Ville"
          value={cv.city ?? ""}
          hint={importHint("city")}
          onCommit={(value) => updateCore({ city: value || null })}
        />
        <DebouncedTextField
          id="pi-postal-code"
          label="Code postal"
          value={cv.postal_code ?? ""}
          hint={importHint("postal_code")}
          onCommit={(value) => updateCore({ postal_code: value || null })}
        />
        <DebouncedTextField
          id="pi-country"
          label="Pays"
          value={cv.country ?? ""}
          hint={importHint("country")}
          onCommit={(value) => updateCore({ country: value || null })}
        />
        <DebouncedTextField
          id="pi-region"
          label="Région"
          value={cv.region ?? ""}
          hint={importHint("region")}
          onCommit={(value) => updateCore({ region: value || null })}
        />
      </div>

      <h3 className={styles.subtitle}>Liens</h3>
      <div className={styles.grid}>
        <DebouncedTextField
          id="pi-website"
          label="Site web"
          value={cv.website_url ?? ""}
          error={!isValidOptionalUrl(cv.website_url) ? "URL invalide (doit commencer par http:// ou https://)." : undefined}
          hint={importHint("website_url")}
          onCommit={(value) => updateCore({ website_url: value || null })}
        />
        <DebouncedTextField
          id="pi-portfolio"
          label="Portfolio"
          value={cv.portfolio_url ?? ""}
          error={!isValidOptionalUrl(cv.portfolio_url) ? "URL invalide (doit commencer par http:// ou https://)." : undefined}
          hint={importHint("portfolio_url")}
          onCommit={(value) => updateCore({ portfolio_url: value || null })}
        />
        <DebouncedTextField
          id="pi-linkedin"
          label="LinkedIn"
          value={cv.linkedin_url ?? ""}
          error={!isValidOptionalUrl(cv.linkedin_url) ? "URL invalide (doit commencer par http:// ou https://)." : undefined}
          hint={importHint("linkedin_url")}
          onCommit={(value) => updateCore({ linkedin_url: value || null })}
        />
        <DebouncedTextField
          id="pi-github"
          label="GitHub"
          value={cv.github_url ?? ""}
          error={!isValidOptionalUrl(cv.github_url) ? "URL invalide (doit commencer par http:// ou https://)." : undefined}
          hint={importHint("github_url")}
          onCommit={(value) => updateCore({ github_url: value || null })}
        />
      </div>

      <div className={styles.otherLinks}>
        {cv.other_links.map((link, index) => (
          <div key={`${link.label}-${index}`} className={styles.otherLinkRow}>
            <span className={styles.otherLinkLabel}>{link.label}</span>
            <a href={link.url} target="_blank" rel="noreferrer" className={styles.otherLinkUrl}>
              {link.url}
            </a>
            <button
              type="button"
              className={styles.removeLink}
              onClick={() => removeLink(index)}
              aria-label={`Retirer le lien ${link.label}`}
            >
              ✕
            </button>
          </div>
        ))}

        {cv.other_links.length < 10 ? (
          <div className={styles.addLinkRow}>
            <Input
              placeholder="Nom du réseau (ex. Behance)"
              value={newLink.label}
              onChange={(event) => setNewLink((current) => ({ ...current, label: event.target.value }))}
            />
            <Input
              placeholder="https://..."
              value={newLink.url}
              onChange={(event) => setNewLink((current) => ({ ...current, url: event.target.value }))}
            />
            <Button type="button" variant="secondary" small onClick={addLink}>
              + Ajouter
            </Button>
          </div>
        ) : null}
      </div>

      <h3 className={styles.subtitle}>Informations complémentaires</h3>
      <div className={styles.optionalChips}>
        {OPTIONAL_FIELDS.filter((field) => !visibleOptional.includes(field.key)).map((field) => (
          <button
            key={field.key}
            type="button"
            className={styles.optionalChip}
            onClick={() => showOptionalField(field.key)}
          >
            + {field.label}
          </button>
        ))}
      </div>

      <div className={styles.grid}>
        {visibleOptional.includes("birth_date") ? (
          <div className={styles.optionalField}>
            <FormField label="Date de naissance" htmlFor="pi-birth-date" hint={importHint("birth_date")}>
              <Input
                id="pi-birth-date"
                type="date"
                value={cv.birth_date ?? ""}
                onChange={(event) => updateCore({ birth_date: event.target.value || null })}
              />
            </FormField>
            <button type="button" className={styles.hideField} onClick={() => hideOptionalField("birth_date")}>
              Masquer ce champ
            </button>
          </div>
        ) : null}

        {visibleOptional.includes("age") ? (
          <div className={styles.optionalField}>
            <DebouncedTextField
              id="pi-age"
              label="Âge"
              type="number"
              value={cv.age == null ? "" : String(cv.age)}
              hint={importHint("age")}
              onCommit={(value) => {
                const parsed = Number(value);
                updateCore({ age: value && Number.isFinite(parsed) && parsed >= 0 && parsed <= 120 ? parsed : null });
              }}
            />
            <button type="button" className={styles.hideField} onClick={() => hideOptionalField("age")}>
              Masquer ce champ
            </button>
          </div>
        ) : null}

        {visibleOptional.includes("driving_license") ? (
          <div className={styles.optionalField}>
            <DebouncedTextField
              id="pi-driving-license"
              label="Permis de conduire"
              placeholder="Ex. Permis B"
              value={cv.driving_license ?? ""}
              hint={importHint("driving_license")}
              onCommit={(value) => updateCore({ driving_license: value || null })}
            />
            <button
              type="button"
              className={styles.hideField}
              onClick={() => hideOptionalField("driving_license")}
            >
              Masquer ce champ
            </button>
          </div>
        ) : null}

        {visibleOptional.includes("nationality") ? (
          <div className={styles.optionalField}>
            <DebouncedTextField
              id="pi-nationality"
              label="Nationalité"
              value={cv.nationality ?? ""}
              hint={importHint("nationality")}
              onCommit={(value) => updateCore({ nationality: value || null })}
            />
            <button type="button" className={styles.hideField} onClick={() => hideOptionalField("nationality")}>
              Masquer ce champ
            </button>
          </div>
        ) : null}
      </div>
    </div>
  );
}
