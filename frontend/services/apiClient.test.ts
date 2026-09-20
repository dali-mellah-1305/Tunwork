import { afterEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "./apiClient";
import { ApiError } from "@/types";

function mockFetch(response: Response) {
  const fetchMock = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("apiClient", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("resout sans erreur sur un 204 annonce en JSON mais sans corps (suppression d'un CV)", async () => {
    // Reproduit la reponse reelle de DELETE /api/cv/{id} : FastAPI pose
    // `content-type: application/json` meme sur un 204 sans corps.
    mockFetch(new Response(null, { status: 204, headers: { "content-type": "application/json" } }));

    await expect(apiClient.delete<void>("/cv/1")).resolves.toBeNull();
  });

  it("continue de lever une ApiError avec le message du backend sur un 404 JSON", async () => {
    mockFetch(
      new Response(JSON.stringify({ message: "CV introuvable." }), {
        status: 404,
        headers: { "content-type": "application/json" },
      })
    );

    const error = await apiClient.delete<void>("/cv/1").catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(404);
    expect((error as ApiError).message).toBe("CV introuvable.");
  });
});
