# TunWork — Plan 2 : génération de CV par IA, modèle de secours et page d'aperçu

> Instructions destinées à Claude Code (Opus).
> Rédigé le 2026-08-15 à partir du code réellement présent dans le dépôt **et de mesures
> réelles effectuées contre l'API NVIDIA le même jour** (voir §2).
> Ce document est la **source de vérité** de la phase à implémenter.

---

## 1. Objectif

Faire aboutir la phase « génération du CV par IA » jusqu'à un livrable visible :

```text
Assistant IA guidé
      ↓
génération du CV (modèle principal : GLM 5.2)
      ↓  (si échec / indisponibilité)
génération avec modèle de secours (DeepSeek v4 Flash)
      ↓
écran d'attente avec animation + compteur réel
      ↓
redirection automatique
      ↓
page d'aperçu du CV généré + téléchargement
```

Quatre chantiers :

1. **Vérifier** l'intégration de l'API NVIDIA GLM 5.2 dans la phase de génération.
2. **Ajouter** un modèle de secours (fallback) quand GLM 5.2 ne répond pas ou renvoie une erreur.
3. **Absorber** des temps de génération de plusieurs minutes sans casser la requête.
4. **Afficher** une attente crédible (animation + compteur), puis rediriger vers l'aperçu + téléchargement.

---

## 2. Mesures réelles — à lire avant toute décision technique

Ces chiffres ont été mesurés le 2026-08-15 contre `https://integrate.api.nvidia.com/v1`
avec un prompt demandant **le code HTML complet d'un CV une page**, `max_tokens=4096` :

| Modèle | Latence | Débit | `finish_reason` | Sortie |
|---|---|---|---|---|
| `z-ai/glm-5.2` | **75,6 s** | 54,2 tok/s | `length` ⚠️ | 13 249 car. (tronqué) |
| `deepseek-ai/deepseek-v4-flash-0731` | **560,2 s** (9 min 20) | 7,3 tok/s | `length` ⚠️ | 16 971 car. (tronqué) |

### Ce que ces mesures imposent

**(a) `max_tokens=1024` est très largement insuffisant.**
`backend/app/services/ai/service.py:46` fixe `max_tokens=1024` pour **tous** les appels.
Un CV HTML complet dépasse déjà 4096 tokens (les deux modèles ont été coupés à
`finish_reason=length`). Générer du HTML avec la valeur actuelle produirait un document
tronqué au quart. `max_tokens` doit devenir **paramétrable par type d'appel**.

**(b) `AI_TIMEOUT_SECONDS=90` est déjà à la limite, et sera dépassé.**
`backend/app/core/config.py:50`. GLM est passé en 75,6 s (marge : 14 s) **pour une sortie
tronquée**. Une sortie complète (~8 000 tokens à 54 tok/s ≈ **150 s**) dépasse le délai actuel.

**(c) ⚠️ DeepSeek v4 Flash est 7,4× PLUS LENT que GLM 5.2, malgré son nom.**
C'est le constat le plus important de cette mesure. À 7,3 tok/s, une sortie complète de
8 000 tokens prendrait ≈ **18 minutes**. Ce modèle n'est donc **pas** un remplaçant
transparent de GLM 5.2 pour la génération HTML longue.

> **Conséquence pour le fallback** — ne pas le câbler aveuglément sur tous les appels.
> Voir §5 pour la stratégie recommandée (fallback plein sur les appels courts, fallback
> dégradé/averti sur la génération HTML longue).

**(d) Les deux modèles bavardent avant le HTML.**
Réponses observées : `"Pour ce CV de développeuse full stack, je pars sur une esthétique…"`,
`"Voici le code HTML complet pour un CV…"`. La sortie n'est **pas** du HTML pur : le prompt
doit l'interdire explicitement **et** le code doit extraire le bloc HTML de façon défensive
(comme le fait déjà `_extract_json()` pour le JSON, `service.py:85-96`).

**(e) Le fournisseur renvoie réellement des 429.**
Observé plusieurs fois le 2026-08-15 dans les logs backend :
`openai.RateLimitError: Error code: 429 - {'status': 429, 'title': 'Too Many Requests'}`.
C'est la justification concrète du besoin de fallback — ce n'est pas un cas théorique.

### Réserve méthodologique

