# Quota IA — 3 générations / 24 h glissantes, par profil ET par appareil

> **Statut : PLAN validé, non implémenté.** Aucun fichier de code n'a été modifié.
> Ce document est le résultat de la phase d'analyse. Il est conçu pour être exécuté
> tel quel, sans refaire l'analyse depuis zéro.

---

## Context

Chaque action « Améliorer avec l'IA » / « Générer » / « Importer un CV » déclenche aujourd'hui un appel au fournisseur LLM **sans aucune limite** : le backend ne possède ni rate limiting, ni quota, ni compteur d'usage persistant (le comptage de tokens existe uniquement en `logger.info`, `backend/app/services/ai/service.py:330-340`, jamais écrit en base). Un utilisateur — ou un script appelant directement l'API — peut consommer des tokens sans borne.

Objectif : **3 générations IA maximum par fenêtre glissante de 24 h**, contrôlées simultanément par profil et par appareil, refus **avant** tout appel au fournisseur (zéro token consommé sur une requête bloquée), avec retour du nombre d'essais restants au frontend.

Décisions validées :
- **Périmètre du quota** : les 4 endpoints lourds seulement. Les micro-actions inline restent libres.
- **Identification appareil** : cookie httpOnly émis par le backend, stocké en base sous forme de HMAC (la vraie MAC est inaccessible — voir section B).

---

## A. Architecture actuelle identifiée

### Flux réel

```
Navigateur (Next.js App Router, frontend/)
   │  fetch(`/api${path}`, credentials:"include")   ← client unique services/apiClient.ts:67
   ▼
Proxy Next.js  (next.config.mjs:22-29, rewrite /api/:path* → http://127.0.0.1:8000/api/:path*)
   │  same-origin → le cookie httpOnly d'auth circule sans CORS
   ▼
FastAPI  (backend/app/main.py, routers montés l.169-180 sous /api)
   │
   ├─ Depends(get_current_user)  → backend/app/api/deps.py:34-57
   │     cookie httpOnly `tunwork_access_token` (deps.py:23) puis Authorization: Bearer (deps.py:27)
   │     JWT HS256, claim `sub` = id entier User (deps.py:45)
   │
   ├─ _get_owned_cv(...) → cv_service.get_cv_or_404(db, cv_id, current_user.id)   (404 si non propriétaire)
   │
   ▼
ai_service.*  (backend/app/services/ai/service.py)
   │  _complete_with_model()  service.py:205
   │     chaîne de fallback _build_attempt_chain()  service.py:65-90
   │     Baseten/GLM-5.3 → NVIDIA → Gemini → OpenRouter
   ▼
tier.client.chat.completions.create(**kwargs)   ← service.py:259
   UNIQUE point d'appel réseau au fournisseur LLM de tout le backend
```

### Points établis par l'exploration

| Sujet | État réel |
|---|---|
| **Auth** | JWT + cookie httpOnly. Le porteur d'identité est le `User` (`models_mongo/user.py:13`). **Il n'existe pas d'entité « candidat » distincte** — un CV (`cvs.user_id`) appartient à un User. Le « profil » du quota = `user.id`. |
| **Base** | MongoDB via **PyMongo synchrone** (`requirements.txt:7`). **Pas d'ORM, pas d'Alembic, pas de migrations.** Le schéma se crée à l'usage ; les index sont posés au démarrage par `_ensure_indexes()` (`backend/app/database/mongo.py:66-101`). |
| **Transactions** | `MONGODB_URI = "mongodb://localhost:27017"` (`core/config.py:31`) → **instance standalone, pas de replica set → les transactions multi-documents sont indisponibles.** Contrainte structurante pour la section G. |
| **Ids** | Entiers auto-incrémentés via `models_mongo/counters.py::next_id`. |
| **Collections existantes** | `users`, `cvs`, `cv_versions`, `job_offers`, `scraping_runs`, `admin_notifications`, `counters`. **Aucune** collection d'usage, quota, audit ou tokens. |
| **Quota / rate limiting** | **Inexistant.** Pas de `slowapi`, `fastapi-limiter`, ni redis dans `requirements.txt`. Aucun middleware. |
| **Monitoring tokens** | `_usage_values()` (`service.py:156-165`) → **log seul** (`service.py:330-340`, logger `tunwork.ai`, StreamHandler stdout). Rien en base. **Rien à casser, rien à modifier.** |
| **Erreurs** | 3 handlers globaux dans `main.py:118-160`. Contrat de sortie : `{message}` (ou `{message, errors}` en 422). **`main.py:149` : si `HTTPException.detail` est un `dict`, il est transmis tel quel** → un 429 avec un corps structuré passe sans modifier le handler. |
| **En-têtes lus** | Uniquement `Cookie` et `Authorization` (`deps.py:23,27`). **`request.client.host` n'est lu nulle part**, et derrière le proxy Next.js toutes les requêtes proviennent de la même IP → l'IP n'est de toute façon pas exploitable. Un seul middleware : CORS (`main.py:109-115`). |
| **Identifiant appareil côté client** | **Aucun.** `utils/cvClientId.ts` est un id de ligne éphémère en mémoire pour le drag-and-drop, jamais persisté. Seul usage de stockage navigateur : `sessionStorage` pour les avertissements d'import (`utils/cvImportConfidence.ts:158-181`). |
| **Toasts** | Système maison, **aucune lib externe**. `context/ToastContext.tsx`, monté dans `app/layout.tsx:33-43`. API : `const { showToast } = useToast(); showToast(message, "success" \| "error" \| "info")`. Auto-dismiss 5 s. |
| **Gestion 429 frontend** | **Aucune aujourd'hui.** Un 429 JSON tomberait dans la branche `else` générique et afficherait `error.message` — donc exploitable tel quel si le backend écrit un message français complet. |
| **Anti-double-submit** | Pattern `useRef` synchrone déjà établi et commenté (`CvEditorContext.tsx:168-175`, `CvEditorShell.tsx:74-79`, `dashboard/page.tsx:36-41`, `QuickImprovePanel.tsx:46-56`). À réutiliser, pas à réinventer. |

### Les 7 endpoints qui consomment réellement des tokens

