# Architecture de l'application — État actuel (as-is)

> Ce document décrit l'architecture **réelle** du code tel qu'il existe aujourd'hui,
> et non la cible théorique du `README.md`. Dernière mise à jour : 2026-08-25.

---

## 1. Vue d'ensemble

Application web full-stack de génération de CV assistée par IA, composée de
**trois processus séparés** :

```text
                 UTILISATEUR (navigateur)
                          │
                          ▼
              FRONTEND — Next.js 14 (App Router)
              React 18 · TypeScript strict · CSS Modules
                          │
                  proxy same-origin /api/*
                (cookie httpOnly, pas de CORS)
                          │
                          ▼
              BACKEND — FastAPI (Python 3.9)
              app/api/routers → app/services → MongoDB
                    │               │
                    │               ▼
                    │          MongoDB 6+
                    │     (docker-compose ou natif)
                    │
                    ▼  HTTP (OCR_SERVICE_URL)
              OCR-RUNTIME — service Python séparé
              PaddleOCR-VL-1.5 (CPU) · server.py
```

| Composant | Technologie | Port / accès | Rôle |
|---|---|---|---|
| Frontend | Next.js 14.2, React 18.3, TS 5.6 strict, Vitest | 3000 | UI, éditeur CV, prévisualisation, proxy `/api/*` |
| Backend | FastAPI, Pydantic, pymongo | 8000 | API REST, auth JWT, orchestration métier, persistance |
| OCR runtime | PaddleOCR, FastAPI/HTTP (`server.py`) | configuré via `runtime_config.yaml` | OCR PDF/images → blocs typés (label, bbox, ordre de lecture natifs du moteur VL-1.5) ; authentification optionnelle par `X-OCR-Token` |
| MongoDB | 6+ (docker-compose : **uniquement** Mongo) | 27017 | Persistance users, CVs, versions |

Le backend ne contient ni PaddlePaddle ni PaddleOCR : il dialogue avec l'OCR en HTTP.
Le LLM est appelé directement par le backend via `services/ai/client.py`
(clé `AI_API_KEY`).

---

## 2. Structure des répertoires (réelle)

```text
AI_Cv_Genarator/
├── frontend/                     # Next.js App Router
│   ├── app/                      # routes (login, register, dashboard, cv/import)
│   ├── components/
│   │   ├── ui/                   # 15 primitives réutilisables (+ *.module.css)
│   │   ├── cv-editor/            # shell, sections/, design/, audit/, improve/, ai/
│   │   ├── auth/                 # ProtectedRoute, etc.
│   │   ├── cv-import/            # ImportDropzone, ImportSummary
│   │   └── layout/               # Navbar, Footer
│   ├── context/                  # AuthContext, CvEditorContext, ToastContext
│   ├── hooks/                    # useAuth, useCvEditor, useToast,
│   │                             # useDebouncedAutosave, useLocalValue
│   ├── services/                 # apiClient + services domaine (auth, cv, ai…)
│   ├── types/                    # types domaine (cv, ai, ats, jobs…)
│   ├── utils/                    # fonctions pures testées (mapping, validation…)
│   ├── styles/globals.css
│   └── vitest.config.ts          # jsdom, alias @
│
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI, lifespan, handlers d'erreurs globaux
│   │   ├── core/                 # config.py (settings), security.py (JWT/bcrypt)
│   │   ├── database/mongo.py     # connexion, get_db, index auto
│   │   ├── api/
│   │   │   ├── deps.py           # get_current_user (cookie puis Bearer)
│   │   │   └── routers/          # auth, cv, cv_sections, cv_versions,
│   │   │                         # cv_import, cv_improve, ai
│   │   ├── schemas/              # schémas Pydantic (validation entrée/sortie)
│   │   ├── models_mongo/         # mappers documents ↔ objets (user, cv, …)
│   │   └── services/             # logique métier (~17 modules)
│   │       └── ai/               # client.py (HTTP), prompts.py, service.py
│   ├── tests/                    # pytest + mongomock (conftest override get_db)
│   └── scripts/                  # migration ponctuelle Postgres → MongoDB
│
├── ocr-runtime/                  # service PaddleOCR isolé
├── docker-compose.yml            # MongoDB uniquement
├── .env / .env.example
├── ARCHITECTURE.md               # ce fichier
└── TODO.md                       # plan d'amélioration priorisé
```

