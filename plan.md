# TunWork — Plan d'amélioration

> Audit réalisé le 2026-08-14 sur le code réellement présent dans le dépôt.
> Ce document est la **source de vérité** pour la phase d'implémentation.
> Aucune modification de code n'a été faite pendant l'audit.

---

## 1. Executive Summary

### État de santé actuel : **bon**

La base est saine. Les trois portes de qualité passent sans erreur :

| Vérification | Commande | Résultat |
|---|---|---|
| Tests backend | `pytest -q` | **81 passed**, 0 échec, 0 warning |
| Types frontend | `npx tsc --noEmit` | **0 erreur** |
| Build production | `npm run build` | **✓ Compiled successfully**, 7 routes |
| Tests frontend | `npm test` | 3 passed (1 seul fichier de test) |

Le projet n'a **pas** besoin de réécriture. L'architecture en couches du backend
(`routers → services → models`) et l'organisation frontend (`app/` + `components/` par
domaine + `services/` + `context/`) sont cohérentes et respectées de bout en bout.
Les fichiers restent petits (max 281 lignes frontend, 239 backend) : aucun monolithe.

### Ce qui est réellement à corriger

Les problèmes identifiés ne sont **pas** structurels — ce sont des **trous de
finition** sur des sujets à fort impact : sécurité/coût, données personnelles,
et absence de filet de sécurité (tests + lint) sur la partie la plus complexe
de l'application.

**Les 5 priorités réelles :**

1. **SEC-001 (P0)** — Supprimer un CV laisse sa photo de profil sur le disque **et
   accessible publiquement par URL**. Donnée personnelle non supprimée : problème RGPD direct.
2. **SEC-002 (P0)** — Aucune limitation de débit sur les endpoints IA. `/ai/generate`
   déclenche jusqu'à 4 appels amont facturés (~50 s chacun) ; n'importe quel compte
   authentifié peut épuiser le quota NVIDIA.
3. **TEST-001 (P1)** — 1 seul test frontend, qui couvre un composant d'auth. **Zéro test**
   sur l'éditeur de CV, l'autosave, l'import ou le mapping — soit ~90 % de la valeur produit.
4. **DX-001 (P1)** — `npm run lint` est déclaré mais ESLint n'est **pas installé**.
   Des commentaires `eslint-disable-next-line` existent dans le code sans linter pour les lire.
5. **PERF-001 (P1)** — `/ai/generate` enchaîne ses appels séquentiellement :
   jusqu'à ~3-4 minutes d'attente bloquante mesurée (~50 s par appel unitaire).

### Ce qu'il ne faut **pas** faire

- Pas de changement de framework, d'ORM ou de bibliothèque fonctionnelle.
- Pas de passage à une architecture `features/` : l'organisation actuelle est lisible
  et cohérente à cette taille (~7 400 lignes frontend, ~3 400 backend).
- Pas d'ajout de state manager global : le découpage Context (`Auth`, `Toast`, `CvEditor`)
  est correctement scopé.

---

## 2. Architecture actuelle

### Stack réellement constatée

| Couche | Technologie | Notes |
|---|---|---|
| Frontend | Next.js 14.2.35, App Router, React 18.3.1 | TypeScript `strict: true`, alias `@/*` |
| Styles | **CSS Modules + custom properties** | Pas de Tailwind, pas de CSS-in-JS, pas de lib UI |
| État | React Context uniquement | `AuthContext`, `ToastContext`, `CvEditorContext` |
| Data fetching | `fetch` maison (`services/apiClient.ts`) | Pas de React Query / SWR |
| Drag & drop | `@dnd-kit/core` + `sortable` + `utilities` | Seule dépendance runtime ajoutée |
| Backend | FastAPI, SQLAlchemy 2.0 (`Mapped`), Alembic | Python **3.9** (contrainte `greenlet` figée) |
| DB | PostgreSQL 18 locale, base `tunwork` | Migration `0002` appliquée, 11 tables + `alembic_version` |
| Auth | JWT en cookie httpOnly `tunwork_access_token` | Fallback header `Bearer` |
| IA | Endpoint compatible OpenAI hébergé NVIDIA, `z-ai/glm-5.2` | Non-streaming, clé serveur uniquement |
| Parsing | `pypdf` + `python-docx` | Extraction en mémoire, fichier jamais persisté |

### Arborescence réelle

```text
AI_Cv_Genarator/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py              # get_current_user (cookie → header)
│   │   │   └── routers/             # auth, cv, cv_sections, cv_import, ai
│   │   ├── core/                    # config (pydantic-settings), security (bcrypt+JWT)
│   │   ├── database/                # base.py (DeclarativeBase), session.py (get_db)
│   │   ├── models/                  # user, cv, cv_section_items, cv_custom_section,
│   │   │                            #   cv_version, mixins (TimestampMixin)
│   │   ├── schemas/                 # auth, user, cv, cv_sections, cv_custom_section,
│   │   │                            #   cv_import, ai, ats, common (validateurs partagés)
│   │   ├── services/                # auth, cv, cv_section, cv_photo, cv_import, ats
│   │   │   └── ai/                  # client.py, prompts.py, service.py
│   │   └── main.py                  # handlers d'erreur globaux + montage /api/uploads
│   ├── migrations/versions/         # 0001_create_users_table, 0002_cree_les_tables_cv
│   └── tests/                       # 8 fichiers, 81 tests
│
└── frontend/
    ├── app/
    │   ├── login/  register/        # auth
    │   ├── dashboard/               # layout (ProtectedRoute) + liste + [cvId] éditeur
    │   └── cv/import/               # layout (ProtectedRoute) + page d'import
    ├── components/
    │   ├── ui/                      # Button Input Textarea Select Checkbox FormField
    │   │                            #   Alert Modal Menu Toast Tabs Skeleton Spinner Logo
    │   ├── layout/                  # Container Navbar Footer
    │   ├── auth/                    # AuthLayout AuthCard PasswordStrength ProtectedRoute
    │   ├── dashboard/               # CvCard EmptyState
    │   ├── cv-editor/               # Shell, ActionBar, SectionNavSidebar, Completeness,
    │   │   ├── sections/            #   9 sections + AtsPanel
    │   │   ├── ai/                  #   MicroActionButton, SuggestionDiffPanel, RestoreLink
    │   │   ├── dnd/                 #   SortableList, SortableItem
    │   │   └── fields/              #   DebouncedTextField, TagListField
    │   ├── cv-preview/              # PreviewPane, CvDocument, sections/Preview*
    │   └── cv-import/               # ImportDropzone, ImportSummary
    ├── context/  hooks/  services/  types/  utils/  styles/globals.css
```

### Séparation des responsabilités — constat

**Correcte :**
- Backend : les routers ne contiennent **aucune** logique métier ; ils délèguent aux
  services et traduisent les exceptions métier en `HTTPException`. Vérifié sur les 5 routers.
- La gestion d'erreur est **centralisée** dans `main.py` (3 handlers) et normalise
  toute réponse en `{message, errors?}` — les nouveaux routers en héritent gratuitement.
- Les validateurs partagés sont factorisés dans `schemas/common.py` (URL, plages de dates).
- Frontend : `apiClient` → `services/*` → `context` → composants. Aucun `fetch` direct
  dans un composant.

**Le point d'architecture le plus important, et il est respecté :**
les deux parcours (saisie manuelle et import) convergent vers le **même modèle `Cv`**
via les **mêmes endpoints**. `ImportSummary` appelle `cvService.replace*` exactement
comme l'éditeur. Il n'existe **pas** de second modèle de données parallèle.

---

## 3. Diagramme d'architecture

```mermaid
flowchart TD
    subgraph FE["Frontend — Next.js App Router"]
        Pages["app/ (login, register, dashboard, cv/import)"]
        Guard["ProtectedRoute (garde client)"]
        Ctx["Context: Auth / Toast / CvEditor"]
        Hooks["hooks: useAuth, useCvEditor,<br/>useDebouncedAutosave, useLocalValue"]
        Svc["services/: apiClient, auth, cv, ai"]
        Pages --> Guard --> Ctx --> Hooks --> Svc
    end

    Svc -->|"/api/* same-origin<br/>(rewrite next.config.mjs)"| Proxy["Proxy Next.js"]
    Proxy --> API

    subgraph BE["Backend — FastAPI"]
        API["api/routers/<br/>auth · cv · cv_sections · cv_import · ai"]
        Deps["api/deps.py<br/>get_current_user (cookie httpOnly)"]
        Services["services/<br/>cv · cv_section · cv_photo · cv_import · ats · ai"]
        Models["models/ SQLAlchemy 2.0"]
        API --> Deps
        API --> Services --> Models
    end

    Models --> DB[("PostgreSQL<br/>base tunwork")]
    Services -->|"openai SDK<br/>stream=False"| NV["NVIDIA<br/>z-ai/glm-5.2"]
    Services -->|"pypdf / python-docx<br/>(mémoire seule)"| Parse["Extraction texte"]
    API -.->|"StaticFiles<br/>NON authentifié"| Uploads[("uploads/cv_photos/")]

    style Uploads fill:#ffe6e6,stroke:#c00
    style NV fill:#fff4e6,stroke:#e69500
```

