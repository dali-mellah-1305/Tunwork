"use client";

import { EmptyState } from "@/components/dashboard/EmptyState";
import { useCvEditor } from "@/hooks/useCvEditor";
import type { CvSkill } from "@/types/cv";
import { SectionHeader } from "../SectionHeader";
import { SortableList } from "../dnd/SortableList";
import { SortableItem } from "../dnd/SortableItem";
import { createEmptySkill } from "./factories";
import { SkillItemRow } from "./SkillItemRow";

export function SkillsSection() {
  const { cv, updateSkills } = useCvEditor();
  if (!cv) return null;

  const items = cv.skills;

  function addItem() {
    updateSkills([...items, createEmptySkill()]);
  }

  function commitItem(updated: CvSkill) {
    updateSkills(items.map((item) => (item.client_id === updated.client_id ? updated : item)));
  }

  function removeItem(item: CvSkill) {
    updateSkills(items.filter((current) => current.client_id !== item.client_id));
  }

  return (
    <div>
      <SectionHeader
        title="Compétences"
        description="Techniques, métier, management, outils, soft skills — glissez pour réorganiser."
        onAdd={addItem}
        addLabel="+ Ajouter une compétence"
      />

      {items.length === 0 ? (
        <EmptyState
          title="Aucune compétence pour l'instant"
          description="Ajoutez au moins 3 compétences pour améliorer votre CV."
        />
      ) : (
        <SortableList items={items} onReorder={updateSkills}>
          {(item) => (
            <SortableItem key={item.client_id} id={item.client_id}>
              {(dragHandle) => (
                <SkillItemRow item={item} dragHandle={dragHandle} onCommit={commitItem} onRemove={() => removeItem(item)} />
              )}
            </SortableItem>
          )}
        </SortableList>
      )}
    </div>
  );
}
