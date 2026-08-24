"use client";

import { EmptyState } from "@/components/dashboard/EmptyState";
import { useCvEditor } from "@/hooks/useCvEditor";
import type { CvLanguage } from "@/types/cv";
import { SectionHeader } from "../SectionHeader";
import { SortableList } from "../dnd/SortableList";
import { SortableItem } from "../dnd/SortableItem";
import { createEmptyLanguage } from "./factories";
import { LanguageItemRow } from "./LanguageItemRow";

export function LanguagesSection() {
  const { cv, updateLanguages } = useCvEditor();
  if (!cv) return null;

  const items = cv.languages;

  function addItem() {
    updateLanguages([...items, createEmptyLanguage()]);
  }

  function commitItem(updated: CvLanguage) {
    updateLanguages(items.map((item) => (item.client_id === updated.client_id ? updated : item)));
  }

  function removeItem(item: CvLanguage) {
    updateLanguages(items.filter((current) => current.client_id !== item.client_id));
  }

  return (
    <div>
      <SectionHeader
        title="Langues"
        description="Indiquez les langues parlées et leur niveau."
        onAdd={addItem}
        addLabel="+ Ajouter une langue"
      />

      {items.length === 0 ? (
        <EmptyState title="Aucune langue pour l'instant" description="Ajoutez au moins une langue parlée." />
      ) : (
        <SortableList items={items} onReorder={updateLanguages}>
          {(item) => (
            <SortableItem key={item.client_id} id={item.client_id}>
              {(dragHandle) => (
                <LanguageItemRow
                  item={item}
                  dragHandle={dragHandle}
                  onCommit={commitItem}
                  onRemove={() => removeItem(item)}
                />
              )}
            </SortableItem>
          )}
        </SortableList>
      )}
    </div>
  );
}
