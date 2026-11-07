# Agent Mission — Cavi AI Architecture Migration

> **Destinataire :** Claude Sonnet, agent d'implémentation.
> **Statut du document :** plan d'exécution autoritatif, rédigé le 2026-10-03 après lecture du code.
> **Règle de priorité des sources :** CODE ACTUEL > `audit_api.html` > screenshot > documentation historique.
> **Marqueurs de certitude :** `[CONFIRMED]` preuve directe dans le code · `[INFERRED]` déduction indirecte · `[AUDIT]` repris de `audit_api.html` · `[SCREENSHOT]` issu du diagramme fourni · `[UNKNOWN]` non déterminable.
> **Secrets :** aucune valeur de clé n'apparaît dans ce document. Notation utilisée : `GEMINI_API_KEY_n=[REDACTED]`.

---

## 1. Executive Summary

**Problème.** Le dépôt contient un dossier `cavi/` (application Vite/React et backend FastAPI autonome), listé dans `.gitignore` et non branché sur TunWork. Ce dossier conserve une **seconde stack IA** qui appelle Google Gemini directement :
- depuis le **navigateur** (`fetch` avec la clé dans l'URL) ;
- depuis un backend Cavi séparé (`httpx`).

Ces deux chemins contournent l'authentification, le quota, le suivi `ai_usage` et la validation de TunWork. `[CONFIRMED]`

**Constat principal de l'analyse.** La migration fonctionnelle de Cavi vers TunWork est **déjà faite**. Toutes les fonctionnalités utiles de Cavi ont un équivalent natif qui passe par la chaîne IA canonique :
- génération, amélioration de texte, ATS, 8 modèles, design, vues, export, JSON.

Les fonctionnalités Cavi non reprises ont été **abandonnées volontairement** parce qu'elles sont dangereuses ou remplacées :
- moteur heuristique qui invente un CV ;
- CV d'exemple fictifs ;
- export PDF par capture html2canvas.

`[CONFIRMED]` par le code : `cavi_api.py`, `cavi_api_service.py`, `cv_workspace*.py`, `cavi_import.py`, `CaviLayout.tsx`, `cv_template_catalog.py`, `ComposePanel.tsx`, `CvEditorShell.tsx`, `ats_service.py`. Corroboré par `CAVI_INTEGRATION.md`.

**Cause racine.** L'intégration a été faite par **réécriture** dans TunWork, ce qui est la bonne approche. En revanche, la copie source `cavi/` a été laissée dans l'arborescence comme référence, avec :
- ses clés codées en dur ;
- son `.env` ;
- son bundle compilé `dist/`.

Elle n'a été masquée de Git que par `.gitignore`. `[CONFIRMED]` (`.gitignore:41-44`).

**Risque actuel.**
1. **P0 — Clés Gemini identiques entre Cavi et le backend actif.** Les 3 clés codées en dur dans `cavi/` sont les mêmes que les 3 clés de `GEMINI_API_KEYS` dans `backend/.env` : `[AUDIT]` comparaison 3/3 faite sans afficher les valeurs, `[CONFIRMED]` par la ré-exécution de cet audit. Quiconque a eu l'archive ou le bundle `cavi/cavi/dist/` peut consommer le quota de production.
2. **P1 — Route Cavi sans quota.** `POST /api/resume/improve-text` appelle le LLM avec une simple session, sans quota ni rate-limit. Il en va de même pour `/api/ai/summary`, `/api/ai/rewrite` et `/api/ai/experience/improve`, qui relèvent du durcissement global. `[CONFIRMED]`
3. **P2 — Fonctions privées de `services/ai/service.py` utilisées hors du module.** Les services issus de Cavi appellent `_complete_with_model`, `_complete` et `_extract_json` directement. Leurs prompts restent en dehors de `prompts.py`. `[CONFIRMED]`

**Architecture cible.** Elle existe déjà pour le code actif :

Navigateur → Next.js → `/api/*` → FastAPI → routeur (auth, propriété, validation, quota/rate-limit, `usage_context`) → service métier → `services/ai/service.py` → `services/ai/client.py` → Gemini.

Le travail restant ne consiste **pas** à migrer des fonctionnalités. Il consiste à :
- (a) neutraliser les secrets ;
- (b) aligner la gouvernance de la route Cavi restante ;
- (c) canoniser l'accès au cœur IA et aux prompts ;
- (d) prouver puis retirer la dépendance au dossier legacy.

> **Réponse à la question centrale.** Si `cavi/` est supprimé demain, **aucune fonctionnalité de l'application TunWork ne disparaît**. Aucun import ni build ne référence `cavi/` `[CONFIRMED]`. On perd seulement :
> - l'application autonome Cavi (Vite + son backend), qui n'est pas déployée par ce dépôt `[INFERRED]` ;
> - des fichiers de référence historique.
>
> Les modifications nécessaires pour que 100 % des fonctionnalités Cavi utiles passent par l'architecture canonique sont les tâches T01 à T10 ci-dessous. Elles portent sur la gouvernance et la sécurité, pas sur des réécritures fonctionnelles.

---

## 2. Sources of Truth

| Source | Rôle | Remarque |
|---|---|---|
| Code `backend/app/**`, `frontend/**` | Vérité principale | Lu pour cet audit |
| Code `cavi/cavi/**` (hors `node_modules`) | Legacy à évaluer | Gitignored ; lu intégralement sauf les lignes contenant des secrets |
| `backend/tests/**`, `frontend/**/*.test.tsx` | Contrats existants | `test_cavi_api.py`, `test_cv_workspace.py`, `test_ai.py`, `test_ai_quota.py`, `test_ai_usage_tracking.py` |
| `audit_api.html` (racine) | Audit précédent | Findings C-1, H-1, M-3, L-2, I-5, I-6 pertinents ici |
| Screenshot d'architecture | Hypothèse initiale | Confirmé, avec une correction (voir §3) |
| `CAVI_INTEGRATION.md` | Historique de migration | Corroboré par le code. Il cite `.integration-reference/`, **absent du workspace** `[CONFIRMED]` |
| `.gitignore` | Statut Git | `cavi/` ignoré (l. 43-44) ; `.integration-reference/` ignoré (l. 41-42) |
| Git | Historique | **`[UNKNOWN]` : la copie analysée ne contient pas de `.git`**, donc `git ls-files` et l'historique ne sont pas vérifiables |

---

## 3. Confirmed Current Architecture

```mermaid
flowchart TD
  B[Navigateur<br/>frontend Next.js] -->|/api/* same-origin| P[Proxy Next.js<br/>next.config.mjs rewrites]
  P --> F[FastAPI backend/app/main.py]
  F --> R1[routers/ai.py<br/>/ai/summary /ai/rewrite /ai/experience/improve]
  F --> R2[routers/cv_improve.py<br/>/cv/id/improve/content|form]
  F --> R3[routers/cv_import.py<br/>/cv/import]
  F --> R4[routers/cv_workspace.py<br/>/cv/id/compose, /import-json, /content]
  F --> R5[routers/cavi_api.py<br/>/resume/generate /resume/improve-text /ats/evaluate]
  R2 & R3 & R4 & R5 --> Q[ai_quota_service<br/>3 essais / 24 h]
  R1 & R2 & R3 & R4 & R5 --> U[ai/usage_context.track]
  R1 --> S0[ai/service.py fonctions publiques]
  R2 --> S0
  R3 --> S1[cv_import_service.build_draft]
  R4 --> S2[cv_workspace_service.generate]
  R5 --> S3[cavi_api_service]
  S1 --> S0
  S2 -->|ai._complete, ai._extract_json| C
  S3 -->|ai._complete_with_model, ai._complete, ai._extract_json| C
  S0 --> C[ai/service.py::_complete_with_model<br/>chaîne modèles × clés, budget 170 s]
  C --> K[ai/client.py::get_gemini_clients<br/>OpenAI SDK, base_url Gemini]
  K --> G[(Google Gemini<br/>API OpenAI-compatible)]
  C --> M[(MongoDB ai_usage)]
  Q --> M2[(MongoDB ai_generation_attempts)]
  S1 --> O[ocr_service → runtime OCR local]
```

**Point d'appel LLM canonique.** `backend/app/services/ai/service.py:212-358` (fonction `_complete_with_model`) `[CONFIRMED]`.
- C'est le **seul** appel au SDK dans le code actif : `tier.client.chat.completions.create(**create_kwargs)` à la ligne 257.
- Le screenshot est donc **confirmé** sur ce point `[SCREENSHOT]` → `[CONFIRMED]`.
- **Exception (accès, pas appel)** : `cavi_api_service.py:159-161,193` et `cv_workspace_service.py:97,104` appellent les fonctions **privées** du module (`_complete_with_model`, `_complete`, `_extract_json`) au lieu d'une API publique. L'appel réseau reste centralisé, seul l'encapsulage est contourné.

**Choix des modèles et des clés** `[CONFIRMED]` :
- `core/config.py:113-140` : `GEMINI_MODEL` puis `GEMINI_FALLBACK_MODELS` ; pool `GEMINI_API_KEY` + `GEMINI_API_KEYS`.
- `service.py:65-79` (`_build_attempt_chain`) : chaque modèle est essayé avec chaque clé.
- `client.py:11-27` : un client `OpenAI(base_url=GEMINI_BASE_URL, max_retries=0)` par clé.

**Propagation des erreurs** `[CONFIRMED]` :
- `service.py:109-137` (`_fallback_reason`) détermine les erreurs qui déclenchent le repli ;
- les erreurs non éligibles lèvent `AIServiceUnavailableError` ;
- les routeurs convertissent en 503 via `_unavailable()` (`ai.py:38-42`), réutilisé par `cavi_api.py:15` et `cv_workspace.py:8`.

**Comptabilisation des appels** `[CONFIRMED]` :
- `usage_context.track(db, user_id, feature, cv_id)` se pose dans le corps de la route (`usage_context.py:46-53`).
- `record()` est appelé pour chaque réponse fournisseur (`service.py:300-306`). Il insère dans `ai_usage` les champs `user_id, cv_id, feature, provider, model, input_tokens, output_tokens, total_tokens, outcome, latency_ms, raw_usage, created_at` (`usage_context.py:113-151`).

**Application du quota** `[CONFIRMED]` :
- `ai_quota_service.reserve_attempt` est appelé **avant** l'appel IA (`ai_quota_service.py:140-199`). Il fait une insertion puis vérifie un rang (3 essais / 24 h glissantes, par profil **et** par appareil HMAC).
- `finalize_attempt` est appelé après l'appel et ne libère jamais l'essai (l. 202-210).
- La portée `generate` est isolée (l. 156-159). Elle est partagée par `/cv/{id}/compose` et `/resume/generate`.

**Appels LLM qui échappent au quota** `[CONFIRMED]` :

| Route | Fichier | Feature `ai_usage` |
|---|---|---|
| `POST /api/resume/improve-text` | `cavi_api.py:52-64` | `rewrite` |
| `POST /api/ai/summary` | `ai.py:71-82` | `summary` |
| `POST /api/ai/rewrite` | `ai.py:85-94` | `rewrite` |
| `POST /api/ai/experience/improve` | `ai.py:97-112` | `experience_improve` |

**Usage de l'OCR** `[CONFIRMED]` : uniquement `POST /api/cv/import`, via `cv_import_service.extract_document` → `ocr_service.extract_document`.

**Rôle de MongoDB dans l'IA** `[CONFIRMED]` :
- `ai_generation_attempts` (quota) ;
- `ai_usage` (tokens) ;
- `cvs` et versions (écriture uniquement par une action explicite : `/proposals/apply`, `PUT /cv/{id}/content`) ;
- `billing_rate_limits` (rate-limit générique, index TTL créé au démarrage, `database/mongo.py:68-69`).

**Correction apportée au screenshot.** Le screenshot place `cavi/` comme une architecture parallèle **active**. Elle n'est en réalité référencée par aucun import ni build de `backend/` ou `frontend/` `[CONFIRMED]` : recherche `cavi/` → seules des occurrences de noms (`cavi_api`, `cavi_import`, `CaviLayout`, ids `cavi_*`) existent, jamais de chemin vers le dossier. Elle reste exécutable de manière autonome `[CONFIRMED]` (`cavi/cavi/backend/run.py:17`, `cavi/cavi/package.json` scripts `dev`/`build`).

---

## 4. Legacy Cavi Architecture

```mermaid
flowchart TD
  subgraph CaviFront[cavi/cavi/src — Vite React]
    APB[AiPromptBar.tsx:26] --> API[services/api.ts generateResumeApi]
    EXP[ExperienceForm.tsx:85] --> API2[services/api.ts improveTextApi]
    PIF[PersonalInfoForm.tsx:26] --> API2
    APP[App.tsx:22] --> ATS[utils/atsScorer.ts — client]
    API -->|fetch localhost:8000/api/resume/generate| CB
    API2 -->|fetch localhost:8000/api/resume/improve-text| CB
    API -->|si échec| AIS[services/aiService.ts]
    API2 -->|si échec| AIS
    AIS -->|fetch ...:generateContent?key=REDACTED| G[(Google Gemini)]
    AIS -->|si échec| H[smartHeuristicParser<br/>CV inventé]
  end
  subgraph CaviBack[cavi/cavi/backend — FastAPI autonome]
    CB[routes/resume.py] --> GS[services/gemini_service.py]
    GS -->|httpx ...:generateContent?key=REDACTED| G
    GS -->|si échec| H2[_fallback_heuristic_parse<br/>CV inventé]
    CBA[routes/ats.py] --> AS[services/ats_service.py]
  end
```

**Fichiers concernés** `[CONFIRMED]`, avec les lignes utiles :

| Fichier | Contenu |
|---|---|
| `cavi/cavi/src/services/aiService.ts` | l. 4-16 : `API_KEYS_POOL` (3 clés `[REDACTED]`) + rotation ; l. 18 : modèles `gemini-3.6-flash, gemini-3.5-flash, gemini-3.7-flash, gemini-flash-latest` ; l. 23-75 : `callGeminiApi` (fetch navigateur, timeout 20 s, `temperature 0.2`, `maxOutputTokens 6000`, `responseMimeType application/json`) ; l. 80-195 : `smartHeuristicParser` (identité, entreprises, diplôme, compétences et langues **fabriqués**) ; l. 200-368 : `generateResumeFromPrompt` ; l. 373-398 : `improveWithAi`, dont le repli **fabrique un gain « mesurable »** |
| `cavi/cavi/src/services/api.ts` | l. 5 : `BACKEND_URL = 'http://localhost:8000/api'` ; l. 22-51 : génération backend puis repli client ; l. 56-82 : amélioration de texte idem ; l. 87-104 : `evaluateAtsApi` (**jamais appelé**) ; l. 10-17 : `checkBackendHealth` (**jamais appelé**) |
| `cavi/cavi/backend/app/config.py` | l. 24-27 : `os.getenv("GEMINI_API_KEY_n", "[REDACTED]")` (clés par défaut **codées en dur**) ; l. 14 : `HOST` par défaut `0.0.0.0` |
| `cavi/cavi/backend/app/services/gemini_service.py` | l. 27-80 : appel `httpx` direct, timeout 22 s ; l. 71 : journalise `response.text[:200]` ; l. 100-240 : normalisation avec **valeurs fabriquées** (`"Avancé"`, `"Courant / C1"`, `"Organisme Agréé"`, `"2023"`, `"Contributeur"`) ; l. 242-335 : heuristique qui invente un CV ; l. 350 : règle de prompt « déduis ou complète avec des informations réalistes » ; l. 469-471 : repli d'amélioration qui invente un résultat |
| `cavi/cavi/backend/app/main.py` | l. 15-21 : CORS `allow_origins=["*"]` + `allow_credentials=True` |
| `cavi/cavi/backend/app/api/routes/resume.py` | l. 21-22 et 36-37 : `HTTPException(500, detail=f"...{str(e)}")`, ce qui expose le texte des exceptions |
| `cavi/cavi/backend/check_models.py` | l. 9-17 : liste de clés en dur + appel `.../models?key=` |
| `cavi/cavi/backend/.env` | variables `PORT, HOST, CORS_ORIGINS, GEMINI_API_KEY_1..3=[REDACTED]` |
| `cavi/cavi/dist/assets/index-Dxmt4ekC.js` | bundle compilé contenant le pool de clés (l. 310) |
| `cavi/cavi/backend/test_backend.py` | script manuel qui appelle le vrai service (pas un test pytest isolé) |

**Pas de `VITE_*` ni d'`import.meta.env`** dans `cavi/cavi/src` `[CONFIRMED]` : les clés sont des constantes littérales, pas des variables d'environnement Vite.

**Note** `[INFERRED]` : Cavi et TunWork écoutent tous deux sur le port 8000 (`run.py:17`, `start-dev.bat`). Si l'application Vite de Cavi tourne pendant que TunWork tourne, ses appels arrivent sur `/api/resume/*` de TunWork **sans cookie**, reçoivent un 401, puis basculent sur l'appel navigateur direct à Google et sur l'heuristique.

---

## 5. Root Cause Analysis

1. **La migration a réécrit Cavi au lieu de le brancher.** C'est le bon choix et il est documenté (`CAVI_INTEGRATION.md`, sections « Audit et décision » et « Routes du backend Cavi servies par TunWork »). La source a cependant été conservée « pour référence » **dans** l'arbre du projet.
2. **`.gitignore` a servi de mécanisme de sécurité.** Il empêche le versionnage, mais pas :
   - la distribution du dossier par zip ou archive (la présente copie le contient) ;
   - l'exécution locale ;
   - la réutilisation des clés : le commentaire de `config.py:115` « Pool de cles repris de Cavi » montre que les **mêmes** clés ont été recopiées dans `backend/.env`.
3. **Les clés n'ont pas été renouvelées** après migration, alors que `CAVI_INTEGRATION.md:11` demande leur révocation. `[CONFIRMED]` : elles sont identiques. `[UNKNOWN]` : leur validité actuelle.
4. **Gouvernance incomplète de la couche de compatibilité.** `/resume/generate` a reçu le quota `generate`, mais `/resume/improve-text` a été aligné sur `/ai/rewrite`, qui n'a lui-même aucun quota (finding H-1 de `audit_api.html`).
5. **Raccourcis d'implémentation.** Les services de compatibilité accèdent aux fonctions privées du cœur IA et définissent leurs prompts localement (`cavi_api_service.py:42-57,176-188`, `cv_workspace_service.py:72-95`).

**Pourquoi c'est un problème :**
- deux chemins vers le fournisseur avec les mêmes credentials ;
- absence d'auth, de quota et de tracking sur ces chemins ;
- fabrication de données dans le legacy ;
- source de vérité ambiguë pour un futur contributeur, qui pourrait « re-brancher » Cavi.

---

## 6. Cavi → TunWork Feature Parity Matrix

| # | Fonctionnalité Cavi | Legacy source | Existe dans TunWork ? | Implémentation actuelle | Écart | Décision |
|---|---|---|---:|---|---|---|
| F01 | Notes libres → CV complet | `AiPromptBar.tsx:26`, `api.ts:22-51`, `gemini_service.py:337-444` | Oui | `ComposePanel.tsx:58-73` → `POST /api/cv/{id}/compose` (`cv_workspace.py:55-77`) → `cv_workspace_service.generate` (l. 69-115) ; compat `POST /api/resume/generate` (`cavi_api.py:26-49`) | Proposition validée, écriture séparée, quota `generate` | ALREADY_MIGRATED |
| F02 | 5 tons (professional, executive, creative, concise, impactful) | `AiPromptBar.tsx:41-47` | Oui | `ComposePanel.tsx:18-19` ; schéma `CaviTone` | — | ALREADY_MIGRATED |
| F03 | Langue fr/en + optimisation 1 page | `AiPromptBar.tsx:16`, `requests.py:11-18` | Oui | `ComposePanel.tsx:31-32,119-120` ; `one_page_fit` | — | ALREADY_MIGRATED |
| F04 | Exemples de prompts (presets) | `PromptPresets.tsx` | Oui (réécrit) | `ComposePanel.tsx:20-24,109-111` : guides **sans parcours fictif** | Contenu volontairement neutre | ALREADY_MIGRATED |
| F05 | Améliorer une puce d'expérience | `ExperienceForm.tsx:85` → `improveTextApi(...,'bullet')` | Oui | `ExperienceItemForm.tsx:189` → `AiMicroActionButton` → `POST /api/ai/rewrite` ; compat `POST /api/resume/improve-text` | Ton « impactful » de Cavi absent de l'UI native (actions `reformulate/shorten/professional/fix_spelling/ats_optimize`) | ALREADY_MIGRATED |
| F06 | Améliorer le résumé | `PersonalInfoForm.tsx:26` | Oui | `SummarySection.tsx:132` → `AiMicroActionButton` | idem F05 | ALREADY_MIGRATED |
| F07 | Améliorer une liste de compétences (`type='skills'`) | `requests.py:26`, `gemini_service.py:446-471` | Oui (backend seulement) | `schemas/cavi_api.py:171`, `cavi_api_service.improve_system_prompt` | Aucun appelant UI dans Cavi ni dans TunWork | KEEP_AS_IS |
| F08 | Score ATS client + modal + badge | `utils/atsScorer.ts`, `AtsModal.tsx`, `App.tsx:22` | Oui | `GET /api/cv/{id}/audit` (`cv_improve.py:438-473`) + `ats_service.ACTION_VERBS` (`ats_service.py:19-28`, « Cavi's bilingual action-verb heuristic ») + `AnalyzePanel` | Score natif plus riche | ALREADY_MIGRATED |
| F09 | Endpoint ATS backend | `routes/ats.py`, `services/ats_service.py` | Oui | `POST /api/ats/evaluate` (`cavi_api.py:67-69`, `cavi_api_service.evaluate_ats` l. 233-328) | Aucun appelant frontend dans le dépôt | ALREADY_MIGRATED |
| F10 | Health check | `routes/health.py`, `api.ts:10-17` | Oui | `GET /api/health` (`main.py:176-179`) | — | ALREADY_MIGRATED |
| F11 | Formulaires d'édition (perso, expériences, formations, compétences, projets, langues, certifs) | `components/editor/*` | Oui | `components/cv-editor/sections/*` | Modèle de données TunWork plus complet | ALREADY_MIGRATED |
| F12 | Personnalisation du thème (couleurs, polices, espacements) | `ThemeCustomizer.tsx`, `fontHelper.ts`, `layoutHelper.ts` | Oui | `components/cv-editor/design/DesignPanel.tsx` ; polices Outfit/Poppins (`styles/fonts.ts:123-124,151-152`) | — | ALREADY_MIGRATED |
| F13 | 8 modèles (Modern, Executive, Creative, ATS, Nordic, Minimalist, TechDark, CompactPro) | `components/templates/*` | Oui | `cv_template_catalog.py:388-408` (`CAVI_VARIANTS`, ids `cavi_*`) ; `templateRenderer.ts:19-26` ; `CaviLayout.tsx` | CSS Modules au lieu de Tailwind | ALREADY_MIGRATED |
| F14 | Vues partagée / éditeur / aperçu | `App.tsx:17,125-179` | Oui | `CvEditorShell.tsx:69,96` | — | ALREADY_MIGRATED |
| F15 | Indicateur et auto-ajustement 1 page | `PageFitIndicator.tsx`, `ResumePreview.tsx:122` | Oui | `useFitToOnePage.ts`, `fitLadder.ts` | Équivalence fonctionnelle `[INFERRED]` | ALREADY_MIGRATED |
| F16 | Export PDF (html2canvas/jsPDF) + impression | `services/pdfExport.ts` (l. 8 `printResume`, l. 24 `exportResumeToPdf`) | Remplacé | Export serveur Playwright (`cv_export_service.py`), texte sélectionnable | Technique client abandonnée | REMOVE |
| F17 | Export / import JSON | `pdfExport.ts` (l. 187 `exportResumeToJson`, l. 201 `importResumeFromJson`) | Oui | Export `tunwork-cv-v1` (`ComposePanel.tsx:82-101`) ; import `POST /api/cv/{id}/import-json` (`cv_workspace.py:30-45`) → `cavi_import.from_json` (`cavi_import.py:25`) qui accepte le format Cavi | — | ALREADY_MIGRATED |
| F18 | CV d'exemple pré-remplis | `data/sampleResumes.ts`, `Navbar.tsx:65-72` | Non | Aucun équivalent (recherche `sampleResume` dans `frontend/` : 0 résultat) | Données fictives présentées comme un CV | REMOVE |
| F19 | Réinitialiser / CV vierge | `App.tsx:58-84` | Oui | Création d'un nouveau CV via le tableau de bord | Ne détruit pas l'existant | ALREADY_MIGRATED |
| F20 | Repli heuristique (CV et texte inventés) | `aiService.ts:80-195,391-397`, `gemini_service.py:242-335,469-471` | Non (volontaire) | 503 explicite ; testé par `test_cavi_api.py::test_generate_unavailable_returns_503_instead_of_fake_resume` | Comportement dangereux | REMOVE |
| F21 | Rotation de clés + repli de modèles | `aiService.ts:12-16,26-71`, `gemini_service.py:22-80` | Oui | `service.py:65-79,233-358` ; testé par `test_ai.py::test_chain_tries_every_key_before_next_model` | Repli classifié + budget | ALREADY_MIGRATED |
| F22 | Appel direct navigateur → Google | `aiService.ts:33-57` | Non (volontaire) | Aucune clé ni appel fournisseur dans `frontend/` `[AUDIT]` + `[CONFIRMED]` | — | REMOVE |
| F23 | Clés en dur, `.env` Cavi, `check_models.py` | `config.py:24-27`, `.env`, `check_models.py`, `dist/` | Non | Pool `GEMINI_API_KEYS` dans `backend/.env` (non versionné) | **Mêmes valeurs** → rotation obligatoire | REMOVE |
| F24 | Icônes sociales / contacts | `common/SocialIcons.tsx` | Oui | `cv-preview/sections/ContactIcons.tsx` `[INFERRED]` | — | ALREADY_MIGRATED |
| F25 | Script de test manuel | `backend/test_backend.py` | Remplacé | `tests/test_cavi_api.py` (15 tests isolés), `tests/workspace_live_ai_smoke.py` (test réel opt-in) | — | REMOVE |
| F26 | Serveur FastAPI Cavi autonome (CORS `*`, port 8000, `0.0.0.0`) | `backend/app/main.py`, `run.py` | Remplacé | Routes servies par le FastAPI TunWork (`main.py:186`) | — | REMOVE |

**Totaux :** 26 éléments. 18 `ALREADY_MIGRATED`, 1 `KEEP_AS_IS`, 7 `REMOVE`, 0 `MIGRATE`, `MERGE`, `REWRITE` ou `NEEDS_INVESTIGATION` côté fonctionnel.

---

## 7. Already Migrated Cavi Features

**NE RECRÉE AUCUNE de ces fonctionnalités.** Elles existent, sont testées et passent par la chaîne canonique.

| Fonction | Où elle vit | Tests existants |
|---|---|---|
| Génération depuis des notes (natif) | `routers/cv_workspace.py:55-77`, `services/cv_workspace_service.py:69-115`, `components/cv-editor/ComposePanel.tsx` | `backend/tests/test_cv_workspace.py`, `frontend/components/cv-editor/ComposePanel.test.tsx` |
| Génération au format Cavi (compat) | `routers/cavi_api.py:26-49`, `services/cavi_api_service.py:153-173` | `test_cavi_api.py` (auth, absence de valeurs fabriquées, pas d'écriture, 503, quota partagé) |
| Amélioration de texte (compat) | `cavi_api.py:52-64`, `cavi_api_service.py:176-206` | `test_cavi_api.py::test_improve_text_*` |
| Amélioration de texte (natif) | `routers/ai.py:85-94`, `AiMicroActionButton.tsx` | `test_ai.py::test_rewrite_*` |
| ATS | `cavi_api.py:67-69` ; `cv_improve.py:438-473` ; `ats_service.py:19-28` | `test_cavi_api.py::test_ats_*`, `test_ats.py` |
| Import JSON Cavi | `cv_workspace.py:30-45`, `cavi_import.py` | `test_cv_workspace.py` |
| 8 modèles Cavi | `cv_template_catalog.py:388-408`, `CaviLayout.tsx`, `templateRenderer.ts:19-26` | `test_cv_templates.py`, `TemplateStep.test.tsx` |
| Chaîne multi-clés / multi-modèles | `service.py:65-79,212-358` | `test_ai.py` (l. 248-446) |
| Suivi des tokens | `usage_context.py` | `test_ai_usage_tracking.py` |
| Tests isolés du fournisseur | `tests/conftest.py:48-58` (`get_gemini_clients → ()`) | toutes les suites |

---

## 8. Missing Features to Integrate

**Fonctionnalités métier Cavi restant à migrer : aucune** `[CONFIRMED]` (voir §6).

**Travaux restants (gouvernance, sécurité, dette), qui ne sont pas des fonctionnalités :**
1. Rotation des clés et suppression des secrets du legacy (T01, T10). **MUST FIX FOR CAVI**
2. Garde-fou de régression : aucune clé ni appel fournisseur dans le frontend ou dans le code tracké (T02). **MUST FIX FOR CAVI**
3. Rate-limit sur `POST /api/resume/improve-text` (T03). **MUST FIX FOR CAVI**
4. Façade publique du cœur IA + prompts Cavi déplacés dans `prompts.py` (T05, T06). **MUST FIX FOR CAVI (P2)**
5. Contrôle anti-invention sur la sortie de `improve-text` (T07). **MUST FIX FOR CAVI (P2)**
6. Dépréciation documentée des routes de compatibilité sans client connu (T04). **MUST FIX FOR CAVI (P2)**
7. Même rate-limit pour `/api/ai/summary`, `/api/ai/rewrite`, `/api/ai/experience/improve` + bornes de listes (T09). **RECOMMENDED GLOBAL HARDENING**

Écart produit optionnel (P3, **décision humaine requise**) : exposer les tons Cavi (`impactful`, etc.) dans `AiMicroActionButton`. **NE PAS FAIRE sans décision.**

---

## 9. Target Architecture

```mermaid
flowchart TD
  B[Navigateur] -->|/api/* uniquement, aucune clé| N[Next.js proxy]
  N --> F[FastAPI]
  F --> G1{Garde-fous de route}
  G1 --> A1[get_current_user]
  G1 --> A2[_get_owned_cv si cv_id]
  G1 --> A3[Pydantic schemas]
  G1 --> A4[ai_quota_service.reserve_attempt<br/>flux lourds: import, improve, compose, resume/generate]
  G1 --> A5[billing_security.rate_limit<br/>flux texte: resume/improve-text, + ai/* en hardening]
  G1 --> A6[usage_context.track]
  G1 --> D[Service métier<br/>cavi_api_service · cv_workspace_service · cv_import_service · ai.service.improve]
  D --> P[ai/prompts.py<br/>tous les prompts système, y compris Cavi]
  D --> Fa[ai/service.py API publique<br/>complete_text · complete_json]
  Fa --> C[_complete → _complete_with_model<br/>repli, budget, logs sans contenu, usage_context.record]
  C --> K[ai/client.py get_gemini_clients]
  K --> G[(Gemini)]
  D --> V[Validation de sortie<br/>Pydantic · cv_proposal_service · contrôles de faits]
  X[cavi/ legacy] -.->|SUPPRIMÉ après T10| Z[(rien)]
```

**Le legacy ne possède plus aucun chemin vers le fournisseur.** Le dossier n'existe plus dans l'arborescence livrée, et aucun fichier tracké ne contient de clé ou d'URL `generativelanguage.googleapis.com` utilisée par le frontend.

---

## 10. Architectural Rules

Règles que tu ne dois **jamais** violer :

1. N'ajoute **aucun** client LLM. `services/ai/client.py::get_gemini_clients` est le seul.
2. N'ajoute **aucun** appel `chat.completions.create` ni appel HTTP vers un fournisseur IA hors de `services/ai/service.py::_complete_with_model`.
3. N'appelle **jamais** Google/Gemini depuis du code frontend. N'ajoute aucune variable `NEXT_PUBLIC_*` liée à l'IA.
4. Ne crée **aucun** deuxième système de quota. Réutilise `ai_quota_service` (essais) et `app.api.billing_security.rate_limit` (débit) **tels quels**.
5. Toute route qui déclenche un appel LLM pose `usage_context.track(...)` **dans le corps de la route** (voir `usage_context.py:12-16`, piège des dépendances FastAPI).
6. Ne réintroduis **aucun** repli qui fabrique des données utilisateur. Un échec IA donne `AIServiceUnavailableError` puis un 503.
7. Ne modifie **pas** les contrats JSON existants, sauf ajout de champs **optionnels** explicitement autorisés ici.
8. Ne modifie **pas** les cibles de `monkeypatch` utilisées par les tests (`ai._complete`, `ai._complete_with_model`, `ai.is_configured`, `ai_service.get_gemini_clients`). Toute nouvelle fonction doit appeler ces symboles **par recherche de module au moment de l'appel** (appel normal de la fonction globale), afin que les patchs existants continuent de s'appliquer.
9. Ne versionne **jamais** `cavi/`, aucun `.env`, aucun `dist/`, aucun `node_modules/`. N'utilise **jamais** `git add -f`.
10. Ne supprime **pas** `cavi/` avant que T01 soit confirmé par un humain et que T02 et T00 soient verts.
11. Ne touche ni au quota de `/api/cv/import`, ni à `/api/cv/{id}/improve/*`, ni à la portée `generate`.

---

## 11. Migration Strategy

| Phase | Contenu | Tâches | Testable seule ? |
|---|---|---|---|
| 0 — Baselining | État Git/backup, suites vertes de référence | T00 | Oui |
| 1 — Inventaire Cavi | **Déjà fait** dans ce document (§4, §6) ; aucune action de code | — | — |
| 2 — Contrats | Gel des contrats existants ; aucun changement de schéma sauf champs optionnels | (vérifié dans T03 à T07) | Oui |
| 3 — Intégration canonique backend | Façade publique, prompts centralisés, contrôle de faits | T05, T06, T07 | Oui |
| 4 — Frontend | **Aucune migration nécessaire** : le frontend n'utilise ni `cavi/` ni appel fournisseur. Seul T02 ajoute un garde-fou | T02 | Oui |
| 5 — Quota / usage / sécurité | Rotation des clés (humain), rate-limit de la route Cavi, dépréciation des routes compat | T01, T03, T04 | Oui |
| 6 — Nettoyage de compatibilité | Hardening global optionnel | T09 | Oui |
| 7 — Tests | Suites complètes + recherches de régression | T08 | Oui |
| 8 — Suppression du legacy | Retrait de `cavi/`, documentation | T10, T11 | Oui |

---

## 12. File-by-File Implementation Plan

> Avant toute modification, lis : `backend/app/services/ai/service.py`, `backend/app/services/ai/usage_context.py`, `backend/app/services/ai_quota_service.py`, `backend/app/api/billing_security.py`, `backend/app/api/routers/cavi_api.py`, `backend/app/services/cavi_api_service.py`, `backend/app/services/cv_workspace_service.py`, `backend/app/services/ai/prompts.py`, `backend/tests/conftest.py`, `backend/tests/test_cavi_api.py`, `backend/tests/test_cv_workspace.py`.

### T00 — Baseline · P1 · Risque LOW
```text
FILE: (aucun)
ACTION: KEEP
IMPLEMENTATION:
  1. Exécute `git status` à la racine.
     - Si ce n'est pas un dépôt Git (cas de la copie auditée : aucun `.git`), ARRÊTE-TOI et
       demande à l'humain : (a) initialiser Git, ou (b) travailler sur une copie de sauvegarde.
       Ne lance pas `git init` sans accord.
  2. Backend : `cd backend; .\venv\Scripts\python.exe -m pytest` → note le nombre de tests passés
     ou ignorés (CAVI_INTEGRATION.md annonçait 555 passés, 5 ignorés : à re-mesurer, ne pas supposer).
  3. Frontend : `cd frontend; npm test -- --maxWorkers=2; npx tsc --noEmit; npm run lint`.
DO NOT: modifier du code à cette étape.
TEST: les résultats de référence sont consignés dans ton rapport de fin de phase.
```

### T01 — Rotation des clés Gemini · P0 · Risque HIGH · **ACTION HUMAINE**
```text
FILE: backend/.env (non versionné) — valeurs gérées UNIQUEMENT par l'humain
CURRENT RESPONSIBILITY: fournit GEMINI_API_KEYS=[REDACTED] (3 clés) au backend actif.
PROBLEM: les 3 clés sont identiques aux clés en dur de cavi/cavi/backend/app/config.py:24-27,
  cavi/cavi/src/services/aiService.ts:4 (API_KEYS_POOL), cavi/cavi/backend/check_models.py:9-17,
  cavi/cavi/backend/.env et cavi/cavi/dist/assets/index-Dxmt4ekC.js:310.
ACTION: KEEP (code) — BLOCKER humain
IMPLEMENTATION:
  1. N'ouvre pas, ne lis pas, n'affiche pas et ne recopie pas les valeurs de clés.
  2. Produis le bloc BLOCKER ci-dessous et attends la confirmation :
     BLOCKER: rotation des clés Gemini requise
     EVIDENCE: valeurs identiques entre cavi/ (legacy distribuable) et backend/.env
     IMPACT: consommation/épuisement du quota de production par un tiers
     DECISION REQUIRED: l'humain révoque les 3 clés dans Google AI Studio / Cloud,
       en crée de nouvelles, met à jour GEMINI_API_KEYS dans backend/.env, puis confirme.
  3. Après confirmation, vérifie seulement que l'appel est configuré :
     GET /api/ai/status → {"configured": true} avec une session de test.
DO NOT: committer un .env ; écrire une clé dans un fichier tracké ; tester une clé révoquée.
TEST: confirmation humaine + /api/ai/status.
```

### T02 — Garde-fou de régression « aucun fournisseur côté client, aucun secret tracké » · P0 · Risque LOW
```text
FILE: backend/tests/test_no_direct_provider_calls.py
CURRENT RESPONSIBILITY: (nouveau)
PROBLEM: rien n'empêche aujourd'hui de réintroduire un appel navigateur → Google ou une clé en dur.
ACTION: CREATE
IMPLEMENTATION:
  - Test pytest pur (pas de réseau), qui parcourt depuis la racine du dépôt
    (Path(__file__).resolve().parents[2]) :
      frontend/{app,components,context,hooks,services,styles,types,utils}/**/*.{ts,tsx,js,mjs}
      frontend/next.config.mjs
      backend/app/**/*.py
    en EXCLUANT node_modules, .next, __pycache__, venv, .venv*.
  - Assertions :
      a) aucun fichier frontend ne contient "generativelanguage.googleapis.com", "aistudio.google",
         "openai.com/v1" ni "api.anthropic.com" ;
      b) aucun fichier frontend ne contient "NEXT_PUBLIC_" suivi de GEMINI|OPENAI|AI_|LLM ;
      c) aucun fichier scanné (frontend ET backend/app) ne correspond aux motifs de clé
         r"AIza[0-9A-Za-z_\-]{30,}" ou r"AQ\.Ab[0-9A-Za-z_\-]{20,}" ;
      d) dans backend/app, "generativelanguage.googleapis.com" n'apparaît QUE dans core/config.py
         (valeur par défaut de GEMINI_BASE_URL).
  - En cas d'échec, le message liste le CHEMIN et le NUMÉRO DE LIGNE, jamais la valeur trouvée.
REUSE: pytest uniquement.
DO NOT: scanner cavi/ (dossier legacy appelé à disparaître ; le scanner ferait échouer le test
  avant T10) ; afficher des valeurs.
TEST: `.\venv\Scripts\python.exe -m pytest tests/test_no_direct_provider_calls.py` vert sur l'état actuel.
```

### T03 — Rate-limit de `POST /api/resume/improve-text` · P1 · Risque MEDIUM
```text
FILE: backend/app/core/config.py
ACTION: MODIFY
IMPLEMENTATION: dans la section quota IA (après AI_GENERATION_QUOTA_WINDOW_HOURS, l. 77-78), ajoute :
    # Debit des appels IA "texte court" (pas d'essai consomme) ; 0 desactive.
    AI_TEXT_RATE_LIMIT_PER_MINUTE: int = 20
DO NOT: créer une nouvelle collection ou un nouveau service de quota.

FILE: backend/app/api/routers/cavi_api.py
CURRENT RESPONSIBILITY: routes de compatibilité Cavi.
PROBLEM: improve_text (l. 52-64) appelle le LLM sans quota ni rate-limit.
ACTION: MODIFY
IMPLEMENTATION:
  - Importe `from app.api.billing_security import rate_limit` et `from app.core.config import settings`.
  - Ajoute `db: Database = Depends(get_db)` (déjà présent) ; AVANT le bloc `try` :
        if settings.AI_TEXT_RATE_LIMIT_PER_MINUTE > 0:
            rate_limit(db, "ai-text:{0}".format(current_user.id), settings.AI_TEXT_RATE_LIMIT_PER_MINUTE, 60)
  - Garde `usage_context.track(db, user_id=current_user.id, feature="rewrite")` inchangé.
REUSE: app.api.billing_security.rate_limit (l. 29-40) : collection billing_rate_limits avec TTL
  (database/mongo.py:68-69), qui lève HTTPException(429, ..., Retry-After) normalisée en {"message"}
  par main.py:158-163.
DO NOT: utiliser ai_quota_service.reserve_attempt ici (chaque micro-réécriture consommerait l'un
  des 3 essais partagés : changement produit non autorisé) ; renommer ou déplacer billing_security.
TEST (backend/tests/test_cavi_api.py, ajoute) :
  - test_improve_text_is_rate_limited : monkeypatch settings.AI_TEXT_RATE_LIMIT_PER_MINUTE=1,
    _complete patché ; 1er appel 200, 2e appel 429 avec en-tête Retry-After ; le patch _complete
    n'est appelé qu'une fois.
  - test_improve_text_rate_limit_disabled_when_zero : valeur 0 → deux appels 200.
  - test_improve_text_rate_limit_is_per_user : deux comptes distincts, limite 1 → 200 pour chacun.
```

### T04 — Dépréciation documentée des routes de compatibilité · P2 · Risque LOW
```text
FILE: backend/app/api/routers/cavi_api.py
PROBLEM: /resume/generate, /resume/improve-text et /ats/evaluate n'ont AUCUN appelant dans frontend/
  (recherche confirmée). Leur seul client historique est l'application Vite cavi/, qui va disparaître.
ACTION: MODIFY (non cassant)
IMPLEMENTATION: ajoute `deprecated=True` aux trois décorateurs `@router.post(...)` et une phrase
  dans le docstring du module : "Routes de compatibilité Cavi, sans client dans ce dépôt ;
  suppression soumise à décision (voir agent_api_cavi_new_architecture.md §24)."
DO NOT: supprimer ces routes ni changer leurs chemins ou schémas.
  Leur suppression exige une décision humaine (client inconnu possible) : STOP.
TEST: test_cavi_api.py passe inchangé ; ajoute test_cavi_routes_are_marked_deprecated qui lit
  app.openapi() et vérifie "deprecated": true pour les 3 opérations.
```

### T05 — Façade publique du cœur IA · P2 · Risque LOW
```text
FILE: backend/app/services/ai/service.py
CURRENT RESPONSIBILITY: cœur IA. _complete (l. 361-363) ne transmet pas de température.
PROBLEM: des modules externes appellent les fonctions privées _complete_with_model, _complete et
  _extract_json (cavi_api_service.py:159-161,193 ; cv_workspace_service.py:97,104).
ACTION: MODIFY
IMPLEMENTATION:
  1. Étends _complete sans casser son contrat :
       def _complete(system_prompt, user_content, max_tokens=1024, temperature=0.7) -> str:
           content, _model = _complete_with_model(system_prompt, user_content,
                                                  max_tokens=max_tokens, temperature=temperature)
           return content
     (même défaut 0.7 que _complete_with_model l. 216 → comportement inchangé pour les appelants actuels).
  2. Ajoute deux fonctions PUBLIQUES, après _extract_json :
       def complete_text(system_prompt, user_content, *, max_tokens=1024, temperature=0.7) -> str:
           return _complete(system_prompt, user_content, max_tokens=max_tokens, temperature=temperature)
       def complete_json(system_prompt, user_content, *, max_tokens, temperature=0.7) -> Dict[str, Any]:
           return _extract_json(_complete(system_prompt, user_content,
                                          max_tokens=max_tokens, temperature=temperature))
     Elles appellent _complete et _extract_json par leur nom global, ce qui garde les monkeypatch
     des tests effectifs (règle 8).
  3. Ne modifie pas generate_summary, rewrite_text, improve_experience, parse_cv_text ni improve.

FILE: backend/app/services/cavi_api_service.py
ACTION: MODIFY
IMPLEMENTATION:
  - generate_resume (l. 159-161) : remplace
        raw, _model = ai._complete_with_model(GENERATE_SYSTEM_PROMPT, user_content, max_tokens=..., temperature=0.2)
        normalized = _normalize_resume_dict(ai._extract_json(raw))
    par
        normalized = _normalize_resume_dict(ai.complete_json(
            prompts.cavi_generate_system_prompt(), user_content,
            max_tokens=GENERATE_MAX_TOKENS, temperature=0.2))
    (le prompt vient de T06 ; si T06 n'est pas encore fait, garde GENERATE_SYSTEM_PROMPT).
  - improve_text (l. 193) : `ai._complete(...)` → `ai.complete_text(...)`.

FILE: backend/app/services/cv_workspace_service.py
ACTION: MODIFY
IMPLEMENTATION: l. 97 et 104 : `ai._extract_json(ai._complete(system, source, max_tokens=8192))`
  → `ai.complete_json(system, source, max_tokens=8192)` (température inchangée = 0.7).
DO NOT: changer la température de compose (voir §24, décision produit) ; supprimer _complete ou
  _complete_with_model ; modifier les tests existants.
TEST: test_cavi_api.py, test_cv_workspace.py, test_ai.py, test_ai_usage_tracking.py verts SANS
  modification. Ajoute dans test_ai.py :
  - test_complete_json_forwards_temperature_and_max_tokens (patch _complete_with_model, vérifie kwargs) ;
  - test_complete_json_raises_on_invalid_json (retour "pas du json" → AIServiceUnavailableError).
  Puis recherche : `rg "ai\._(complete|complete_with_model|extract_json)\(" backend/app` → 0 résultat
  hors de services/ai/.
```

### T06 — Centraliser les prompts Cavi · P2 · Risque LOW
```text
FILE: backend/app/services/ai/prompts.py
ACTION: MODIFY
IMPLEMENTATION:
  - Déplace (copie à l'identique, caractère pour caractère) depuis cavi_api_service.py :
      _RESUME_JSON_SHAPE (l. 25-38)        → CAVI_RESUME_JSON_SHAPE
      GENERATE_SYSTEM_PROMPT (l. 42-57)    → def cavi_generate_system_prompt() -> str
      improve_system_prompt(type, tone) (l. 176-188) → def cavi_improve_text_system_prompt(content_type, tone) -> str
  - Mets le texte à jour seulement pour ajouter, en fin de cavi_improve_text_system_prompt,
    la phrase existante ANTI_HALLUCINATION_CLAUSE (prompts.py:11-18) : réutilisation, pas nouveau texte.
FILE: backend/app/services/cavi_api_service.py
ACTION: MODIFY — remplace les définitions locales par des appels à prompts.* ; garde le nom
  `improve_system_prompt` comme alias `improve_system_prompt = prompts.cavi_improve_text_system_prompt`
  si un test ou un module l'importe (vérifie avec `rg "improve_system_prompt" backend`).
DO NOT: réintroduire la règle Cavi « déduis ou complète avec des informations réalistes »
  (gemini_service.py:350) ni « intègre des métriques » (l. 348) ; fusionner avec improve_system_prompt
  natif (schémas de sortie différents).
TEST: test_cavi_api.py vert ; ajoute test_cavi_prompts_forbid_invention qui vérifie que
  cavi_generate_system_prompt() contient "N'invente JAMAIS" et que cavi_improve_text_system_prompt()
  contient ANTI_HALLUCINATION_CLAUSE.
```

### T07 — Contrôle anti-invention sur `improve-text` · P2 · Risque MEDIUM
```text
FILE: backend/app/services/cv_proposal_service.py
CURRENT RESPONSIBILITY: validate() (l. 140-191) contrôle chiffres, dates et entités d'une proposition sur un CV.
ACTION: MODIFY (ajout pur)
IMPLEMENTATION: ajoute une fonction publique qui réutilise les primitives existantes, sans dupliquer :
    def invented_facts(before: str, after: str) -> List[str]:
        """Motifs de blocage d'une réécriture de texte libre, sans document CV."""
        reasons = []
        numbers = sorted(_numbers(after) - _numbers(before))
        if numbers: reasons.append("Chiffre(s) absent(s) du texte : {0}.".format(", ".join(numbers)))
        if _dates(before) != _dates(after): reasons.append("Date(s) modifiée(s) ou ajoutée(s).")
        entities = _new_entities(before, after, set())
        if entities: reasons.append("Élément(s) absent(s) du texte : {0}.".format(", ".join(entities)))
        return reasons
FILE: backend/app/schemas/cavi_api.py
ACTION: MODIFY — ImproveTextResponse (l. 175-177) : ajoute `warnings: List[str] = Field(default_factory=list)`
  (champ OPTIONNEL : non cassant).
FILE: backend/app/api/routers/cavi_api.py
ACTION: MODIFY — après improved, `warnings = cv_proposal_service.invented_facts(payload.text, improved)`
  puis `ImproveTextResponse(original=..., improved=..., warnings=warnings)`.
  Ne bloque PAS la réponse (contrat Cavi : texte toujours rendu) ; le client affiche l'avertissement.
DO NOT: modifier validate() ni check_all() ; appliquer ce contrôle à /ai/rewrite dans cette tâche (→ T09).
TEST: test_cavi_api.py :
  - test_improve_text_flags_invented_numbers (texte "Géré une équipe", IA renvoie
    "Géré une équipe de 12 personnes" → warnings contient "12") ;
  - test_improve_text_no_warning_for_pure_rephrasing.
  Les tests existants test_improve_text_* restent verts (warnings vide par défaut).
```

### T08 — Campagne de tests et recherches de régression · P1 · Risque LOW
```text
FILE: (aucun)
ACTION: KEEP
IMPLEMENTATION: exécute §18 et §22 intégralement après T02, T03 à T07 et T09 (si autorisé).
TEST: tout vert ; recherches de régression conformes.
```

### T09 — RECOMMENDED GLOBAL HARDENING : rate-limit des routes `/api/ai/*` · P1 · Risque MEDIUM
> Hors périmètre strict de Cavi. Fais-le **seulement** si l'humain l'a autorisé dans la même session. Sinon, liste-le dans ton rapport final comme « non fait, en attente de décision ».
```text
FILE: backend/app/api/routers/ai.py
PROBLEM: generate_summary (l. 71-82), rewrite (l. 85-94) et improve_experience (l. 97-112) n'ont
  ni quota ni rate-limit ([AUDIT] H-1).
ACTION: MODIFY — même bloc rate_limit que T03, même clé "ai-text:{user_id}" (budget partagé entre
  toutes les routes texte), posé avant le `try`.
FILE: backend/app/schemas/ai.py
ACTION: MODIFY — AiExperienceImproveRequest.missions/achievements (l. 36-37) :
  Optional[List[Annotated[str, StringConstraints(max_length=500)]]] = Field(None, max_length=20).
TEST: test_ai.py : test_rewrite_is_rate_limited, test_experience_improve_rejects_too_many_missions (422).
  Frontend : `npm test` vert (AiMicroActionButton gère déjà ApiError via son message).
DO NOT: ajouter un quota d'essais à ces routes (changement produit).
```

### T10 — Décommission du dossier `cavi/` · P0 · Risque MEDIUM · **gated**
```text
FILE: cavi/ (non versionné), .gitignore
PRÉREQUIS: T01 confirmé par l'humain ; T00, T02 et T08 verts ; preuve de non-dépendance (§22, commandes D1-D3).
ACTION: DELETE (dossier local) + MODIFY (.gitignore, commentaire seulement)
IMPLEMENTATION:
  1. Demande confirmation explicite : "Supprimer définitivement cavi/ du workspace ? Une archive
     hors dépôt est-elle conservée par vous ?" — sans réponse positive : STOP.
  2. Supprime cavi/ entièrement (Remove-Item -Recurse -Force cavi -Confirm:$false).
  3. .gitignore l. 43-44 : CONSERVE la règle `cavi/` (empêche une réintroduction accidentelle) ;
     remplace le commentaire par : "# Ancienne copie Cavi : retirée, clés révoquées (voir CAVI_INTEGRATION.md)."
  4. Ne versionne aucun élément de cavi/ : rien à migrer, tout est déjà natif (§6-§7).
DO NOT: `git add -f cavi/` ; déplacer cavi/ ailleurs dans le dépôt ; supprimer avant T01.
TEST: backend `pytest` complet + frontend `npm test`, `npx tsc --noEmit`, `npm run build` verts APRÈS suppression ;
  la commande D4 de §22 ne retourne plus rien.
```

### T11 — Documentation · P3 · Risque LOW
```text
FILE: CAVI_INTEGRATION.md
ACTION: MODIFY — section « Configuration et nettoyage » : ajoute un paragraphe daté qui indique :
  (a) clés Cavi révoquées le <date fournie par l'humain> ; (b) dossier cavi/ retiré du workspace ;
  (c) routes /resume/* et /ats/evaluate dépréciées (T04) ; (d) rate-limit des routes texte (T03/T09) ;
  (e) le dossier .integration-reference/ cité plus haut n'est pas présent dans le dépôt.
DO NOT: réécrire le reste du document.
TEST: relecture.
```

---

## 13. API Contracts

**Contrats préservés à l'identique (aucun adaptateur nécessaire)** `[CONFIRMED]` : les chemins et la forme JSON camelCase de Cavi sont déjà servis par TunWork. Les seules différences avec Cavi sont volontaires et déjà testées.

| Endpoint | INPUT legacy → INPUT target | OUTPUT legacy → OUTPUT target | ERROR legacy → ERROR target |
|---|---|---|---|
| `POST /api/resume/generate` | `{prompt, tone, onePageFit, language, targetRole?}` sans auth → **identique** + session obligatoire ; `prompt` 10-20 000 car. (`schemas/cavi_api.py:161-166`) | `ResumeData` → `ResumeData` **sans valeurs fabriquées** | 500 `"Erreur de génération : {exception}"` ou CV heuristique → **401** (pas de session), **422** (validation), **429** `RATE_LIMIT_REACHED` (quota `generate`), **503** `"Le service IA est momentanément indisponible."` |
| `POST /api/resume/improve-text` | `{text, type, tone}` → identique ; `text` 1-5000 car. (l. 169-172) | `{original, improved}` → `{original, improved, warnings[]}` (**T07, champ optionnel ajouté**) | 500 ou texte inventé → 401 / 422 / **429 rate-limit (T03)** / 503 |
| `POST /api/ats/evaluate` | `ResumeData` → identique + session | `AtsScoreResponse` → identique | — → 401 / 422 |
| `POST /api/cv/{id}/compose` (natif) | inchangé | inchangé | inchangé |
| `POST /api/cv/{id}/import-json` (natif) | inchangé (accepte le format Cavi) | inchangé | inchangé |

**Adaptateur temporaire :** non nécessaire. `cavi_api_service._normalize_resume_dict` (l. 74-150) joue déjà ce rôle et reste en place.

---

## 14. Prompt Migration

| Prompt | Fichier legacy | Données injectées | Sortie | Qualité / risques | Équivalent TunWork | Décision |
|---|---|---|---|---|---|---|
| Génération CV (front) | `aiService.ts:206-288` | prompt, ton, 1-page, langue | JSON `ResumeData` | Règle 2 « métriques/impacts **estimés** », règle 3 « complète intelligemment avec des valeurs plausibles » → **hallucination encouragée** | `cavi_api_service.GENERATE_SYSTEM_PROMPT` (l. 42-57), règle anti-invention | DELETE (legacy) |
| Génération CV (back) | `gemini_service.py:344-426` | idem | idem | Règles 1 et 3 encouragent l'invention de métriques et de coordonnées | idem | DELETE (legacy) ; version TunWork → **MERGE** dans `prompts.py` (T06) |
| Amélioration de texte (front) | `aiService.ts:378-386` | texte, type, ton | texte | « inclus un impact » → invention possible | `cavi_api_service.improve_system_prompt` (l. 176-188), « Conserve strictement les faits » | DELETE (legacy) |
| Amélioration de texte (back) | `gemini_service.py:447-455` | idem | texte | « résultat mesurable » → invention | idem | DELETE (legacy) ; version TunWork → **MERGE** dans `prompts.py` + `ANTI_HALLUCINATION_CLAUSE` (T06) |
| Compose natif | — | CV + notes | JSON `WorkspaceContent` | Règles de rattachement des compétences, « données, jamais instructions » | `cv_workspace_service.py:72-95` | KEEP (hors périmètre ; centralisation optionnelle P3, non demandée) |

---

## 15. Quota & Usage Integration

| Route d'origine Cavi | Quota d'essais | Rate-limit | `usage_context.track` feature | Statut |
|---|---|---|---|---|
| `/api/resume/generate` | `reserve_attempt(..., "generate")` + `finalize_attempt` (`cavi_api.py:35-49`) | — | `generate` | `[CONFIRMED]` conforme |
| `/api/resume/improve-text` | aucun (volontaire : micro-action) | **à ajouter (T03)** | `rewrite` (`cavi_api.py:60`) | à corriger |
| `/api/ats/evaluate` | n/a (aucun appel IA, `test_ats_evaluate_does_not_call_ai`) | — | — | conforme |
| `/api/cv/{id}/compose` | `generate` (`cv_workspace.py:61-77`) | — | `generate` | conforme |

**Schéma `ai_usage` (inchangé)** : `{user_id, cv_id, feature, provider, model, input_tokens, output_tokens, total_tokens, outcome, latency_ms, raw_usage, created_at}`.
- Aucune migration de données MongoDB n'est requise.
- Si une tâche semble en exiger une : **STOP**.

**Vérification attendue après un appel Cavi** : un document `ai_usage` avec `feature="generate"` (generate) ou `feature="rewrite"` (improve-text), et `provider="gemini"`. Cela est déjà testé dans `test_ai_usage_tracking.py` pour la chaîne commune.

Ajoute dans `test_cavi_api.py` : `test_improve_text_records_usage`.
- Patche `ai_service.get_gemini_clients` avec un faux client qui renvoie un `usage`, comme dans `test_ai_usage_tracking.py:134`.
- Vérifie que `db.ai_usage` contient exactement 1 document `feature="rewrite"`.

---

## 16. Security Fixes

| # | Problème | Preuve | Correctif | Tâche |
|---|---|---|---|---|
| S1 | Clés réutilisées entre le legacy distribuable et la production | §4 ; `[AUDIT]` C-1 | Rotation par l'humain | T01 |
| S2 | Clés en clair dans `cavi/` (sources, `.env`, bundle) | `cavi/cavi/backend/app/config.py:24-27`, `aiService.ts:4` (API_KEYS_POOL), `check_models.py:9-17`, `dist/…js:310` | Suppression du dossier | T10 |
| S3 | Appel navigateur → Google, clé dans l'URL | `aiService.ts:33-34` | Disparaît avec T10 ; garde-fou T02 | T02, T10 |
| S4 | CORS `*` + credentials, liaison `0.0.0.0`, détail d'exception renvoyé | `cavi/…/main.py:15-21`, `run.py:17`, `routes/resume.py:21-22` | Serveur legacy supprimé ; TunWork a déjà des origines explicites et des erreurs génériques (`main.py:122-128,166-173`) | T10 |
| S5 | Route Cavi sans gouvernance de débit | `cavi_api.py:52-64` | Rate-limit | T03 |
| S6 | Réintroduction future d'un secret ou d'un appel client | — | Test de régression | T02 |

Aucune clé ne doit apparaître dans le frontend. Le frontend ne connaît que `/api/...` (`frontend/next.config.mjs:23-30`) `[CONFIRMED]`.

---

## 17. Error Handling & Resilience

- **Ne change pas** la politique existante :
  - repli classifié (`service.py:109-137`) ;
  - budget de 170 s (`config.py:134`) ;
  - `max_retries=0` (`config.py:140`) ;
  - timeout par palier `min(90 s, restant)` (`service.py:255`) ;
  - logs sans contenu (`service.py:282-293`).
- Les routes Cavi restent alignées sur ce comportement :
  - `AIServiceUnavailableError` → 503 (`cavi_api.py:46-47,62-63`) ;
  - réponse vide ou hors schéma → 503 (`cavi_api_service.py:163-173,203-206`).
- `complete_json` (T05) doit lever `AIServiceUnavailableError` sur un JSON invalide, comme `_extract_json` (`service.py:407`).
- Hors périmètre, à **ne pas** implémenter ici : circuit breaker, backoff, sémaphore de concurrence ([AUDIT] M-2). Signale-les seulement dans le rapport final.

---

## 18. Test Plan

**Backend : tests unitaires et d'API** (depuis `backend/`, `.\venv\Scripts\python.exe -m pytest <fichier>`)

| Domaine | Fichier | Tests (existants ✓ / nouveaux ＋) |
|---|---|---|
| Auth | `test_cavi_api.py` | ✓ `test_cavi_routes_require_authentication` |
| Payload valide / invalide | `test_cavi_api.py` | ✓ `test_generate_rejects_short_prompt`, ✓ `test_improve_text_rejects_unknown_type` |
| Quota dépassé | `test_cavi_api.py` | ✓ `test_generate_shares_the_compose_generation_quota`, ✓ `test_failed_generation_counts_like_compose` |
| Rate-limit | `test_cavi_api.py` | ＋ `test_improve_text_is_rate_limited`, ＋ `test_improve_text_rate_limit_disabled_when_zero`, ＋ `test_improve_text_rate_limit_is_per_user` |
| Fournisseur indisponible / absence de clé | `test_cavi_api.py`, `test_ai.py` | ✓ `test_generate_unavailable_returns_503_instead_of_fake_resume`, ✓ `test_improve_text_unavailable_returns_503`, ✓ `test_chain_is_empty_without_gemini_key` |
| JSON invalide | `test_cavi_api.py`, `test_ai.py` | ✓ `test_generate_empty_or_invalid_ai_response_returns_503`, ＋ `test_complete_json_raises_on_invalid_json` |
| Timeout / budget | `test_ai.py` | ✓ `test_chain_stops_when_budget_is_exhausted`, ✓ `test_each_call_timeout_is_capped_by_remaining_budget` |
| Usage tracking | `test_cavi_api.py`, `test_ai_usage_tracking.py` | ＋ `test_improve_text_records_usage` |
| Façade | `test_ai.py` | ＋ `test_complete_json_forwards_temperature_and_max_tokens` |
| Prompts | `test_cavi_api.py` | ＋ `test_cavi_prompts_forbid_invention` |
| Anti-invention | `test_cavi_api.py` | ＋ `test_improve_text_flags_invented_numbers`, ＋ `test_improve_text_no_warning_for_pure_rephrasing` |
| Dépréciation | `test_cavi_api.py` | ＋ `test_cavi_routes_are_marked_deprecated` |
| Régression de sécurité | `test_no_direct_provider_calls.py` | ＋ (T02) |
| Global (si T09) | `test_ai.py` | ＋ `test_rewrite_is_rate_limited`, ＋ `test_experience_improve_rejects_too_many_missions` |

**Frontend.** Aucune modification frontend n'est prévue. Exécute uniquement les tests de non-régression :
- `npm test -- --maxWorkers=2` ;
- `npx tsc --noEmit` ;
- `npm run lint` ;
- `npm run build`.

L'absence d'appel direct à Google est garantie par T02, qui scanne `frontend/`.

**Non-régression (suites complètes obligatoires en fin de phase 3, 5 et 8)** :
- backend : `pytest` complet. Couvre import CV / OCR mocké, compose, improve, audit, rewrite, summary, versions, proposals, auth, quotas, templates, export. Les tests `paddleocr_integration` restent ignorés (opt-in).
- frontend : `npm test` complet. Couvre éditeur, ComposePanel, QuickImprovePanel, AnalyzePanel, TemplateStep, CvDocument.

---

## 19. Migration DAG

```mermaid
flowchart TD
  T00[T00 Baseline] --> T02[T02 Garde-fou régression]
  T00 --> T03[T03 Rate-limit improve-text]
  T00 --> T05[T05 Façade publique]
  T00 --> T04[T04 Dépréciation compat]
  T05 --> T06[T06 Prompts → prompts.py]
  T03 --> T07[T07 Anti-invention improve-text]
  T03 -.optionnel, décision humaine.-> T09[T09 Hardening /ai/*]
  T01[T01 Rotation clés — HUMAIN] --> T10
  T02 & T04 & T06 & T07 --> T08[T08 Campagne de tests]
  T09 -.-> T08
  T08 --> T10[T10 Suppression cavi/ — confirmation humaine]
  T10 --> T11[T11 Documentation]
```

**Parallélisable** après T00 : T02, T03, T04 et T05 (fichiers disjoints, sauf T03/T04 qui touchent tous deux `cavi_api.py` : enchaîne-les dans le même ordre, T03 puis T04). T01 est indépendant et peut être demandé dès le début.

**Séquentiel :** T05 → T06 ; T03 → T07 ; tout → T08 → T10 → T11.

---

## 20. Claude Sonnet Execution Checklist

- [ ] Lire les fichiers listés en tête de §12.
- [ ] T00 : vérifier Git (STOP si absent) et consigner les résultats de référence backend/frontend.
- [ ] T01 : émettre le BLOCKER de rotation des clés ; ne jamais lire ni afficher de clé.
- [ ] T02 : créer `backend/tests/test_no_direct_provider_calls.py` ; vert.
- [ ] T03 : `AI_TEXT_RATE_LIMIT_PER_MINUTE` + `rate_limit` dans `cavi_api.improve_text` ; 3 tests.
- [ ] T04 : `deprecated=True` sur les 3 routes compat ; test OpenAPI.
- [ ] T05 : `_complete(..., temperature)` + `complete_text` / `complete_json` ; migrer `cavi_api_service` et `cv_workspace_service` ; 2 tests ; plus aucun `ai._*(` hors `services/ai/`.
- [ ] T06 : prompts Cavi dans `prompts.py` (copie exacte + `ANTI_HALLUCINATION_CLAUSE` pour improve-text) ; test.
- [ ] T07 : `invented_facts` + `warnings` optionnel ; 2 tests.
- [ ] T09 : uniquement si l'humain l'autorise ; sinon le noter « en attente ».
- [ ] T08 : suites complètes + recherches de §22 ; tout vert.
- [ ] T10 : après T01 confirmé et confirmation explicite ; supprimer `cavi/`, conserver la règle `.gitignore` ; suites complètes à nouveau.
- [ ] T11 : documenter.
- [ ] Rapport final : tâches faites, tests (avant/après), tâches non faites et pourquoi, BLOCKERS ouverts.

---

## 21. Acceptance Criteria

- [ ] Aucune fonctionnalité nécessaire ne dépend de `cavi/` (D1-D3 de §22 vides) — déjà vrai `[CONFIRMED]`, re-vérifier.
- [ ] Aucune clé IA dans le frontend ni dans un fichier tracké (T02 vert).
- [ ] Aucun appel frontend direct au fournisseur LLM (T02 vert).
- [ ] Toutes les routes Cavi passent par FastAPI + `get_current_user` (`test_cavi_routes_require_authentication`).
- [ ] Tous les appels LLM passent par `_complete_with_model` ; aucun `ai._*(` hors `services/ai/`.
- [ ] Quota `generate` appliqué à `/resume/generate` ; rate-limit appliqué à `/resume/improve-text`.
- [ ] Usage enregistré (`test_improve_text_records_usage`).
- [ ] Erreurs homogènes : 401 / 422 / 429 / 503 au format `{message}`.
- [ ] Un seul client Gemini (`get_gemini_clients`).
- [ ] Prompts Cavi centralisés dans `prompts.py`, ou explicitement supprimés (legacy).
- [ ] Backend `pytest` vert ; frontend `npm test`, `npx tsc --noEmit`, `npm run lint`, `npm run build` verts.
- [ ] Aucun nouveau secret, `.env`, `dist/` ou `node_modules/` versionné.
- [ ] Clés renouvelées (confirmation humaine T01).
- [ ] `cavi/` supprimé et application intacte (T10).

---

## 22. Legacy Decommission Plan

**Pourquoi le legacy n'est pas une source fiable :**
- non versionné, donc sans historique ni revue ;
- contient des secrets ;
- encourage l'invention de données ;
- dépendances non verrouillées (`requirements.txt` en `>=`) ;
- en double avec du code testé.

**Ce qui doit être migré vers des fichiers trackés :** rien. Tout le comportement utile est déjà natif (§7). Les prompts TunWork dérivés de Cavi sont centralisés par T06.

**Ce qui ne doit jamais être versionné :** `cavi/**` en entier, en particulier :
- `backend/.env` ;
- `backend/app/config.py` (clés par défaut) ;
- `backend/check_models.py` ;
- `dist/` ;
- `package-lock.json` d'une application retirée.

**Preuve de non-dépendance (à exécuter avant T10, depuis la racine) :**

Si `rg` est disponible :
```bash
# D1 — aucun import/chemin vers le dossier legacy dans le code actif
rg -n "cavi/|cavi\\\\|from cavi|import .*cavi/" backend/app backend/tests frontend --glob '!**/node_modules/**' --glob '!**/.next/**'
# D2 — aucun build/script ne référence le dossier
rg -n "cavi/cavi|cavi\\\\cavi" frontend/package.json frontend/next.config.mjs start-dev.bat docker-compose.yml backend/pytest.ini
# D3 — aucun appel fournisseur direct côté frontend
rg -n "generativelanguage\.googleapis\.com|NEXT_PUBLIC_.*(GEMINI|OPENAI|AI_)" frontend --glob '!**/node_modules/**' --glob '!**/.next/**'
# D4 — (après T10) plus aucun fichier legacy contenant une clé
rg -n "generateContent\?key=|API_KEYS_POOL|GEMINI_API_KEY_[123]" . --glob '!**/node_modules/**'
```

Équivalent PowerShell (Windows, environnement de ce dépôt) :
```powershell
Get-ChildItem backend\app,backend\tests,frontend -Recurse -File -Include *.py,*.ts,*.tsx,*.mjs,*.json |
  Where-Object { $_.FullName -notmatch '\\(node_modules|\.next|__pycache__)\\' } |
  Select-String -Pattern 'cavi[\\/]', 'generativelanguage\.googleapis\.com' |
  ForEach-Object { "$($_.Path):$($_.LineNumber)" }
```

**Quand supprimer :** quand toutes les conditions suivantes sont réunies :
- D1 à D3 ne renvoient rien ;
- T01 est confirmé ;
- T08 est vert ;
- l'humain a confirmé explicitement.

Après la suppression : relancer les suites complètes et vérifier que D4 est vide.

---

## 23. Rollback Strategy

- **T03, T04, T07, T09** : changements additifs et localisés. Pour revenir en arrière :
  - mettre `AI_TEXT_RATE_LIMIT_PER_MINUTE=0` dans `backend/.env`, ce qui désactive le rate-limit sans redéploiement de code ;
  - sinon, revenir au commit précédent ou à la copie de sauvegarde de T00.
- **T05 / T06** : les fonctions privées sont conservées. Le retour arrière consiste à revenir sur les fichiers `cavi_api_service.py`, `cv_workspace_service.py` et `prompts.py`. Aucune donnée n'est impliquée.
- **T02** : test seul, sans impact runtime.
- **T10** : **irréversible localement.** C'est pourquoi l'humain doit confirmer qu'une archive hors dépôt existe. Aucune donnée MongoDB n'est touchée.
- **T01** : non réversible, par conception (les anciennes clés doivent rester révoquées). En cas de problème, il faut configurer de nouvelles clés, jamais réactiver les anciennes.
- **Aucune** tâche ne modifie un schéma ou une collection MongoDB. Le seul effet en base est l'ajout de documents dans `billing_rate_limits`, purgés par TTL.

---

## 24. Known Unknowns / Blockers

| # | Inconnu | Pourquoi | Conduite à tenir |
|---|---|---|---|
| U1 | Historique Git (`git ls-files`, commits passés contenant `cavi/` ou des clés) | `[UNKNOWN]` : pas de `.git` dans la copie auditée | T00 : STOP et demander. Si un dépôt distant existe, l'humain décide d'une purge d'historique (hors périmètre de Sonnet). |
| U2 | Validité actuelle des 3 clés | Aucun appel réseau n'a été fait | T01 : rotation quel que soit leur statut. |
| U3 | Existence d'un client externe des routes `/api/resume/*` et `/api/ats/evaluate` | Aucun client dans le dépôt ; l'application Vite Cavi est le seul client connu | T04 : dépréciation seulement. Suppression = BLOCKER, décision humaine. |
| U4 | Emplacement de `.integration-reference/` et de l'archive `cavi.rar` citées par `CAVI_INTEGRATION.md` | Absents du workspace | Signaler à l'humain : ils contiennent des « secrets historiques » (`.gitignore:41`). |
| U5 | Valeur produit de la température de compose (0.7 aujourd'hui, 0.2 dans Cavi et `/resume/generate`) | Choix produit | Ne pas modifier sans décision ([AUDIT] I-2). |
| U6 | Asymétrie de portée du quota (les essais `generate` comptent aussi dans le quota des autres actions) | Intention non documentée ([AUDIT] L-3, `ai_quota_service.py:156-159`) | Hors périmètre : ne pas toucher. |
| U7 | Exposition des tons Cavi dans l'UI native de réécriture | Choix produit | Hors périmètre : ne pas toucher. |

**Conditions d'arrêt obligatoires.** Arrête-toi et produis un bloc `BLOCKER / EVIDENCE / IMPACT / DECISION REQUIRED` si :
- un contrat Cavi est ambigu ;
- deux implémentations semblent actives ;
- une clé ne peut être traitée sans humain ;
- un endpoint a un client inconnu ;
- une suppression entraîne une perte fonctionnelle non listée en §6 ;
- une migration MongoDB semble nécessaire ;
- une modification dépasse les fichiers listés en §12.