### Flux de données CV (source de vérité unique — respecté)

```mermaid
flowchart LR
    Manual["Saisie manuelle"] --> Model
    Import["Import PDF/DOCX"] --> Parse["parse_cv_text (IA)"] --> Mapping["utils/cvImportMapping"] --> Model
    AI["Suggestions IA"] -->|"acceptation explicite<br/>utilisateur"| Model
    Model[("Modèle Cv<br/>(cvs + 8 tables enfants)")] --> Editor["Éditeur"]
    Editor --> Review["CvReviewPanel<br/>(Aperçu final)"]
    Review -->|"status = completed"| Done["CV confirmé"]
    Model --> Preview["CvDocument (A4)"] --> Print["window.print() → PDF"]
```

---

## 4. Audit technique

### 4.1 Architecture

| Constat | Gravité |
|---|---|
| Couches respectées, aucune logique métier dans les routers | ✅ conforme |
| Gestion d'erreur centralisée dans `main.py` | ✅ conforme |
| Modèle CV unique partagé manuel/import | ✅ conforme |
| **`CvVersion` : modèle + table `cv_versions` créés, aucun endpoint, aucun service** | **Moyen** |
| Duplication de la logique liste dans 4 composants de section | Moyen |
| 11 breakpoints ad hoc sans échelle partagée | Faible |

**ARCH-001 — Schéma mort `CvVersion`.**
`backend/app/models/cv_version.py` + la table `cv_versions` (migration 0002) existent et
sont créés en base. `grep CvVersion` ne trouve **aucune** référence hors de `models/`.
Aucun endpoint, aucun service, aucun schéma Pydantic. C'est la Phase 9 planifiée puis
non livrée. Impact : table morte en production, lecteur induit en erreur sur les
capacités réelles du produit. → Décision requise : **implémenter** ou **retirer**.

### 4.2 Qualité du code

**Points forts vérifiés :**
- Aucun fichier monolithique (max 281 lignes).
- Nommage cohérent : PascalCase composants, camelCase hooks/fonctions,
  **snake_case pour les champs mappés sur l'API** (convention explicite et tenue).
- Commentaires en français expliquant le *pourquoi* des décisions non évidentes
  (bulk-replace, `client_id`, `keepalive`, dégradation IA). Densité correcte, pas de bruit.

**CODE-001 — Frontière API non typée.**
`frontend/services/cv.ts:24` — `function hydrateCv(raw: any): Cv`. C'est le **seul**
`any` du code source frontend. Il masque tout décalage entre la réponse backend et le
type `Cv` : un champ renommé côté API compilerait sans erreur et casserait au runtime.

**CODE-002 — Duplication des composants de section.**
`ExperiencesSection` (73 l.), `EducationSection` (70), `CertificationsSection` (70),
`ProjectsSection` (70) partagent la même structure : `addItem` / `commitItem` /
`duplicateItem` / `removeItem` + `SortableList` + `RepeatableItemCard`, à
l'item-form et aux libellés près. ~283 lignes pour ~4 comportements identiques.

### 4.3 TypeScript

- `strict: true` actif, `npx tsc --noEmit` → **0 erreur**.
- 1 seul `any` (CODE-001). Aucun `@ts-ignore`, aucune assertion non sûre.
- Les 6 `eslint-disable-next-line` sont **délibérés et justifiés** (`exhaustive-deps`
  sur des effets « au montage seulement », `no-img-element` sur des photos aux
  dimensions non maîtrisées) — mais **aucun linter ne les lit** (voir DX-001).

### 4.4 Gestion d'état

Correcte et bien scopée. `CvEditorContext` mérite une mention : le pattern de
canal d'autosave par section (`useSectionChannel`) garantit **une seule écriture en
vol par canal**, avec mise en file de la valeur suivante et `flush({keepalive:true})`
au démontage. C'est la bonne réponse au risque de course introduit par le
bulk-replace. Vérifié dans `hooks/useDebouncedAutosave.ts`.

**Réserve mineure (CODE-003)** : la `value` du contexte est mémoïsée avec un tableau de
dépendances volontairement incomplet (`[cv, isLoading, loadError, saveStatus]`) et un
`eslint-disable`. Correct aujourd'hui car les callbacks sont stables, mais fragile
si un futur callback devient dépendant d'une prop.

### 4.5 API / Services

- Convention respectée : un module de service par domaine, objet plat de méthodes.
- `apiClient` gère timeout (`AbortController`), détection hors-ligne (`navigator.onLine`),
  et sérialise toujours au moins `{}` — correctif d'un bug réel où FastAPI renvoyait 422
  sur un corps absent.
- Le contrat d'erreur `{message, errors?}` est uniforme, `ApiError` porte le `status`.

### 4.6 Sécurité

**SEC-001 (Critique) — Photos orphelines après suppression d'un CV.**
`services/cv_service.py::delete_cv` fait `db.delete(cv)` uniquement. Le fichier
`uploads/cv_photos/<uuid>.<ext>` n'est **jamais** supprimé (contrairement à
`DELETE /cv/{id}/photo` qui, lui, appelle bien `cv_photo_service.delete_photo`).
Conséquences : (a) accumulation de fichiers orphelins ; (b) **la photo — donnée
personnelle biométrique au sens large — reste servie publiquement à son URL après
que l'utilisateur a supprimé son CV**. Un utilisateur qui supprime son CV pour
effacer ses données ne les efface pas.
*Même problème sur la suppression de compte, si elle est ajoutée plus tard.*

**SEC-002 (Critique) — Aucune limitation sur les endpoints IA.**
`grep -i "rate|limiter|throttle"` sur `backend/app` → aucun résultat. Or `/ai/generate`
déclenche jusqu'à **4 appels amont** (1 résumé + 3 expériences), chacun mesuré à
**~50 s** contre un endpoint à quota. Tout compte authentifié peut boucler dessus :
épuisement de quota, coût, et saturation des workers uvicorn (appels **synchrones
bloquants** dans des routes `def`, donc consommant le threadpool).

**SEC-003 (Élevé) — `/api/uploads` monté sans authentification.**
`main.py` : `app.mount("/api/uploads", StaticFiles(directory=...))`. Toute photo est
lisible par quiconque connaît l'URL, sans session. L'imprévisibilité de `uuid4()` est
la seule protection (« security by obscurity »). Acceptable pour une photo destinée
à un CV partagé, mais c'est une **décision produit à assumer explicitement**, pas un
défaut à laisser implicite.

**Points sûrs vérifiés :**
- ✅ Isolation par utilisateur : `_get_owned_cv` utilisé **8 fois** dans `cv.py`,
  **8 fois** dans `cv_sections.py`, **3 fois** dans `ai.py`. Toutes les routes portant
  un `cv_id` sont couvertes. `cv_import` n'a pas de `cv_id` (rien à posséder).
- ✅ Renvoie **404** (jamais 403) sur un CV d'autrui : pas de fuite d'existence.
  Couvert par des tests dédiés dans `test_cv.py`, `test_cv_sections.py`, `test_cv_photo.py`, `test_ai.py`.
- ✅ Uploads : type MIME **et** taille validés serveur ; nom de fichier régénéré
  (`uuid4`), jamais celui de l'utilisateur ; garde anti-traversée de répertoire dans
  `delete_photo`.
- ✅ Secrets : `AI_API_KEY` vide dans les deux `.env.example` (committés) ; `.env`
  couvert par `.gitignore` ; la clé n'est **jamais** exposée au client (aucune variable
  `NEXT_PUBLIC_*`).
- ✅ Import : fichier **jamais écrit sur disque**, texte extrait en mémoire.

### 4.7 Performance

**PERF-001 (Élevé) — `/ai/generate` séquentiel.**
`services/ai/service.py::generate_suggestions` boucle sur les expériences et appelle
`improve_experience` **en série**, après `generate_summary`. À ~50 s l'appel (mesuré),
un CV avec 3 expériences = **~3 min 20 s** d'attente. Le frontend a un timeout de
240 s, donc ça « marche », mais l'UX est mauvaise et un worker reste bloqué.

**PERF-002 (Moyen) — Appels IA bloquants dans des routes synchrones.**
Les routes `/ai/*` sont `def` (non `async def`), donc exécutées dans le threadpool —
correct pour ne pas bloquer la boucle d'événements, mais chaque requête IA occupe un
thread ~50 s. Sous charge, le pool sature.

