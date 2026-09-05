# TODO — Plan d'amélioration du projet

> Issues de l'audit architecture / clean code du 2026-08-25.
> Priorités : 🔴 P0 = risque bug/sécurité réel · 🟠 P1 = dette d'architecture ·
> 🟡 P2 = qualité de code · ⚪ P3 = nice-to-have.

---

## 1. Backend

### Architecture & SRP

- [ ] 🔴 **Décomposer `app/services/cv_import_service.py`** (1179 lignes, 6 responsabilités)
  en package `cv_import/` sans changer la logique :
  - `extraction.py` — détection type/magic bytes + extraction PDF/DOCX/image (l. 61–333)
  - `sanitizers.py` — normalisation dates/enums/URLs/emails/téléphones (l. 342–390, 604–807)
  - `sections_builders.py` — les 7 builders `_xxx_from(structured)` (l. 393–601, 816–871)
  - `evidence.py` — preuves OCR + mini-moteur JSONPath `$.path[0].field` (l. 874–1153, 906–957)
  - `draft_builder.py` — orchestration `build_draft` / `_build_structured_draft`
- [ ] 🟠 **Sortir MongoDB des routers** (violation de couches) :
  - `api/routers/cv_improve.py:151` (`update_style` : ~40 lignes de fusion + écriture + versionnage dans le routeur) → déplacer vers un service
  - `api/routers/cv_improve.py:298` (écriture `country_profile`)
  - `api/routers/cv_versions.py:77-79` et `:223` (lectures brutes `db.cvs.find_one`)
  - `api/routers/ai.py:57` (montage du `profile_text` à passer au service IA)
- [ ] 🟠 Factoriser les helpers dupliqués entre routers en module partagé ou dépendance FastAPI :
  - `_get_owned_cv` copié-collé ×5 (`cv.py:20`, `cv_sections.py:31`, `cv_versions.py:38`, `cv_improve.py:53`, `ai.py:33`) — avec incohérence entre copies
  - `_checked_to_read` ×2 (`cv_versions.py:61-74` ≡ `cv_improve.py:67-80`)
  - `_unavailable()` ×2 (`ai.py:40-44`, `cv_improve.py:60-64`)
- [ ] 🟡 Remplacer le boilerplate try/except → HTTPException par des handlers d'exception FastAPI enregistrés une fois (ex. chaîne de 8 except dans `routers/cv_import.py:29-82`, paires NothingToUndo/Redo dans `cv_versions.py:161-185`)
- [ ] 🟡 Scinder les fonctions >100 lignes :
  - `_build_structured_draft` (123 l., `cv_import_service.py:1235`)
  - `_audit_consistency` (114 l., `cv_audit_service.py:205`) ; imbrication jusqu'à 7 niveaux
  - `_audit_ats` (86 l., `cv_audit_service.py:335`)
  - `_complete_with_model` (76 l., `ai/service.py:74`)
- [ ] 🟡 Commencer à découper `ai/service.py` (520 l.) par feature (parsing CV / revue / amélioration)
- [ ] ⚪ Évaluer une mince couche repository (`cv_repository.py`) autour de `cvs`/`cv_versions`

### Nommage & code mort

- [ ] 🟡 Supprimer/renommer les alias trompeurs ou moribonds :
  - `get_cv_or_404` (`cv_service.py:56-64`) ne lève pas de 404 mais `CvNotFoundError`, et doublonne `get_cv_owned`
  - façades « rétrocompatibilité » sans date d'expiration : `extract_text` (`cv_import_service.py:336`), `extract_text_from_images` (`ocr_service.py:327`)
- [ ] 🟡 Extraire les magic numbers résiduels en constantes nommées :
  - plafond années d'expérience `min(80, ...)` (`cv_import_service.py:903`), bornes âge `(0,120)`/`(0,80)` (`:777`, `:1284`)
  - seuils/pénalités inline du matching `>=0.35`, `>=0.8`, `max(0.3, 1.0 - 0.15*gap)` (`job_matching.py:349-351,490-495`)
  - troncature `[:1500]` (`ai/service.py:245`)

### Typage

- [ ] 🟡 Annoter les retours des helpers de routers non annotés (`_get_owned_cv` ×5, helpers de `cv_versions.py`)
- [ ] ⚪ Remplacer les `list`/`dict` nus par des génériques (`cv_import_service.py:393,436,514`, `models_mongo/cv.py:215-229`, `job_matching.py:101`)

### Configuration & cohérence

- [ ] 🔴 Mettre à jour `.env.example` : supprimer les 5 variables OCR inexistantes (`OCR_USE_IMAGE_UNWARPING`, etc.) et les références PaddleOCR-VL (`.env.example:24-34`)
- [ ] 🔴 Changer `AI_MODEL` par défaut (`core/config.py:50`) pointant sur un modèle EOL depuis le 2026-08-24
- [ ] ⚪ Injecter `settings` comme dépendance plutôt qu'import singleton (testabilité config)

---

## 2. Frontend

### Duplication

- [ ] 🔴 **Factoriser `hydrateCv` dupliqué ×3 à l'identique** (~55 lignes) :
  `services/cv.ts:24-42` ≡ `services/cvVersions.ts:22-40` ≡ `services/cvImprove.ts:19-37`
  → une seule fonction dans `utils/cvClientId.ts` (un bug de coordination inter-fichiers a déjà eu lieu, cf. commentaire `cvVersions.ts:14-20`)
