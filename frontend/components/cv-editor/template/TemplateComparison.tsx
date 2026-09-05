import styles from "./TemplateComparison.module.css";

interface ComparisonRow {
  family: string;
  audience: string;
  structure: string;
  format: string;
  ats: string;
  photo: string;
  zone: string;
}

// Contenu statique et volontairement prudent dans ses formulations (voir
// plan4.md §4.3 / §7) : "compatible/optimisé/inspiré", jamais "certifié".
const ROWS: ComparisonRow[] = [
  {
    family: "Exécutif",
    audience: "Professionnels et cadres expérimentés",
    structure: "2 colonnes ou colonne latérale, design premium, frise possible",
    format: "A4",
    ats: "Priorité au design",
    photo: "Facultative",
    zone: "Tunisie, France, international",
  },
  {
    family: "Canadien ATS",
    audience: "Candidats Canada / États-Unis",
    structure: "1 colonne, sobre, sans élément graphique complexe",
    format: "A4",
    ats: "Optimisé pour les ATS",
    photo: "Jamais affichée",
    zone: "Canada, États-Unis" + " (Royaume-Uni pour la variante minimale)",
  },
  {
    family: "Europass / style européen",
    audience: "Candidatures dans l'Union européenne",
    structure: "Structure inspirée du standard Europass",
    format: "A4",
    ats: "Compatible ATS",
    photo: "Selon réglage",
    zone: "France, Allemagne, international",
  },
];

/**
 * Etude comparative des 3 familles - aide au choix, pas une liste de
 * garanties : aucune caracteristique non verifiee par l'implementation
 * reelle n'y est affirmee (voir plan4.md §7).
 */
export function TemplateComparison() {
  return (
    <div className={styles.wrapper}>
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Famille</th>
            <th>Public cible</th>
            <th>Structure</th>
            <th>Format</th>
            <th>ATS</th>
            <th>Photo</th>
            <th>Zone cible</th>
          </tr>
        </thead>
        <tbody>
          {ROWS.map((row) => (
            <tr key={row.family}>
              <td className={styles.familyCell}>{row.family}</td>
              <td>{row.audience}</td>
              <td>{row.structure}</td>
              <td>{row.format}</td>
              <td>{row.ats}</td>
              <td>{row.photo}</td>
              <td>{row.zone}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
