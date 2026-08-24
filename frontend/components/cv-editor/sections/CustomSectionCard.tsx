"use client";

import { useEffect, useState } from "react";
import { Checkbox } from "@/components/ui/Checkbox";
import { Input } from "@/components/ui/Input";
import type { CvCustomSection, CvCustomSectionEntry } from "@/types/cv";
import type { DragHandleProps } from "../dnd/SortableItem";
import { SortableList } from "../dnd/SortableList";
import { SortableItem } from "../dnd/SortableItem";
import { RepeatableItemCard } from "../RepeatableItemCard";
import { TagListField } from "../fields/TagListField";
import { CUSTOM_SECTION_KIND_LABELS, isTagOnlyKind } from "./customSectionKinds";
import { createEmptyCustomSectionEntry, duplicateWithNewId } from "./factories";
import { CustomSectionEntryForm } from "./CustomSectionEntryForm";
import styles from "./CustomSectionCard.module.css";

interface CustomSectionCardProps {
  section: CvCustomSection;
  dragHandle: DragHandleProps;
  onCommit: (section: CvCustomSection) => void;
  onDuplicate: () => void;
  onRemove: () => void;
}

export function CustomSectionCard({ section, dragHandle, onCommit, onDuplicate, onRemove }: CustomSectionCardProps) {
  const [title, setTitle] = useState(section.title);
  useEffect(() => setTitle(section.title), [section.title]);

  const entries = section.entries;

  function commitEntries(nextEntries: CvCustomSectionEntry[]) {
    onCommit({ ...section, entries: nextEntries });
  }

  function addEntry() {
    commitEntries([...entries, createEmptyCustomSectionEntry()]);
  }

  function commitEntry(updated: CvCustomSectionEntry) {
    commitEntries(entries.map((entry) => (entry.client_id === updated.client_id ? updated : entry)));
  }

  function duplicateEntry(entry: CvCustomSectionEntry) {
    const index = entries.findIndex((current) => current.client_id === entry.client_id);
    const clone = duplicateWithNewId(entry);
    const next = [...entries];
    next.splice(index + 1, 0, clone);
    commitEntries(next);
  }

  function removeEntry(entry: CvCustomSectionEntry) {
    commitEntries(entries.filter((current) => current.client_id !== entry.client_id));
  }

  const tagOnly = isTagOnlyKind(section.kind);

  return (
    <div className={styles.card}>
      <div className={styles.header}>
        <button
          type="button"
          className={styles.dragHandle}
          aria-label="Réorganiser la section (maintenir puis utiliser les flèches)"
          {...dragHandle.attributes}
          {...dragHandle.listeners}
        >
          ⠿
        </button>
        <Input
          value={title}
          aria-label="Titre de la section"
          className={styles.titleInput}
          onChange={(event) => setTitle(event.target.value)}
          onBlur={() => title.trim() && onCommit({ ...section, title: title.trim() })}
        />
        <span className={styles.kindBadge}>{CUSTOM_SECTION_KIND_LABELS[section.kind]}</span>
        <div className={styles.actions}>
          <button type="button" className={styles.actionButton} onClick={onDuplicate}>
            Dupliquer
          </button>
          <button type="button" className={[styles.actionButton, styles.danger].join(" ")} onClick={onRemove}>
            Supprimer
          </button>
        </div>
      </div>

      <div className={styles.body}>
        <Checkbox
          id={`custom-visible-${section.client_id}`}
          label="Visible sur le CV"
          checked={section.is_visible}
          onChange={(event) => onCommit({ ...section, is_visible: event.target.checked })}
        />

        {tagOnly ? (
          <TagListField
            id={`custom-tags-${section.client_id}`}
            label="Éléments"
            values={entries.map((entry) => entry.title ?? "").filter(Boolean)}
            onChange={(values) =>
              commitEntries(values.map((value) => ({ ...createEmptyCustomSectionEntry(), title: value })))
            }
            placeholder="Ajouter un élément et appuyer sur Entrée"
          />
        ) : entries.length === 0 ? (
          <p className={styles.emptyHint}>Aucun élément pour l&rsquo;instant.</p>
        ) : (
          <SortableList items={entries} onReorder={commitEntries}>
            {(entry) => (
              <SortableItem key={entry.client_id} id={entry.client_id}>
                {(entryHandle) => (
                  <RepeatableItemCard
                    dragHandle={entryHandle}
                    title={entry.title || "Nouvel élément"}
                    onDuplicate={() => duplicateEntry(entry)}
                    onRemove={() => removeEntry(entry)}
                  >
                    <CustomSectionEntryForm item={entry} onCommit={commitEntry} />
                  </RepeatableItemCard>
                )}
              </SortableItem>
            )}
          </SortableList>
        )}

        {!tagOnly ? (
          <button type="button" className={styles.addEntry} onClick={addEntry}>
            + Ajouter un élément
          </button>
        ) : null}
      </div>
    </div>
  );
}
