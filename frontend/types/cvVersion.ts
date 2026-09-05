/**
 * Historique de versions et propositions de modification.
 *
 * Le format de proposition est commun à toutes les actions qui modifient le
 * CV via l'assistant (Améliorer, Adapter à une offre, Analyser/Erreurs
 * éliminatoires, Personnaliser) : un seul composant d'affichage
 * (`ProposalList`) et un seul chemin de sauvegarde (`/proposals/apply`).
 */

export type VersionSource = "generation" | "design" | "content" | "form" | "fixes" | "job_fit" | "manual";

/** Valeur d'un champ adressable : texte, liste de puces, ou objet (mise en forme). */
export type ProposalValue = string | string[] | Record<string, unknown> | null;

export interface CvVersion {
  id: string;
  parent_id: string | null;
  label: string | null;
  source: VersionSource;
  pinned: boolean;
  is_current: boolean;
  created_at: string;
}

export interface CvHistory {
  versions: CvVersion[];
  current_version_id: string | null;
  can_undo: boolean;
  can_redo: boolean;
}

/** Une modification proposée, telle que produite par une action d'amélioration. */
export interface Proposal {
  id: string;
  /** Chemin du champ visé — grammaire définie côté serveur (voir `app/services/cv_targets.py`). */
  target: string;
  section_label?: string | null;
  option_key?: string | null;
  before: ProposalValue;
  after: ProposalValue;
  reason?: string | null;
  /** Correction sûre (passe déterministe) : pré-cochée dans la liste. */
  auto_applicable?: boolean;
}

/** Une proposition accompagnée du verdict du validateur anti-invention. */
export interface CheckedProposal extends Proposal {
  blocked: boolean;
  blocked_reasons: string[];
}

export interface ProposalApplyResult {
  applied: CheckedProposal[];
  rejected: CheckedProposal[];
  version_id: string | null;
  can_undo: boolean;
  can_redo: boolean;
}

export interface VersionDiffEntry {
  target: string;
  section_label: string | null;
  before: ProposalValue;
  after: ProposalValue;
}