Un seul échantillon par modèle, un jour où l'endpoint renvoyait des 429 (donc possiblement
sous charge). **Re-mesurer avant de figer les valeurs de timeout** (§4.1) : l'ordre de
grandeur est fiable, la valeur exacte ne l'est pas.

---

## 3. État actuel du code — ne pas réécrire, brancher dessus

### Backend

| Fichier | Rôle | À retenir |
|---|---|---|
| `backend/app/core/config.py:47-50` | `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`, `AI_TIMEOUT_SECONDS` | 4 réglages, `AI_MODEL` = `z-ai/glm-5.2` |
| `backend/app/services/ai/client.py` | `get_client()`, `@lru_cache`, `timeout=AI_TIMEOUT_SECONDS` | **1 seul client, 1 seul timeout global** |
| `backend/app/services/ai/service.py:33-56` | `_complete()` | **Entonnoir unique de tous les appels IA** |
| `backend/app/services/ai/service.py:149-186` | `generate_suggestions()` | Jusqu'à 4 appels séquentiels |
| `backend/app/api/routers/ai.py` | Routes `/ai/*` | Routes en `def` **synchrone** |
| `backend/app/schemas/ai.py:45-62` | `AiGenerateRequest/Response` | Contrat actuel |

Deux points structurants :

- **`_complete()` est le seul point de passage.** Le fallback et le `max_tokens` variable
  doivent s'implémenter **là**, pas dupliqués dans chaque fonction appelante.
- **Les routes `/ai/*` sont en `def` (synchrone), pas `async def`.** FastAPI les exécute
  déjà dans un threadpool : la boucle d'événements n'est donc **pas** bloquée.
  ⚠️ **Ne pas les convertir en `async def`** — ce serait exactement le bug corrigé le
  2026-08-15 dans `cv_import.py` (appel synchrone long dans une route `async` → gel complet
  du serveur → `socket hang up` côté proxy Next.js). Si du code `async` devient nécessaire,
  passer par `starlette.concurrency.run_in_threadpool`.

### Frontend

| Fichier | Rôle | À retenir |
|---|---|---|
| `frontend/services/ai.ts:14` | `AI_GENERATE_TIMEOUT_MS = 240000` | 4 min côté client |
| `frontend/services/apiClient.ts:7-10` | `AI_TIMEOUT_MS`, `CV_IMPORT_TIMEOUT_MS` | timeouts par `AbortController` |
| `frontend/components/cv-preview/CvDocument.tsx:93` | Rendu du CV, `id="cv-print-root"` | **Le rendu existe déjà** |
| `frontend/components/cv-preview/PreviewPane.tsx:62` | Bouton `window.print()` | **Le téléchargement existe déjà** |
| `frontend/styles/globals.css:163-176` | Feuille d'impression | N'imprime que `#cv-print-root` |
| Routes existantes | `/`, `/login`, `/register`, `/dashboard`, `/dashboard/[cvId]`, `/cv/import` | **Aucune route d'aperçu dédiée** |

> **Décision de projet à respecter** : l'export PDF est **volontairement** client-side
> (`window.print()` + `#cv-print-root`). Ne pas introduire de rendu PDF serveur
> (WeasyPrint / wkhtmltopdf) — écarté délibérément à cause des dépendances natives sous Windows.
> Le « télécharger le CV » de la page d'aperçu doit **réutiliser ce chemin existant**.

---

## 4. Chantier 1 — Absorber les générations de plusieurs minutes

### 4.1 La décision d'architecture (la « bonne solution » demandée)

**❌ Ne pas se contenter d'augmenter les timeouts HTTP jusqu'à 5-10 minutes.**

Raison empirique, constatée dans ce projet le 2026-08-15 : une requête longue maintenue
ouverte à travers le proxy Next.js s'est fait couper avec
`Failed to proxy … Error: socket hang up (ECONNRESET)`, et le frontend n'a affiché qu'un
`"Une erreur est survenue."` générique. Tenir une connexion HTTP ouverte 5 à 18 minutes est
fragile : proxy de dev Next.js, reverse-proxy en production, navigateur en arrière-plan,
veille de la machine — chacun peut la fermer.

**✅ Adopter un travail asynchrone avec sondage (job + polling).**

```text
POST /api/ai/cv-generation           → 202 Accepted { job_id }        (retour immédiat)
GET  /api/ai/cv-generation/{job_id}  → { status, phase, progress, … } (sondé toutes les 2 s)
```

