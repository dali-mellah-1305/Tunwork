"use client";

import { EmptyState } from "@/components/dashboard/EmptyState";
import { useCvEditor } from "@/hooks/useCvEditor";
import type { CvProject } from "@/types/cv";
import { SectionHeader } from "../SectionHeader";
import { RepeatableItemCard } from "../RepeatableItemCard";
import { SortableList } from "../dnd/SortableList";
import { SortableItem } from "../dnd/SortableItem";
import { createEmptyProject, duplicateWithNewId } from "./factories";
import { ProjectItemForm } from "./ProjectItemForm";

export function ProjectsSection() {
  const { cv, updateProjects } = useCvEditor();
  if (!cv) return null;

  const items = cv.projects;

  function addItem() {
    updateProjects([...items, createEmptyProject()]);
  }

  function commitItem(updated: CvProject) {
    updateProjects(items.map((item) => (item.client_id === updated.client_id ? updated : item)));
  }

  function duplicateItem(item: CvProject) {
    const index = items.findIndex((current) => current.client_id === item.client_id);
    const clone = duplicateWithNewId(item);
    const next = [...items];
    next.splice(index + 1, 0, clone);
    updateProjects(next);
  }

  function removeItem(item: CvProject) {
    updateProjects(items.filter((current) => current.client_id !== item.client_id));
  }

  return (
    <div>
      <SectionHeader
        title="Projets"
        description="Projets personnels, associatifs, freelance ou académiques pertinents pour la candidature."
        onAdd={addItem}
        addLabel="+ Ajouter un projet"
      />

      {items.length === 0 ? (
        <EmptyState title="Aucun projet pour l'instant" description="Ajoutez un projet qui illustre vos compétences." />
      ) : (
        <SortableList items={items} onReorder={updateProjects}>
          {(item) => (
            <SortableItem key={item.client_id} id={item.client_id}>
              {(dragHandle) => (
                <RepeatableItemCard
                  dragHandle={dragHandle}
                  title={item.name || "Nouveau projet"}
                  onDuplicate={() => duplicateItem(item)}
                  onRemove={() => removeItem(item)}
                >
                  <ProjectItemForm item={item} onCommit={commitItem} />
                </RepeatableItemCard>
              )}
            </SortableItem>
          )}
        </SortableList>
      )}
    </div>
  );
}