**Points corrects :** `selectinload` sur toutes les relations (pas de N+1) ;
mémoïsation ciblée des sections de preview ; saisie tamponnée en local
(`useLocalValue`) puis propagée au blur → pas de re-render global par frappe.

### 4.8 Tests

| Périmètre | Couverture |
|---|---|
| Backend auth | ✅ 21 tests, cas nominaux + erreurs |
| Backend CV / sections / photo / import / ATS / IA | ✅ 60 tests, isolation entre utilisateurs testée partout |
| **Frontend** | ❌ **1 fichier** (`PasswordStrength.test.tsx`, 3 tests) |

**TEST-001 (Élevé).** Aucun test ne couvre : `useDebouncedAutosave` (file d'attente,
flush), `cvImportMapping` (normalisation import → modèle), `apiClient` (timeout,
hors-ligne, corps `{}`), `getMissingHighlights`, ni aucun composant de l'éditeur.
Ce sont précisément les zones où deux bugs réels ont déjà été trouvés pendant le
développement (corps vide → 422 ; ponctuation dans les mots-clés ATS).

### 4.9 Outillage / DX

**DX-001 (Élevé).** `package.json` déclare `"lint": "next lint"` mais **ESLint n'est
pas dans les dépendances** et **aucun fichier de configuration** (`.eslintrc*`,
`eslint.config.*`) n'existe. La commande échouerait ou lancerait un assistant
interactif. Les `eslint-disable` du code ne sont donc lus par personne.

**DX-002 (Moyen).** Aucune CI. Aucun garde-fou automatique : les 81 tests backend et
le typecheck ne tournent que si on y pense.

**DX-003 (Moyen).** `uvicorn --reload` s'est révélé **non fiable** sur cette machine :
plusieurs fois il n'a pas rechargé après création de nouveaux modules (routes absentes
alors que le code était correct), obligeant à redémarrer. Par ailleurs, lancer
`npm run build` pendant que `next dev` tourne a **corrompu `.next/`**
(`MODULE_NOT_FOUND` sur `/register`), nécessitant `rm -rf .next`. À documenter.

### 4.10 Documentation

**DOC-001 (Élevé).** `README.md` fait **1 739 lignes** et décrit une architecture qui
**n'existe pas** :
- §25 documente une séparation `flask_app/` + `fastapi_app/` — le backend est un
  unique paquet `app/`, FastAPI seul, sans Flask.
- §2 pose comme contrainte structurante que l'application « ne propose pas et ne
  proposera pas » de sélection de template — **décision explicitement révisée**
  (approche hybride retenue : design par défaut + panneau de style).
- §32 liste des routes planifiées qui ne correspondent pas aux routes réelles.

Un développeur (ou une IA) qui lit ce README construira sur des prémisses fausses.

---

## 5. Audit design

### 5.1 Design system