> ⚠️ Le README mentionne une structure cible avec `flask_app/`, `fastapi_app/`,
> `services/{ai,nlp,matching,…}` au niveau racine : **cette structure n'existe pas
> dans le code réel**. Il n'y a qu'une seule application backend (`app/`, FastAPI),
> sans Flask ni dossier `database/` racine.

---

## 3. Backend — organisation en couches

### 3.1 Couches et dépendances

```text
routers (api/routers/)        ← HTTP in/out, traduction exceptions → codes HTTP
      │  Depends(get_db), Depends(get_current_user)
      ▼
services/                     ← logique métier, exceptions métier propres
      │  pymongo direct
      ▼
models_mongo/                 ← mappers purs document ↔ objet (aucune requête)
schemas/                      ← validation Pydantic des payloads
```

- Les routers sont globalement **fins** et délèguent aux services.
- Exceptions métier par domaine (`AuthError`, `CvNotFoundError`,
  `OcrUnavailableError`…) traduites en HTTP soit dans les routers, soit par les
  **handlers globaux** de `main.py` (format uniforme `{message, errors?}`,
  catch-all anti-fuite technique).
- Authentification : JWT signé, transporté en cookie httpOnly `SameSite=Lax`
  (repli header Bearer). bcrypt avec garde 72 octets, anti-énumération par
  timing à la connexion.

### 3.2 Routers existants

| Router | Responsabilité |
|---|---|
| `auth.py` | register/login/logout/me, pose du cookie |
| `cv.py` | CRUD CV |
| `cv_sections.py` | remplacement des sections répétables (générique) |
| `cv_versions.py` | historique, undo/redo, restauration, proposals apply |
| `cv_import.py` | import PDF/image/DOCX (pipeline OCR + structuration IA) |
| `cv_improve.py` | revue IA, audit qualité, style, photo, country profile |
| `ai.py` | résumé, amélioration expérience, génération contenu |

### 3.3 Services principaux

