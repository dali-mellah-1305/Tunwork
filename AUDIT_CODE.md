# Audit de code — Analyse qualité & Clean Code

> Audit complet du projet **AI CV Generator** réalisé le 2026-08-25.
> Ce document contient **l'analyse détaillée justifiant** les actions listées dans
> [TODO.md](TODO.md). La structure générale est décrite dans [ARCHITECTURE.md](ARCHITECTURE.md).
>
> Périmètre : backend FastAPI (`backend/app/`, ~5 800 lignes), frontend Next.js
> (`frontend/`, ~180 fichiers TS/TSX), ocr-runtime (revue d'interface uniquement).

---

## Sommaire

1. [Méthodologie et métriques](#1-méthodologie-et-métriques)
2. [Verdict global](#2-verdict-global)
3. [Analyse backend](#3-analyse-backend)
4. [Analyse frontend](#4-analyse-frontend)
5. [Scorecard clean code](#5-scorecard-clean-code)
6. [Correspondance constats → actions](#6-correspondance-constats--actions)

---

## 1. Méthodologie et métriques

### Métriques mesurées

| Métrique | Backend | Frontend |
|---|---|---|
| Volume | ~5 800 lignes Python (`app/`) | ~180 fichiers TS/TSX |
| Modules | 7 routers · 17 services · 12 schemas · 4 models | 15 primitives UI · 5 contexts/hooks métier |
| Fonctions > 40 lignes | **32** (mesure AST) | 3 panneaux > 300 lignes |
| Annotations de type | 297/344 fonctions (**86 %**) | `strict: true` · seulement 6 `any` (justifiés) |
| Tests | 15 suites (mongomock) | 14 fichiers (Vitest + Testing Library) |
| TODO/FIXME/code mort | **0** | **0** |
| Linter/type-checker forcé | ❌ aucune config | ESLint (Next) + tsc |

### Méthode

Lecture statique des couches critiques (routers, services, contexts, hooks,
services HTTP), recherche exhaustive des patterns de dette (`TODO`, `any`,
`eslint-disable`, duplications par similarité structurelle), mesure AST des
longueurs de fonctions, revue sécurité (auth, upload, secrets, CORS).

---

## 2. Verdict global

**Code nettement au-dessus de la moyenne pour un projet de ce type.**
L'architecture en couches est réelle et respectée à ~90 %, la gestion d'erreurs
par exceptions métier est exemplaire, la sécurité va chercher dans les bonnes
pratiques rares, et la documentation de décision (le *pourquoi* dans chaque
docstring/commentaire) est d'un niveau professionnel.

Les faiblesses identifiées sont **localisées et réparables sans refonte** :
un god module côté backend, quelques duplications précises des deux côtés,
et deux trous de tests sur les modules les plus risqués du frontend.

---

## 3. Analyse backend

### 3.1 Points forts ✅

#### Séparation des couches réelle et documentée
- Routers fins qui délèguent aux services : `api/routers/auth.py:44-51` se
  contente de mapper `EmailAlreadyRegisteredError` → 409 ; le CRUD CV
  (`cv.py:27-68`) est un pur passe-plat.
- Chaîne complète routers → services → mappers (`models_mongo/`) → schémas
  (`schemas/`). Chaque collection Mongo n'est touchée que par son service dédié.
- Garde-fou anti-hallucination architectural : les routes IA ne modifient
  jamais le CV directement, tout passe par l'endpoint proposals apply
  (`cv_versions.py:1-8`, `cv_improve.py:1-16`).

#### Injection de dépendances idiomatique et prouvée testable
- `Depends(get_db)` systématique ; `get_current_user` centralise cookie
  httpOnly puis repli Bearer (`api/deps.py:21-57`).
- Cycle de vie propre via lifespan (`main.py:64-81`) ; skip conditionnel en mode test.
- Surcharge `app.dependency_overrides[get_db]` avec mongomock
  (`tests/conftest.py:52-58`) — usage exemplaire de la DI FastAPI.

#### Gestion d'erreurs professionnelle
- Hiérarchies d'exceptions métier par domaine :
  `auth_service.py:19-32` (4 erreurs), `cv_import_service.py:97-138`
  (8 erreurs spécialisées dont `OcrBusyError(OcrUnavailableError)`),
  `ocr_service.py:39-56`, `ai/service.py:36-49`.
- Trois handlers globaux normalisent tout (`main.py:104-146`) avec catch-all
  anti-fuite technique vers le client.
- Convention anti-énumération assumée : CV d'un autre utilisateur → 404, pas 403
  (`cv_service.py:44-53`, commenté).

#### Sécurité défensive en profondeur
- Aucun secret hardcodé ; **refus de démarrer en prod** si le secret JWT par
  défaut n'a pas été changé (`core/config.py:100-103`).
- bcrypt avec garde 72 octets (`security.py:11-16`) ; **anti-énumération par
  timing** avec hash factice quand l'email est inconnu (`auth_service.py:87-89`)
  — rare à voir implémenté.
- Uploads : vérification des **magic bytes**, jamais confiance à
  l'extension/MIME (`cv_import_service.py:86-94,168-172`) ; contenu jamais
  écrit sur disque ; anti path-traversal sur suppression photo
  (`cv_photo_service.py:62-71`).
- Confidentialité jusque dans les logs : jamais le contenu des CV ni les
  messages d'erreur serveurs tiers (`ocr_service.py:216-219`, `ai/service.py:117-125`).

#### Hygiène de code
- Zéro TODO/FIXME/HACK, zéro code commenté-mort (recherche exhaustive).
- Constantes nommées et documentées partout : seuils de confiance
  (`LOW_CONFIDENCE_THRESHOLD = 0.6`), poids du matching, budgets tokens.
- Logging structuré clé=valeur cherchable en production
  (`"cv_import strategy=pdf_native_fallback reason=ocr_failed pages=%d"`).
- Décisions de couplage réfléchies et écrites : pourquoi pas de transactions
  Mongo (`cv_version_service.py:9-13`).

### 3.2 Faiblesses ⚠️

#### W-B1. God module `cv_import_service.py` (1179 lignes, 6 responsabilités)

Ce n'est pas une classe mais un **god module** indiscutable :

| # | Responsabilité | Localisation |
|---|---|---|
| 1 | Détection type + validation signature binaire | l. 61–172 |
| 2 | Extraction multi-format PDF/DOCX/image + replis | l. 175–333 |
| 3 | Normalisation dates/enums/URLs/emails/téléphones | l. 342–390, 604–807 |
| 4 | 7 builders de sections quasi parallèles | l. 393–601, 816–871 |
| 5 | **Mini-moteur JSONPath maison** (`$.path[0].field`) | l. 906–957 |
| 6 | Machine de preuves OCR (remap, élagage, confiance) | l. 874–1153 |

S'y ajoutent les orchestrateurs `build_draft` (77 l.) et
`_build_structured_draft` (**123 lignes — plus longue fonction du projet**).

#### W-B2. Violations de frontière router/service
- Écritures Mongo directes dans les routers :
  `cv_improve.py:151` (~40 lignes de fusion design + écriture + versionnage
  dans le contrôleur) et `cv_improve.py:298`.
- Lectures brutes : `cv_versions.py:77-79,223`.
- Orchestration qui fuit : montage du `profile_text` dans `ai.py:57`.

#### W-B3. Duplication entre routers
- `_get_owned_cv` copié-collé ×5 (`cv.py:20`, `cv_sections.py:31`,
  `cv_versions.py:38`, `cv_improve.py:53`, `ai.py:33`) — **avec incohérence
  entre copies** (`cv_sections.py:33` appelle `get_cv_owned`, les autres
  `get_cv_or_404`, alias documenté comme tel = dette assumée).
- `_checked_to_read` ×2 à l'identique (14 lignes) ;
  `_unavailable()` ×2.

#### W-B4. Fonctions longues et imbrication
32 fonctions > 40 lignes ; top : `_build_structured_draft` (123 l.),
`_audit_consistency` (114 l.), `_audit_ats` (86 l.), `_complete_with_model`
(76 l.). Imbrication jusqu'à **7 niveaux** dans `cv_audit_service.py` et
`ai/service.py`. Route d'import de 66 lignes à cause d'une chaîne de 8 except
(`routers/cv_import.py:20-82`).

#### W-B5. Typage partiel
- Toutes les aides de routers non annotées en retour ; `cls` non annoté dans
  les classmethods des modèles (9 sites) ; quelques `list`/`dict` nus au lieu
  de génériques.
- **Aucune config mypy/pyright/ruff dans le dépôt** : rien ne force la qualité.

#### W-B6. Nommage trompeur / code moribond
- `get_cv_or_404` ne lève pas de 404 (héritage SQLAlchemy) et doublonne
  `get_cv_owned` (`cv_service.py:56-64`).
- Façades « rétrocompatibilité » sans date d'expiration :
  `extract_text`, `extract_text_from_images`.

#### W-B7. Configuration périmée
- `.env.example` référence PaddleOCR-VL et 5 variables OCR inexistantes
  (`.env.example:24-34`) — désinformation de configuration.
- `AI_MODEL` par défaut (`core/config.py:50`) en fin de vie depuis le
  2026-08-24 (le fallback compense, mais le défaut est périmé).

#### W-B8. Sécurité résiduelle
- Pas de rate limiting sur `/auth/login` (anti-timing présent, brute force libre).
- `AUTH_COOKIE_SECURE=False` par défaut **sans garde en prod** (contrairement
  au secret JWT qui est contrôlé).
- `allow_headers=["*"]` (`main.py:100`) large.
- Clé API réelle sur disque dans `backend/.env` (gitignorée, mais exposée hors VCS).

---

## 4. Analyse frontend

### 4.1 Points forts ✅

#### Architecture en couches réellement respectée
Aucun composant n'appelle `fetch` directement ; tout passe par
`services/apiClient.ts`. Pages fines (ex. `dashboard/[cvId]/page.tsx:8-23` =
23 lignes de composition pure). La logique lourde vit aux bons endroits :
autosave dans `hooks/useDebouncedAutosave.ts`, orchestration dans
`context/CvEditorContext.tsx`, validation extraite dans `utils/validation.ts`,
mapping import en fonction pure testée (`utils/cvImportMapping.ts:199`).

#### apiClient complet et défensif
Timeouts différenciés (30 s / 100 s IA / 420 s import), détection hors-ligne,
classe `ApiError` typée, messages contextualisés 502/503/504/413,
`credentials: "include"` (aucun token en JS), contournement documenté du piège
FastAPI 422 sur corps vide, upload sans Content-Type manuel (erreur classique évitée).

#### Gestion d'état maîtrisée
Trois contexts ciblés plutôt qu'un méga-context ; hooks gardiens qui échouent
explicitement hors provider (`useAuth.ts:8-10`, etc.) ; callbacks stables
(`useCallback` partout) ; pas de props drilling ; état serveur jamais dupliqué
quand évitable (`canUndo/canRedo` relus du serveur pour le multi-onglets) ;
verrous anti double-soumission synchrones via `useRef<Set>` avec commentaires
expliquant pourquoi le flag React seul ne suffit pas.

#### Composants UI de qualité librairie
15 primitives cohérentes : Button extensible (`...rest`), Input/PasswordInput
en `forwardRef` + `aria-invalid`, **Modal avec focus trap complet**
(Tab/Shift+Tab, Escape, restauration focus, verrou scroll, portail, ARIA),
Menu avec fermeture clic-extérieur + rendu du focus au trigger.

#### Accessibilité nettement au-dessus de la moyenne
~100 attributs ARIA pertinents : `aria-live`/`role="alert"` sur erreurs et
statuts, `aria-current="step"` sur le stepper, `radiogroup` simulés,
dropzone clavier, décoratifs neutralisés (`aria-hidden`).

#### Gestion d'erreurs/chargements homogène
Modèle `{ data | null, loadError | null, isLoading }` avec quatre rendus
distincts (erreur / skeleton / vide / données) sur toutes les vues ; erreurs
d'action toastées via `instanceof ApiError` avec fallback générique ;
statut de sauvegarde visible agrégé multi-canaux.

#### Typage strict quasi sans échappatoire
`strict: true` ; types domaine riches organisés par domaine (unions
discriminées, `WithClientId`) ; convention snake_case alignée backend
documentée en tête de `types/cv.ts` ; seulement 6 `any`, tous confinés aux
fonctions `hydrateCv` avec `eslint-disable` justifiés.

#### Tests orientés comportement utilisateur
`CvEditorShell.test.tsx` teste des parcours (blocage Suivant sous erreur,
non-perte de saisie au retour arrière, reprise sur première étape incomplète)
avec requêtes par rôles/labels accessibles.

### 4.2 Faiblesses ⚠️

#### W-F1. `hydrateCv` triplicatait mot pour mot (risque réel matérialisé)
`services/cv.ts:24-42` ≡ `services/cvVersions.ts:22-40` ≡
`services/cvImprove.ts:19-37` (~55 lignes ×3). Le commentaire de
`cvVersions.ts:14-20` **prouve qu'un bug de coordination inter-fichiers a déjà
eu lieu**. C'est la duplication la plus dangereuse du projet.

#### W-F2. `DesignPanel.tsx` : 462 lignes, 5 responsabilités
1. File de sauvegarde debounce faite main (l. 92-158) qui **réimplémente une
   variation de `useDebouncedAutosave`** déjà existant — deux implémentations
   d'autosave coexistent ;
2. Chargement catalogue (avec bug latent : dépendance `[cv]` objet entier au
   lieu de `[cv?.id]`, l. 112) ;
3. Vérification contraste ;
4. Six blocs d'UI au rendu quasi identique (3 copies du même squelette de cartes) ;
5. Deux sous-composants inline (badge ATS, vignette SVG layout).
Défauts annexes : flush fire-and-forget après démontage (setState potentiel
post-unmount), casts `(design as unknown as Record<string, unknown>)` répétés.
`AuditPanel` (342 l.) et `ImprovePanel` (334 l.) ont le même profil, mieux contenu.

#### W-F3. Sections répétables clonées
`addItem`/`commitItem`/`duplicateItem`/`removeItem` + squelette
SectionHeader → SortableList → Card dupliqués dans Experiences (73 l.),
Education (70 l.), Projects (70 l.) + variantes Skills/Languages/Certifications
→ ~250 lignes dont ~180 redondantes. Un `RepeatableSection<T>` générique absorberait tout.

#### W-F4. Risque de drift silencieux
`pickCoreUpdatePayload` (`CvEditorContext.tsx:22-58`) liste manuellement ~35
champs qui doivent rester synchrones avec `CvUpdatePayload` (`types/cv.ts:269-307`)
— aucun garde-fou compilateur ; un champ ajouté au type sera silencieusement
perdu à la sauvegarde.

#### W-F5. Duplication secondaire
`request`/`uploadFile` dans apiClient (~35 lignes communes) ;
joining de classes `.filter(Boolean).join(" ")` ~40 fois ;
`genericErrorMessage` défini ×2.

#### W-F6. Fragilités React localisées
- 9 `eslint-disable react-hooks/exhaustive-deps` — plusieurs légitimes, mais
  `AuditPanel.tsx:82-85` masque des deps potentiellement manquantes sans filet.
- `useMemo` de la value du contexte excluant ~13 deps sous disable
  (`CvEditorContext.tsx:290-316`) : correct aujourd'hui (toutes les fonctions
  sont stables), cassable silencieusement demain.
- `ToastContext.tsx:35` : setTimeout jamais annulé au démontage (impact nul
  aujourd'hui, provider racine jamais démonté).

#### W-F7. Trous de tests sur les modules les plus risqués
`useDebouncedAutosave` (concurrence subtile : flush pendant vol, re-file après
échec, keepalive) et `apiClient` (timeouts, parsing erreurs) sont **non testés**,
alors qu'un bug y coûte des données utilisateur. Les trois gros panneaux
(~1 140 lignes cumulées de logique de sélection/application) ne sont pas testés
non plus.

#### W-F8. Accessibilité résiduelle
Pas d'`aria-describedby` reliant input ↔ message d'erreur (`FormField.tsx:13`
génère l'id mais ne l'expose pas) ; bouton œil de `PasswordInput.tsx:31`
inaccessible au clavier (`tabIndex={-1}`).

#### W-F9. Incohérences mineures
Mapping du 503 IA spécialisé dans certains composants, absent ailleurs
(à mutualiser dans apiClient) ; erreurs silencieuses assumées à deux endroits
(commentées comme choix volontaires).

---

## 5. Scorecard clean code

| Critère | Note | Justification synthétique |
|---|---|---|
| Architecture en couches | ★★★★☆ (90 %) | Réelle des deux côtés ; 2 routers backend percent la frontière |
| SRP | ★★★☆☆ | Excellent sauf `cv_import_service` (6 resp.), `DesignPanel` (5 resp.), `ai/service` (3 resp.) |
| DRY | ★★★☆☆ | Peu de duplication mais points chauds dangereux (`hydrateCv`, sections répétables) |
| Typage | ★★★★☆ | TS strict quasi irréprochable ; Python 86 % annoté, pas de checker forcé |
| Nommage | ★★★★★ | Cohérent et parlant partout ; 1 alias trompeur (`get_cv_or_404`) |
| Fonctions | ★★★☆☆ | 32 fonctions > 40 l. backend, imbrication jusqu'à 7 niveaux |
| Gestion d'erreurs | ★★★★★ | Exceptions métier + handlers globaux + états UI homogènes |
| Sécurité | ★★★★☆ | Défense en profondeur ; rate limiting et cookie secure manquants |
| Tests | ★★★☆☆ | Présents et pertinents ; trous sur autosave/apiClient/panneaux |
| Documentation | ★★★★★ | Décisions documentées dans le code (le *pourquoi*), zéro commentaire mort |
| Accessibilité | ★★★★☆ | Très bon niveau ; 2 lacunes précises |

**Note globale : ~4/5.** Dette technique localisée, aucune dette structurelle.

---

## 6. Correspondance constats → actions

Chaque constat ci-dessus est associé à son action dans [TODO.md](TODO.md) :

| Constat | Gravité | Action TODO.md |
|---|---|---|
| W-B1 god module | 🔴 | §1 — découpage en package `cv_import/` (5 fichiers) |
| W-B2 MongoDB dans routers | 🟠 | §1 — déplacer vers services |
| W-B3 duplication routers | 🟠 | §1 — module partagé / dépendance FastAPI |
| W-B4 fonctions longues | 🟡 | §1 — scission des 4 pires |
| W-B5 typage + pas de linting | 🟡/⚪ | §1 typage + §4 mypy/ruff |
| W-B6 nommage/moribond | 🟡 | §1 nommage |
| W-B7 config périmée | 🔴 | §1 configuration |
| W-B8 sécurité résiduelle | 🔴 | §3 |
| W-F1 `hydrateCv` ×3 | 🔴 | §2 duplication |
| W-F2 `DesignPanel` | 🟠 | §2 composants |
| W-F3 sections clonées | 🟠 | §2 duplication |
| W-F4 drift payload | 🟡 | §2 composants |
| W-F5 duplication mineure | 🟡 | §2 duplication |
| W-F6 fragilités React | 🟡 | §2 hooks |
| W-F7 trous de tests | 🟠 | §4 tests |
| W-F8/W-F9 a11y & cohérence | 🟡 | §2 accessibilité |