- `status` : `pending` | `running` | `succeeded` | `failed`
- Le frontend sonde toutes les **2 s**, affiche l'attente (§6), puis redirige (§7).
- Chaque requête HTTP redevient **courte** → plus aucun risque de coupure.
- Effet de bord bénéfique : l'utilisateur peut fermer l'onglet et revenir.

**Alternative envisagée puis écartée** : streaming SSE de bout en bout. Cela résout
l'affichage de la progression mais **pas** la fragilité de la connexion longue (une coupure
SSE perd tout le travail). Le streaming reste utile *à l'intérieur* du worker (§4.3).

### 4.2 Timeouts à régler, et à quel niveau

La règle : **allonger uniquement le tronçon backend → NVIDIA**, et **raccourcir** le tronçon navigateur → backend.

| Niveau | Actuel | Cible | Justification |
|---|---|---|---|
| Navigateur → backend (`POST` création du job) | 240 000 ms | **~15 000 ms** | Ne fait plus que créer un job |
| Navigateur → backend (`GET` sondage) | — | **~10 000 ms** | Requête triviale |
| Backend → NVIDIA (`AI_TIMEOUT_SECONDS`) | 90 s | **cf. ci-dessous** | Seul endroit qui doit être long |

Pour `AI_TIMEOUT_SECONDS`, ne pas mettre une valeur unique : la scinder en deux réglages,
parce que les deux modèles ont des débits incomparables (§2c).

```python
AI_TIMEOUT_SECONDS: int = 120          # appels courts (résumé, réécriture, parse import)
AI_LONG_TIMEOUT_SECONDS: int = 900     # génération HTML longue (marge sur ~150 s GLM)
```

`get_client()` étant `@lru_cache` avec un timeout figé (`client.py:11-24`), prévoir soit
**deux clients mis en cache** (court / long), soit un timeout passé **par requête**
(le SDK OpenAI accepte `client.with_options(timeout=…)`). Préférer la seconde solution :
un seul client, pas de duplication.

### 4.3 Exécution du job

- Exécuter le travail **hors du cycle requête/réponse**. `BackgroundTasks` de FastAPI suffit
  pour un MVP mono-processus ; un worker séparé serait plus robuste mais hors périmètre ici.
- ⚠️ **Persistance** : un dictionnaire en mémoire perd tous les jobs au redémarrage du
  serveur — or `uvicorn --reload` redémarre en permanence sur cette machine, et son
  auto-reload y est déjà peu fiable. Créer une **table `CvGenerationJob`** (migration Alembic,
  la `0002` existe déjà comme modèle) avec au minimum :
  `id`, `cv_id`, `user_id`, `status`, `phase`, `model_used`, `chars_generated`,
  `error_code`, `created_at`, `finished_at`, `result`.
  Un dictionnaire mémoire reste acceptable en MVP **à condition de le documenter explicitement**.
- Utiliser `stream=True` dans le worker : cela permet d'incrémenter `chars_generated` au fil
  de l'eau, donc d'alimenter une progression **réelle** (§6) plutôt qu'inventée.
- **Garde-fou anti-abus** : un seul job actif par utilisateur (409 si un job tourne déjà).
  `plan.md` §1 signale déjà « SEC-002 : aucune limitation de débit sur les endpoints IA » ;
  un endpoint qui déclenche 2 à 18 minutes de calcul facturé aggrave ce risque.

---

## 5. Chantier 2 — Modèle de secours (fallback)

### 5.1 Identifiants de modèles — vérifiés

Vérifiés le 2026-08-15 via `GET https://integrate.api.nvidia.com/v1/models` (102 modèles disponibles) :

| Rôle | Identifiant exact | Statut |
|---|---|---|
| Principal | `z-ai/glm-5.2` | ✅ existe |
| Secours | `deepseek-ai/deepseek-v4-flash-0731` | ✅ existe |

> ⚠️ L'identifiant du modèle de secours est `deepseek-ai/deepseek-v4-flash-0731` —
> pas `deepseek-flash-v4`. **Ne pas l'écrire de mémoire** : le confirmer via l'endpoint
> `/models` avant de le figer en configuration.

### 5.2 Configuration

