"use client";

import { EmptyState } from "@/components/dashboard/EmptyState";
import { Badge } from "@/components/ui/Badge";
import { useCvEditor } from "@/hooks/useCvEditor";
import type { CvEducation } from "@/types/cv";
import { SectionHeader } from "../SectionHeader";
import { RepeatableItemCard } from "../RepeatableItemCard";
import { SortableList } from "../dnd/SortableList";
import { SortableItem } from "../dnd/SortableItem";
import { createEmptyEducation, duplicateWithNewId } from "./factories";
import { EducationItemForm } from "./EducationItemForm";

export function EducationSection() {
  const { cv, updateEducation, importFieldWarnings } = useCvEditor();
  if (!cv) return null;

  const items = cv.education_entries;

  function addItem() {
    updateEducation([...items, createEmptyEducation()]);
  }

  function commitItem(updated: CvEducation) {
    updateEducation(items.map((item) => (item.client_id === updated.client_id ? updated : item)));
  }

  function duplicateItem(item: CvEducation) {
    const index = items.findIndex((current) => current.client_id === item.client_id);
    const clone = duplicateWithNewId(item);
    const next = [...items];
    next.splice(index + 1, 0, clone);
    updateEducation(next);
  }

  function removeItem(item: CvEducation) {
    updateEducation(items.filter((current) => current.client_id !== item.client_id));
  }

  return (
    <div>
      <SectionHeader
        title="Formation"
        description="Ajoutez vos diplômes et formations, de la plus récente à la plus ancienne."
        onAdd={addItem}
        addLabel="+ Ajouter une formation"
      />

      {items.length === 0 ? (
        <EmptyState title="Aucune formation pour l'instant" description="Ajoutez votre premier diplôme ou formation." />
      ) : (
        <SortableList items={items} onReorder={updateEducation}>
          {(item) => (
            <SortableItem key={item.client_id} id={item.client_id}>
              {(dragHandle) => (
                <RepeatableItemCard
                  dragHandle={dragHandle}
                  title={item.degree || "Nouvelle formation"}
                  badges={
                    importFieldWarnings?.education.includes(item.client_id) ? (
                      <Badge tone="warning">⚠ À vérifier</Badge>
                    ) : undefined
                  }
                  onDuplicate={() => duplicateItem(item)}
                  onRemove={() => removeItem(item)}
                >
                  <EducationItemForm item={item} onCommit={commitItem} />
                </RepeatableItemCard>
              )}
            </SortableItem>
          )}
        </SortableList>
      )}
    </div>
  );
}
