import { apiClient } from "@/services/apiClient";
import { newClientId, withClientIds } from "@/utils/cvClientId";
import type { Cv } from "@/types/cv";
import type {
  CheckedProposal,
  CvHistory,
  CvVersion,
  Proposal,
  ProposalApplyResult,
  VersionDiffEntry,
  VersionSource,
} from "@/types/cvVersion";

/**
 * Même hydratation que `services/cv.ts` : le backend ne connaît pas
 * `client_id`, on l'attache à chaque élément répétable dès réception. Les
 * routes d'historique renvoyant un `CvRead` complet (undo, redo, restore),
 * elles doivent passer par la même transformation, sinon les listes
 * réordonnables perdent leurs clés.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function hydrateCv(raw: any): Cv {
  return {
    ...raw,
    experiences: withClientIds(raw.experiences ?? []),
    education_entries: withClientIds(raw.education_entries ?? []),
    skills: withClientIds(raw.skills ?? []),
    languages: withClientIds(raw.languages ?? []),
    certifications: withClientIds(raw.certifications ?? []),
    projects: withClientIds(raw.projects ?? []),
    custom_sections: (raw.custom_sections ?? []).map(
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      (section: any) => ({
        ...section,
        client_id: newClientId(),
        entries: withClientIds(section.entries ?? []),
      })
    ),
  };
}

async function history(cvId: number): Promise<CvHistory> {
  return apiClient.get<CvHistory>(`/cv/${cvId}/versions`);
}

async function snapshot(cvId: number, label?: string, source: VersionSource = "manual"): Promise<CvVersion> {
  return apiClient.post<CvVersion>(`/cv/${cvId}/versions`, { label, source });
}

async function restore(cvId: number, versionId: string): Promise<Cv> {
  return hydrateCv(await apiClient.post<Cv>(`/cv/${cvId}/versions/${versionId}/restore`));
}

async function setPinned(cvId: number, versionId: string, pinned: boolean): Promise<CvVersion> {
  return apiClient.patch<CvVersion>(`/cv/${cvId}/versions/${versionId}`, { pinned });
}

async function undo(cvId: number): Promise<Cv> {
  return hydrateCv(await apiClient.post<Cv>(`/cv/${cvId}/undo`));
}

async function redo(cvId: number): Promise<Cv> {
  return hydrateCv(await apiClient.post<Cv>(`/cv/${cvId}/redo`));
}

async function diff(cvId: number, a: string, b: string): Promise<VersionDiffEntry[]> {
  const response = await apiClient.get<{ changes: VersionDiffEntry[] }>(
    `/cv/${cvId}/versions/diff?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`
  );
  return response.changes;
}

/** Valide un lot sans rien écrire : sert à afficher les blocages avant décision. */
async function validateProposals(cvId: number, proposals: Proposal[]): Promise<CheckedProposal[]> {
  const response = await apiClient.post<{ proposals: CheckedProposal[] }>(
    `/cv/${cvId}/proposals/validate`,
    { proposals }
  );
  return response.proposals;
}

/**
 * Applique les propositions retenues en une seule version. Le lot complet est
 * renvoyé au serveur, qui revalide chaque proposition contre l'état réel du
 * CV — ce qui rattrape toute modification survenue depuis la génération.
 */
async function applyProposals(
  cvId: number,
  proposals: Proposal[],
  proposalIds: string[],
  source: VersionSource,
  label?: string
): Promise<ProposalApplyResult> {
  return apiClient.post<ProposalApplyResult>(`/cv/${cvId}/proposals/apply`, {
    proposals,
    proposal_ids: proposalIds,
    source,
    label,
  });
}

export const cvVersionService = {
  history,
  snapshot,
  restore,
  setPinned,
  undo,
  redo,
  diff,
  validateProposals,
  applyProposals,
};