Ajouter dans `config.py` + `.env` + `.env.example`, sans casser l'existant :

```python
AI_MODEL: str = "z-ai/glm-5.2"                                  # inchangé
AI_FALLBACK_MODEL: str = "deepseek-ai/deepseek-v4-flash-0731"   # nouveau
```

### 5.3 Quand basculer — et quand ne PAS basculer

Le problème actuel : `_complete()` (`service.py:49-51`) capture `Exception` de façon large et
la convertit en `AIServiceUnavailableError`. **Impossible de distinguer les cas.** Il faut
différencier avant de pouvoir décider d'un fallback.

| Situation | Bascule ? | Pourquoi |
|---|---|---|
| `RateLimitError` (429) | ✅ oui | Cas réellement observé (§2e) |
| `APIStatusError` 5xx | ✅ oui | Panne côté fournisseur |
| `APITimeoutError` / `APIConnectionError` | ✅ oui | Modèle principal muet |
| Réponse vide / inexploitable | ✅ oui | Équivaut à une non-réponse |
| `AuthenticationError` (401/403) | ❌ **non** | Clé invalide : le secours échouera pareil |
| `BadRequestError` (400) | ❌ **non** | Prompt fautif : rejouer ne sert à rien |
| `finish_reason == "length"` | ❌ **non** | Ce n'est pas une panne → augmenter `max_tokens` |

Règles impératives :

- **Une seule tentative de secours.** Pas de boucle de reprise : à 7,3 tok/s, un
  enchaînement d'essais dépasserait le quart d'heure.
- **Journaliser la bascule** (`WARNING`) avec modèle d'origine, modèle de secours et cause.
- **Exposer `model_used`** dans la réponse du job, et l'afficher discrètement côté interface
  (« généré avec le modèle de secours ») : l'utilisateur doit savoir qu'il n'a pas eu le
  moteur nominal.

### 5.4 ⚠️ Le piège du fallback sur la génération HTML longue

Mesure §2c : le secours est **7,4× plus lent** que le principal. Sur une génération HTML
complète, cela signifie basculer d'un travail de ~2,5 min vers un travail de ~18 min.

Traiter ce cas explicitement plutôt que de le subir :

- **Appels courts** (résumé, réécriture, amélioration d'expérience, parsing d'import) :
  fallback plein, transparent. À 1 024 tokens ≈ 140 s, c'est acceptable.
- **Génération HTML longue** : au choix, à confirmer avec l'utilisateur —
  1. basculer quand même, en avertissant l'interface que l'attente sera nettement plus longue ;
  2. **(recommandé)** basculer sur une génération **structurée** (JSON, sortie courte) plutôt
     que HTML, puis laisser `CvDocument` faire le rendu — le résultat reste correct et rapide ;
  3. échouer proprement et proposer de réessayer plus tard.

C'est un arbitrage produit, pas technique : **demander avant d'implémenter**.

---

## 6. Chantier 3 — Attente : animation et compteur

### Règle absolue

**Aucun pourcentage inventé.** Le modèle ne fournit pas de progression ; simuler une barre
qui avance toute seule est un mensonge d'interface qui se voit dès que la génération dure
9 minutes.

### Ce qu'il faut afficher — uniquement des signaux réels

| Élément | Source | Réel ? |
|---|---|---|
| Animation indéterminée (spinner / barre) | — | ✅ n'annonce rien |
| **Compteur de temps écoulé** (`02:14`) | horloge client | ✅ exact |
| **Libellé d'étape** (« Rédaction du résumé… ») | `job.phase` | ✅ vient du backend |
| Caractères générés (« 4 812 caractères ») | `job.chars_generated` (stream) | ✅ mesuré |
| Mention du modèle de secours | `job.model_used` | ✅ factuel |
| Barre en % | ❌ | **interdit** sauf estimation explicitement libellée |

Si une progression chiffrée est vraiment souhaitée, la dériver de
`chars_generated / cible_estimée` **et la libeller comme une estimation** — jamais comme
une certitude.

### Exigences de robustesse

- Message d'attente honnête sur la durée : « Cette opération peut prendre plusieurs
  minutes. » — pas « quelques instants » (mesuré : 2,5 à 9 min).
- Le sondage doit **s'arrêter** sur `succeeded`, `failed`, et après un plafond absolu
  (ex. 20 min) → message d'échec exploitable.