| Endpoint | Fichier | Appels LLM logiques | Compté ? |
|---|---|---|---|
| `POST /api/cv/import` | `routers/cv_import.py:38-126` | 1 (`max_tokens=8192`, le plus cher) | ✅ **1 essai** |
| `POST /api/ai/generate` | `routers/ai.py:86-100` | **1 à 4** (`service.py:484,494-496`) | ✅ **1 essai** |
| `POST /api/cv/{id}/improve/content` | `routers/cv_improve.py:250-282` | 1 | ✅ **1 essai** |
| `POST /api/cv/{id}/improve/form` | `routers/cv_improve.py:298-343` | 1 (+ passe déterministe) | ✅ **regroupé** |
| `POST /api/ai/summary` | `routers/ai.py:49-59` | 1 | ❌ libre |
| `POST /api/ai/rewrite` | `routers/ai.py:62-68` | 1 | ❌ libre |
| `POST /api/ai/experience/improve` | `routers/ai.py:71-83` | 1 | ❌ libre |

> Endpoints **sans IA** — aucun changement : `GET /cv/{id}/audit`, `POST /cv/{id}/audit/fix`, `PATCH /cv/{id}/style`, tout `cv_templates.py`, `ats-analysis`, `recommended-jobs` (tous déterministes).

### Définition de « 1 essai »

**1 action utilisateur = 1 essai**, même si elle produit plusieurs requêtes HTTP ou plusieurs appels LLM internes.

Cas décisif trouvé dans le code : `frontend/components/cv-editor/ai-hub/QuickImprovePanel.tsx:79-82` déclenche `improveContent` **et** `improveForm` **en parallèle pour un seul clic**. Un quota compté « par requête HTTP » consommerait 2 essais pour 1 clic. → C'est ce constat qui rend l'**identifiant de génération nécessaire** : les deux requêtes partagent le même `X-Generation-Id` et ne réservent qu'un seul essai.

Inversement, `generate_suggestions` émet jusqu'à 4 appels LLM en interne (`service.py:468-505`) : **1 essai**, pas 4. Et la chaîne de fallback (jusqu'à 4 tiers + 1 retry SDK Baseten = 5 requêtes HTTP sortantes) reste **1 essai**.

---

## B. Faisabilité de l'adresse MAC

### Verdict : **NON — la vraie adresse MAC n'est pas accessible.**

**Type d'application** : application web classique. Frontend Next.js exécuté dans le navigateur (`"use client"`, `app/layout.tsx`), backend FastAPI joint via HTTP. Aucun client natif, aucune application desktop ou mobile, aucun agent installé sur le poste. Le déploiement visé n'est pas restreint à un LAN.

**Justification technique, en trois niveaux :**

1. **Le navigateur n'expose aucune API donnant la MAC.** Il n'existe pas d'API web (ni `navigator.*`, ni WebRTC depuis le masquage des candidats mDNS) permettant de lire une adresse matérielle. C'est une limitation volontaire et universelle des navigateurs.

2. **La MAC ne franchit pas le premier routeur.** L'adresse MAC est une donnée de couche 2 (liaison), réécrite à chaque saut. Un serveur ne la voit que s'il est sur **le même segment réseau L2** que le poste client — donc uniquement en LAN direct. Ce n'est pas le cas ici.

3. **Ici, le serveur ne voit même pas l'IP du client.** `next.config.mjs:22-29` proxifie `/api/*` côté serveur Next.js. FastAPI reçoit donc une connexion depuis le process Next.js : `request.client.host` vaudrait `127.0.0.1` pour **tous** les utilisateurs. Le code ne lit d'ailleurs jamais cette valeur (`deps.py` ne lit que cookies et `Authorization`).

| Option | Faisabilité | Détail |
|---|---|---|
| **A — vraie MAC** | ❌ **NON** | Ne serait possible que si l'application devenait un client natif installé (Electron/desktop/mobile avec permission réseau) **et** que la MAC était transmise dans la requête — donc une donnée fournie par le client, triviale à falsifier, et sans valeur de sécurité supplémentaire. Hors périmètre et non recommandé. |
| **B — identifiant d'appareil persistant** | ✅ **OUI** | Retenu. Détail ci-dessous. |

### Option B retenue — cookie appareil httpOnly émis par le backend

**Ce n'est pas une adresse MAC.** C'est un identifiant applicatif opaque, généré par le backend et attaché au navigateur.

Mécanique :
1. À la première requête sur un endpoint concerné, si le cookie `tunwork_device_id` est absent, le backend génère un `uuid4()` et le pose : `httponly=True`, `samesite=lax`, `secure=AUTH_COOKIE_SECURE`, `max_age` ≈ 400 jours.
2. En base, on ne stocke **jamais** l'UUID en clair mais `device_hash = HMAC-SHA256(uuid, secret)`.
3. L'identifiant n'est **jamais renvoyé au frontend** dans un corps de réponse.

**Garanties**
- Stable pour un même navigateur sur un même poste, à travers déconnexion, redémarrage, nouveaux onglets, rechargements.
- `httpOnly` → invisible et non modifiable par du JavaScript, donc non falsifiable depuis la console.
- **Zéro modification du transport frontend** : les cookies partent déjà avec `credentials: "include"` (`apiClient.ts:69,118`) — y compris sur `uploadFile` (import de CV) qui, lui, n'accepte aucun en-tête custom (`apiClient.ts:116-121`). C'est l'argument décisif contre une approche par en-tête.
- Effacer le cookie appareil pour réinitialiser le quota efface aussi, dans le même geste utilisateur, le cookie d'authentification → l'utilisateur se déconnecte. Effet dissuasif réel.

**Limites — à assumer explicitement**
- Contournable par : effacer les cookies, navigation privée, un autre navigateur, un autre poste, un autre appareil.
- Ne distingue pas deux profils de navigateur sur la même machine physique.
- Un appel direct à l'API sans cookie (curl, Postman) obtient un nouvel identifiant appareil à chaque fois → **le quota appareil ne le retient pas ; c'est le quota profil qui borne ce cas** (le JWT reste obligatoire).

**Recommandation** : Option B, cookie httpOnly. C'est le meilleur rapport fiabilité / périmètre pour cette architecture. Le quota **profil** reste la barrière dure (adossée à l'authentification) ; le quota **appareil** est une barrière complémentaire contre la création de comptes multiples, honnêtement présentée comme telle et non comme un contrôle matériel.

---

## C. Périmètre exact

### Backend — nouveaux fichiers

