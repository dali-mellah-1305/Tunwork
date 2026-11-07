# TunWork — Générateur de CV assisté par IA

Application web full-stack qui permet à un candidat de **créer, importer, améliorer et exporter**
un CV professionnel avec l'aide d'un LLM, puis de le **confronter à des offres d'emploi réelles**
collectées automatiquement par scraping.

> Ce README décrit le projet tel qu'il existe dans le dépôt.
> Documents complémentaires : [ARCHITECTURE.md](ARCHITECTURE.md) (vue as-is détaillée),
> [TODO.md](TODO.md) (dette technique priorisée), [CV_AI_AUDIT.md](CV_AI_AUDIT.md) (audit du module IA),
> [plan_scraping.md](plan_scraping.md) (conception du pipeline de scraping).
> [BILLING.md](BILLING.md) (abonnements Flouci, migration, sécurité, configuration et tests).

---

## 1. Le besoin

### Problème

Rédiger un CV efficace demande trois compétences que la plupart des candidats n'ont pas simultanément :

| Difficulté | Conséquence concrète |
|---|---|
| **Rédactionnelle** | Descriptions vagues, verbes faibles, pas de résultats chiffrés |
| **Technique (ATS)** | Le CV est rejeté par les filtres automatiques avant d'être lu par un humain |
| **Stratégique** | Le CV n'est pas aligné sur l'offre visée ; le candidat ne sait pas quelles offres lui correspondent |

S'y ajoute une friction pratique : un candidat possède déjà un CV (souvent un PDF, parfois un scan),
et **retaper ce contenu dans un nouvel outil est un abandon garanti**.

### Réponses apportées par l'application

| Besoin | Fonctionnalité |
|---|---|
| Ne pas repartir de zéro | **Import** PDF / DOCX / image (scan) → OCR → structuration IA → brouillon éditable |
| Structurer le contenu | **Créateur IA intégré depuis Cavi**, notes libres, aperçu avant application et édition libre par sections avec autosave et undo/redo |
| Améliorer la rédaction | **Assistant IA** : résumé professionnel, reformulation, enrichissement d'expériences |
| Ne pas se faire filtrer | **Analyse ATS** + **Quality Gate** (cohérence, mentions à risque, hallucinations) |
| Rendu professionnel | 17 **modèles** de CV (Executive / ATS canadien / Europass / Cavi) + réglages de mise en forme |
| Livrable exploitable | **Export** PDF, DOCX, PNG, JPEG |
| Trouver des offres | **Matching CV ↔ offres** avec score pondéré et raisons explicites |
| Alimenter la base d'offres | **Scraping** de sites d'emploi tunisiens, piloté depuis un back-office admin |

### Contrainte transversale : ne jamais inventer

Le LLM ne modifie **jamais** le CV directement. Il produit des **propositions** que l'utilisateur
applique explicitement, et chaque fait avancé doit être traçable au profil existant
(garde-fou anti-hallucination, voir §5.3).

---

## 2. Vue d'ensemble de l'architecture

Quatre processus séparés, chacun avec sa propre responsabilité et son propre cycle de vie :

```text
                       UTILISATEUR (navigateur)
                                │
                                ▼
              ┌──────────────────────────────────────┐
              │  FRONTEND — Next.js 14 (App Router)  │  :3000
              │  React 18 · TypeScript strict        │
              │  CSS Modules · Vitest                │
              └──────────────────────────────────────┘
                                │  proxy same-origin /api/*
                                │  (cookie httpOnly, pas de CORS navigateur)
                                ▼
              ┌──────────────────────────────────────┐
              │  BACKEND — FastAPI (Python 3.9)      │  :8000
              │  routers → services → models_mongo   │
              └──────────────────────────────────────┘
                    │           │            │
      HTTP          │           │            │  pymongo
   (OCR_SERVICE_URL)│           │            ▼
                    │           │      ┌─────────────┐
                    ▼           │      │  MongoDB 7  │  :27017
        ┌────────────────────┐  │      └─────────────┘
        │  OCR-RUNTIME       │  │
        │  PaddleOCR (CPU)   │  │  HTTPS (API OpenAI-compatible)
        │  PaddleOCR-VL-1.5   │  │
        │  Paddle · PyMuPDF  │  ▼
        │  :8080             │   LLM : Baseten → NVIDIA → Gemini
        └────────────────────┘   (chaîne de repli, §4)
                                        │
                                        │  Playwright (Chromium headless)
                                        └──▶ retour vers le frontend
                                             /cv/{id}/print pour l'export PDF/PNG
```