- [ ] 🟠 Créer un composant générique `RepeatableSection<T>` pour absorber les sections répétables clonées (~180 lignes redondantes) : `ExperiencesSection` (73 l.), `EducationSection` (70 l.), `ProjectsSection` (70 l.), variantes Skills/Languages/Certifications
- [ ] 🟡 Mutualiser `genericErrorMessage` défini ×2 (`dashboard/(with-sidebar)/page.tsx:18-20`, `jobs/page.tsx:30-32`)
- [ ] 🟡 Créer un helper `cx(...classes)` (3 lignes) pour remplacer ~40 occurrences de `[a, cond ? b : "", className ?? ""].filter(Boolean).join(" ")`
- [ ] 🟡 Fusionner le cœur commun de `request`/`uploadFile` dans `services/apiClient.ts:40-123` (~35 lignes dupliquées)

### Composants

- [ ] 🟠 **Refondre `components/cv-editor/design/DesignPanel.tsx`** (462 l., 5 responsabilités) :
  - réutiliser `useDebouncedAutosave` au lieu de la file debounce faite main (l. 92-158) — deux implémentations d'autosave coexistent actuellement
  - extraire les sous-blocs en sous-composants (Palette / Police / Layout / Densité / Toggles / Ordre sections) → cible < 200 lignes
  - corriger la dépendance d'effet `[cv]` → `[cv?.id]` (l. 112) qui recharge inutilement le catalogue
  - éviter le `flush()` fire-and-forget après démontage (l. 139-141, `setState` potentiel post-unmount)
- [ ] 🟡 Sécuriser `pickCoreUpdatePayload` (`context/CvEditorContext.tsx:22-58`, ~35 champs listés à la main) contre le drift avec `CvUpdatePayload` (`types/cv.ts:269-307`) — ex. type dérivé de `keyof CvUpdatePayload`
- [ ] 🟡 Rendre extensible le statut global par ternaires imbriqués (`CvEditorContext.tsx:219-225`)
- [ ] ⚪ Annuler le `setTimeout` du ToastContext au démontage (`ToastContext.tsx:35`)

### Typage

- [ ] 🟡 Remplacer le `any` résiduel dans le type public `types/cvImprove.ts:146`
- [ ] ⚪ Typer les accès dynamiques pilotés par catalogue dans DesignPanel (casts `(design as unknown as Record<string, unknown>)` l. 334, 379, 387)

### Accessibilité

- [ ] 🟡 Exposer l'`errorId` de `FormField.tsx:13` pour brancher `aria-describedby` sur les inputs (lien champ ↔ erreur complet)
- [ ] 🟡 Rendre le bouton œil de `PasswordInput.tsx:31` accessible au clavier (supprimer `tabIndex={-1}`)

### Hooks

- [ ] 🟡 Réduire progressivement les 9 `eslint-disable react-hooks/exhaustive-deps` aux cas vraiment justifiés (notamment `AuditPanel.tsx:82-85` où le disable masque des deps manquantes potentielles)

---

## 3. Sécurité

- [ ] 🔴 Ajouter un **rate limiting** sur `/auth/login` (slowapi ou middleware équivalent) — la protection anti-timing existe mais rien ne bride le brute force
- [ ] 🔴 Forcer `AUTH_COOKIE_SECURE=True` en production (garde au démarrage comme pour `JWT_SECRET_KEY`, cf. `core/config.py:41` vs `:100-103`)
- [ ] 🔴 **Révoquer la clé API NVIDIA présente dans `backend/.env:18`** si le dossier doit être partagé/sauvegardé (hors git, mais exposée hors VCS)
- [ ] 🟡 Restreindre `allow_headers=["*"]` (`main.py:100`) aux headers réellement utilisés
- [ ] ⚪ Vérifier que `frontend/.env.local` reste hors VCS si le workspace devient un repo git

---

## 4. Tests (trous identifiés)

Backend :
- [ ] ⚪ Ajouter mypy ou pyright + ruff/flake8 en CI (aucune config de lint/type-check Python aujourd'hui)

Frontend :
- [ ] 🟠 Tester `hooks/useDebouncedAutosave.ts` (concurrence : flush pendant vol, re-file après échec, keepalive) — gardien des données utilisateur, non testé
- [ ] 🟠 Tester `services/apiClient.ts` (timeouts, parsing erreurs, offline)
- [ ] 🟡 Tester les trois gros panneaux non couverts : `DesignPanel`, `AuditPanel`, `ImprovePanel` (~1 140 lignes cumulées)
- [ ] ⚪ Test isolé des contexts (`AuthContext` logout notamment)

---

## 5. Hygiène du dépôt

- [ ] 🟡 Gitigner les artefacts : `*.log` (`backend_stdout.log`, `nextdev.log`, `ocr_dev*.log`…), `tsconfig.tsbuildinfo`
- [ ] 🟡 Synchroniser le `README.md` §25 avec la structure réelle (il décrit encore `flask_app/`, `fastapi_app/`, `database/` racine qui n'existent pas)
- [ ] ⚪ Initialiser un repo git (le workspace n'en est pas un actuellement) avant tout partage

---

## Ordre d'exécution suggéré

1. Sécurité P0 (rate limiting, cookie secure, révocation clé API)
2. `hydrateCv` ×3 → 1 (risque de bug réel déjà matérialisé)
3. Sortir MongoDB des routers + factoriser `_get_owned_cv`
4. Décomposer `cv_import_service.py`
5. Refonte `DesignPanel.tsx` sur `useDebouncedAutosave`
6. Tests autosave/apiClient, puis `.env.example` + modèle IA par défaut
7. Le reste (P2/P3) au fil de l'eau
