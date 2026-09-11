"use client";

import { EmptyState } from "@/components/dashboard/EmptyState";
import { Badge } from "@/components/ui/Badge";
import { useCvEditor } from "@/hooks/useCvEditor";
import type { CvCertification } from "@/types/cv";
import { SectionHeader } from "../SectionHeader";
import { RepeatableItemCard } from "../RepeatableItemCard";
import { SortableList } from "../dnd/SortableList";
import { SortableItem } from "../dnd/SortableItem";
import { createEmptyCertification, duplicateWithNewId } from "./factories";
import { CertificationItemForm } from "./CertificationItemForm";

export function CertificationsSection() {
  const { cv, updateCertifications, importFieldWarnings } = useCvEditor();
  if (!cv) return null;

  const items = cv.certifications;

  function addItem() {
    updateCertifications([...items, createEmptyCertification()]);
  }

  function commitItem(updated: CvCertification) {
    updateCertifications(items.map((item) => (item.client_id === updated.client_id ? updated : item)));
  }

  function duplicateItem(item: CvCertification) {
    const index = items.findIndex((current) => current.client_id === item.client_id);
    const clone = duplicateWithNewId(item);
    const next = [...items];
    next.splice(index + 1, 0, clone);
    updateCertifications(next);
  }

  function removeItem(item: CvCertification) {
    updateCertifications(items.filter((current) => current.client_id !== item.client_id));
  }

  return (
    <div>
      <SectionHeader
        title="Certifications"
        description="Certifications professionnelles, avec leur date et un lien vérifiable si possible."
        onAdd={addItem}
        addLabel="+ Ajouter une certification"
      />

      {items.length === 0 ? (
        <EmptyState title="Aucune certification pour l'instant" description="Ajoutez vos certifications professionnelles." />
      ) : (
        <SortableList items={items} onReorder={updateCertifications}>
          {(item) => (
            <SortableItem key={item.client_id} id={item.client_id}>
              {(dragHandle) => (
                <RepeatableItemCard
                  dragHandle={dragHandle}
                  title={item.name || "Nouvelle certification"}
                  badges={
                    importFieldWarnings?.certifications.includes(item.client_id) ? (
                      <Badge tone="warning">⚠ À vérifier</Badge>
                    ) : undefined
                  }
                  onDuplicate={() => duplicateItem(item)}
                  onRemove={() => removeItem(item)}
                >
                  <CertificationItemForm item={item} onCommit={commitItem} />
                </RepeatableItemCard>
              )}
            </SortableItem>
          )}
        </SortableList>
      )}
    </div>
  );
}