| Composant | Rôle | Pourquoi séparé |
|---|---|---|
| **frontend/** | UI, éditeur, prévisualisation, proxy `/api/*` | — |
| **backend/** | API REST, auth, orchestration métier, persistance | — |
| **ocr-runtime/** | OCR et layout (image/PDF → blocs + bbox) | PaddlePaddle + PaddleOCR pèsent plusieurs centaines de Mo et bloquent le rechargement à chaud du backend ; l'isolation garde le backend léger et redémarrable en une seconde |
| **MongoDB** | `users`, `cvs`, `cv_versions`, `job_offers`, `scraping_runs`, `admin_notifications`, `counters` | Schéma de CV très imbriqué et évolutif (7 sections répétables + sections libres) |

**Le backend ne contient ni PaddlePaddle ni PaddleOCR** : il dialogue avec l'OCR en HTTP
(`services/ocr_service.py`). Les blocs, leur ordre de lecture et leurs bbox sont fournis
nativement par le moteur PaddleOCR-VL-1.5 ; `services/ocr_layout.py` est un reste LEGACY
(contrat PP-OCRv5 « lignes »), non atteint par le runtime actuel.

---

## 3. Stack technique

### Frontend

| Techno | Version | Usage |
|---|---|---|
| Next.js | 14.2 (App Router) | Routage, rendu, **proxy `/api/*`** vers le backend |
| React | 18.3 | UI |
| TypeScript | 5.6 (`strict`) | Typage du domaine (`types/`) |
| CSS Modules | — | Styles scopés, zéro framework CSS |
| @dnd-kit | 6 / 10 | Réordonnancement drag & drop des sections et des entrées |
| Vitest + Testing Library + jsdom | 3.2 / 16 | Tests unitaires (utils purs) et d'intégration (shell éditeur) |

Aucune librairie d'état global (Redux, Zustand) ni de data-fetching (React Query) :
l'orchestration passe par des **Contexts React + hooks maison** (§5.1).

### Backend

| Techno | Version | Usage |
|---|---|---|
| FastAPI | 0.115 | API REST, OpenAPI auto (`/api/docs`) |
| Pydantic / pydantic-settings | 2.10 / 2.7 | Validation entrée-sortie, configuration typée par env |
| pymongo | 4.17 | Accès MongoDB (driver **synchrone**, cohérent partout) |
| PyJWT + bcrypt | 2.10 / 4.2 | Auth JWT en cookie httpOnly, hash de mot de passe |
| openai (SDK) | 2.48 | Client unique pour **trois fournisseurs** compatibles OpenAI |
| httpx | 0.28 | Client HTTP vers l'OCR runtime et les sites scrapés |
| pypdf · python-docx · Pillow | — | Extraction PDF natif, DOCX, images |
| Playwright (Chromium) | 1.60 | Export PDF/PNG/JPEG via navigateur headless |
| selectolax · nh3 | 0.4 / 0.3 | Parsing HTML rapide (liaison C) et sanitization (liaison Rust d'Ammonia) |
| phonenumbers · email-validator | — | Normalisation des données personnelles importées |
| pytest + mongomock | 8.3 / 4.3 | 30 suites de tests, base en mémoire |

### OCR runtime

| Techno | Version | Note |
|---|---|---|
| PaddleOCR | 3.7.0 + doc-parser | Explicit PaddleOCRVL v1.5, multilingual layout |
| PaddlePaddle | 3.3.1 (CPU default) | GPU requires a compatible separate installation |
| PyMuPDF | 1.26.4 | Rasterisation PDF → image (pas de dépendance binaire poppler) |
| FastAPI + uvicorn + PyYAML | — | Serveur HTTP du runtime, config dans `runtime_config.yaml` |

### Infrastructure

- `docker-compose.yml` : **MongoDB uniquement** (mongo:7 + healthcheck + volume nommé).
  Les trois processus applicatifs tournent en natif — `start-dev.bat` les lance en une commande.
- Toute la configuration passe par des variables d'environnement (`.env`, modèle dans `.env.example`).
  **Aucun secret en dur dans le code.**

---

## 4. Modèles utilisés

### 4.1 Modèles de langage (LLM) — chaîne de repli à 3 paliers

Le service IA (`backend/app/services/ai/service.py::_build_attempt_chain`) construit une chaîne
ordonnée. Un palier non configuré est simplement omis ; un palier en échec **éligible** passe au suivant.

| Palier | Fournisseur | Modèle | Mode | Timeout |
|---|---|---|---|---|
| 1 — primaire | Baseten | `zai-org/GLM-5.3-Flash` | streaming | — (`max_retries=1`) |
| 2 — repli | NVIDIA NIM | `nvidia/nemotron-3-super-120b-a12b` | non-streaming | 90 s (`max_retries=0`) |
| 3 — dernier recours | Google Gemini | `gemini-3.6-flash` | non-streaming | 90 s (`max_retries=0`) |

Les trois exposent une **API compatible OpenAI**, donc un seul SDK (`openai`) et quatre clients
configurés dans `ai/client.py` — changer de fournisseur ne coûte qu'une variable d'environnement.

**Le repli est classifié, pas systématique** (`_fallback_reason`) : seuls un timeout, une erreur
réseau, un 408/429/404/409/410, un 5xx, ou un code fournisseur de type « limite de tokens » /
« modèle indisponible » autorisent la bascule. Une erreur d'authentification, de validation ou un
bug local **ne rebascule jamais** — sinon la même erreur serait payée trois fois.

`max_retries=0` sur les paliers 2 et 3 est délibéré : le retry interne du SDK doublait la latence
(175 s observés pour un budget de 90 s) pendant que le client avait déjà abandonné.

> Les variables `OPENROUTER_*`, `AI_FALLBACK_MODEL` et `AI_FALLBACK_MODEL_2` sont conservées pour la
> compatibilité des déploiements existants mais **ne font plus partie de la chaîne active**.
> Les commentaires de `core/config.py` documentent, modèle par modèle, pourquoi chaque candidat écarté
> l'a été (410 Gone, 429 immédiat, timeout à 50/90 s, 404 sur le compte). À lire avant d'en réactiver un.

### 4.2 Modèles de vision / OCR

| Modèle | Rôle |
|---|---|
| **PP-DocLayoutV3** | Layout: columns, headings, tables and text blocks |
| **PaddleOCR-VL-1.5-0.9B** | Multilingual visual document recognition |
| Deskew (`preprocessing.py`) | Conditional image preprocessing |

The isolated runtime preserves native block labels and reading order. The
backend passes these identified blocks to the existing extraction LLM,
normalizes and validates the candidate data, and returns `CvImportDraft`.
All PDFs use VL layout analysis; DOCX keeps native extraction. See
[installation and configuration](ocr-runtime/README.md). Dates retain their
source precision; the existing storage adapter uses an ISO date plus a
precision field, which prevents the UI from displaying invented components.

### 4.3 Modèles de matching (sans LLM)

`services/job_matching.py` calcule un **Match Score pondéré** entièrement déterministe — donc
gratuit, instantané et explicable :

- **TF-IDF + similarité cosinus** pour la proximité sémantique CV ↔ offre
- Scores par dimension : compétences, années d'expérience, niveau d'études, localisation, intitulé
- Chaque score produit des **raisons lisibles** (`_build_reasons`) affichées à l'utilisateur

### 4.4 Modèles de données (domaine)

`backend/app/models_mongo/` — mappers purs document ↔ objet, **sans aucune requête** :

```text
User        (role: user | admin, is_active)
Cv          ├─ personal (nom, contact, photo, liens…)
            ├─ experiences[]      ── missions[], achievements[], technologies[]
            ├─ education_entries[]
            ├─ skills[]           ── catégorie, niveau, années
            ├─ languages[]        ── échelle descriptive ou CECRL
            ├─ certifications[]
            ├─ projects[]
            ├─ custom_sections[]  ── sections libres définies par l'utilisateur
            ├─ style / template   ── mise en forme et modèle choisi
CvVersion   (historique chaîné par parent_id, max 20 versions, undo/redo)
JobOffer    (offre normalisée + dedup_key + status)
ScrapingRun (état d'une exécution : running / success / partial / failed)
AdminNotification
```

Toutes les dates supportent une **précision partielle** (`start_date_precision`) : un CV importé
mentionne souvent « 2021 » ou « mars 2021 », jamais un jour exact.

### 4.5 Modèles de CV (rendu)

17 modèles dans `services/cv_template_catalog.py` : les 9 modèles TunWork et 8 compositions Cavi,
avec 4 types de mise en page (`single`, `two_column`, `sidebar`, `header_band`) :

| Famille | Cible |
|---|---|
| **Executive** (classic / modern / premium) | Marché européen, postes à responsabilité |
| **ATS canadien** (classic / modern / minimal) | Mise en page mono-colonne, lisible par les robots |
| **Europass** (classic / modern / compact) | Format normalisé européen |
| **Cavi / Collection créative** (modern, executive, creative, ats, nordic, minimalist, tech_dark, compact_pro) | Huit compositions adaptées aux données et au rendu natifs |

Le catalogue est **côté serveur** ; le frontend utilise les layouts React natifs et `CaviLayout`
(`components/cv-preview/layouts/`) pilotés par les métadonnées du catalogue.

Le workflow, le mapping JSON, les contrôles de propriété et les tests sont détaillés dans
[CAVI_INTEGRATION.md](CAVI_INTEGRATION.md).

---

## 5. Patterns d'architecture

### 5.1 Frontend — flux de données unidirectionnel en 5 couches

```text
app/          pages fines, composition pure — aucune logique métier
  └─▶ components/     présentation, ZÉRO fetch direct
        └─▶ context/ + hooks/     état et orchestration
              └─▶ services/       HTTP centralisé (apiClient.ts)
                    └─▶ types/ + utils/     domaine, fonctions pures testées
```

**Patterns appliqués :**

- **Client HTTP unique** (`services/apiClient.ts`) — tout `fetch` y passe. Point unique pour les
  timeouts différenciés (30 s standard / 200 s IA / 870 s import / 45 s export), la détection
  hors-ligne, la classe `ApiError` (status + erreurs par champ) et les messages contextualisés
  502/503/504/413. `credentials: "include"` : **aucun token ne transite par JavaScript**.
- **Provider + hook gardien** — `AuthContext`, `CvEditorContext`, `ToastContext`, chacun avec son
  hook (`useAuth`, `useCvEditor`, `useToast`) qui **échoue explicitement** hors de son provider.
- **Autosave multi-canal** — chaque section répétable a son propre canal d'autosave debouncé
  (`useSectionChannel` + `useDebouncedAutosave`) : une seule écriture en vol par canal, re-file
  après échec, `keepalive` au démontage. Le statut global est **agrégé** des 8 canaux
  (`SaveStatusIndicator`).
- **Bulk-replace plutôt que CRUD par item** — une section répétable se sauvegarde avec un seul
  `PUT /cv/{id}/experiences` qui remplace le tableau entier. Réordonnancement, suppression et
  édition deviennent la même opération, sans réconciliation d'IDs côté client.
- **`client_id` comme source de vérité locale** — les entrées en cours d'édition sont clés sur un id
  client stable (`utils/cvClientId.ts`), ce qui survit à un remplacement complet du tableau serveur.
- **État UI homogène** — `{ data | null, loadError | null, isLoading }` partout, avec trois rendus
  distincts : erreur / skeleton / vide. Toute erreur est également toastée.
- **Primitives UI** — 16 composants dans `components/ui/` (Button, Input, Modal avec focus trap,
  Menu, Tabs, Pagination, Skeleton…), en CSS Modules, avec un soin particulier sur ARIA.

### 5.2 Backend — architecture en couches

```text
api/routers/     HTTP in/out uniquement, traduction exception métier → code HTTP
      │   Depends(get_db), Depends(get_current_user | get_current_admin)
      ▼
services/        logique métier, exceptions métier typées
      │   pymongo direct
      ▼
models_mongo/    mappers purs document ↔ objet (aucune requête)
schemas/         validation Pydantic des payloads
```

**Patterns appliqués :**

- **Routers fins** — ils délèguent aux services et ne portent aucune règle métier.
- **Exceptions métier typées par domaine** (`AuthError`, `CvNotFoundError`, `OcrUnavailableError`,
  `OcrBusyError`, `AIServiceUnavailableError`, `SourceBlockedError`…) traduites en codes HTTP.
  Trois **handlers globaux** dans `main.py` garantissent un format uniforme `{message, errors?}` —
  y compris un catch-all qui empêche toute fuite de détail technique au client.
- **Injection de dépendances FastAPI** — `Depends(get_db)` est le seul point d'accès à la base, ce
  qui permet de la remplacer intégralement par mongomock en test
  (`app.dependency_overrides[get_db]`), sans mock dispersé dans le code.
- **Auth en deux dépendances chaînées** — `get_current_admin` s'appuie sur `get_current_user` plutôt
  que de redécoder le token : un seul chemin d'authentification dans toute l'application.
- **Compteurs auto-incrémentés** (`models_mongo/counters.py`) — MongoDB n'a pas de `SERIAL` ; le
  pattern standard (collection `counters` + `$inc` atomique) préserve des `_id` entiers, dont
  dépendent le JWT (`sub`), les routes (`cv_id: int`) et les types frontend.
- **Registre + classe abstraite pour les sources de scraping** (`scraping/base.py::ScrapingSource`) —
  ajouter un site = implémenter 2 méthodes et l'enregistrer dans `SOURCE_REGISTRY`. Aucune autre
  partie du pipeline (normalisation, dédup, persistance, runs, API, UI) ne change.
- **Catalogue déclaratif** (`cv_template_catalog.py`, `cv_style_catalog.py`, `ai/improve_options.py`) —
  modèles, réglages de style et options d'amélioration sont des données, pas du code.
- **Prompts versionnés dans le code** (`ai/prompts.py`) — revus en diff comme le reste.

### 5.3 Patterns métier transverses

**Proposition/application (anti-hallucination).**
Aucune route IA n'écrit dans le CV. Le LLM renvoie des *proposals* typées, ciblant des chemins de
document précis ; `cv_proposal_service.py` les applique **après validation** que chaque fait est
traçable au profil existant. L'utilisateur voit un diff mot à mot (`utils/wordDiff.ts`) avant
d'accepter.

**Import vérifiable par la confiance.**
Le LLM renvoie, pour chaque champ extrait, un score de confiance et une preuve textuelle :

| Confiance | Traitement |
|---|---|
| ≥ 0,8 | Champ rempli |
| 0,6 – 0,8 | Champ rempli, marqué **à vérifier** |
| < 0,6 | Champ **laissé vide** — mieux vaut un trou qu'une invention |

Les scores restent **backend-only** : l'utilisateur voit un état à vérifier, pas un pourcentage.
La vérification se fait dans le **même appel** que l'extraction (self-verify), pas en doublant la latence.

**Dégradation explicite, jamais silencieuse.**
Chaque étape a un échec nommé : `422` document invalide, `503` OCR occupé, `504` délai dépassé,
`ai_structured=false` si le LLM est indisponible (l'import produit alors un brouillon texte brut
plutôt que rien).

**Versioning sans transactions.**
MongoDB n'est pas garanti en replica set ici, donc pas de transactions : `cv_version_service.py`
**ordonne ses écritures** de façon à rester cohérent même si le processus est interrompu au milieu.
Même logique au démarrage pour le scraping — `reset_orphaned_running_runs` libère le verrou d'un run
tué en plein vol (index partiel unique par source).

**Proxy same-origin plutôt que CORS navigateur.**
Le frontend appelle `/api/*` sur sa propre origine ; Next.js réécrit vers le backend. Le cookie
httpOnly fonctionne sans `SameSite=None`, et aucun préflight CORS n'est nécessaire depuis le
navigateur. Le `proxyTimeout` est porté à **900 s** — au-dessus du timeout client (870 s, lui-même > OCR max 660 s + budget IA 170 s), pour que
ce soit le client qui abandonne avec un message clair, plutôt que le proxy avec un 500 opaque.

---

## 6. Structure du dépôt

```text
AI_Cv_Genarator/
├── frontend/                      # Next.js 14 — App Router
│   ├── app/                       # routes : login, register, dashboard, cv/[id], jobs, admin
│   ├── components/
│   │   ├── ui/                    # 16 primitives (+ *.module.css)
│   │   ├── cv-editor/             # shell, ComposePanel, sections/, design/, template/, ai-hub/, improve/, dnd/
│   │   ├── cv-preview/            # rendu du CV : layouts/ (3) + sections/
│   │   ├── cv-import/ · jobs/ · admin/ · dashboard/ · auth/ · layout/ · home/
│   ├── context/                   # AuthContext, CvEditorContext, ToastContext
│   ├── hooks/                     # useAuth, useCvEditor, useDebouncedAutosave, useLocalValue, useToast
│   ├── services/                  # apiClient + services de domaine (auth, cv, ai, jobs, admin…)
│   ├── types/ · utils/            # domaine typé, fonctions pures testées
│   └── vitest.config.ts
│
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI, lifespan, handlers d'erreurs globaux
│   │   ├── core/                  # config.py (settings typés), security.py (JWT/bcrypt)
│   │   ├── database/mongo.py      # connexion, get_db, création des index
│   │   ├── api/
│   │   │   ├── deps.py            # get_current_user / get_current_admin
│   │   │   └── routers/           # auth, cv, cv_sections, cv_templates, cv_versions,
│   │   │                          # cv_import, cv_improve, ai, jobs, admin*, 12 routers
│   │   ├── schemas/               # 17 modules Pydantic
│   │   ├── models_mongo/          # mappers documents ↔ objets
│   │   └── services/              # 21 modules métier + 2 sous-packages
│   │       ├── ai/                # client.py, prompts.py, service.py, improve_options.py
│   │       └── scraping/          # base, http, jsonld, normalizer, dedup, sanitize,
│   │                              # repository, runner, browser, notifications, sources/
│   ├── tests/                     # 30 suites pytest (mongomock)
│   └── scripts/                   # seed_admin, migration Postgres → MongoDB,
│                                  # backfill_template_id, capture_source_fixture
│
├── ocr-runtime/                   # service PaddleOCR isolé (server.py, runtime_config.yaml, scripts PS)
├── job_db/                        # jeu d'offres statique (fallback du matching)
├── docker-compose.yml             # MongoDB uniquement
├── start-dev.bat                  # lance OCR + backend + frontend
└── .env.example
```

---

## 7. Installation et lancement

### Prérequis

- **Python >= 3.10** pour le runtime PaddleOCR-VL-1.5
- **Node.js 18+**
- **MongoDB 7** — via Docker (`docker compose up -d mongo`) ou service natif
- Au moins **une clé LLM** parmi `BASETEN_API_KEY`, `AI_API_KEY` (NVIDIA), `GEMINI_API_KEY`

### Configuration

```bash
cp .env.example .env
# Renseigner au minimum : JWT_SECRET_KEY et une clé LLM
python -c "import secrets; print(secrets.token_urlsafe(48))"   # pour JWT_SECRET_KEY
```

### Backend

```bash
cd backend
python -m venv venv && venv\Scripts\activate     # Windows
pip install -r requirements.txt
python -m playwright install chromium            # requis pour l'export PDF/PNG
python scripts/seed_admin.py                     # crée le premier compte admin
uvicorn app.main:app --reload --port 8000
```

### Runtime OCR

```bash
cd ocr-runtime
powershell -ExecutionPolicy Bypass -File .\setup.ps1           # venv + dépendances
powershell -ExecutionPolicy Bypass -File .\download_models.ps1 # modèles PaddleOCR
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

> Le runtime charge son modèle au démarrage et met **environ une minute** avant de répondre.
> Tant qu'il n'est pas prêt, l'import d'un CV renvoie un `503` explicite.

### Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
```

### Tout en une commande (Windows)

```bash
start-dev.bat      # ouvre 3 fenêtres : OCR, backend, frontend
```

MongoDB n'est pas géré par ce script : le démarrer avant.

### Points d'entrée

| URL | Contenu |
|---|---|
| http://localhost:3000 | Application |
| http://127.0.0.1:8000/api/docs | Documentation OpenAPI interactive |
| http://127.0.0.1:8000/api/health | Sonde de santé |
| http://127.0.0.1:8080 | Runtime OCR |

---

## 8. Tests

```bash
cd backend && pytest       # 30 suites : auth, cv, versions, sections, import, improve,
                           # ai, ats, matching, ocr, templates, admin, scraping (9 suites)
cd frontend && npm test    # Vitest : utils purs + intégration du shell éditeur
```

Le backend tourne intégralement sur **mongomock** (aucune instance MongoDB requise en test) grâce à
`app.dependency_overrides[get_db]` dans `tests/conftest.py`.

**Trous connus** : `apiClient.ts` et `useDebouncedAutosave.ts` ne sont pas testés ; aucune
configuration mypy/ruff/flake8 n'est forcée côté Python.

---

## 9. Sécurité

| Mesure | Mise en œuvre |
|---|---|
| Mots de passe | bcrypt, avec garde explicite sur la limite de 72 octets |
| Session | JWT signé HS256, transporté en **cookie httpOnly `SameSite=Lax`** (repli Bearer) |
| XSS sur token | Impossible : aucun token accessible en JavaScript |
| Énumération de comptes | Réponse à temps constant à la connexion |
| Fuite technique | Handler catch-all — le client ne reçoit jamais une stack trace |
| HTML externe | Descriptions d'offres scrapées assainies par **nh3** avant stockage et affichage |
| Uploads | Vérification des *magic bytes*, pas seulement du `Content-Type` ; taille plafonnée (10 Mo import, 5 Mo photo) |
| Secrets | Uniquement via l'environnement ; `get_settings()` **refuse de démarrer** en production avec le `JWT_SECRET_KEY` par défaut |
| Politesse du scraping | User-Agent identifiable, délai entre requêtes, concurrence et nombre de pages plafonnés |

---

## 10. Limites connues

Détaillées et priorisées dans [TODO.md](TODO.md) :

1. `cv_import_service.py` (1357 lignes) cumule 6 responsabilités, dont un mini-moteur JSONPath maison.
2. Deux routers (`cv_improve.py`, `cv_versions.py`) écrivent directement dans MongoDB — franchissement
   de la frontière router/service.
3. Helpers dupliqués entre routers (`_get_owned_cv` ×5, `_checked_to_read` ×2).
4. Frontend : `hydrateCv` dupliqué ×3 dans `services/` ; `DesignPanel.tsx` mélange 5 responsabilités
   et réimplémente une autosave debouncée au lieu de réutiliser le hook.
5. Pas de couche repository — le couplage à pymongo est diffus, quoique contrôlé (une collection par service).
6. Pas de linting ni de type-checking forcé côté Python.
7. Le repli navigateur du scraping (Playwright) est désactivé par défaut : coût mémoire trop élevé sur
   la machine de développement (8 Go).