| Fichier | Élément | Rôle | Justification |
|---|---|---|---|
| `backend/app/services/ai_quota_service.py` | **NOUVEAU** — `QuotaExceededError`, `QuotaState`, `reserve_attempt()`, `finalize_attempt()`, `release_attempt()`, `peek_quota()` | Toute la logique de quota, isolée | Un seul endroit à tester et à auditer ; les routers restent lisibles |
| `backend/app/api/device.py` | **NOUVEAU** — `get_device_hash(request, response) -> str`, `_hash_device_id()` | Dépendance FastAPI : lit/émet le cookie appareil, renvoie le HMAC | Séparé de `deps.py` : `deps.py` porte l'authentification, pas l'identification d'appareil |
| `backend/app/schemas/ai_quota.py` | **NOUVEAU** — `QuotaRead` | Bloc `quota` sérialisé dans les réponses | Convention du projet : un module de schémas par domaine |
| `backend/tests/test_ai_quota.py` | **NOUVEAU** | Cas A→O | — |

### Backend — fichiers modifiés

| Fichier | Élément | Modification prévue | Justification |
|---|---|---|---|
| `backend/app/core/config.py` | classe `Settings` (~l.40-42) | + `AI_GENERATION_QUOTA_MAX: int = 3`, `AI_GENERATION_QUOTA_WINDOW_HOURS: int = 24`, `DEVICE_COOKIE_NAME: str = "tunwork_device_id"`, `DEVICE_COOKIE_MAX_AGE_SECONDS: int = 34_560_000`, `DEVICE_ID_HMAC_SECRET: str = ""` (repli sur `JWT_SECRET_KEY` si vide) | Valeurs configurables par `.env` ; réutilise `AUTH_COOKIE_SECURE`/`AUTH_COOKIE_SAMESITE` plutôt que d'ajouter de la config redondante |
| `backend/app/database/mongo.py` | `_ensure_indexes()` (l.66-101) | + 3 index sur `ai_generation_attempts` (§D) | C'est le mécanisme de « migration » du projet (il n'y en a pas d'autre) |
| `backend/app/api/routers/ai.py` | `generate()` (l.86-100) | + `Depends(get_device_hash)`, garde `is_configured()`, `reserve_attempt()` juste avant `ai_service.generate_suggestions`, `finalize_attempt()` après, `quota=` dans la réponse | Endpoint compté |
| `backend/app/api/routers/cv_improve.py` | `improve_content()` (l.250-282), `improve_form()` (l.298-343) | Idem, avec `X-Generation-Id` partagé entre les deux | Endpoints comptés, regroupés en un essai |
| `backend/app/api/routers/cv_import.py` | `import_cv()` (l.38-126) | Idem, réservation **après** `extract_document` (OCR terminé) et avant `build_draft` | Endpoint compté ; réserver avant l'OCR consommerait un essai sur un fichier corrompu |
| `backend/app/schemas/ai.py` | `AiGenerateResponse` | + `quota: QuotaRead` | Retour du restant |
| `backend/app/schemas/cv_improve.py` | `ImproveResponse` | + `quota: QuotaRead` | Idem |
| `backend/app/schemas/cv_import.py` | `CvImportDraft` | + `quota: QuotaRead` | Idem |

> **`backend/app/services/ai/service.py`, `client.py`, `prompts.py` : AUCUNE modification.** Le contrôle est en amont, dans les routers. Le monitoring de tokens existant est intact.

### Frontend — fichiers modifiés

