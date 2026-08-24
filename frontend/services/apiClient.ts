import { ApiError, type ApiErrorBody } from "@/types";

const DEFAULT_TIMEOUT_MS = 30000;
// Les appels IA (services/ai.ts, import de CV) peuvent prendre 30 a 60s avec
// le fournisseur configure : on laisse une marge au-dela du timeout cote
// backend (AI_TIMEOUT_SECONDS=90) plutot que de couper une requete en cours.
export const AI_TIMEOUT_MS = 100000;
// L'import de CV peut en plus passer par l'OCR (PDF scanne, image) avant la
// structuration IA : la latence cumulee peut depasser AI_TIMEOUT_MS.
export const CV_IMPORT_TIMEOUT_MS = 420000;

function isOffline(): boolean {
  return typeof navigator !== "undefined" && navigator.onLine === false;
}

// Reponse non-2xx sans corps JSON : le backend FastAPI renvoie toujours du
// JSON (handlers d'exception dans main.py), donc ce cas signale que quelque
// chose EN AMONT du backend a repondu a sa place (page d'erreur du proxy
// Next.js en dev, passerelle/reverse-proxy en prod). Le statut HTTP reste
// fiable ; seul le corps est inexploitable.
function nonJsonErrorMessage(status: number): string {
  if (status === 502 || status === 503 || status === 504) {
    return "Le serveur met trop de temps à répondre. Réessayez dans quelques instants.";
  }
  if (status === 413) {
    return "Le fichier est trop volumineux.";
  }
  if (status >= 500) {
    return "Une erreur inattendue est survenue pendant le traitement. Réessayez dans quelques instants.";
  }
  return "Une erreur est survenue.";
}

/**
 * Client HTTP unique pour tout le frontend. Toutes les requetes passent par
 * /api/* (proxy Next.js -> FastAPI, cf next.config.mjs) afin de rester
 * same-origin : le cookie httpOnly d'authentification est alors envoye et
 * recu automatiquement, sans configuration CORS cote navigateur.
 */
async function request<T>(path: string, init?: RequestInit, timeoutMs: number = DEFAULT_TIMEOUT_MS): Promise<T> {
  if (isOffline()) {
    throw new ApiError(0, { message: "Vous êtes hors connexion. Vérifiez votre réseau et réessayez." });
  }

  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...init,
      credentials: "include",
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...init?.headers,
      },
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError(0, { message: "La requête a expiré. Vérifiez votre connexion et réessayez." });
    }
    throw new ApiError(0, { message: "Impossible de contacter le serveur. Vérifiez votre connexion." });
  } finally {
    window.clearTimeout(timer);
  }

  const isJson = response.headers.get("content-type")?.includes("application/json");
  const body = isJson ? await response.json() : null;

  if (!response.ok) {
    const errorBody: ApiErrorBody = body ?? { message: nonJsonErrorMessage(response.status) };
    throw new ApiError(response.status, errorBody);
  }

  return body as T;
}

async function uploadFile<T>(
  path: string,
  file: File,
  fieldName = "file",
  timeoutMs: number = DEFAULT_TIMEOUT_MS
): Promise<T> {
  if (isOffline()) {
    throw new ApiError(0, { message: "Vous êtes hors connexion. Vérifiez votre réseau et réessayez." });
  }

  const body = new FormData();
  body.append(fieldName, file);

  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    // Pas de Content-Type manuel ici : le navigateur doit poser lui-meme
    // l'en-tete multipart/form-data avec sa boundary.
    response = await fetch(`/api${path}`, {
      method: "POST",
      credentials: "include",
      signal: controller.signal,
      body,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError(0, { message: "La requête a expiré. Vérifiez votre connexion et réessayez." });
    }
    throw new ApiError(0, { message: "Impossible de contacter le serveur. Vérifiez votre connexion." });
  } finally {
    window.clearTimeout(timer);
  }

  const isJson = response.headers.get("content-type")?.includes("application/json");
  const responseBody = isJson ? await response.json() : null;

  if (!response.ok) {
    const errorBody: ApiErrorBody = responseBody ?? { message: nonJsonErrorMessage(response.status) };
    throw new ApiError(response.status, errorBody);
  }

  return responseBody as T;
}

// FastAPI leve une erreur 422 si un corps JSON est attendu (meme un schema
// dont tous les champs sont optionnels) mais qu'aucun corps n'est envoye du
// tout : on serialise donc toujours au moins "{}" plutot que d'omettre le
// corps, pour les methodes qui en portent un.
function jsonBody(data: unknown): string {
  return JSON.stringify(data ?? {});
}

export const apiClient = {
  get: <T>(path: string) => request<T>(path, { method: "GET" }),
  post: <T>(path: string, data?: unknown, init?: RequestInit, timeoutMs?: number) =>
    request<T>(
      path,
      {
        ...init,
        method: "POST",
        body: jsonBody(data),
      },
      timeoutMs
    ),
  put: <T>(path: string, data?: unknown, init?: RequestInit) =>
    request<T>(path, {
      ...init,
      method: "PUT",
      body: jsonBody(data),
    }),
  patch: <T>(path: string, data?: unknown, init?: RequestInit) =>
    request<T>(path, {
      ...init,
      method: "PATCH",
      body: jsonBody(data),
    }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  uploadFile,
};
