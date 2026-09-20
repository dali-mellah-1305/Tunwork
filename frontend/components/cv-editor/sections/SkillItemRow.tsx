"use client";

import { useEffect, useState } from "react";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { CvSkill } from "@/types/cv";
import type { DragHandleProps } from "../dnd/SortableItem";
import { SKILL_SUGGESTIONS } from "./skillSuggestions";
import styles from "./SkillItemRow.module.css";

const CATEGORIES: { value: CvSkill["category"]; label: string }[] = [
  { value: "technique", label: "Technique" },
  { value: "metier", label: "Métier" },
  { value: "management", label: "Management" },
  { value: "outils", label: "Outils" },
  { value: "soft_skills", label: "Soft skills" },
  { value: "langage", label: "Langage" },
  { value: "framework", label: "Framework" },
  { value: "bibliotheque", label: "Bibliothèque" },
  { value: "base_de_donnees", label: "Base de données" },
  { value: "cloud", label: "Cloud" },
  { value: "devops", label: "DevOps" },
  { value: "outil", label: "Outil" },
  { value: "methodologie", label: "Méthodologie" },
  { value: "systeme", label: "Système" },
  { value: "fonctionnel", label: "Fonctionnel" },
  { value: "soft_skill", label: "Savoir-être" },
  { value: "autre", label: "Autre" },
];

const LEVELS: { value: string; label: string }[] = [
  { value: "", label: "Niveau —" },
  { value: "debutant", label: "Débutant" },
  { value: "intermediaire", label: "Intermédiaire" },
  { value: "avance", label: "Avancé" },
  { value: "expert", label: "Expert" },
];

interface SkillItemRowProps {
  item: CvSkill;
  dragHandle: DragHandleProps;
  onCommit: (item: CvSkill) => void;
  onRemove: () => void;
}

export function SkillItemRow({ item, dragHandle, onCommit, onRemove }: SkillItemRowProps) {
  const [local, setLocal] = useState(item);
  useEffect(() => setLocal(item), [item]);

  function commitNow<K extends keyof CvSkill>(key: K, value: CvSkill[K]) {
    const next = { ...local, [key]: value, ...(key === "category" ? { category_label: null } : {}) };
    setLocal(next);
    onCommit(next);
  }

  return (
    <div className={styles.row}>
      <button
        type="button"
        className={styles.dragHandle}
        aria-label="Réorganiser (maintenir puis utiliser les flèches)"
        {...dragHandle.attributes}
        {...dragHandle.listeners}
      >
        ⠿
      </button>

      <Input
        list="skill-suggestions"
        aria-label="Compétence"
        placeholder="Ex. Python"
        value={local.name}
        className={styles.name}
        onChange={(event) => setLocal((current) => ({ ...current, name: event.target.value }))}
        onBlur={() => onCommit(local)}
      />
      <datalist id="skill-suggestions">
        {SKILL_SUGGESTIONS.map((suggestion) => (
          <option key={suggestion} value={suggestion} />
        ))}
      </datalist>

      {local.category_label != null && <Input aria-label="Groupe de compétences" value={local.category_label}
        maxLength={100} onChange={(event) => setLocal((current) => ({ ...current, category_label: event.target.value }))}
        onBlur={() => onCommit(local)} />}
      <Select
        aria-label="Catégorie"
        value={local.category}
        className={styles.category}
        onChange={(event) => commitNow("category", event.target.value as CvSkill["category"])}
      >
        {CATEGORIES.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </Select>

      <Select
        aria-label="Niveau"
        value={local.level ?? ""}
        className={styles.level}
        onChange={(event) => commitNow("level", (event.target.value || null) as CvSkill["level"])}
      >
        {LEVELS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </Select>

      <Input
        type="number"
        min={0}
        max={60}
        aria-label="Années d'expérience"
        placeholder="Ans"
        value={local.years_experience ?? ""}
        className={styles.years}
        onChange={(event) =>
          setLocal((current) => ({
            ...current,
            years_experience: event.target.value === "" ? null : Number(event.target.value),
          }))
        }
        onBlur={() => onCommit(local)}
      />

      <button type="button" className={styles.remove} onClick={onRemove} aria-label={`Retirer ${item.name || "cette compétence"}`}>
        ✕
      </button>
    </div>
  );
}