**Solide.** `styles/globals.css` centralise **tous** les jetons : couleurs (oklch pour
l'accent), surfaces, bordures, texte, typographies (Manrope / Newsreader),
`--radius-*`, `--shadow-*`, `--container-max`. Les CSS Modules consomment
`var(--token)` de façon quasi systématique.

**UI-001 (Faible) — Couleurs en dur.** 4 occurrences hors jetons, dont **3 justifiées** :
`CvDocument.module.css` (`#ffffff`/`#1c1b17` — document imprimé, doit rester littéral
quel que soit le thème), `Logo.module.css` (`#ffffff` sur pastille accent),
`PricingSection.module.css` (`#fff`). `PasswordStrength.module.css` utilise `#c9971f`
et `#966400` avec un **commentaire documentant le ratio de contraste WCAG mesuré** —
c'est de la rigueur, pas de la dette. → Simplement promouvoir ces valeurs en jetons.

**UI-002 (Moyen) — Breakpoints ad hoc.** 11 valeurs distinctes sur l'ensemble des
modules : `640px` (×16), `900px` (×6), `560px` (×5), `480px` (×5), `720px` (×2),
puis `700`, `440`, `420`, `340`, `1024`, `1280` une fois chacun. Les valeurs uniques
sont probablement du réglage à l'œil plutôt qu'une décision. Sans échelle documentée,
chaque nouveau composant en invente une de plus.

**UI-003 (Faible) — Pas de composant `ProgressBar`.** La barre de progression est
réimplémentée à l'identique dans `CvCard.module.css` (`.progressTrack`/`.progressFill`)
et `CompletenessWidget.module.css` (`.track`/`.fill`) — même structure, mêmes valeurs.

### 5.2 UX

**Parcours vérifiés comme cohérents :**
Connexion → `/dashboard` (redirection en place, `app/login/page.tsx:54`) → création ou
import → éditeur → `Aperçu final` → `Confirmer` (passe `status` à `completed`) → dashboard.
Le retour « Modifier mes informations » depuis l'aperçu ramène à l'éditeur **sans perte**.
L'import atterrit directement sur `?section=review` — les deux parcours convergent.

**UX-001 (Moyen) — Aucun indicateur d'étape sur le parcours d'import.**
Le candidat passe par Dépôt → Analyse (~55 s) → Récapitulatif → Éditeur → Aperçu sans
jamais voir où il en est ni combien d'étapes restent. Le `CompletenessWidget` couvre la
complétude du contenu, pas la progression dans le flux.

**UX-002 (Moyen) — Attente IA longue et peu accompagnée.**
~50 s pour une action unitaire, jusqu'à ~3 min pour l'assistant. Il y a un `Spinner` et
une phrase d'attente dans `AiAssistantModal`, mais aucune indication de progression
réelle (« 2/4 suggestions générées »). Risque : l'utilisateur croit à un plantage.

**UX-003 (Faible) — Le bouton « Générer avec l'IA » du dashboard crée un CV vide.**
`handleGenerateWithAi` crée un CV puis ouvre l'assistant sur un profil vide : l'IA n'a
alors presque aucune matière (la règle anti-hallucination l'empêche d'inventer), donc
le résultat est nécessairement pauvre. Le parcours logique serait : remplir un minimum,
*puis* proposer la génération.

### 5.3 Responsive

Structure saine : grille 3 colonnes (sidebar / éditeur / preview) → 1 colonne avec
bascule par onglets `Formulaire`/`Aperçu` sous 900 px ; navigation de section en
`<select>` natif sur mobile (bon choix : 11 sections ne tiennent pas en onglets) ;
`overflow-x: hidden` global.

**RESP-001 (Moyen) — Le document A4 déborde sur mobile.** `CvDocument.module.css`
fixe `width: 210mm` (~794 px). `PreviewPane` applique un zoom par défaut de `0.75`
(~595 px) — toujours plus large qu'un écran de 390 px. Le conteneur `.viewport` est en
`overflow: auto`, donc il n'y a pas de casse de page, mais l'aperçu mobile demande un
scroll horizontal permanent. Un zoom initial calculé sur la largeur disponible serait
plus utilisable.

### 5.4 Accessibilité

**Déjà en place :** focus trap + `Escape` + restauration du focus dans `Modal` ;
`aria-live` sur le statut de sauvegarde et les toasts ; `KeyboardSensor` dnd-kit
(réorganisation au clavier) ; libellés explicites sur les boutons-icônes (y compris
`ariaLabel` ajouté au `Menu` pour `CvCard`) ; `FormField` associe systématiquement
label / erreur / hint ; `aria-invalid` sur les champs.

**A11Y-001 (Moyen) — Zone de dépôt `role="button"`.** `ImportDropzone` place
`role="button"` + `tabIndex={0}` sur un `<div>` qui **contient** un vrai `<button>`
(« Choisir un fichier ») → bouton imbriqué dans un élément de rôle bouton, structure
invalide pour les lecteurs d'écran.

**A11Y-002 (Moyen) — Pas d'annonce des changements de section.** Changer de section
via la sidebar remplace tout le contenu de `<main>` sans annonce ; l'utilisateur de
lecteur d'écran n'est pas informé.

**A11Y-003 (Faible) — dnd-kit sans annonces personnalisées.** Les annonces par défaut
sont en anglais dans une interface entièrement française.

---

## 6. Dette technique

| ID | Problème | Impact | Priorité | Effort | Risque | Recommandation |
|---|---|---|---|---|---|---|
| SEC-001 | Photo non supprimée avec le CV (fichier + URL publique persistants) | Élevé (RGPD) | **P0** | S | Faible | Supprimer le fichier dans `delete_cv` |
| SEC-002 | Aucun rate limit / quota sur `/ai/*` | Élevé (coût, dispo) | **P0** | M | Faible | Limite par utilisateur en mémoire + verrou anti-concurrence |
| SEC-003 | `/api/uploads` public non authentifié | Moyen | P1 | S–M | Moyen | Décider : documenter ou servir via route authentifiée |
| DX-001 | `npm run lint` déclaré, ESLint absent | Moyen (qualité) | P1 | S | Faible | Installer `eslint` + `eslint-config-next` |
| TEST-001 | Aucun test frontend sur le domaine CV | Élevé (régressions) | P1 | M–L | Faible | Tests unitaires ciblés (voir TASK-TEST-*) |
| PERF-001 | `/ai/generate` séquentiel (~3 min) | Élevé (UX) | P1 | M | Moyen | Paralléliser via `asyncio.to_thread` |
| DOC-001 | README décrit une architecture inexistante | Moyen | P1 | S | Faible | Corriger §25/§2/§32 |
| ARCH-001 | `CvVersion` : table sans aucun code | Moyen | P2 | S ou L | Faible | Retirer **ou** implémenter |
| CODE-001 | `hydrateCv(raw: any)` — frontière API non typée | Moyen | P2 | S | Faible | Typer la réponse brute |
| CODE-002 | 4 composants de section quasi identiques | Moyen | P2 | M | Moyen | Extraire `RepeatableSection<T>` |
| UX-001 | Pas de stepper sur le parcours d'import | Moyen | P2 | M | Faible | `CvProgressStepper` |
| UX-002 | Attente IA sans progression | Moyen | P2 | S | Faible | Compteur d'étapes |
| RESP-001 | Aperçu A4 non ajusté sur mobile | Moyen | P2 | S | Faible | Zoom initial calculé |
| A11Y-001 | Dropzone : bouton imbriqué dans `role="button"` | Moyen | P2 | S | Faible | Restructurer |
| A11Y-002 | Changement de section non annoncé | Moyen | P2 | S | Faible | `aria-live` + focus |
| UI-002 | 11 breakpoints ad hoc | Faible | P3 | S | Faible | Documenter une échelle |
| UI-003 | Barre de progression dupliquée | Faible | P3 | XS | Faible | Composant `ProgressBar` |
| A11Y-003 | Annonces dnd-kit en anglais | Faible | P3 | XS | Faible | `announcements` FR |
| DX-002 | Pas de CI | Moyen | P3 | S | Faible | Workflow GitHub Actions |
| DX-003 | `--reload` non fiable, `.next` corruptible | Faible (DX) | P3 | XS | Faible | Documenter dans README |

---

## 7. Architecture cible

**L'architecture cible est l'architecture actuelle, consolidée.** Aucune migration
structurelle n'est justifiée à cette taille. Les seuls déplacements recommandés :

1. **Un module transversal côté backend** pour les préoccupations partagées qui
   n'appartiennent à aucun domaine — aujourd'hui il n'y en a pas, et le rate limiting
   (SEC-002) n'a nulle part où vivre proprement :
   ```text
   backend/app/core/rate_limit.py     # nouveau — dépendance FastAPI réutilisable
   ```

2. **Une abstraction de liste répétable côté frontend**, pour absorber CODE-002 :
   ```text
   frontend/components/cv-editor/RepeatableSection.tsx   # nouveau — générique <T>
   ```

3. **Un point unique de typage de la réponse API** pour absorber CODE-001 :
   ```text
   frontend/types/api.ts              # nouveau — formes brutes renvoyées par le backend
   ```

Rien d'autre ne bouge. Pas de dossier `features/`, pas de `shared/`, pas de couche
supplémentaire.

---

## 8. Structure de dossiers recommandée

```text
backend/app/
├── core/
│   ├── config.py
│   ├── security.py
│   └── rate_limit.py          ← NOUVEAU (SEC-002)
├── services/
│   ├── cv_service.py          ← modifié (SEC-001 : suppression photo)
│   └── ai/service.py          ← modifié (PERF-001 : parallélisation)
└── tests/
    └── test_rate_limit.py     ← NOUVEAU

frontend/
├── components/cv-editor/
│   ├── RepeatableSection.tsx  ← NOUVEAU (CODE-002)
│   └── CvProgressStepper.tsx  ← NOUVEAU (UX-001)
├── components/ui/
│   └── ProgressBar.tsx        ← NOUVEAU (UI-003)
├── types/
│   └── api.ts                 ← NOUVEAU (CODE-001)
├── utils/__tests__/           ← NOUVEAU (TEST-001)
├── hooks/__tests__/           ← NOUVEAU (TEST-001)
├── .eslintrc.json             ← NOUVEAU (DX-001)
└── styles/globals.css         ← modifié (UI-001/UI-002 : jetons + échelle documentée)
```

---

## 9. Stratégie de migration

Progressive, sans « big bang ». Trois règles :

1. **Une phase = un lot cohérent, livrable et vérifiable.** À la fin de chaque phase,
   les trois portes (pytest / tsc / build) doivent passer.
2. **Sécurité d'abord, filet ensuite, confort après.** Phase 0 corrige ce qui expose
   des données ou du budget. Phase 1 installe le filet (lint + tests) **avant** tout
   refactor, pour que les refactors de Phase 3 soient couverts.
3. **Aucun refactor sans test préalable.** CODE-002 (extraction du générique) ne doit
   être fait qu'après TASK-TEST-004.

---

## 10. Roadmap

### Phase 0 — Sécurité et coût (P0) · effort ~S+M

Corriger ce qui expose des données personnelles ou le budget IA.
`SEC-001`, `SEC-002`, `SEC-003`.

### Phase 1 — Filet de sécurité (P1) · effort ~M

Installer les garde-fous **avant** de refactorer : `DX-001` (ESLint), `TEST-001`
(tests des utilitaires critiques), `DOC-001` (README non trompeur).

### Phase 2 — Performance et fiabilité IA (P1) · effort ~M

`PERF-001` (parallélisation), `UX-002` (progression visible).

### Phase 3 — Consolidation du code (P2) · effort ~M

`CODE-001` (typage frontière), `CODE-002` (générique de section), `ARCH-001`
(décision `CvVersion`).

### Phase 4 — UX et parcours (P2) · effort ~M

`UX-001` (stepper), `UX-003` (entrée IA), `RESP-001` (aperçu mobile).

### Phase 5 — Accessibilité (P2) · effort ~S

`A11Y-001`, `A11Y-002`, `A11Y-003`.

### Phase 6 — Design system et outillage (P3) · effort ~S

`UI-001`, `UI-002`, `UI-003`, `DX-002`, `DX-003`.

---

## 11. Tâches détaillées

### Phase 0

---

#### TASK-SEC-001 — Supprimer la photo de profil avec le CV

**Priorité** P0 · **Effort** S · **Risque** Faible · **Valeur** Élevée
**Dépend de** — (aucune)

**Fichiers**
- `backend/app/services/cv_service.py`
- `backend/tests/test_cv_photo.py`

**Problème**
`delete_cv` supprime la ligne en base (cascade sur les enfants) mais laisse
`uploads/cv_photos/<uuid>.<ext>` sur le disque, toujours servi publiquement par
`/api/uploads/...`. La donnée personnelle survit à la suppression demandée.

**Action**
1. Dans `cv_service.delete_cv`, capturer `cv.photo_url` **avant** `db.delete(cv)`.
2. Après le `commit`, appeler `cv_photo_service.delete_photo(photo_url)`
   (déjà idempotente et protégée contre la traversée de répertoire).
3. Attention à l'import circulaire : `cv_photo_service` n'importe pas `cv_service`,
   l'import direct est donc sûr. Vérifier avec `python -c "import app.main"`.
4. Ajouter un test : créer un CV, téléverser une photo, relever le chemin sur disque,
   `DELETE /api/cv/{id}`, asserter que le fichier n'existe plus.

**Résultat attendu**
Supprimer un CV efface aussi sa photo du disque ; l'URL renvoie 404.

**Validation**
`pytest -q` → 82 tests verts. Vérifier manuellement que `uploads/cv_photos/`
ne se remplit plus d'orphelins.

---

#### TASK-SEC-002 — Limiter les appels IA par utilisateur

**Priorité** P0 · **Effort** M · **Risque** Faible · **Valeur** Élevée
**Dépend de** — (aucune)

**Fichiers**
- `backend/app/core/rate_limit.py` (nouveau)
- `backend/app/api/routers/ai.py`
- `backend/app/core/config.py`
- `backend/tests/test_rate_limit.py` (nouveau)
- `backend/.env.example`, `.env.example`

**Problème**
Aucune limite. `/ai/generate` = jusqu'à 4 appels amont à ~50 s contre un endpoint à
quota. Un compte peut épuiser le quota et saturer le threadpool uvicorn.

**Action**
1. Créer `core/rate_limit.py` : compteur **en mémoire** par `user_id`, fenêtre
   glissante. Pas de Redis — mono-processus en développement ; documenter en commentaire
   que le passage multi-worker exigera un store partagé.
2. Exposer une dépendance FastAPI paramétrable :
   `RateLimiter(max_calls=..., window_seconds=...)` levant
   `HTTPException(429, detail="Trop de requêtes IA. Réessayez dans quelques instants.")`.
3. Ajouter un **verrou par utilisateur** interdisant deux générations IA simultanées
   pour le même compte (une génération dure ~1 min ; en lancer 10 en parallèle est
   toujours une erreur d'usage).
4. Appliquer via `dependencies=[Depends(...)]` sur les 4 routes IA coûteuses
   (`/summary`, `/rewrite`, `/experience/improve`, `/generate`) **et** sur `/cv/import`
   (qui appelle aussi l'IA). Ne **pas** limiter `/ai/status` (gratuit).
5. Nouveaux réglages : `AI_RATE_LIMIT_MAX_CALLS` (défaut 20), `AI_RATE_LIMIT_WINDOW_SECONDS`
   (défaut 3600). Les documenter dans les deux `.env.example`.
6. Tests : sous la limite → 200 ; au-delà → 429 ; deux utilisateurs différents ne
   partagent pas leur compteur.
7. Frontend : `services/ai.ts` / `AiMicroActionButton` / `AiAssistantModal` doivent
   afficher le message du 429 comme les autres erreurs (`ApiError.message` — déjà
   le cas via le contrat uniforme, à confirmer).

**Résultat attendu**
Un utilisateur ne peut pas dépasser N appels IA par heure ni lancer deux générations
concurrentes ; le message d'erreur est explicite.

**Validation**
`pytest -q` verts, nouveaux tests inclus. Test manuel : deux clics rapides sur
« Générer » → le second est refusé proprement, sans page cassée.

---

#### TASK-SEC-003 — Trancher l'exposition publique des photos

**Priorité** P1 · **Effort** S (documenter) ou M (protéger) · **Risque** Moyen
**Dépend de** — (aucune)

**Fichiers**
- `backend/app/main.py`
- `backend/app/api/routers/cv.py` (si option B)
- `README.md`

**Problème**
`/api/uploads` est un `StaticFiles` sans authentification : toute photo est lisible
par quiconque possède l'URL. Seul `uuid4()` protège.

**Action — demander l'arbitrage produit avant d'implémenter :**
- **Option A (S)** — assumer : les photos de CV sont destinées à être partagées.
  Documenter explicitement le choix dans le README **et** dans un commentaire au
  point de montage. Ne rien changer au code.
- **Option B (M)** — protéger : remplacer le montage statique par
  `GET /api/cv/{cv_id}/photo`, gardé par `_get_owned_cv`, renvoyant une `FileResponse`.
  Impose de mettre à jour `photo_url` (stocker le nom de fichier, construire l'URL au
  rendu) et casse les `photo_url` déjà en base → migration de données nécessaire.

**Recommandation** : Option A pour l'instant (le produit sert à *diffuser* un CV),
en la documentant. Revoir si le produit stocke un jour des pièces jointes non publiques.

**Validation**
Décision écrite dans le README ; si Option B, `pytest` + test d'accès inter-utilisateur.

---

### Phase 1

---

#### TASK-DX-001 — Installer et configurer ESLint

**Priorité** P1 · **Effort** S · **Risque** Faible · **Valeur** Élevée
**Dépend de** — (aucune)

**Fichiers**
- `frontend/package.json`
- `frontend/.eslintrc.json` (nouveau)

**Problème**
`"lint": "next lint"` est déclaré mais ESLint n'est pas installé et aucune config
n'existe. Les 6 `eslint-disable-next-line` du code ne sont lus par rien.

**Action**
1. `npm install -D eslint eslint-config-next` (versions alignées sur Next 14.2.35).
2. Créer `.eslintrc.json` : `{ "extends": "next/core-web-vitals" }`.
3. Lancer `npm run lint`, **corriger uniquement les erreurs réelles**. Ne pas ajouter
   de nouveaux `eslint-disable` pour faire taire le linter : si une règle est
   inapplicable au projet, la désactiver **globalement** dans la config, avec un commentaire.
4. Vérifier que les 6 `eslint-disable` existants correspondent à des règles réellement
   actives ; retirer ceux qui sont devenus inutiles (ils deviendraient des directives mortes).

**Résultat attendu**
`npm run lint` s'exécute et sort proprement.

**Validation**
`npm run lint` → 0 erreur. `npx tsc --noEmit` et `npm run build` toujours verts.

---

#### TASK-TEST-001 — Tester `useDebouncedAutosave`

**Priorité** P1 · **Effort** M · **Risque** Faible · **Valeur** Élevée
**Dépend de** TASK-DX-001

**Fichiers**
- `frontend/hooks/__tests__/useDebouncedAutosave.test.ts` (nouveau)

**Problème**
C'est le hook le plus critique du produit (aucune perte de données) et le moins
trivial : debounce + une seule écriture en vol + mise en file + flush au démontage.
Il n'est couvert par aucun test.

**Action**
Avec `vitest` + `@testing-library/react` (`renderHook`) et les timers simulés :
1. `schedule` n'appelle pas `save` avant l'expiration du délai.
2. Deux `schedule` rapprochés → **un seul** `save`, avec la **dernière** valeur.
3. Un `schedule` pendant un `save` en cours → le second `save` n'est lancé qu'après
   résolution du premier (jamais deux en parallèle).
4. Statut : `idle` → `saving` → `saved`.
5. `save` qui rejette → statut `error`, et un `schedule` ultérieur refonctionne.
6. Démontage avec valeur en attente → `save` appelé avec `{ keepalive: true }`.

**Résultat attendu**
Le comportement anti-course est verrouillé par des tests.

**Validation**
`npm test` vert.

---

#### TASK-TEST-002 — Tester `cvImportMapping`

**Priorité** P1 · **Effort** S · **Risque** Faible · **Valeur** Élevée
**Dépend de** TASK-DX-001

**Fichiers**
- `frontend/utils/__tests__/cvImportMapping.test.ts` (nouveau)

**Problème**
C'est le point de convergence des deux parcours (import → modèle `Cv`). Une erreur
ici = perte silencieuse de données importées. Le périmètre a déjà changé une fois
(ajout de `certifications` et `projects`).

**Action**
1. Pour un `CvImportDraft` complet, vérifier que **chaque** collection est mappée :
   experiences, education, skills, languages, **certifications**, **projects**
   (régression : ces deux dernières ont été ajoutées après coup).
2. Vérifier que `buildCorePatchFromDraft` mappe tous les champs de `personal_info`
   + `professional_summary`, et convertit `""` en `null`.
3. Vérifier qu'un `client_id` unique est attribué à chaque élément.
4. Draft vide / `ai_structured: false` → collections vides, aucune exception.

**Résultat attendu**
Aucune donnée importée ne peut être perdue silencieusement.

**Validation**
`npm test` vert.

---

#### TASK-TEST-003 — Tester `apiClient`

**Priorité** P1 · **Effort** M · **Risque** Faible · **Valeur** Moyenne
**Dépend de** TASK-DX-001

**Fichiers**
- `frontend/services/__tests__/apiClient.test.ts` (nouveau)

**Problème**
Contient trois comportements non évidents nés de bugs réels : corps `{}` obligatoire
(FastAPI renvoie 422 sur corps absent), timeout par `AbortController`, détection
hors-ligne. Aucun n'est testé.

**Action**
Avec un `fetch` simulé :
1. `post()` sans données envoie bien `"{}"` (**régression** : bug 422 corrigé).
2. `uploadFile` n'envoie **pas** d'en-tête `Content-Type` (la boundary multipart doit
   être posée par le navigateur).
3. Réponse non-OK → `ApiError` portant le bon `status` et le bon `message`.
4. `navigator.onLine === false` → `ApiError` « hors connexion » **sans** appel réseau.
5. Abandon sur délai → message « La requête a expiré ».

**Validation**
`npm test` vert.

---

#### TASK-TEST-004 — Tester une section répétable (contrat avant refactor)

**Priorité** P1 · **Effort** M · **Risque** Faible · **Valeur** Élevée
**Dépend de** TASK-DX-001
**Bloque** TASK-CODE-002

**Fichiers**
- `frontend/components/cv-editor/sections/__tests__/ExperiencesSection.test.tsx` (nouveau)

**Problème**
`CODE-002` propose d'extraire un générique à partir de 4 composants. Refactorer sans
test de contrat, c'est refactorer à l'aveugle.

**Action**
Rendre `ExperiencesSection` dans un `CvEditorProvider` simulé et vérifier :
ajout (liste +1), suppression (−1), duplication (+1 avec un `client_id` **différent**),
état vide affiché quand la liste est vide, modification d'un champ propagée au contexte.

**Résultat attendu**
Un contrat exécutable, réutilisable tel quel pour valider le générique de TASK-CODE-002.

**Validation**
`npm test` vert.

---

#### TASK-DOC-001 — Corriger le README

**Priorité** P1 · **Effort** S · **Risque** Faible · **Valeur** Moyenne
**Dépend de** — (aucune)

**Fichiers**
- `README.md`

**Problème**
1 739 lignes décrivant une architecture inexistante : §25 documente `flask_app/` +
`fastapi_app/` (le backend est un seul paquet `app/`, FastAPI seul) ; §2 pose comme
contrainte l'absence de sélection de template, **décision révisée** ; §32 liste des
routes qui ne correspondent pas aux routes réelles.

**Action**
1. §25 : remplacer l'arborescence par la structure réelle (cf. §2 du présent plan).
2. §2 : remplacer la contrainte par la décision retenue — design par défaut généré,
   panneau de style optionnel (variantes + couleur/police/densité), **pas** de galerie
   de templates nommés. Mentionner que c'est une révision assumée.
3. §32 : remplacer par la liste réelle des routes (`/api/openapi.json` fait foi).
4. §26 : corriger les versions (Node, Python **3.9**, PostgreSQL 18) et la commande
   de lancement réelle (`uvicorn app.main:app --reload --port 8000`).
5. Ajouter une note DX (cf. DX-003) : ne pas lancer `npm run build` pendant que
   `next dev` tourne (corrompt `.next/`) ; redémarrer uvicorn après ajout d'un module.
6. Marquer clairement les sections encore prospectives (design engine, matching,
   export DOCX) comme **non implémentées**.

**Résultat attendu**
Le README ne contredit plus le code.

**Validation**
Relecture : toute affirmation d'architecture est vérifiable dans le dépôt.

---

### Phase 2

---

#### TASK-PERF-001 — Paralléliser `/ai/generate`

**Priorité** P1 · **Effort** M · **Risque** Moyen · **Valeur** Élevée
**Dépend de** TASK-SEC-002 (limiter avant d'accélérer)

**Fichiers**
- `backend/app/services/ai/service.py`
- `backend/app/api/routers/ai.py`
- `backend/tests/test_ai.py`

**Problème**
`generate_suggestions` enchaîne `generate_summary` puis jusqu'à 3
`improve_experience` **en série**. À ~50 s l'appel, ~3 min 20 s au total.

**Action**
1. Rendre `generate_suggestions` `async` et lancer les appels indépendants en
   parallèle via `asyncio.gather` + `asyncio.to_thread` (le SDK OpenAI est synchrone ;
   `to_thread` évite de bloquer la boucle d'événements).
2. Passer la route `/ai/generate` en `async def`.
3. **Tolérance aux échecs partiels** : `return_exceptions=True`. Si une suggestion
   d'expérience échoue, retourner les autres plutôt que de tout perdre ; ne lever
   `AIServiceUnavailableError` que si **toutes** échouent.
4. Conserver `MAX_EXPERIENCES_PER_GENERATE = 3` : la parallélisation ne doit pas
   servir à multiplier les appels amont.
5. Tests : le client simulé doit vérifier que les suggestions restent correctement
   associées à leur `target` (`experience:<order_index>`) malgré l'exécution concurrente,
   **et** qu'un échec partiel renvoie quand même les suggestions réussies.

**Résultat attendu**
Durée ≈ celle de l'appel le plus long (~50-60 s) au lieu de la somme.

**Validation**
`pytest -q` verts. Mesure manuelle sur un CV à 3 expériences : nettement sous 90 s.

---

#### TASK-UX-002 — Rendre l'attente IA lisible

**Priorité** P2 · **Effort** S · **Risque** Faible · **Valeur** Moyenne
**Dépend de** TASK-PERF-001

**Fichiers**
- `frontend/components/cv-editor/AiAssistantModal.tsx` + `.module.css`

**Problème**
~50-60 s d'attente avec un simple spinner et une phrase statique : l'utilisateur
peut croire à un plantage.

**Action**
1. Remplacer la phrase statique par une progression indicative par étapes
   (« Analyse du profil… » → « Rédaction du résumé… » → « Amélioration des
   expériences… »), avec un minuteur écoulé.
2. **Ne pas simuler une progression numérique** : le backend ne renvoie pas
   d'avancement réel. Rester qualitatif et honnête.
3. Neutraliser le bouton pendant l'exécution (déjà fait via `isLoading`) et empêcher
   la fermeture accidentelle par clic sur le fond pendant la génération.
4. `aria-live="polite"` sur la zone de statut.

**Validation**
`npx tsc --noEmit` + `npm run build` verts ; vérification manuelle sur un vrai appel.

---

### Phase 3

---

#### TASK-CODE-001 — Typer la frontière API

**Priorité** P2 · **Effort** S · **Risque** Faible · **Valeur** Moyenne
**Dépend de** TASK-TEST-003

**Fichiers**
- `frontend/types/api.ts` (nouveau)
- `frontend/services/cv.ts`

**Problème**
`hydrateCv(raw: any)` est le seul `any` du code source. Un renommage de champ côté
backend compile sans erreur et casse au runtime.

**Action**
1. Créer `types/api.ts` avec les formes **brutes** renvoyées par le backend :
   `ApiCv`, `ApiCvCustomSection`, etc. — identiques aux types du domaine mais **sans**
   `client_id` (ajouté côté client).
2. Définir `Cv` comme la forme hydratée et exprimer la relation par des types utilitaires
   plutôt que par duplication.
3. Changer la signature en `hydrateCv(raw: ApiCv): Cv` et supprimer les deux
   `eslint-disable @typescript-eslint/no-explicit-any`.
4. Ne **pas** introduire de validation runtime (zod) : hors périmètre, coût
   disproportionné ici.

**Résultat attendu**
Zéro `any` dans le code source frontend.

**Validation**
`npx tsc --noEmit` vert ; `grep -rn ": any" app components services context hooks utils types` → aucun résultat.

---

#### TASK-CODE-002 — Extraire un composant `RepeatableSection`

**Priorité** P2 · **Effort** M · **Risque** Moyen · **Valeur** Moyenne
**Dépend de** TASK-TEST-004 (**obligatoire** — ne pas refactorer sans le contrat)

**Fichiers**
- `frontend/components/cv-editor/RepeatableSection.tsx` (nouveau)
- `ExperiencesSection.tsx`, `EducationSection.tsx`, `CertificationsSection.tsx`,
  `ProjectsSection.tsx`

**Problème**
4 composants (~283 lignes) répètent la même logique add / commit / duplicate / remove
+ `SortableList` + `RepeatableItemCard`.

**Action**
1. Créer `RepeatableSection<T extends { client_id: string }>` prenant :
   `items`, `onChange`, `title`, `description`, `addLabel`, `emptyTitle`,
   `emptyDescription`, `createItem: () => T`, `getItemTitle: (item: T) => string`,
   `renderForm: (item: T, onCommit: (item: T) => void) => ReactNode`.
2. Y déplacer add / commit / duplicate (via `duplicateWithNewId`) / remove / réorganisation.
3. Réécrire les 4 sections comme de fines configurations.
4. **Ne pas** y intégrer `SkillsSection` / `LanguagesSection` : elles utilisent un
   rendu en ligne (`*ItemRow`) et non `RepeatableItemCard`. Les forcer dans
   l'abstraction la rendrait paramétrique à l'excès. Les laisser telles quelles.
5. Ne pas toucher `CustomSectionsSection` (listes imbriquées, cas distinct).

**Résultat attendu**
~283 lignes → ~120, comportement inchangé.

**Validation**
Les tests de TASK-TEST-004 passent **sans modification** — c'est le critère décisif.
`npx tsc --noEmit` + `npm run build` verts.

---

#### TASK-ARCH-001 — Trancher le sort de `CvVersion`

**Priorité** P2 · **Effort** S (retirer) ou L (implémenter) · **Risque** Faible
**Dépend de** — (aucune)

**Fichiers**
- `backend/app/models/cv_version.py`, `backend/app/models/__init__.py`,
  `backend/app/models/cv.py` (relation `versions`)
- `backend/migrations/versions/` (nouvelle migration si retrait)

**Problème**
Le modèle et la table `cv_versions` existent ; aucun endpoint, service ou schéma ne
les utilise. Fonctionnalité planifiée puis non livrée.

**Action — demander l'arbitrage produit :**
- **Option A — Retirer (S, recommandé).** Supprimer le modèle, la relation `versions`
  sur `Cv`, l'export dans `__init__.py`, et créer une migration `0003` qui
  `drop_table("cv_versions")`. Le code redevient le reflet exact des capacités réelles.
  L'historique de versions pourra être réintroduit proprement le jour où il est décidé.
- **Option B — Implémenter (L).** Service + schémas + 3 routes
  (`GET/POST /cv/{id}/versions`, `POST /cv/{id}/versions/{vid}/restore`) + panneau UI +
  tests. À ne faire que si le besoin est confirmé.

**Recommandation** : Option A. Une table morte coûte plus qu'elle ne rapporte, et la
fonctionnalité n'apparaît dans aucun critère d'acceptation.

**Validation**
`pytest -q` verts ; `alembic upgrade head` puis `alembic downgrade -1` fonctionnent
tous les deux (migration symétrique, conforme aux migrations existantes).

---

### Phase 4

---

#### TASK-UX-001 — Indicateur de progression du parcours d'import

**Priorité** P2 · **Effort** M · **Risque** Faible · **Valeur** Moyenne
**Dépend de** — (aucune)

**Fichiers**
- `frontend/components/cv-editor/CvProgressStepper.tsx` + `.module.css` (nouveaux)
- `frontend/app/cv/import/page.tsx`

**Problème**
Dépôt → Analyse (~55 s) → Récapitulatif → Éditeur → Aperçu, sans jamais indiquer où
l'on en est.

**Action**
1. Créer un `CvProgressStepper` présentational : `steps: {label}[]` + `currentIndex`.
   Marquage `aria-current="step"`, `<ol>` sémantique.
2. L'utiliser sur `/cv/import` avec : `1. Import → 2. Vérification → 3. Aperçu`.
3. Responsive : sous 640 px, réduire à « Étape 2 sur 3 — Vérification » plutôt que
   de comprimer les libellés.
4. **Ne pas** l'ajouter dans l'éditeur : la navigation y est libre (sidebar), pas
   linéaire ; un stepper y serait mensonger.

**Validation**
`npm run build` vert ; vérification visuelle desktop + 390 px.

---

#### TASK-UX-003 — Repositionner l'entrée « Générer avec l'IA » du dashboard

**Priorité** P2 · **Effort** S · **Risque** Faible · **Valeur** Moyenne
**Dépend de** — (aucune)

**Fichiers**
- `frontend/app/dashboard/page.tsx`

**Problème**
`handleGenerateWithAi` crée un CV **vide** puis ouvre l'assistant. La règle
anti-hallucination interdisant d'inventer, l'IA n'a aucune matière : le résultat est
nécessairement décevant, sur le CTA le plus visible.

**Action**
1. Depuis le dashboard, envoyer vers l'éditeur **sans** ouvrir l'assistant, avec une
   invite à compléter d'abord les informations de base.
2. Conserver l'assistant accessible depuis la barre d'action de l'éditeur (contexte
   où le CV a du contenu) — comportement actuel, à ne pas changer.
3. Alternative si le CTA doit rester : ouvrir l'assistant mais afficher d'emblée les
   `flags` de complétude (« Aucune expérience renseignée ») avant de proposer
   « Générer ».

**Validation**
`npm run build` vert ; parcours manuel : le CTA ne mène plus à une génération vide.

---

#### TASK-RESP-001 — Ajuster l'aperçu A4 sur mobile

**Priorité** P2 · **Effort** S · **Risque** Faible · **Valeur** Moyenne
**Dépend de** — (aucune)

**Fichiers**
- `frontend/components/cv-preview/PreviewPane.tsx`

**Problème**
`CvDocument` fait `210mm` (~794 px) ; le zoom par défaut de `0.75` donne ~595 px,
toujours supérieur à un écran de 390 px → scroll horizontal permanent.

**Action**
1. Au montage et au redimensionnement, calculer un zoom initial =
   `min(0.75, largeurViewport / largeurPagePx)` avec une petite marge.
2. Conserver les commandes +/− et les bornes `ZOOM_MIN`/`ZOOM_MAX` manuelles.
3. Ne recalculer automatiquement que tant que l'utilisateur n'a pas réglé le zoom
   lui-même (ne pas écraser son choix au redimensionnement).

**Validation**
À 390 px, l'aperçu tient en largeur sans scroll horizontal ; à 1440 px, comportement inchangé.

---

### Phase 5

---

#### TASK-A11Y-001 — Corriger la sémantique de la zone de dépôt

**Priorité** P2 · **Effort** S · **Risque** Faible · **Valeur** Moyenne
**Dépend de** — (aucune)

**Fichiers**
- `frontend/components/cv-import/ImportDropzone.tsx` + `.module.css`

**Problème**
Un `<div role="button" tabIndex={0}>` **contient** un `<button>` réel : bouton
imbriqué dans un élément de rôle bouton — structure invalide pour les lecteurs d'écran.

**Action**
1. Retirer `role="button"` et `tabIndex={0}` du `<div>` ; le garder comme simple
   cible de dépôt (`onDragOver`/`onDrop`) avec `aria-hidden` sur l'illustration.
2. Laisser le `<button>` « Choisir un fichier » comme **unique** élément focalisable,
   correctement libellé.
3. Retirer le gestionnaire `onClick` du `<div>` **ou** le conserver uniquement comme
   confort souris (le clavier passe alors par le bouton).
4. Décrire la zone via `aria-describedby` pointant sur le texte des formats acceptés.

**Validation**
Parcours clavier : `Tab` atteint un seul contrôle, l'active à `Entrée`/`Espace`.
`npm run lint` (post TASK-DX-001) sans avertissement jsx-a11y.

---

#### TASK-A11Y-002 — Annoncer les changements de section

**Priorité** P2 · **Effort** S · **Risque** Faible · **Valeur** Moyenne
**Dépend de** — (aucune)

**Fichiers**
- `frontend/components/cv-editor/CvEditorShell.tsx` + `.module.css`

**Problème**
Le changement de section remplace tout `<main>` sans annonce ni déplacement du focus.

**Action**
1. Ajouter un `<h1>`/`<h2>` visuellement masqué (classe `.srOnly`) reflétant la
   section active dans `<main>`.
2. Déplacer le focus sur ce titre (`tabIndex={-1}` + `.focus()`) après changement
   **déclenché par l'utilisateur** — pas au montage initial.
3. Ajouter la classe utilitaire `.srOnly` dans `globals.css` (elle n'existe pas encore).

**Validation**
Lecteur d'écran (ou inspection du DOM) : la nouvelle section est annoncée.

---

#### TASK-A11Y-003 — Franciser les annonces dnd-kit

**Priorité** P3 · **Effort** XS · **Risque** Faible · **Valeur** Faible
**Dépend de** — (aucune)

**Fichiers**
- `frontend/components/cv-editor/dnd/SortableList.tsx`

**Action**
Passer `accessibility={{ announcements: {...} }}` au `DndContext` avec des messages
français (`onDragStart`, `onDragOver`, `onDragEnd`, `onDragCancel`), cohérents avec
le reste de l'interface.

**Validation**
`npm run build` vert ; réorganisation au clavier toujours fonctionnelle.

---

### Phase 6

---

#### TASK-UI-001 — Promouvoir les couleurs résiduelles en jetons

**Priorité** P3 · **Effort** XS · **Risque** Faible · **Valeur** Faible
**Dépend de** — (aucune)

**Fichiers**
- `frontend/styles/globals.css`
- `PasswordStrength.module.css`, `PricingSection.module.css`, `Logo.module.css`

**Action**
1. Ajouter `--color-warning` (`#c9971f`) et `--color-warning-text` (`#966400`) dans
   `:root`, **en conservant le commentaire sur le ratio de contraste WCAG mesuré**
   (information précieuse, à ne pas perdre).
2. Remplacer les usages dans `PasswordStrength.module.css` et le `#fff` de
   `PricingSection.module.css` (→ `--color-accent-on`).
3. **Ne pas** toucher `CvDocument.module.css` : le document imprimé doit rester
   littéralement blanc/noir, indépendamment de tout thème. Ajouter un commentaire
   l'expliquant, pour éviter une « correction » ultérieure.

**Validation**
Aucune régression visuelle ; contraste inchangé.

---

#### TASK-UI-002 — Documenter une échelle de breakpoints

**Priorité** P3 · **Effort** S · **Risque** Faible · **Valeur** Faible
**Dépend de** — (aucune)

**Fichiers**
- `frontend/styles/globals.css` (commentaire de référence)
- modules utilisant une valeur isolée (`700`, `440`, `420`, `340`, `1024`)

**Problème**
11 valeurs distinctes ; `640` (×16), `900` (×6), `560` (×5), `480` (×5) sont des
conventions de fait, le reste est du réglage ponctuel.

**Action**
1. Documenter l'échelle en tête de `globals.css` : `480 / 640 / 900 / 1280`
   (les custom properties CSS ne fonctionnant pas dans les `@media`, un commentaire
   de référence est la bonne solution ici — ne pas introduire de préprocesseur pour ça).
2. Rapprocher les valeurs isolées du palier le plus proche **en vérifiant visuellement**
   chaque composant. Ne pas faire de remplacement aveugle.
3. Laisser `560` et `720` si un composant en a un besoin justifié, avec un commentaire.

**Validation**
Inspection visuelle à 390 / 480 / 640 / 900 / 1280 px : aucune régression.

---

#### TASK-UI-003 — Extraire un composant `ProgressBar`

**Priorité** P3 · **Effort** XS · **Risque** Faible · **Valeur** Faible
**Dépend de** — (aucune)

**Fichiers**
- `frontend/components/ui/ProgressBar.tsx` + `.module.css` (nouveaux)
- `components/dashboard/CvCard.tsx`, `components/cv-editor/CompletenessWidget.tsx`

**Action**
Créer `ProgressBar` (`value: number`, `label?: string`) avec les attributs ARIA
(`role="progressbar"`, `aria-valuenow/min/max`) — actuellement absents des deux
implémentations — puis l'utiliser dans les deux composants.

**Validation**
`npm run build` vert ; rendu identique.

---

#### TASK-DX-002 — Ajouter une CI

**Priorité** P3 · **Effort** S · **Risque** Faible · **Valeur** Moyenne
**Dépend de** TASK-DX-001

**Fichiers**
- `.github/workflows/ci.yml` (nouveau)

**Action**
1. Job backend : Python 3.9, `pip install -r requirements.txt`, `pytest -q`
   (les tests tournent sur SQLite en mémoire — **aucun service Postgres requis**).
2. Job frontend : Node, `npm ci`, `npm run lint`, `npx tsc --noEmit`, `npm test`, `npm run build`.
3. Déclencheurs : `push` et `pull_request`.
4. **Ne jamais** exposer `AI_API_KEY` en CI : les tests IA utilisent un client simulé
   et ne doivent atteindre aucun réseau.

**Validation**
Le workflow passe au vert sur une branche de test.

---

## 12. Quick wins

Faibles risque et effort, valeur immédiate. Peuvent être groupés en un seul lot :

| Tâche | Effort | Pourquoi c'est un quick win |
|---|---|---|
| TASK-SEC-001 | S | Quelques lignes ; supprime un défaut RGPD réel |
| TASK-DX-001 | S | Installation + 3 lignes de config ; débloque toute la qualité statique |
| TASK-DOC-001 | S | Édition de texte seule ; supprime un piège majeur pour la suite |
| TASK-A11Y-003 | XS | Objet de configuration ; corrige une incohérence de langue |
| TASK-UI-003 | XS | Extraction mécanique ; ajoute les ARIA manquants au passage |
| TASK-UI-001 | XS | Deux jetons ; aucune régression visuelle |

## 13. Refactors structurants

À traiter avec méthode, tests d'abord :

| Tâche | Effort | Pourquoi c'est structurant |
|---|---|---|
| TASK-SEC-002 | M | Nouveau module transversal + dépendance sur 5 routes |
| TASK-PERF-001 | M | Change le modèle d'exécution (sync → async/gather) du service IA |
| TASK-CODE-002 | M | Réécrit 4 composants derrière une abstraction générique |
| TASK-CODE-001 | S | Touche la frontière de typage de tout le domaine CV |
| TASK-ARCH-001 (option B) | L | Nouvelle fonctionnalité complète, pas un refactor |

---

## 14. Risques

| Risque | Probabilité | Impact | Atténuation |
|---|---|---|---|
| **TASK-PERF-001** : `asyncio.gather` change l'ordre des suggestions | Moyenne | Élevé (mauvaise suggestion appliquée à la mauvaise expérience) | Associer par `target` explicite, jamais par ordre d'arrivée ; test dédié |
| **TASK-CODE-002** : régression silencieuse sur une des 4 sections | Moyenne | Moyen | TASK-TEST-004 **obligatoire** en amont ; les tests doivent passer sans modification |
| **TASK-SEC-002** : limite trop basse gênant l'usage normal | Moyenne | Moyen | Défauts généreux (20/h), configurables par variable d'environnement |
| **TASK-ARCH-001 option A** : suppression d'une table qu'on voudra plus tard | Faible | Faible | Migration symétrique (`downgrade` recrée la table) ; modèle récupérable via l'historique |
| **TASK-SEC-003 option B** : casse les `photo_url` déjà en base | Élevée | Élevé | Raison principale de recommander l'option A ; si B, prévoir une migration de données |
| **Rate limiting en mémoire** inopérant en multi-worker | Certaine (si déploiement multi-worker) | Moyen | Documenté explicitement dans le code ; store partagé à prévoir au déploiement |
| **Régression de l'autosave** pendant les refactors | Faible | Élevé (perte de données) | TASK-TEST-001 en amont ; ne pas toucher `useDebouncedAutosave` sans lui |

---

## 15. Stratégie de validation

Après **chaque** tâche :

```bash
# Backend
cd backend && venv/Scripts/python.exe -m pytest -q

# Frontend
cd frontend && npx tsc --noEmit && npm run lint && npm test

# Build complet (⚠ arrêter next dev avant : lancer les deux corrompt .next/)
cd frontend && npm run build
```

Vérifications manuelles en fin de phase (les serveurs tournent déjà :
backend `:8000`, frontend `:3000`) :

1. Connexion → redirection vers `/dashboard`.
2. Créer un CV, remplir les informations personnelles, vérifier que l'aperçu se met à jour.
3. Rafraîchir en cours de saisie → les données sont conservées (autosave).
4. Réorganiser une expérience à la souris **et** au clavier.
5. Importer un DOCX réel → vérifier que **toutes** les collections détectées arrivent
   dans l'éditeur (y compris certifications et projets).
6. Lancer une action IA → vérifier les états chargement / succès / erreur.
7. Passer à 390 px : formulaire utilisable, aucun débordement horizontal.
8. Aperçu final → Confirmer → statut « Terminé » sur la carte du dashboard.

---

## 16. Definition of Done

### Par tâche
- [ ] Les trois portes passent : `pytest -q`, `npx tsc --noEmit`, `npm run build`.
- [ ] `npm run lint` passe (à partir de TASK-DX-001).
- [ ] Aucun `any` ni `@ts-ignore` ajouté sans justification écrite en commentaire.
- [ ] Aucune duplication significative introduite.
- [ ] Les messages destinés à l'utilisateur sont en français, cohérents avec l'existant.
- [ ] Les commentaires expliquent le *pourquoi*, pas le *quoi* (convention du dépôt).

### Par phase

**Phase 0** — Supprimer un CV supprime sa photo (testé) ; les endpoints IA renvoient
429 au-delà de la limite (testé) ; la décision sur `/api/uploads` est écrite.

**Phase 1** — `npm run lint` opérationnel ; `useDebouncedAutosave`, `cvImportMapping`,
`apiClient` et une section répétable sont couverts ; le README ne contredit plus le code.

**Phase 2** — `/ai/generate` sur 3 expériences termine sous 90 s ; un échec partiel
renvoie les suggestions réussies ; l'attente est lisible pour l'utilisateur.

**Phase 3** — Zéro `any` dans le code source frontend ; les 4 sections passent par le
générique et les tests de TASK-TEST-004 passent **sans modification** ; le sort de
`CvVersion` est tranché et appliqué.

**Phase 4** — Le parcours d'import affiche sa progression ; l'aperçu tient à 390 px ;
le CTA IA ne mène plus à une génération vide.

**Phase 5** — Parcours clavier complet sur l'import et l'éditeur ; changements de
section annoncés ; annonces dnd-kit en français.

**Phase 6** — Aucune couleur en dur hors document imprimé (justifiée par commentaire) ;
échelle de breakpoints documentée et appliquée ; CI verte sur push et pull request.

---

## Annexe — Mesures de référence (2026-08-14)

| Métrique | Valeur |
|---|---|
| Tests backend | 81 passed |
| Tests frontend | 3 passed (1 fichier) |
| Erreurs TypeScript | 0 |
| Build production | ✓ 7 routes |
| Lignes source frontend | ~7 428 (`.ts`/`.tsx`, hors tests) |
| Lignes source backend | ~3 370 (`.py`, hors tests) |
| Plus gros fichier frontend | `types/cv.ts` — 281 lignes |
| Plus gros fichier backend | `services/cv_service.py` — 239 lignes |
| First Load JS (éditeur) | 137 kB |
| Latence IA mesurée | ~48 s (résumé), ~55 s (import + structuration) |
| Migration Alembic | `0002` (à jour) |
| Tables en base | 11 + `alembic_version` |
| Dépendances runtime frontend ajoutées | 3 (`@dnd-kit/core`, `/sortable`, `/utilities`) |
| Dépendances backend ajoutées | 4 (`openai`, `pypdf`, `python-docx`, `python-multipart`) |
