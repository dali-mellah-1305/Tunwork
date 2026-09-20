import { memo } from "react";
import type { CvSkill, SkillCategory } from "@/types/cv";
import shared from "./PreviewShared.module.css";

const CATEGORY_LABELS: Record<SkillCategory, string> = {
  technique: "Techniques",
  metier: "Métier",
  management: "Management",
  outils: "Outils",
  soft_skills: "Savoir-être",
  langage: "Langages",
  framework: "Frameworks",
  bibliotheque: "Bibliothèques",
  base_de_donnees: "Bases de données",
  cloud: "Cloud",
  devops: "DevOps",
  outil: "Outils",
  methodologie: "Méthodologies",
  systeme: "Systèmes",
  fonctionnel: "Fonctionnel",
  soft_skill: "Savoir-être",
  autre: "Autres",
};

export const PreviewSkills = memo(function PreviewSkills({ items }: { items: CvSkill[] }) {
  const byCategory = new Map<string, CvSkill[]>();
  for (const skill of items) {
    const category = skill.category_label || CATEGORY_LABELS[skill.category];
    const list = byCategory.get(category) ?? [];
    list.push(skill);
    byCategory.set(category, list);
  }

  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Compétences</h2>
      {/* Grille 2 colonnes plutot qu'une pile verticale de categories : la
          largeur de page etait sous-exploitee (chaque categorie sur sa
          propre ligne, meme les plus courtes - "Systèmes" a elle seule sur
          toute la largeur pour un seul mot). Meme espacement vertical
          qu'avant (row-gap reprend la valeur de shared.entry), gagne
          seulement en HORIZONTAL (plan_modelcv.md, priorite "exploitation
          horizontale" avant toute reduction). */}
      <div className={shared.twoColGrid}>
        {Array.from(byCategory.entries()).map(([category, skills]) => (
          <div key={category}>
            <span className={shared.entrySubtitle}>{category}</span>
            <div className={shared.tagRow}>
              {skills.map((skill) => (
                <span key={skill.client_id} className={shared.tag}>
                  {skill.name}
                  {skill.level ? ` · ${skill.level}` : ""}
                  {skill.years_experience != null ? ` · ${skill.years_experience} an(s)` : ""}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
});
