"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { EmptyState } from "@/components/dashboard/EmptyState";
import { useCvEditor } from "@/hooks/useCvEditor";
import type { CvCustomSection, CustomSectionKind } from "@/types/cv";
import { SortableList } from "../dnd/SortableList";
import { SortableItem } from "../dnd/SortableItem";
import { CUSTOM_SECTION_KIND_OPTIONS, CUSTOM_SECTION_KIND_LABELS } from "./customSectionKinds";
import { createEmptyCustomSection, duplicateWithNewId } from "./factories";
import { CustomSectionCard } from "./CustomSectionCard";
import styles from "./CustomSectionsSection.module.css";

export function CustomSectionsSection() {
  const { cv, updateCustomSections } = useCvEditor();
  const [selectedKind, setSelectedKind] = useState<CustomSectionKind>("benevolat");

  if (!cv) return null;

  const items = cv.custom_sections;

  function addSection() {
    updateCustomSections([...items, createEmptyCustomSection(selectedKind, CUSTOM_SECTION_KIND_LABELS[selectedKind])]);
  }

  function commitSection(updated: CvCustomSection) {
    updateCustomSections(items.map((item) => (item.client_id === updated.client_id ? updated : item)));
  }

  function duplicateSection(item: CvCustomSection) {
    const index = items.findIndex((current) => current.client_id === item.client_id);
    const clone = duplicateWithNewId(item);
    const next = [...items];
    next.splice(index + 1, 0, clone);
    updateCustomSections(next);
  }

  function removeSection(item: CvCustomSection) {
    updateCustomSections(items.filter((current) => current.client_id !== item.client_id));
  }

  return (
    <div>
      <div className={styles.header}>
        <div>
          <h2 className={styles.title}>Autres sections</h2>
          <p className={styles.description}>
            Bénévolat, publications, prix, centres d&rsquo;intérêt, références… ou une section entièrement libre.
          </p>
        </div>
        <div className={styles.addRow}>
          <Select
            aria-label="Type de section"
            value={selectedKind}
            onChange={(event) => setSelectedKind(event.target.value as CustomSectionKind)}
            className={styles.kindSelect}
          >
            {CUSTOM_SECTION_KIND_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
          <Button type="button" variant="secondary" small onClick={addSection}>
            + Ajouter
          </Button>
        </div>
      </div>

      {items.length === 0 ? (
        <EmptyState
          title="Aucune section additionnelle"
          description="Ajoutez du bénévolat, des publications, vos centres d'intérêt ou toute autre section utile à votre candidature."
        />
      ) : (
        <SortableList items={items} onReorder={updateCustomSections}>
          {(item) => (
            <SortableItem key={item.client_id} id={item.client_id}>
              {(dragHandle) => (
                <CustomSectionCard
                  section={item}
                  dragHandle={dragHandle}
                  onCommit={commitSection}
                  onDuplicate={() => duplicateSection(item)}
                  onRemove={() => removeSection(item)}
                />
              )}
            </SortableItem>
          )}
        </SortableList>
      )}
    </div>
  );
}
