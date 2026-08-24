/**
 * Les sections repetables sont remplacees en bloc a chaque sauvegarde (voir
 * `services/cv.ts`) : l'id serveur d'un element change donc a chaque
 * autosave. Les listes/drag-and-drop cote client doivent s'appuyer sur un
 * identifiant stable genere ici, jamais sur l'id serveur.
 */
export function newClientId(): string {
  return crypto.randomUUID();
}

/** Attache un `client_id` stable aux elements recus du serveur (lecture). */
export function withClientIds<T extends object>(items: T[]): (T & { client_id: string })[] {
  return items.map((item) => ({ ...item, client_id: newClientId() }));
}

/** Retire les champs client-only avant d'envoyer un element au serveur. */
export function toWritePayload<T extends { client_id: string; id?: number }>(
  items: T[]
): Omit<T, "client_id" | "id">[] {
  return items.map(({ client_id: _clientId, id: _id, ...rest }) => rest);
}
