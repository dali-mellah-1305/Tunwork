import { ApiError, type ApiErrorBody } from "@/types";

const DEFAULT_TIMEOUT_MS = 30000;
// Les appels IA simples (resume, reecriture, amelioration d'experience)
// passent par Gemini cote backend (GEMINI_MODEL puis GEMINI_FALLBACK_MODELS,
// voir ai/service.py::_build_attempt_chain) : chaque modele peut consommer
// jusqu'a GEMINI_TIMEOUT_SECONDS (90s, core/config.py) avant de basculer au
// suivant. Pire cas avec un repli : ~180s. Une marge trop courte ici fait
// echouer cote client une requete que le backend aurait fini par honorer.
export const AI_TIMEOUT_MS = 200000;
// L'import de CV est un job de fond borne cote backend a
// CV_IMPORT_TIMEOUT_SECONDS (120 s), qui passe lui-meme en erreur "timeout" :
// cette valeur n'est que le filet du polling (services/cv.ts::importCv) si le
// serveur ne repond plus, avec une marge pour la file d'attente et le reseau.
export const CV_IMPORT_TIMEOUT_MS = 150000;
// Le PDF/PNG/JPEG passe par un navigateur headless cote backend (navigation
// + rendu + capture, voir services/cv_export_service.py). Depuis la boucle de
// validation "une page" (_render_via_browser), ce n'est plus UN rendu mais
// jusqu'a MAX_FIT_PASSES+1 = 3 rendus complets sequentiels dans le meme
// navigateur (chacun : navigation, attente des polices/images, capture,
// comptage de pages) quand le contenu ne tient pas des le premier essai -
// jusqu'a 3x plus lent qu'avant. 45s (calibre a l'epoque pour un seul rendu)
// coupait alors des exports pourtant valides, avec le message generique
// "La requete a expire" (voir plan_modelcv.md, export CV 24). Valeur
// genereuse par le meme raisonnement que AI_TIMEOUT_MS ci-dessus : mieux vaut
// que le client patiente que d'abandonner une requete que le backend aurait
// fini par honorer.
export const CV_EXPORT_TIMEOUT_MS = 120000;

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
  // Filet pour un 429 sans corps JSON (ex. reverse-proxy en amont) : le
  // backend renvoie normalement {message, reason, quota}, voir 3_Essaies.md.
  if (status === 429) {
    return "Limite de génération atteinte. Réessayez dans quelques instants.";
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

  // Un 204/205 n'a pas de corps, mais FastAPI le renvoie quand meme avec
  // `content-type: application/json` : response.json() lèverait alors une
  // SyntaxError (non-ApiError) et une suppression reussie s'affichait en erreur.
  const hasBody = response.status !== 204 && response.status !== 205;
  const isJson = response.headers.get("content-type")?.includes("application/json");
  const body = hasBody && isJson ? await response.json() : null;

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

interface BlobResult {
  blob: Blob;
  filename: string | null;
}

function filenameFromContentDisposition(header: string | null): string | null {
  if (!header) return null;
  const match = /filename="?([^";]+)"?/i.exec(header);
  return match ? match[1] : null;
}

/**
 * Comme `request`, mais pour un fichier binaire (export CV) plutot qu'une
 * reponse JSON : pas de parsing JSON systematique, le nom de fichier suggere
 * par le backend (Content-Disposition) est renvoye pour le declenchement du
 * telechargement cote appelant.
 */
async function getBlob(path: string, timeoutMs: number = DEFAULT_TIMEOUT_MS): Promise<BlobResult> {
  if (isOffline()) {
    throw new ApiError(0, { message: "Vous êtes hors connexion. Vérifiez votre réseau et réessayez." });
  }

  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    response = await fetch(`/api${path}`, { credentials: "include", signal: controller.signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError(0, { message: "La requête a expiré. Vérifiez votre connexion et réessayez." });
    }
    throw new ApiError(0, { message: "Impossible de contacter le serveur. Vérifiez votre connexion." });
  } finally {
    window.clearTimeout(timer);
  }

  if (!response.ok) {
    const isJson = response.headers.get("content-type")?.includes("application/json");
    const body: ApiErrorBody = isJson ? await response.json() : { message: nonJsonErrorMessage(response.status) };
    throw new ApiError(response.status, body);
  }

  return {
    blob: await response.blob(),
    filename: filenameFromContentDisposition(response.headers.get("content-disposition")),
  };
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
  delete: <T>(path: string, init?: RequestInit) => request<T>(path, { ...init, method: "DELETE" }),
  uploadFile,
  getBlob,
};