| Service | Lignes | Rôle |
|---|---|---|
| `cv_service.py` | ~143 | CRUD + complétude CV ; définit `get_cv_owned` |
| `cv_import_service.py` | **1179** | pipeline import complet (voir §6, dette connue) |
| `cv_audit_service.py` | 509 | Quality Gate : cohérence, ATS, hallucinations |
| `job_matching.py` | 480 | matching lexical + sémantique, Match Score pondéré |
| `cv_version_service.py` | 189 | versioning, undo/redo (ordre d'écriture sans transaction) |
| `cv_proposal_service.py` | 242 | application des propositions IA (garde-fou anti-hallucination) |
| `ocr_service.py` | 261 | client HTTP vers ocr-runtime (timeouts, 503/504) |
| `ocr_layout.py` | 192 | LEGACY : reconstruction colonnes/blocs depuis des « lignes » (contrat PP-OCRv5, non émis par le runtime VL-1.5) |
| `ai/service.py` | 520 | orchestration LLM : parsing CV, revue, amélioration |
| `ai/client.py` | 24 | client HTTP LLM (singleton interne) |
| `ai/prompts.py` | 257 | prompts versionnés dans le code |
| `auth_service.py` | — | register/login, hash bcrypt, erreurs typées |

### 3.4 Persistance MongoDB

- Accès **direct pymongo dans les services** via `Depends(get_db)` — pas de
  couche repository. Chaque collection n'est touchée que par son service dédié.
- Collections principales : `users`, `cvs`, `cv_versions`.
- Index créés automatiquement à la connexion (`users.email` unique,
  `cvs.user_id`, `cv_versions.cv_id`) — voir `database/mongo.py`.
- Pas de transactions Mongo (pas de replica set garanti) : `cv_version_service`
  ordonne les écritures pour rester cohérent en cas d'interruption.

### 3.5 Tests backend

- `pytest` + **mongomock** via `app.dependency_overrides[get_db]`.
- 15 suites : auth, cv, versions, sections, import (x2), improve, ai, ats,
  matching, OCR service/layout, intégration PaddleOCR, endpoints jobs.
- Aucune config mypy/ruff/flake8 dans le dépôt (pas de linting forcé).

---

## 4. Frontend — organisation en couches

### 4.1 Flux de données

```text
app/ (pages fines, composition pure)
  └─▶ components/ (présentation, zéro fetch direct)
        └─▶ context/ + hooks/ (état & orchestration)
              └─▶ services/ (HTTP centralisé via apiClient.ts)
                    └─▶ types/ + utils/ (domaine, fonctions pures testées)
```

### 4.2 Points clés

- **`services/apiClient.ts`** : tout `fetch` passe par là — timeout central
  (30 s / 100 s IA / 870 s import), détection hors-ligne, classe `ApiError`
  (status + errors), messages contextualisés 502/503/504/413,
  `credentials: "include"` (cookie httpOnly, aucun token en JS).
- **Contexts** : `AuthContext`, `CvEditorContext` (orchestration édition :
  autosave multi-canal, undo/redo, proposals, style — source de vérité locale
  clé sur `client_id`), `ToastContext`. Hooks gardiens qui échouent
  explicitement hors provider.
- **`useDebouncedAutosave`** : hook générique (écriture unique en vol,
  re-file après échec, keepalive au démontage).
- **`components/ui/`** : 15 primitives (Button, Input, Modal avec focus trap,
  Menu, Tabs, FormField…) en CSS Modules, accessibilité soignée (~100 ARIA).
- **États UI homogènes** : `{ data | null, loadError | null, isLoading }` avec
  rendus distincts erreur / skeleton / vide sur toutes les vues ; erreurs
  toastées systématiquement.
- **Tests** : Vitest + Testing Library — utils critiques (mapping import,
  wordDiff, jobMatch, validation wizard) et tests d'intégration du shell
  éditeur. Trous : `apiClient` et `useDebouncedAutosave` non testés.

### 4.3 Pages

| Route | Contenu |
|---|---|
| `/` | landing |
| `/login`, `/register` | auth (validation extraite dans `utils/validation.ts`) |
| `/dashboard` | liste CVs + recommandations jobs |
| `/dashboard/jobs` | offres recommandées |
| `/dashboard/[cvId]` | éditeur CV (wizard + panneaux design/audit/improve) |
| `/cv/import` | import PDF/image/DOCX |

---

## 5. Flux métier principaux

### 5.1 Import d'un CV

```text
Upload → POST /cv/import (router)
       → cv_import_service : magic bytes → extraction (PDF natif / DOCX / OCR)
       → OCR HTTP (ocr-runtime) si nécessaire → reconstruction layout
       → structuration IA (LLM, JSON schématisé + preuves par bloc)
       → brouillon vérifiable (confiance <0,6 = champ vide, 0,6–0,8 = à vérifier)
```

Fallbacks explicites : 422 doc invalide, 503 OCR occupé, 504 délai dépassé,
`ai_structured=false` si LLM indisponible.

### 5.2 Édition et sauvegarde

État local (`client_id`) → commit section par section → PUT ciblés →
autosave debouncé → statut global agrégé (`SaveStatusIndicator`). Undo/redo
et versioning gérés côté serveur (`cv_versions`, max 20 versions).

### 5.3 Modifications IA

Les routes IA ne modifient jamais le CV directement : elles produisent des
**proposals** appliquées via un endpoint dédié (`cv_proposal_service`) —
garde-fou anti-hallucination (tout fait doit être traçable au profil).

---

## 6. Écarts connus entre architecture actuelle et bonne pratique

Ces points sont détaillés et priorisés dans [TODO.md](TODO.md) :

1. `cv_import_service.py` cumule 6 responsabilités (god module) dont un
   mini-moteur JSONPath maison.
2. Deux routers font des écritures Mongo directes (`cv_improve.py`,
   `cv_versions.py`) — violation de la frontière router/service.
3. Helpers dupliqués entre routers (`_get_owned_cv` ×5, `_checked_to_read` ×2).
4. Frontend : `hydrateCv` dupliqué ×3 dans `services/`, `DesignPanel.tsx`
   mélange 5 responsabilités et réimplémente une autosave debouncée.
5. Pas de couche repository (couplage pymongo diffus mais contrôlé).
6. Pas de linting/type-checking forcé côté Python ; pas de tests sur
   `apiClient`/`useDebouncedAutosave` côté frontend.
7. `.env.example` obsolète (références PaddleOCR-VL) ; modèle IA par défaut
   en fin de vie dans `core/config.py`.