- Nettoyer l'intervalle de sondage au démontage du composant (`useEffect` → `clearInterval`),
  sinon il continue après navigation.
- L'état de chargement doit **toujours** se relâcher (`finally`), y compris en cas d'erreur
  réseau pendant le sondage.
- Permettre à l'utilisateur de **quitter la page** sans annuler le job (il tourne côté serveur)
  et de retrouver son état en revenant.

---

## 7. Chantier 4 — Page d'aperçu + téléchargement

### Route

Créer `frontend/app/dashboard/[cvId]/preview/page.tsx` (cohérent avec l'arborescence
existante). Redirection automatique à la fin du job.

### Contenu — réutiliser, ne pas réécrire

- **Rendu** : réutiliser `CvDocument` (`components/cv-preview/CvDocument.tsx`) qui porte déjà
  `id="cv-print-root"` et le style A4.
- **Téléchargement** : réutiliser `window.print()` comme `PreviewPane.tsx:62`. La feuille
  `globals.css:163-176` n'imprime déjà que `#cv-print-root` — rien à réinventer.
- **Actions attendues** : « Télécharger / Imprimer », « Modifier le CV » (retour au builder
  `/dashboard/[cvId]`), « Régénérer ».

### Si la sortie est du HTML brut généré par l'IA

⚠️ **Sanitisation obligatoire avant tout rendu.** Du HTML produit par un modèle et injecté
tel quel est une faille XSS directe. Au minimum : nettoyage côté serveur (liste blanche de
balises/attributs), interdiction de `<script>`, `on*=`, `javascript:`, et rendu dans un
conteneur isolé. Vérifier aussi que la feuille d'impression existante s'applique toujours.

---

## 8. Décision préalable à confirmer avec l'utilisateur

Le brief parle d'« écriture de code HTML d'un CV ». Or aujourd'hui, l'IA produit du **contenu
structuré** (résumé, descriptions) et c'est **React qui fait le rendu** (`CvDocument`).
Ce sont deux architectures différentes :

| Option | Vitesse | Risque | Réutilise l'existant |
|---|---|---|---|
| **A** — IA → JSON structuré, React rend | ✅ quelques s | ✅ faible | ✅ tout |
| **B** — IA → HTML brut | ❌ 2,5 à 18 min | ⚠️ XSS, non éditable ensuite | ❌ contourne `CvDocument` |
| **C — recommandée** — IA → contenu structuré **+** `design_settings` (couleurs, police, densité), React rend | ✅ rapide | ✅ faible | ✅ tout |

L'option **C** correspond à la décision « hybride » déjà actée dans ce projet :
`Cv.design_settings` existe (`backend/app/schemas/cv.py:119,169`) et pilote déjà les variables
CSS de l'aperçu. Elle satisfait l'exigence du README (design dérivé du contexte par l'IA,
pas de galerie de gabarits) **sans** payer 18 minutes de génération HTML.

> **Poser la question avant de coder.** Si l'option B est confirmée malgré tout, appliquer
> §4 (job asynchrone), §5.4 (fallback dégradé) et §7 (sanitisation) sans exception.

---

## 9. Erreurs à gérer

| Cas | Code | Message utilisateur |
|---|---|---|
| Service IA non configuré | 503 | « La génération par IA n'est pas disponible actuellement. » |
| GLM 5.2 en 429, secours OK | 200 | Succès + mention « modèle de secours » |
| Les deux modèles échouent | 503 | « Les services de génération sont saturés. Réessayez dans quelques minutes. » |
| Clé API invalide (401/403) | 503 | Message générique ; **détail technique dans les logs uniquement** |
| Job introuvable / expiré | 404 | « Cette génération n'est plus disponible. Relancez-la. » |
| Job déjà en cours | 409 | « Une génération est déjà en cours pour ce CV. » |
| Dépassement du plafond (20 min) | — | « La génération a pris trop de temps. Réessayez. » |
| Sortie tronquée (`finish_reason=length`) | 200 + avertissement | « Le CV généré est incomplet. » + proposer de régénérer |
| CV inexistant / non possédé | 404 | « CV introuvable. » |

Détails techniques (traceback, modèle, tokens, durée) → **logs backend uniquement**,
jamais dans la réponse HTTP. Ne pas journaliser le contenu du CV (données personnelles).

