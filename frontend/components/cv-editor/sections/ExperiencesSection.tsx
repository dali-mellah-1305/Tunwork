"use client";

import { EmptyState } from "@/components/dashboard/EmptyState";
import { useCvEditor } from "@/hooks/useCvEditor";
import type { CvExperience } from "@/types/cv";
import { SectionHeader } from "../SectionHeader";
import { RepeatableItemCard } from "../RepeatableItemCard";
import { SortableList } from "../dnd/SortableList";
import { SortableItem } from "../dnd/SortableItem";
import { createEmptyExperience, duplicateWithNewId } from "./factories";
import { ExperienceItemForm } from "./ExperienceItemForm";

export function ExperiencesSection() {
  const { cv, updateExperiences } = useCvEditor();
  if (!cv) return null;

  const items = cv.experiences;

  function addItem() {
    updateExperiences([...items, createEmptyExperience()]);
  }

  function commitItem(updated: CvExperience) {
    updateExperiences(items.map((item) => (item.client_id === updated.client_id ? updated : item)));
  }

  function duplicateItem(item: CvExperience) {
    const index = items.findIndex((current) => current.client_id === item.client_id);
    const clone = duplicateWithNewId(item);
    const next = [...items];
    next.splice(index + 1, 0, clone);
    updateExperiences(next);
  }

  function removeItem(item: CvExperience) {
    updateExperiences(items.filter((current) => current.client_id !== item.client_id));
  }

  return (
    <div>
      <SectionHeader
        title="Expériences professionnelles"
        description="Ajoutez vos expériences, de la plus récente à la plus ancienne."
        onAdd={addItem}
        addLabel="+ Ajouter une expérience"
      />

      {items.length === 0 ? (
        <EmptyState
          title="Aucune expérience pour l'instant"
          description="Ajoutez votre première expérience professionnelle pour commencer."
        />
      ) : (
        <SortableList items={items} onReorder={updateExperiences}>
          {(item) => (
            <SortableItem key={item.client_id} id={item.client_id}>
              {(dragHandle) => (
                <RepeatableItemCard
                  dragHandle={dragHandle}
                  title={item.job_title || "Nouvelle expérience"}
                  onDuplicate={() => duplicateItem(item)}
                  onRemove={() => removeItem(item)}
                >
                  <ExperienceItemForm item={item} onCommit={commitItem} />
                </RepeatableItemCard>
              )}
            </SortableItem>
          )}
        </SortableList>
      )}
    </div>
  );
}
