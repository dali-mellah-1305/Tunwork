"use client";

import { useEffect, useState } from "react";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { CvLanguage } from "@/types/cv";
import type { DragHandleProps } from "../dnd/SortableItem";
import styles from "./SkillItemRow.module.css";

const DESCRIPTIVE_LEVELS = [
  { value: "debutant", label: "Débutant" },
  { value: "intermediaire", label: "Intermédiaire" },
  { value: "professionnel", label: "Professionnel" },
  { value: "courant", label: "Courant" },
  { value: "bilingue", label: "Bilingue" },
  { value: "maternelle", label: "Langue maternelle" },
];

const CECRL_LEVELS = [
  { value: "A1", label: "A1" },
  { value: "A2", label: "A2" },
  { value: "B1", label: "B1" },
  { value: "B2", label: "B2" },
  { value: "C1", label: "C1" },
  { value: "C2", label: "C2" },
];

interface LanguageItemRowProps {
  item: CvLanguage;
  dragHandle: DragHandleProps;
  onCommit: (item: CvLanguage) => void;
  onRemove: () => void;
}

export function LanguageItemRow({ item, dragHandle, onCommit, onRemove }: LanguageItemRowProps) {
  const [local, setLocal] = useState(item);
  useEffect(() => setLocal(item), [item]);

  const levelOptions = local.level_scale === "cecrl" ? CECRL_LEVELS : DESCRIPTIVE_LEVELS;

  function commitNow<K extends keyof CvLanguage>(key: K, value: CvLanguage[K]) {
    const next = { ...local, [key]: value };
    setLocal(next);
    onCommit(next);
  }

  function handleScaleChange(scale: CvLanguage["level_scale"]) {
    // Changer d'echelle ne doit pas inventer un niveau. L'utilisateur le
    // choisit explicitement ensuite s'il le connait.
    const next = { ...local, level_scale: scale, level: null };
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
        aria-label="Langue"
        placeholder="Ex. Anglais"
        value={local.name}
        className={styles.name}
        onChange={(event) => setLocal((current) => ({ ...current, name: event.target.value }))}
        onBlur={() => onCommit(local)}
      />

      <Select
        aria-label="Échelle de niveau"
        value={local.level_scale}
        className={styles.category}
        onChange={(event) => handleScaleChange(event.target.value as CvLanguage["level_scale"])}
      >
        <option value="descriptive">Niveau courant</option>
        <option value="cecrl">Échelle CECRL</option>
      </Select>

      <Select
        aria-label="Niveau"
        value={local.level ?? ""}
        className={styles.level}
        onChange={(event) => commitNow("level", (event.target.value || null) as CvLanguage["level"])}
      >
        <option value="">Non renseigné</option>
        {levelOptions.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </Select>

      <button type="button" className={styles.remove} onClick={onRemove} aria-label={`Retirer ${item.name || "cette langue"}`}>
        ✕
      </button>
    </div>
  );
}