Journalisation recommandée, alignée sur le format déjà introduit dans `cv_import_service.py` :

```text
cv_generation job=<id> phase=<…> model=<…> tokens=<…> ms=<…>
cv_generation fallback from=z-ai/glm-5.2 to=deepseek-ai/… cause=rate_limit_429
```

---

## 10. Tests attendus

### Backend (`pytest`) — mocker le client IA, aucun appel réseau réel

| Cas | Attendu |
|---|---|
| Création de job | 202 + `job_id` |
| Sondage d'un job en cours | `status=running` + `phase` |
| Sondage d'un job terminé | `status=succeeded` + résultat |
| GLM 429 → secours réussit | 200, `model_used` = modèle de secours |
| GLM 401 → **pas** de bascule | Échec direct, secours non appelé |
| GLM 400 → **pas** de bascule | Échec direct |
| Les deux modèles échouent | `status=failed` + code d'erreur |
| Job d'un autre utilisateur | 404 (pas 403 : ne pas révéler l'existence) |
| Deuxième job concurrent | 409 |
| `finish_reason=length` | Succès + avertissement de troncature |
| `max_tokens` selon le type d'appel | Valeur longue sur génération, courte ailleurs |

### Frontend

| Cas | Attendu |
|---|---|
| Sondage jusqu'au succès | Redirection vers l'aperçu |
| Sondage jusqu'à l'échec | Message d'erreur, chargement relâché |
| Démontage pendant le sondage | Intervalle nettoyé (pas de fuite) |
| Compteur de temps | Progresse réellement |
| Page d'aperçu | Rend le CV, bouton de téléchargement présent |

### Vérifications manuelles

- Un vrai bout en bout avec l'API NVIDIA réelle, chronométré.
- Re-mesurer les débits (§2) avant de figer les timeouts.
- Fermer puis rouvrir l'onglet pendant un job → l'état doit être retrouvé.

---

## 11. Contraintes d'implémentation

1. **Ne pas réécrire la fonctionnalité IA existante.** `_complete()` est l'entonnoir unique :
   fallback et `max_tokens` variable s'y branchent, sans duplication ailleurs.
2. **Ne pas convertir les routes `/ai/*` en `async def`** (§3) — régression garantie.
3. **Ne pas introduire de rendu PDF serveur** — décision de projet, `window.print()` reste la voie.
4. **Ne pas réintroduire de galerie de gabarits prédéfinis** — interdit par le README §2.
5. **Ne pas modifier le contrat de sortie du parsing d'import** (`CvImportDraft`), déjà stabilisé.
6. **Ne pas écrire d'identifiant de modèle de mémoire** — le confirmer via `/models`.
7. **Ne pas afficher de pourcentage simulé** (§6).
8. Conserver les endpoints `/ai/summary`, `/ai/rewrite`, `/ai/experience/improve` en synchrone :
   ils sont courts, le job asynchrone ne concerne que la **génération complète**.
9. Ajouter les nouvelles variables dans `.env.example` en même temps que dans `.env`.

---

## 12. Méthode de travail attendue

1. **Vérifier d'abord**, sans rien modifier : joignabilité de l'API, existence des deux
   identifiants de modèles, latence réelle, valeur actuelle des timeouts. Restituer un
   court constat.
2. **Poser la question de la §8** (contenu structuré vs HTML brut) — elle conditionne tout le reste.
3. **Implémenter par étapes vérifiables**, dans cet ordre :
   `max_tokens` paramétrable → timeouts scindés → fallback dans `_complete()` →
   job asynchrone + sondage → interface d'attente → page d'aperçu.
4. **Tester après chaque étape** (`pytest -q`, `npx tsc --noEmit`), sans attendre la fin.
5. Redémarrer proprement le backend avant toute vérification en direct : sur cette machine,
   l'auto-reload d'`uvicorn` est peu fiable et un worker fantôme peut servir du code périmé.

### Livrable final attendu

```text
- ce qui a été vérifié sur l'API NVIDIA (et les valeurs mesurées) ;
- fichiers modifiés ;
- résumé des changements ;
- stratégie de bascule retenue et cas où elle ne s'applique pas ;
- timeouts modifiés, à quel niveau, et pourquoi ;
- tests ajoutés et résultat d'exécution ;
- points restant à surveiller.
```