| Fichier | Élément | Modification prévue | Justification |
|---|---|---|---|
| `frontend/types/cvQuota.ts` | **NOUVEAU** — `AiQuota` | Type partagé `{ limit, remaining, next_available_at }` | — |
| `frontend/utils/quotaMessage.ts` | **NOUVEAU** — `quotaToastMessage(quota)` | Compose les 3 phrases françaises | Un seul endroit ; évite 5 duplications |
| `frontend/utils/generationId.ts` | **NOUVEAU** — `newGenerationId()` | `crypto.randomUUID()` | Modèle : `utils/cvClientId.ts:7-9` |
| `frontend/services/cvImprove.ts` | `improveContent`, `improveForm` | + argument optionnel `generationId` → en-tête `X-Generation-Id` via le 3ᵉ paramètre `init` déjà accepté par `apiClient.post` (`apiClient.ts:201`) | Regroupement d'un clic en un essai |
| `frontend/services/ai.ts` | `generate` | Idem | — |
| `frontend/components/cv-editor/ai-hub/QuickImprovePanel.tsx` | `run()` (l.58-99) | Un `generationId` pour les deux appels ; toast quota au succès ; branche `429` | Point d'entrée principal |
| `frontend/components/cv-editor/ai-hub/JobFitPanel.tsx` | `handleAnalyze` (l.47-66) | Toast quota + branche `429` (+ `disabled/isLoading` sur le bouton l.178, aujourd'hui non protégé) | Endpoint compté |
| `frontend/components/cv-editor/ai-hub/CustomizePanel.tsx` | `handleRun` (l.45-64) | Idem (bouton l.144) | Endpoint compté |
| `frontend/components/cv-editor/improve/ImprovePanel.tsx` | l.120-144 | Idem (bouton l.334) | Endpoint compté |
| `frontend/components/cv-editor/AiAssistantModal.tsx` | l.64-87 | Idem | Endpoint compté |
| `frontend/app/cv/import/page.tsx` | l.19-32 | Idem | Endpoint compté |
| `frontend/services/apiClient.ts` | `nonJsonErrorMessage` (l.38-49) | + cas `429` | Filet si un proxy renvoie un 429 non-JSON |
| `frontend/components/cv-editor/ai-hub/QuickImprovePanel.test.tsx` | **NOUVEAU** | Toast quota + 429 | Aucun test n'existe sur ces panneaux |

> **`frontend/context/ToastContext.tsx` : AUCUNE modification.** L'API `showToast(message, variant)` existante suffit — pas de nouveau framework de notification.

---

## D. Modèle de données

**Réutilisation examinée, puis écartée.** `cv_versions` est un historique **immuable et chaîné** du contenu des CV (`models_mongo/cv_version.py:26`, sources `("generation","design","content","form",...)`). Y greffer un compteur de quota mélangerait deux responsabilités, et surtout : une version n'est écrite **qu'à l'application** de propositions, pas à la génération — une génération refusée par l'utilisateur n'y laisse aucune trace. Inexploitable pour un quota. Aucune autre collection ne convient (§A). → **Une nouvelle collection est nécessaire.**

### Collection `ai_generation_attempts` — un document par essai

```jsonc
{
  "_id":           ObjectId,      // ordre naturel = départage des ex æquo temporels
  "user_id":       12,            // int — User.id (le « profil »)
  "device_hash":   "9f3a…",       // hex HMAC-SHA256 du cookie appareil, JAMAIS l'UUID en clair
  "generation_id": "b1c2-…",      // clé d'idempotence — 1 action utilisateur
  "endpoint":      "improve_content",
  "created_at":    ISODate,       // même convention que models_mongo/cv_version.py
  "status":        "reserved"     // → "succeeded" | "failed"
}
```

`status` est **informatif** : la fenêtre compte tous les documents présents. Un essai non consommé est **supprimé**, pas marqué (§E) — ainsi un seul critère gouverne le comptage, sans risque de divergence.

### Index — dans `_ensure_indexes()` (`mongo.py:66-101`)

```python
db.ai_generation_attempts.create_index([("user_id", 1), ("created_at", -1)])       # quota profil
db.ai_generation_attempts.create_index([("device_hash", 1), ("created_at", -1)])   # quota appareil
db.ai_generation_attempts.create_index("generation_id", unique=True)               # idempotence (§G)
```

L'index unique sur `generation_id` **est le mécanisme d'idempotence lui-même**, pas une simple optimisation : c'est lui qui rend impossible une double réservation pour un même clic.

Pas de TTL proposé : la collection reste minuscule (≤ 3 documents par couple profil/appareil et par jour) et l'historique a une valeur d'audit. À reconsidérer plus tard si besoin — hors périmètre.

### Stratégie identifiant appareil

```
cookie tunwork_device_id (uuid4, httpOnly)
        ↓  HMAC-SHA256(uuid, DEVICE_ID_HMAC_SECRET or JWT_SECRET_KEY)
device_hash (hex)  →  seule forme écrite en base et dans les logs
```

- Nécessaire au contrôle : `device_hash`, `user_id`, `created_at`.
- **Jamais exposé** : l'UUID en clair ne sort jamais du cookie ; il n'apparaît ni dans un corps de réponse, ni dans un log. Le frontend ne reçoit que `{limit, remaining, next_available_at}`.
- Rotation du secret ⇒ tous les appareils redeviennent inconnus. Conséquence acceptée, à documenter dans `.env.example`.

---

## E. Algorithme du quota

Fichier : `backend/app/services/ai_quota_service.py`. **Pymongo synchrone**, cohérent avec le reste du backend.

```python
MAX    = settings.AI_GENERATION_QUOTA_MAX            # 3
WINDOW = timedelta(hours=settings.AI_GENERATION_QUOTA_WINDOW_HOURS)

class QuotaState:      limit, remaining, next_available_at
class QuotaExceededError(Exception):   state: QuotaState


def _window_attempts(db, key_filter, now):
    """Essais de la fenêtre glissante, triés du plus ancien au plus récent."""
    cutoff = now - WINDOW
    return list(
        db.ai_generation_attempts
          .find({**key_filter, "created_at": {"$gt": cutoff}}, {"_id": 1, "created_at": 1})
          .sort([("created_at", 1), ("_id", 1)])            # ordre total strict
    )


def _rank_of(attempts, attempt_id):
    """Position 1-based du document dans la fenêtre. 0 s'il n'y est plus."""
    for i, doc in enumerate(attempts):
        if doc["_id"] == attempt_id:
            return i + 1
    return 0


def _next_available_at(attempts):
    """Instant où la fenêtre repassera sous MAX (§F)."""
    if len(attempts) < MAX:
        return None
    return attempts[-MAX]["created_at"] + WINDOW


# ---------------------------------------------------------------- réservation
def reserve_attempt(db, user_id, device_hash, generation_id, endpoint) -> QuotaState:
    """Réserve un essai de façon atomique, ou lève QuotaExceededError.

    Aucun appel fournisseur ne doit avoir eu lieu avant cet appel.
    """
    now = utcnow()
    doc = {
        "user_id": user_id, "device_hash": device_hash,
        "generation_id": generation_id, "endpoint": endpoint,
        "created_at": now, "status": "reserved",
    }

    # 1. Insertion — l'index unique sur generation_id fait l'idempotence.
    try:
        attempt_id = db.ai_generation_attempts.insert_one(doc).inserted_id
    except DuplicateKeyError:
        existing = db.ai_generation_attempts.find_one({"generation_id": generation_id})
        if existing is None:
            # Le gagnant de la course vient de rejeter et supprimer le document.
            raise QuotaExceededError(peek_quota(db, user_id, device_hash))
        attempt_id, now = existing["_id"], existing["created_at"]

    # 2. Rang dans chaque fenêtre — calculé sur LE MÊME document, donc les deux
    #    requêtes d'un même generation_id obtiennent la même décision.
    profile_attempts = _window_attempts(db, {"user_id": user_id}, now)
    device_attempts  = _window_attempts(db, {"device_hash": device_hash}, now)
    profile_rank = _rank_of(profile_attempts, attempt_id)
    device_rank  = _rank_of(device_attempts,  attempt_id)

    # 3. Verdict : les DEUX quotas doivent être disponibles.
    if profile_rank > MAX or device_rank > MAX or profile_rank == 0:
        db.ai_generation_attempts.delete_one({"_id": attempt_id})   # idempotent
        raise QuotaExceededError(peek_quota(db, user_id, device_hash))

    return QuotaState(
        limit=MAX,
        remaining=min(MAX - profile_rank, MAX - device_rank),        # quota bloquant
        next_available_at=max_or_none(_next_available_at(profile_attempts),
                                      _next_available_at(device_attempts)),
    )


# ---------------------------------------------------------------- finalisation
def finalize_attempt(db, generation_id, status):
    """Marque l'issue. NE libère PAS l'essai : appelé quand le fournisseur a été contacté."""
    db.ai_generation_attempts.update_one(
        {"generation_id": generation_id}, {"$set": {"status": status}}
    )


# ---------------------------------------------------------------- libération
def release_attempt(db, generation_id):
    """Rend l'essai. Réservé aux cas où AUCUN appel fournisseur n'a été émis."""
    db.ai_generation_attempts.delete_one({"generation_id": generation_id})


# ---------------------------------------------------------------- lecture seule
def peek_quota(db, user_id, device_hash) -> QuotaState:
    """Consulte sans consommer (réponse 429, et endpoint d'affichage éventuel)."""
    now = utcnow()
    p = _window_attempts(db, {"user_id": user_id}, now)
    d = _window_attempts(db, {"device_hash": device_hash}, now)
    return QuotaState(
        limit=MAX,
        remaining=max(0, min(MAX - len(p), MAX - len(d))),
        next_available_at=max_or_none(_next_available_at(p), _next_available_at(d)),
    )
```

### Pourquoi un rang plutôt qu'un `count` préalable

MongoDB est en **standalone** ici (§A) : pas de transaction multi-documents. Un `count_documents(...) < 3` suivi d'un `insert_one` est la faille classique (deux lecteurs voient 2, deux insèrent, on arrive à 4).

Le motif **« insérer d'abord, puis vérifier son rang »** ne présente pas cette faille : l'ordre `(created_at, _id)` est un **ordre total strict** sur l'ensemble des documents insérés. Dans une course à 2 requêtes avec 2 essais déjà consommés, chacune calcule son rang sur l'ensemble visible ; l'une obtient 3, l'autre 4 (ou l'une obtient 3 avant que l'autre n'insère, puis l'autre voit les deux et obtient 4). **Dans tous les entrelacements, au plus une requête obtient un rang ≤ 3** — la seconde se supprime elle-même et reçoit un 429. Aucun verrou, aucune transaction, aucune dépendance nouvelle.

Il repose sur une seule garantie, fournie par MongoDB comme par mongomock : **une requête voit sa propre écriture**.

### Un seul document, deux quotas

Le document inséré porte à la fois `user_id` et `device_hash` : **une seule insertion, deux calculs de rang**. C'est ce qui évite d'avoir à réserver atomiquement dans deux compteurs séparés — problème insoluble sans transaction, qui aurait imposé une saga avec compensation.

---

## F. Gestion des 24 heures

**Fenêtre réellement glissante**, jamais minuit → minuit.

- Comptage : `created_at > now - 24h`, évalué **à chaque requête**. Aucun cron, aucune remise à zéro, aucun compteur stocké susceptible de dériver. Un essai sort de la fenêtre de lui-même.
- `next_available_at` : soit `L` les essais de la fenêtre triés du plus ancien au plus récent pour la clé bloquante.
  ```
  len(L) <  MAX  →  None (un essai est disponible immédiatement)
  len(L) >= MAX  →  L[-MAX].created_at + 24h
  ```
  Avec `MAX = 3` et `L = [t1, t2, t3]` → `t1 + 24h` : à cet instant, `t1` sort de la fenêtre et il ne reste que 2 essais.
- Si les **deux** quotas bloquent, `next_available_at = max(profil, appareil)` — l'instant où la génération redevient **réellement** possible.
- Vérification de l'exemple de référence : générations lundi 14:00 / lundi 17:00 / mardi 10:00. Mardi 12:00 → `L = [14:00, 17:00, 10:00]`, 3 essais → refus, `next = lundi 14:00 + 24h = mardi 14:00`. Mardi 14:01 → `L = [17:00, 10:00]`, 2 essais → autorisé. ✅
- **Fuseaux** : tout en UTC en base ; le frontend formate en heure locale (`toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })`).

---

## G. Concurrence et idempotence

| Menace | Défense | Où |
|---|---|---|
| **2 onglets, 2 générations simultanées à 2/3** (cas H) | Insertion puis contrôle de rang : ordre total ⇒ au plus une requête obtient le rang 3 | `reserve_attempt` §E |
| **Un clic = 2 requêtes** (`improveContent` + `improveForm` en `Promise.all`, `QuickImprovePanel.tsx:79-82`) | Même `X-Generation-Id` → index unique → une seule insertion ; la seconde réutilise le document et calcule le **même** rang | `generation_id` unique |
| **Double-clic rapide / renvoi de la même requête** | Idem : si le frontend réutilise l'id, aucune double consommation. S'il en génère un nouveau, c'est une nouvelle action utilisateur — comportement voulu | idem |
| **Double-clic sans id partagé** | Garde `useRef` **synchrone** — pattern déjà en place et commenté dans le projet (`CvEditorContext.tsx:168-175`, `QuickImprovePanel.tsx:46-56`). À ajouter sur `JobFitPanel:178`, `CustomizePanel:144`, `ImprovePanel:334` (aujourd'hui non protégés) | frontend |
| **Retry technique interne** (chaîne de fallback 4 tiers + retry SDK Baseten, `service.py:234`) | **Entièrement invisible du quota** : la réservation a lieu **avant** l'entrée dans `ai_service`, jamais dans la boucle. Aucun changement à `service.py` | §C |
| **React Strict Mode double-mount** | `hasStartedRef` déjà présent (`QuickImprovePanel.tsx:46-56`) ; à ajouter sur `AnalyzePanel.tsx:115-118` **uniquement si** ce panneau devait un jour consommer (il est déterministe aujourd'hui → **hors périmètre**) | — |
| **Refresh / back-forward** | Sans état côté client : le quota est recalculé en base à chaque requête | §F |
| **Course sur un `generation_id` rejeté** | Sur `DuplicateKeyError` avec document absent (le gagnant a rejeté et supprimé) → 429 immédiat | `reserve_attempt` §E |

> Le frontend n'est **jamais** l'autorité. Ses gardes anti-double-clic améliorent l'ergonomie ; la limite est appliquée en base.

### Quand l'essai est consommé

```
validation du payload (422)                 → 0 essai   (réservation pas encore atteinte)
CV inexistant / non possédé (404)           → 0 essai   (idem)
fichier corrompu, OCR échoué (422/503/504)  → 0 essai   (réservation APRÈS extract_document)
IA non configurée (is_configured() False)   → 0 essai   (503 avant réservation)
── RÉSERVATION ──────────────────────────────────────────────────────────────
CVTextTooLongError (levée service.py:398,
   avant tout appel réseau)                 → release_attempt()  → 0 essai
tout le reste après réservation             → 1 essai CONSOMMÉ
   ├─ succès                                → finalize("succeeded")
   ├─ AIServiceUnavailableError             → finalize("failed")   ← les 4 tiers ont été contactés
   └─ dégradation improve_form (l.332-335)  → finalize("failed"), réponse 200 + ai_available=False
```

La garde `is_configured()` **avant** réservation est ce qui rend cette règle honnête : elle écarte le seul cas où `AIServiceUnavailableError` peut survenir **sans** qu'aucun fournisseur ait été contacté (chaîne vide, `service.py:48-49`). Après réservation, une telle erreur signifie que des tokens ont pu être brûlés → l'essai reste consommé, et **on ne peut pas contourner le quota par des erreurs répétées**.

---

## H. API

### Requête

- **Cookies** (automatiques) : `tunwork_access_token` (existant) + `tunwork_device_id` (nouveau, posé par le backend s'il manque).
- **En-tête optionnel** `X-Generation-Id: <uuid>` sur `POST /api/ai/generate`, `/api/cv/{id}/improve/content`, `/api/cv/{id}/improve/form`. Absent ⇒ le backend en génère un (chaque requête = une action distincte).
- `POST /api/cv/import` : **pas d'en-tête** — une requête = une action, et `apiClient.uploadFile` n'accepte pas d'en-tête custom (`apiClient.ts:116-121`). Ne pas le modifier.

### Succès — `quota` ajouté aux 4 réponses existantes

```jsonc
{
  "proposals": [ /* … inchangé … */ ],
  "missing_info": [ /* … inchangé … */ ],
  "quota": { "limit": 3, "remaining": 2, "next_available_at": null }
}
```

Champ **additif** : aucun champ existant n'est renommé ni supprimé.

### Refus — `429 Too Many Requests`

```jsonc
{
  "message": "Limite de génération atteinte. Votre prochaine génération sera disponible à partir de 14:05.",
  "reason": "RATE_LIMIT_REACHED",
  "quota": { "limit": 3, "remaining": 0, "next_available_at": "2026-09-10T14:05:31Z" }
}
```

Header `Retry-After: <secondes>` — précédent dans le projet : `cv_import.py:113`.

Implémentation :
```python
raise HTTPException(
    status_code=429,
    detail={"message": "…", "reason": "RATE_LIMIT_REACHED", "quota": {…}},
    headers={"Retry-After": str(seconds)},
)
```
**Aucun changement au handler d'erreurs** : `main.py:149` transmet déjà un `detail` de type `dict` tel quel. Le contrat `{message, …}` du projet est respecté.

### Codes

| Code | Cas | Essai |
|---|---|---|
| `200` | Génération effectuée | consommé |
| `401` | Non authentifié (`deps.py`) | 0 |
| `404` | CV inexistant / non possédé | 0 |
| `422` / `413` / `504` | Payload ou fichier invalide | 0 |
| `503` | IA non configurée (avant réservation) | 0 |
| **`429`** | **Quota profil et/ou appareil épuisé — aucun appel IA émis** | **0** |

---

## I. Frontend

### Notification après un essai autorisé

Helper unique `frontend/utils/quotaMessage.ts` :

```ts
export function quotaToastMessage(quota: AiQuota): string {
  if (quota.remaining > 1)  return `CV généré avec succès. Il vous reste ${quota.remaining} générations disponibles dans les prochaines 24 heures.`;
  if (quota.remaining === 1) return "CV généré avec succès. Il vous reste 1 génération disponible dans les prochaines 24 heures.";
  return `CV généré avec succès. Vous avez utilisé vos ${quota.limit} générations disponibles.`;
}
```

Appelé via le système de toast **existant**, sans le modifier :

```ts
showToast(quotaToastMessage(result.quota), "success");
```

Points d'affichage : `QuickImprovePanel.run()` (l.79-88 — le `quota` des deux réponses est identique, même `generation_id` ; prendre celui de `contentResult`), `JobFitPanel.handleAnalyze`, `CustomizePanel`, `ImprovePanel`, `AiAssistantModal`, `app/cv/import/page.tsx`.

**Le nombre restant vient exclusivement de la réponse backend** — aucun compteur décrémenté dans le navigateur, aucune valeur en `localStorage`.

### Quota atteint

Le pattern `catch` existant est déjà en place partout ; il suffit d'insérer une branche avant le `else` générique :

```ts
} catch (error) {
  if (error instanceof ApiError && error.status === 429) {
    showToast(error.message, "error");          // phrase française complète, composée par le backend
    setQuotaBlocked(true);                       // désactive le bouton de relance du panneau
  } else if (error instanceof ApiError && error.status === 503) {
    /* … inchangé … */
  }
}
```

Le backend compose la phrase avec l'heure de disponibilité ⇒ aucune logique de date dupliquée côté client. `nonJsonErrorMessage` (`apiClient.ts:38-49`) reçoit en plus un cas `429`, filet pour un 429 émis par un proxy en amont sans corps JSON.

### Comportement à quota = 0

- Le bouton du panneau concerné passe `disabled` après un 429 (état local, pas une source d'autorité).
- Aucun blocage préventif à l'ouverture de l'application : un rechargement doit toujours pouvoir tenter et recevoir la réponse d'autorité du serveur.
- Les micro-actions inline (`AiMicroActionButton`, « ✨ Reformuler ») **restent utilisables** — hors quota.

---

## J. Tests

### Backend — `backend/tests/test_ai_quota.py` (mongomock, cf. `conftest.py:28-40`)

| Cas | Scénario | Attendu |
|---|---|---|
| **A** | Profil A + appareil X, 1ʳᵉ génération | `200`, `quota.remaining == 2` |
| **B** | Mêmes profil/appareil, 3 générations en 24 h | 3 × `200`, `remaining` = 2, 1, 0 |
| **C** | 4ᵉ génération | `429`, `reason == "RATE_LIMIT_REACHED"`, **mock du client IA jamais appelé** |
| **D** | Profil A à 3/3, **nouvel** appareil | `429` (quota profil) |
| **E** | **Nouveau** profil, appareil X à 3/3 | `429` (quota appareil) |
| **F** | profil 2/3, appareil 1/3 | `200`, `remaining == 1` (le plus restrictif) |
| **G** | Essai daté de `now - 25h` | Hors fenêtre : n'est plus compté |
| **H** | 2 requêtes concurrentes à 2/3 (`ThreadPoolExecutor`) | Exactement un `200` et un `429` ; **3 documents en base, jamais 4** |
| **I** | `cv_id` inexistant → `404` ; fichier corrompu → `422` | **0 document créé** |
| **J** | 2 requêtes avec le **même** `X-Generation-Id` | 1 seul document ; `remaining` identique dans les deux réponses |
| **K** | Appel direct sans cookie appareil, JWT valide, profil à 3/3 | `429` — le quota profil s'applique quoi qu'il arrive |
| **L** | `CVTextTooLongError` levée avant tout appel réseau | Essai libéré : 0 document restant |
| **M** | `is_configured()` faux | `503`, 0 document créé |
| **N** | Chaîne de fallback : les 4 tiers échouent après réservation | `503`, **le document reste** (`status == "failed"`) — pas de contournement par erreurs répétées |
| **O** | `next_available_at` avec `L = [t1, t2, t3]` | `== t1 + 24h` |

**Assertion transversale des cas C/D/E/K** : patcher `tier.client.chat.completions.create` (ou `ai_service.improve`) et vérifier `mock.assert_not_called()` — c'est la preuve directe du critère « aucun token consommé par une requête bloquée ».

### Backend — non-régression

`backend/tests/test_cv_import.py`, `test_cv_improve.py`, `test_cv_import_enriched.py` doivent passer sans modification de leurs assertions existantes (le champ `quota` est additif). Une adaptation est probable si un test compare un dict de réponse **complet** — à vérifier au moment de l'exécution.

### Frontend — Vitest (`frontend/vitest.config.ts`)

Nouveau `frontend/components/cv-editor/ai-hub/QuickImprovePanel.test.tsx` (aucun test n'existe sur ces panneaux) — modèle : `CvEditorShell.test.tsx:50-56` pour le mock des services, wrapper `ToastProvider` + `CvEditorProvider` :
1. Succès avec `quota.remaining === 2` → le toast contient « Il vous reste 2 générations ».
2. Succès avec `quota.remaining === 0` → « Vous avez utilisé vos 3 générations ».
3. `ApiError(429, {message})` → le message du backend est affiché et le bouton de relance est désactivé.
4. Les deux appels `improveContent`/`improveForm` reçoivent le **même** `X-Generation-Id`.

### Vérification manuelle de bout en bout

```powershell
# 1. Backend
cd backend; .\venv\Scripts\Activate.ps1; pytest tests/test_ai_quota.py -v
# 2. Frontend
cd frontend; npm run test; npx tsc --noEmit
# 3. Serveur réel — poser AI_GENERATION_QUOTA_MAX=2 dans backend/.env pour aller vite
#    (dev-server reload peu fiable sur cette machine : redémarrer uvicorn et vérifier
#     que le process a bien rechargé avant de conclure)
```
Puis dans le navigateur : ouvrir l'éditeur, cliquer « 🤖 Améliorer avec l'IA » jusqu'à épuisement, vérifier les 3 toasts, puis le 429. Enfin, contrôler côté serveur que le log `tunwork.ai llm request_succeeded` **n'apparaît pas** pour la requête refusée — preuve visuelle qu'aucun token n'a été consommé.

---

## K. Risques et impacts

| Risque | Gravité | Traitement |
|---|---|---|
| **Développement bloqué à 3 essais/jour** pendant la mise au point | Élevé au quotidien | `AI_GENERATION_QUOTA_MAX` lisible depuis `.env` ; monter la valeur en développement |
| **mongomock** : comportement de l'index unique et du tri `[(created_at,1),(_id,1)]` | Moyen | À valider **en tout premier** (étape 1 du plan) par un test isolé. Repli si défaillant : tri en Python après un `find` non trié — les volumes sont minuscules |
| **Rotation de `DEVICE_ID_HMAC_SECRET`** ⇒ tous les appareils redeviennent inconnus | Faible | Documenter dans `.env.example` ; défaut = repli sur `JWT_SECRET_KEY`, déjà stable |
| **Utilisateurs partageant un poste** (poste public, session partagée) | Moyen | Assumé et documenté : c'est l'objet même du quota appareil. Le message d'erreur reste neutre et n'expose pas lequel des deux quotas bloque |
| **Cookie appareil bloqué** (navigateur strict, extension) | Faible | Un nouveau `device_hash` est émis à chaque requête → le quota appareil devient inopérant, **mais le quota profil reste intégralement appliqué**. Dégradation sûre, jamais un contournement des deux |
| **Contournement par effacement des cookies** | Assumé | Efface simultanément la session : l'utilisateur se déconnecte. Limite explicitée en §B — pas de fausse sécurité |
| **Croissance de la collection** | Négligeable | ≤ 3 documents / profil / jour ; TTL possible plus tard |
| **`quota` ajouté à 3 schémas de réponse** | Faible | Additif. Vérifier `test_cv_import.py` / `test_cv_improve.py` s'ils comparent des dicts complets |
| **`improve_form` en dégradation** (`cv_improve.py:332-335`) renvoie 200 avec `ai_available=False` alors que l'essai est consommé | Moyen | Comportement voulu (le fournisseur a été contacté) ; à couvrir par le cas de test N |

---

## L. Hors périmètre découvert — signalé, non corrigé

1. **`POST /api/auth/forgot-password`** (`routers/auth.py:76`) réinitialise le mot de passe **sans email ni token de vérification** — la docstring l.82-85 l'assume. Combiné à l'absence de rate limiting sur `/auth/login`, c'est le risque de sécurité le plus sérieux du dépôt, sans rapport avec cette tâche.
2. **`POST /api/cv/import`** exige `current_user` (`cv_import.py:43`) mais ne l'utilise **jamais** dans le corps de la fonction : aucun rattachement de l'import à l'utilisateur. La présente tâche l'utilisera enfin, mais ne corrige pas l'absence de traçabilité de l'import lui-même.
3. **`AnalyzePanel.tsx:115-118`** lance un `scan()` au montage **sans** la garde `hasStartedRef` présente dans `QuickImprovePanel.tsx:46-56` → double exécution en React Strict Mode. Sans effet sur le quota (endpoint déterministe), donc non modifié.
4. **`AiMicroActionButton.tsx:28`** reçoit une prop `disabled` qui n'est **jamais utilisée**.
5. **`_unavailable()` dupliqué** à l'identique dans `ai.py:37-41` et `cv_improve.py:63-67`. Ne pas factoriser dans le cadre de cette tâche.
6. **`app/cv/import/page.tsx:25-28`** affiche l'erreur deux fois (état `uploadError` **et** toast).
7. **`genericErrorMessage`** (`utils/errorMessage.ts:4-6`) est redupliqué localement dans `DashboardSidebar.tsx:55-57`.

Aucun de ces points n'est corrigé par ce plan.

---

## M. Plan d'implémentation ordonné

> Règle transversale : le dépôt comporte **beaucoup de travail local non commité** (`git status` : ~45 fichiers modifiés). N'utiliser **aucune** commande destructive — jamais de `git checkout --`, `git reset --hard`, `git stash`, ni de reformatage global. Modifier uniquement les fichiers listés en §C.

| # | Étape | Fichiers | Vérification |
|---|---|---|---|
| **0** | Écrire ce document à la racine du dépôt | `3_Essaies.md` | ✅ fait |
| **1** | **Valider mongomock d'abord** : index unique + `DuplicateKeyError` + tri `[(created_at,1),(_id,1)]` sur ObjectId | test jetable | Si l'un échoue → basculer sur le tri en Python (§K) **avant** d'écrire la suite |
| **2** | Configuration | `core/config.py` (+ `.env.example`) | `python -c "from app.core.config import settings; print(settings.AI_GENERATION_QUOTA_MAX)"` |
| **3** | Index | `database/mongo.py::_ensure_indexes` | Démarrage backend sans erreur |
| **4** | Dépendance appareil | `api/device.py` (nouveau) | Test unitaire : cookie absent → émis ; cookie présent → HMAC stable |
| **5** | Service de quota | `services/ai_quota_service.py` (nouveau) | Tests **G, H, O** en isolation (sans HTTP) — le cœur de l'algorithme validé avant tout branchement |
| **6** | Schéma `QuotaRead` | `schemas/ai_quota.py` (nouveau) | — |
| **7** | Brancher **un seul** endpoint : `improve_content` | `routers/cv_improve.py:250-282`, `schemas/cv_improve.py` | Tests **A, B, C, I** — valider le motif complet sur un endpoint avant de le répliquer |
| **8** | Répliquer sur les 3 autres | `cv_improve.py::improve_form`, `routers/ai.py::generate`, `routers/cv_import.py::import_cv` + leurs schémas | Tests **D, E, F, J, K, L, M, N** |
| **9** | Suite backend complète | `tests/test_ai_quota.py` (nouveau) | `pytest` — **y compris** les suites existantes `test_cv_import.py` / `test_cv_improve.py` |
| **10** | Types + helpers frontend | `types/cvQuota.ts`, `utils/quotaMessage.ts`, `utils/generationId.ts` (nouveaux) | `npx tsc --noEmit` |
| **11** | Services frontend | `services/cvImprove.ts`, `services/ai.ts`, `services/cv.ts`, `services/apiClient.ts:38-49` | `npx tsc --noEmit` |
| **12** | Panneaux : toast quota + branche 429 + gardes `useRef` manquantes | `QuickImprovePanel`, `JobFitPanel`, `CustomizePanel`, `ImprovePanel`, `AiAssistantModal`, `app/cv/import/page.tsx` | `npm run test` |
| **13** | Test frontend | `QuickImprovePanel.test.tsx` (nouveau) | `npm run test` |
| **14** | **Bout en bout sur serveur réel** | — | `AI_GENERATION_QUOTA_MAX=2`, redémarrer uvicorn, épuiser le quota dans le navigateur, vérifier les 3 toasts puis le 429, et l'**absence** de log `llm request_succeeded` sur la requête refusée |
| **15** | **Relecture du diff, fichier par fichier** | `git diff` | Pour chaque bloc : « strictement nécessaire à la limitation 3/24 h ? » Retirer tout écart, **sans toucher au travail préexistant non commité** |

### Critères de réussite — traçabilité

| Critère | Couvert par |
|---|---|
| 3 générations max / 24 h glissantes | §E, §F — tests B, G, O |
| Quota par profil | §E `user_id` — test D |
| Quota par appareil quand possible | §B, §D — test E |
| Changer de compte ne contourne pas le quota appareil | §E rang appareil — test E |
| Changer d'appareil ne contourne pas le quota profil | §E rang profil — test D |
| 4ᵉ génération bloquée **avant** l'appel IA | §G ordonnancement — test C |
| Aucun token consommé sur requête bloquée | test C : `create.assert_not_called()` |
| Contrôle critique côté backend | §E, §H — test K |
| Concurrence ne dépasse jamais 3 | §E rang, §G — test H |
| Retry non compté deux fois | Réservation hors de `ai_service` — §G, test J |
| Restant retourné par le backend | §H bloc `quota` |
| Frontend affiche la notification | §I `quotaToastMessage` |
| Fenêtre réellement de 24 h | §F |
| Génération existante toujours fonctionnelle | Champ additif ; suites existantes en étape 9 |
| Monitoring des tokens non cassé | `services/ai/*` **non modifié** (§C) |
| Aucune donnée MAC inventée | §B — verdict NON assumé, identifiant appareil explicitement distinct |
| Aucune modification hors périmètre | §C + étape 15 |
# Actualisation — quota du créateur intégré Cavi

Le bouton « Générer mon CV » dispose de trois essais sur 24 heures glissantes,
par compte et par appareil, tous CV confondus. Son compteur ne prend en compte
que les tentatives `endpoint=generate` : les opérations `improve_content` et
`improve_form` ne réduisent plus les essais disponibles pour ce bouton.
Les autres actions gardent leur contrôle de quota existant.

Une génération réserve une seule tentative, même si elle déclenche plusieurs
appels fournisseurs ou une correction automatique du résultat. Le quatrième
clic est refusé avant tout appel IA. Une tentative ayant contacté le fournisseur
reste comptée en cas d'échec, conformément à la règle existante ci-dessous.
L'analyse déterministe, l'import JSON, l'aperçu et l'application du contenu
ne réservent aucun essai de génération.

`GET /api/cv/{id}/compose/quota` expose le quota sans le consommer ; le même
bloc est renvoyé après génération. Le panneau affiche les essais restants et
la date du prochain essai lorsqu'ils sont épuisés. L'historique reste intact :
aucune suppression ou remise à zéro des anciennes tentatives.
