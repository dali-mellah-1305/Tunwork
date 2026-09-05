# Plan — Étape « Choisir le modèle de CV » (bibliothèque de gabarits)

Statut : **plan à valider, implémentation à venir**
Date d'analyse : 2026-09-01

Objectif : ajouter une étape obligatoire de **sélection d'un modèle de CV** dans le parcours de
création manuelle, adossée à une bibliothèque de 9 modèles répartis en 3 familles (Exécutif,
Canadien ATS, Europass), avec étude comparative, recommandation automatique, aperçu réel et
persistance du choix jusqu'à l'export PDF.

---

## 1. Architecture identifiée (existant)

Tous les points ci-dessous ont été **vérifiés dans le code**, pas supposés.

| Élément | Réalité du projet |
|---|---|
| Backend | FastAPI, Python 3.9, routeurs dans `backend/app/api/routers/`, enregistrés dans `routers/__init__.py` puis `app/main.py` sous `settings.API_PREFIX` (`/api`) |
| Base de données | **MongoDB via PyMongo synchrone** — pas d'ORM, pas d'Alembic (`backend/migrations/` supprimé lors de la migration PostgreSQL → MongoDB) |
| Modèle CV | `app/models_mongo/cv.py` — un **document unique** `Cv` avec les sections répétables **imbriquées** (`experiences`, `education_entries`, `skills`, `languages`, `certifications`, `projects`, `custom_sections`), remplacées en bloc à chaque sauvegarde |
| Entité « candidat » | **Elle n'existe pas.** Le CV *est* le porteur des informations du candidat (`first_name`, `last_name`, `email`, `photo_url`, …). Il n'y a pas de table `candidates` à relier |
| Champs déjà exploitables | `language` (`fr` par défaut), `country_profile` (`FR/DE/TN/UK/US/CA/INT`), `target_experience_level` (`etudiant/junior/confirme/senior/manager`), `years_experience`, `photo_url`, `design_settings`, `sections_order`, `hidden_sections` |
| Wizard de création | `frontend/components/cv-editor/wizardSteps.ts` — **10 étapes** : `personal → summary → experiences → education → skills → languages → certifications → projects → custom → review`. Aucune étape « modèle » |
| Orchestration du wizard | `CvEditorShell.tsx` — `renderSection()` (switch sur la clé d'étape), `handleNext()` qui appelle `flushPending()` avant d'avancer, `furthestStepIndex`, paramètre d'URL `?section=` |
| Stepper | `CvWizardStepper.tsx` — rail vertical desktop + « Étape X sur Y » et `<select>` mobile. **Entièrement dérivé de `WIZARD_STEPS`** : ajouter une étape suffit |
| Rendu du CV | **Un seul** composant : `frontend/components/cv-preview/CvDocument.tsx`. Il rend `PreviewHeader` puis `cv.sections_order.filter(non masquée).map(renderSection)`. Flux **une colonne**, aucune notion de gabarit |
| Sections de rendu | `components/cv-preview/sections/Preview*.tsx` — 8 composants autonomes (Summary, Experiences, Education, Skills, Languages, Certifications, Projects, CustomSections) |
| Export PDF / PNG / JPEG | `backend/app/services/cv_export_service.py` — **Playwright** (Chromium headless) charge `FRONTEND_BASE_URL/cv/{id}/print` (`frontend/app/cv/[id]/print/page.tsx`), qui rend **le même `CvDocument`**. Aucun template HTML backend |
| Export DOCX | `_build_docx()` via python-docx — mise en forme générique, **ne reprend ni les couleurs ni la mise en page** du design |
| Ajustement une page | `useFitToOnePage.ts` réduit espacements/polices/`zoom` pour tenir sur une page A4. S'applique aussi aux exports image/PDF |
| Panneau Design | `components/cv-editor/design/DesignPanel.tsx` + `backend/app/services/cv_style_catalog.py` — catalogue **statique Python servi par l'API** (`GET /api/cv/{id}/style/catalog`) : palettes, polices, mises en page, interrupteurs visuels, densité, préréglages d'ordre de sections |
| Écriture du design | `PATCH /api/cv/{id}/style` (`api/routers/cv_improve.py:124`) — **fusion partielle** de `design_settings` + versionnement via `cv_version_service` (donc annulable) |
| Frontend | Next.js 14 App Router, TypeScript, **CSS Modules** (pas de Tailwind), primitives dans `components/ui/` (`Button`, `Modal`, `Tabs`, `Select`, `Checkbox`, `Alert`, `Spinner`…), tokens dans `styles/globals.css` |
| `frontend/public/` | **Vide** — aucune image de preview n'existe dans le projet |
| Tests backend | pytest + **mongomock** (base en mémoire), `backend/tests/conftest.py` |
| Tests frontend | vitest + @testing-library, fichiers `*.test.ts(x)` à côté du code |
| Vérifications | `pytest`, `npx tsc --noEmit`, `npm run lint`, `npm run test`, `npm run build` |

### 1.1 Écart critique : `design_settings.layout` est une promesse non tenue

`DesignSettings` (`backend/app/schemas/cv.py`) déclare et valide :

- `layout: "single" | "two_column" | "sidebar" | "header_band"`
- `columns: 1 | 2` (synchronisé automatiquement avec `layout` par `_sync_columns`)
- 7 interrupteurs `show_photo`, `show_contact_icons`, `show_skill_bars`, `show_section_dividers`,
  `show_timeline`, `show_page_numbers`, `show_watermark`

Le `DesignPanel` les propose (`DesignPanel.tsx:303`, vignettes SVG `LayoutThumb`), le backend les
stocke… mais **`CvDocument` ne lit aucun d'eux**. Les seules variables réellement appliquées sont :

```tsx
"--cv-primary-color": cv.design_settings.primary_color
"--cv-font-size-scale": cv.design_settings.font_size
"--cv-density-gap":    cv.design_settings.density
```

**Conséquence** : le rendu multi-colonnes / sidebar / bandeau **n'existe pas** et doit être
construit. Cette fonctionnalité est l'occasion d'honorer ces réglages plutôt que d'en ajouter
une couche parallèle.

### 1.2 Décision produit explicitement contredite

Docstring de `DesignSettings` (`backend/app/schemas/cv.py`) :

> « Le produit ne propose **jamais** de galerie de gabarits : le design est généré puis ajusté
> réglage par réglage. Ces champs sont donc les **seuls** leviers de mise en forme existants. »

La spécification demandée inverse cette décision. Il faut la **réécrire explicitement** dans le
docstring (avec la nouvelle règle : le modèle pose une base, les réglages fins restent
disponibles), et non la contourner en silence — sinon le prochain lecteur du code appliquera une
règle abrogée.

### 1.3 Conséquences pour ce travail

1. **Il n'y a aucun système de gabarit à étendre** — il faut l'introduire. Mais il n'y a pas non
   plus de modèle existant à recréer ou à rattacher à une famille : la question du §Prompt-4
   (« ne recrée pas les modèles existants ») se résout par « il n'y en a aucun ».
2. **L'export PDF suit automatiquement le renderer frontend.** Brancher le choix de modèle sur
   `CvDocument` suffit : aucun moteur de rendu backend à écrire, aucune duplication HTML/CSS.
   La vérification « le PDF n'utilise pas un modèle par défaut codé en dur » est structurellement
   satisfaite.
3. **Pas de migration de schéma au sens SQL.** MongoDB étant sans schéma, ajouter `template_id`
   est rétrocompatible **si et seulement si** la lecture applique un défaut
   (`document.get("template_id", DEFAULT_TEMPLATE_ID)`) — même pattern que `role` dans
   `plan_admin.md`. Aucun script bloquant.
4. **Aucune image de preview disponible.** Les vignettes seront des **SVG inline** générés depuis
   les métadonnées du modèle (même approche que `LayoutThumb`), ce qui supprime le problème de
   « preview inexistante » : elle est toujours calculable.
5. Le `country_profile` existant fournit **déjà** la donnée « marché cible » nécessaire à la
   recommandation automatique. Rien à ajouter côté données pour cela.

---

## 2. Décisions d'architecture

| # | Décision | Justification |
|---|---|---|
| D1 | Le `template_id` est porté par le **CV**, pas par un candidat | Il n'existe pas d'entité candidat ; un même utilisateur peut avoir plusieurs CV ciblant des marchés différents (Canada ATS et Tunisie exécutif), le modèle doit donc varier par CV |
| D2 | **Registry Python** (`cv_template_catalog.py`) source de vérité **+ collection Mongo `cv_template_overrides`** | Chaque modèle pointe un composant React : il doit être versionné avec le code. Les champs éditables par l'admin (`active`, `display_order`, `name`, `description`) vivent en base pour ne pas exiger un déploiement. Suit la convention établie par `cv_style_catalog.py` |
| D3 | **3 composants de layout**, 9 modèles | Les 3 variantes d'une famille diffèrent par leurs couleurs, densité et options visuelles — pas par leur structure. 9 layouts A4 distincts seraient 9 fois la charge de maintenance pour un gain marginal |
| D4 | Le modèle **applique un preset** de `design_settings`, il ne verrouille pas | Le `DesignPanel` est une fonctionnalité existante qu'on ne supprime pas (contrainte §Prompt-23). Le modèle donne une base cohérente, l'utilisateur affine ensuite |
| D5 | Les contraintes **dures** de famille sont imposées par le **renderer**, pas par les réglages | Un modèle ATS ne doit *jamais* afficher de photo, même si `show_photo=true` traîne dans `design_settings`. Le renderer est le seul endroit où cette garantie tient ; la photo reste en base (contrainte §Prompt-12) |
| D6 | Un **seul point de dispatch** `TEMPLATE_LAYOUTS[renderer]` dans toute l'application | Évite les `if template === …` dispersés (contrainte §Prompt-23) |
| D7 | Les 8 composants `Preview*` sont **réutilisés tels quels** par les 3 layouts | Aucune duplication du rendu de section ; un correctif de format de date profite aux 9 modèles |
| D8 | Aucune dépendance npm/pip nouvelle | CSS Modules + SVG inline suffisent ; cohérent avec le reste du projet |

---

## 3. Modèle de données

### 3.1 Champ ajouté

`backend/app/models_mongo/cv.py` — classe `Cv` :

```python
template_id: str = DEFAULT_TEMPLATE_ID   # "executive_classic"
```

et dans `Cv.from_document()`, le champ est repris depuis `flat` avec un défaut appliqué :

```python
flat.setdefault("template_id", DEFAULT_TEMPLATE_ID)
```

→ **tout CV existant devient valide sans aucune écriture en base.** Le champ apparaît en base au
premier enregistrement suivant.

### 3.2 Propagation

| Fichier | Modification |
|---|---|
| `backend/app/schemas/cv.py` | `CvRead.template_id: str = DEFAULT_TEMPLATE_ID` ; `CvUpdate.template_id: Optional[str]` ; réécriture du docstring de `DesignSettings` (§1.2) |
| `backend/app/services/cv_service.py::create_cv` | `"template_id": DEFAULT_TEMPLATE_ID` dans le document initial (à côté de `design_settings` / `sections_order` déjà présents) |
| `frontend/types/cv.ts` | `Cv.template_id: string` ; ajout de `"template_id"` à la liste des clés de `CvUpdatePayload` |

### 3.3 Migration

**Aucun script bloquant.** Un backfill **facultatif** est fourni pour normaliser les documents
existants (utile seulement pour requêter/filtrer par modèle en base) :

```
backend/scripts/backfill_template_id.py
→ db.cvs.update_many({"template_id": {"$exists": False}},
                     {"$set": {"template_id": DEFAULT_TEMPLATE_ID}})
```

Aucune donnée supprimée, opération idempotente.

---

## 4. Registry de modèles

### 4.1 Structure d'une entrée

Correspondance avec les champs demandés par la spécification (§Prompt-5), adaptée aux conventions
du projet :

| Spécification | Champ retenu | Type / valeurs |
|---|---|---|
| `id` | `id` | `str` stable, ex. `"ats_canadian_classic"` |
| `name` | `name` | `str` — « Canadien Classique ATS » |
| `slug` | `slug` | `str` kebab-case, pour URL/tests |
| `family` | `family` | `"executive" \| "ats_canadian" \| "europass"` |
| `description` | `description` | `str` court (une phrase) |
| `target_market` | `target_markets` | `List[CountryProfile]` — réutilise l'énumération **existante** `FR/DE/TN/UK/US/CA/INT` plutôt que d'en créer une seconde |
| `ats_friendly` | `ats_level` | `"safe" \| "ok" \| "risk"` — réutilise `AtsLevel` **déjà** défini par `cv_style_catalog.py` et affiché par `DesignPanel` (même vocabulaire pour le même sujet) |
| `photo_allowed` | `photo_allowed` | `bool` |
| `layout_type` | `layout_type` | `"single" \| "two_column" \| "sidebar" \| "header_band"` — réutilise l'énumération **existante** de `DesignSettings.layout` |
| `page_format` | `page_format` | `"A4"` (seul format rendu ; `Letter` reste possible plus tard) |
| `supported_languages` | `supported_languages` | `List[str]` — `["fr", "en"]` |
| `preview_image` | `preview_variant` | `str` — clé de vignette **SVG** (`frontend/public` est vide, cf. §1.3-4) |
| `template_file / component` | `renderer` | `"executive" \| "ats" \| "europass"` — clé du composant React |
| `active` | `active` | `bool` (surchargeable par l'admin) |
| `display_order` | `display_order` | `int` (surchargeable par l'admin) |
| — | `design_preset` | `dict` fusionné dans `design_settings` à la sélection (D4) |
| — | `columns` | `int` dérivé de `layout_type`, pour l'affichage sur la carte |

### 4.2 Les 9 modèles

#### Famille « Exécutif » — `family: "executive"`, renderer `executive`

| id | Nom | layout_type | Photo | ATS | Marchés | Preset |
|---|---|---|---|---|---|---|
| `executive_classic` | Exécutif Classique | `two_column` | oui | `risk` | TN, FR, INT | `corporate`, Georgia/Arial, densité normale |
| `executive_modern` | Exécutif Moderne | `sidebar` | oui | `risk` | TN, FR, INT | `teal`, Inter, timeline activée |
| `executive_premium` | Exécutif Premium | `sidebar` | oui | `risk` | TN, INT | `navy`, Playfair/Lato, bandeau + timeline, densité aérée |

#### Famille « Canadien ATS » — `family: "ats_canadian"`, renderer `ats`

| id | Nom | layout_type | Photo | ATS | Marchés | Preset |
|---|---|---|---|---|---|---|
| `ats_canadian_classic` | Canadien Classique ATS | `single` | **non** | `safe` | CA, US | `mono`, Arial, densité normale, tous les `show_*` décoratifs à `false` |
| `ats_canadian_modern` | Canadien Moderne ATS | `single` | **non** | `safe` | CA, US | `anthracite`, Inter, séparateurs de section |
| `ats_canadian_minimal` | Canadien Minimal ATS | `single` | **non** | `safe` | CA, US, UK | `mono`, Arial, densité compacte, cible 1 page |

#### Famille « Europass / style européen » — `family: "europass"`, renderer `europass`

| id | Nom | layout_type | Photo | ATS | Marchés | Preset |
|---|---|---|---|---|---|---|
| `europass_classic` | Europass Classique | `single` | selon réglage | `ok` | FR, DE, INT | `corporate`, Arial, libellés de section en colonne de gauche |
| `europass_modern` | Europass Moderne | `header_band` | selon réglage | `ok` | FR, DE, INT | `tech`, Source Sans 3, bandeau d'en-tête |
| `europass_compact` | Europass Compact | `single` | selon réglage | `ok` | FR, DE, INT | `anthracite`, Inter, densité compacte |

`DEFAULT_TEMPLATE_ID = "executive_classic"` — c'est le rendu le plus proche de l'actuel parmi les
modèles à 2 colonnes ; **à trancher à l'implémentation** : si l'on veut garantir que les CV
existants restent rendus **exactement** comme avant, le défaut doit être un modèle `single`
(`europass_classic`). Voir §9.4.

### 4.3 Formulations imposées

Le catalogue ne doit **jamais** annoncer de certification. Libellés retenus :

- « Optimisé pour les ATS » / « Compatible ATS » (jamais « certifié ATS »)
- « Inspiré du format Europass », « Adapté aux candidatures européennes »
  (jamais « document officiel Europass »)
- Le libellé de famille affiché est « **Europass / Style européen** »

### 4.4 Overrides administrables

Collection Mongo `cv_template_overrides`, documents `{_id: template_id, active?, display_order?,
name?, description?, updated_at}`. Lecture :

```python
def list_templates(db, *, include_inactive=False) -> List[Dict]:
    """Registry + overrides fusionnés, triés par display_order."""
```

Un override qui référence un `id` absent du registry est **ignoré** (le code reste la vérité sur
l'existence d'un modèle). Aucun écran d'administration n'est développé maintenant (§12), mais la
structure ne le bloque pas.

---

## 5. Fichiers à créer / modifier

### Backend — créer

| Fichier | Rôle |
|---|---|
| `app/services/cv_template_catalog.py` | Registry des 9 modèles, `DEFAULT_TEMPLATE_ID`, `get_template(id)` avec repli, `list_templates(db)` (registry + overrides), `recommend(cv)` |
| `app/schemas/cv_template.py` | `CvTemplateRead`, `TemplateRecommendation`, `TemplateFamily` |
| `app/api/routers/cv_templates.py` | `GET /api/cv-templates` (liste, filtres optionnels) ; `GET /api/cv-templates/recommendation?cv_id=` |
| `scripts/backfill_template_id.py` | Backfill facultatif (§3.3) |
| `tests/test_cv_templates.py` | Tests (§10) |

### Backend — modifier

| Fichier | Modification |
|---|---|
| `app/models_mongo/cv.py` | Champ `template_id` + défaut à la lecture |
| `app/schemas/cv.py` | `CvRead` / `CvUpdate` + **réécriture du docstring `DesignSettings`** |
| `app/services/cv_service.py` | `template_id` par défaut à la création |
| `app/api/routers/cv_improve.py` | `StyleUpdateRequest.template_id` : si fourni, écrit `template_id` **et** fusionne `design_preset` dans `design_settings` — un seul appel, une seule version d'historique |
| `app/schemas/cv_improve.py` | Champ `template_id` sur `StyleUpdateRequest` |
| `app/api/routers/__init__.py`, `app/main.py` | Enregistrement de `cv_templates_router` |
| `app/database/mongo.py` | Rien d'obligatoire (`cv_template_overrides` est créée à la première écriture) |

### Frontend — créer

| Fichier | Rôle |
|---|---|
| `types/cvTemplate.ts` | `CvTemplate`, `TemplateFamily`, `TemplateRecommendation` |
| `services/cvTemplates.ts` | `list()`, `recommendation(cvId)` via `apiClient` |
| `components/cv-editor/template/TemplateStep.tsx` + `.module.css` | L'étape : onglets « Bibliothèque » / « Comparer les modèles », filtres, grille |
| `components/cv-editor/template/TemplateCard.tsx` + `.module.css` | Carte d'un modèle |
| `components/cv-editor/template/TemplateThumb.tsx` | Vignette SVG A4 générée depuis les métadonnées |
| `components/cv-editor/template/TemplateComparison.tsx` + `.module.css` | Tableau comparatif des familles |
| `components/cv-editor/template/TemplateFilters.tsx` + `.module.css` | Chips de filtrage |
| `components/cv-editor/template/TemplatePreviewModal.tsx` | Aperçu réel dans le `Modal` existant |
| `components/cv-preview/layouts/AtsLayout.tsx` + `.module.css` | Rendu 1 colonne ATS |
| `components/cv-preview/layouts/ExecutiveLayout.tsx` + `.module.css` | Rendu 2 colonnes / sidebar |
| `components/cv-preview/layouts/EuropassLayout.tsx` + `.module.css` | Rendu style européen |
| Tests | `TemplateStep.test.tsx`, complément de `CvDocument.test.tsx` et `wizardSteps.test.ts` |

### Frontend — modifier

| Fichier | Modification |
|---|---|
| `components/cv-editor/editorSections.ts` | Nouvelle clé `"template"` dans `EditorSectionKey` et `EDITOR_SECTIONS` |
| `components/cv-editor/wizardSteps.ts` | Étape `template` insérée avant `review` (§6) |
| `components/cv-editor/CvEditorShell.tsx` | Un `case "template"` dans `renderSection()` |
| `components/cv-preview/CvDocument.tsx` | Devient le **dispatcher** (§7) |
| `components/cv-editor/CvReviewPanel.tsx` | Rappel du modèle actif + blocage export si absent (§9.1) |
| `types/cv.ts` | `template_id` sur `Cv` et `CvUpdatePayload` |
| `context/CvEditorContext.tsx` | Rien si `applyStyle` accepte déjà un objet libre ; sinon ajout de `template_id` à `StyleUpdate` |
| `services/cvImprove.ts` | `StyleUpdate.template_id?: string` |

---

## 6. Position de l'étape dans le wizard

Insérée en **9ᵉ position, juste avant `review`** :

```
personal → summary → experiences → education → skills → languages
        → certifications → projects → custom → [ modèle ] → review
```

Conforme à l'ordre recommandé (informations, expériences, formation, autres sections, **modèle**,
prévisualisation, génération) tout en conservant l'ordre existant du projet, et satisfait la
contrainte « avant la génération finale ».

```ts
{
  id: "template",
  label: "Modèle de CV",
  isComplete: (cv) => Boolean(cv.template_id),
}
```

Impacts vérifiés — **aucun ajustement manuel nécessaire ailleurs** :

- `VALID_SECTION_PARAMS` dans `CvEditorShell` est **dérivé** de `EDITOR_SECTIONS` → automatique.
- `isLastDataStep = currentStepIndex === WIZARD_STEPS.length - 2` reste correct par construction
  (`review` demeure la dernière étape).
- `CvWizardStepper` (rail desktop, compteur mobile, `<select>`) est entièrement dérivé de
  `WIZARD_STEPS` → automatique.
- La reprise « première étape incomplète » (`useEffect` sur `cv?.id`) fonctionne : `template_id`
  ayant un défaut, l'étape est considérée complète et ne bloque pas la reprise d'un CV existant.

---

## 7. Aiguillage du renderer

`CvDocument` devient un **dispatcher** et ne rend plus lui-même la structure :

```tsx
const TEMPLATE_LAYOUTS = {
  executive: ExecutiveLayout,
  ats:       AtsLayout,
  europass:  EuropassLayout,
} as const;

const template = resolveTemplate(cv.template_id);   // repli si inconnu
const Layout = TEMPLATE_LAYOUTS[template.renderer];
return <Layout cv={cv} template={template} ref={...} />;
```

- **Un seul point de décision** dans toute l'application (D6).
- `id="cv-print-root"`, `useFitToOnePage` et la gestion du ref forwarded **restent dans
  `CvDocument`** : l'export Playwright et le `ResizeObserver` de `PreviewPane` continuent de
  fonctionner sans modification.
- Les 3 layouts reçoivent le même contrat `{ cv, template }` et consomment les composants
  `Preview*` existants (D7) — ils ne dupliquent aucun rendu de section.
- `resolveTemplate` est le **seul** endroit qui connaît le repli : un `template_id` inconnu
  (registry modifié entre-temps) ne casse jamais le rendu.

### 7.1 `AtsLayout` — garanties structurelles (§Prompt-13)

| Règle | Application |
|---|---|
| Jamais de photo | `photo_url` **ignoré** par le layout, quel que soit `show_photo`. La photo reste en base |
| Structure simple, 1 colonne | Flux vertical, aucune grille CSS multi-colonnes |
| Pas de tableau HTML dans le contenu | Sections rendues en `<section>` / `<ul>` |
| Pas d'icône remplaçant du texte | `show_contact_icons` ignoré ; libellés textuels (« Téléphone : … ») |
| Titres de section explicites | `<h2>` avec les libellés canoniques (Profil, Expérience professionnelle, Formation, Compétences, Langues) |
| Ordre logique des sections | Ordre canonique ATS appliqué, indépendamment de `sections_order` s'il est incompatible |
| Texte sélectionnable dans le PDF | Rendu HTML natif (Playwright `page.pdf()` produit du texte, pas une image) — déjà le cas |
| Pas de barres de niveau | `show_skill_bars` ignoré |

### 7.2 `ExecutiveLayout` (§Prompt-14)

Grille CSS : sidebar (30 %) + corps (70 %) pour `sidebar`, deux colonnes équilibrées pour
`two_column`. Sidebar colorée depuis `--cv-primary-color`, photo si présente **et** autorisée,
timeline optionnelle sur les expériences, bandeau d'en-tête pour `header_band`.
Impression : couleurs de fond via `print-color-adjust: exact`, contraste texte vérifié par la
fonction `accessible_variant` **déjà existante** dans `cv_style_catalog.py`.

### 7.3 `EuropassLayout` (§Prompt-15)

Structure inspirée d'Europass : colonne de libellés à gauche / contenu à droite (en `single`,
via une grille interne, pas un tableau), **section Langues mise en avant** (niveaux CEFR déjà
gérés par `CvLanguage.level_scale`), formations et expériences détaillées, informations
complémentaires. A4 strict. Aucune revendication d'officialité.

### 7.4 Rendu et `design_settings`

Les layouts lisent enfin `design_settings` au-delà des trois variables actuelles : couleurs,
polices (`font` / `heading_font`), `body_size_pt`, `line_height`, `margins`, `section_gap_px`,
et les `show_*` **quand la famille les autorise**. C'est ce qui rend la sélection du `DesignPanel`
effective (§1.1).

---

## 8. Interface de sélection — créative et moderne

Contraintes de forme : **CSS Modules**, tokens de `globals.css`, primitives `components/ui/`,
aucune dépendance nouvelle.

### 8.1 Disposition

```
┌────────────────────────────────────────────────────────────┐
│  Modèle de CV                                              │
│  [ Bibliothèque ]  [ Comparer les modèles ]      ← Tabs    │
├────────────────────────────────────────────────────────────┤
│  Famille : (Tous) (Exécutif) (Canadien ATS) (Europass)     │
│  ☐ Compatible ATS   ☐ Sans photo   Marché ▾   Langue ▾     │
├────────────────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                  │
│  │ vignette │  │ vignette │  │ vignette │                  │
│  │   A4     │  │   A4     │  │   A4     │                  │
│  ├──────────┤  ├──────────┤  ├──────────┤                  │
│  │ Nom      │  │ Nom      │  │ Nom      │                  │
│  │ Famille  │  │ Famille  │  │ Famille  │                  │
│  │ ✓ ATS    │  │ ✓ ATS    │  │ ✓ ATS    │                  │
│  │ ✓ 1 col. │  │ ✓ photo  │  │ Canada   │                  │
│  │[Aperçu]  │  │[Aperçu]  │  │[Aperçu]  │                  │
│  │[Choisir] │  │✓ Modèle  │  │[Choisir] │                  │
│  └──────────┘  │  choisi  │  └──────────┘                  │
│                └──────────┘                                │
└────────────────────────────────────────────────────────────┘
```

Grille : `grid-template-columns: repeat(auto-fill, minmax(240px, 1fr))` → 3 colonnes desktop,
2 tablette, 1 mobile **sans media query manuelle** (répond au §Prompt-21).

### 8.2 Éléments créatifs

| Élément | Détail |
|---|---|
| **Vignette A4 vivante** | SVG inline en ratio 210×297, dessiné depuis les métadonnées : bandeau/sidebar dans la couleur réelle du preset, barres de texte, emplacement photo si autorisé. Chaque modèle a donc une preview — le cas « preview inexistante » disparaît par construction |
| **Survol** | `translateY(-4px)` + `--shadow-lg`, vignette légèrement agrandie. Désactivé sous `prefers-reduced-motion: reduce` |
| **Sélection** | Bordure `--color-accent` 2 px, fond `--color-accent-surface`, pastille `✓ Modèle sélectionné` en haut de carte, `aria-pressed` sur le bouton |
| **Badge recommandé** | Ruban `Recommandé pour ce candidat` en `--color-accent-soft` sur la carte issue de la reco, avec la raison en `title` (« Vous ciblez le Canada ») |
| **Puces de caractéristiques** | Ligne de badges : ATS (réutilise le vocabulaire `safe/ok/risk` et le style `AtsBadge` du DesignPanel), photo, colonnes, marchés, langues |
| **Aperçu réel** | Bouton « Aperçu » → `Modal` existant affichant le **vrai CV courant** rendu par le layout du modèle, à l'échelle. Faisable sans surcoût : les layouts sont des composants React que l'on peut instancier avec un `template` arbitraire sans rien enregistrer |
| **Filtres** | Chips (famille) + `Checkbox` (ATS, sans photo) + `Select` (marché, langue). **Masqués tant que ≤ 6 modèles visibles** pour ne pas surcharger (§Prompt-17) |
| **Comparatif** | Onglet `Tabs` → tableau Famille / Public cible / Structure / Format / ATS / Photo / Zone cible, dans un conteneur `overflow-x: auto` sur mobile |
| **Langue** | La langue du CV reste un concept **séparé** (champ `cv.language`). Un modèle qui ne supporterait pas la langue courante est affiché **désactivé** avec le message « Ce modèle n'est pas disponible en \<langue\> » — aujourd'hui aucun modèle n'est concerné (`["fr","en"]` partout) |

### 8.3 Enregistrement du choix

Un clic sur « Choisir » appelle `applyStyle({ template_id, label: "Modèle : <nom>" })` →
`PATCH /api/cv/{id}/style`. Une seule requête, une seule entrée d'historique, **annulable** par
le mécanisme d'undo existant. Le preset de design est fusionné côté serveur.

---

## 9. États, validations et compatibilité

### 9.1 Aucun modèle sélectionné

En pratique impossible (défaut à la création), mais géré défensivement : si `cv.template_id` est
vide/absent après résolution, `CvReviewPanel` **désactive le téléchargement et la finalisation**
et affiche :

> Veuillez sélectionner un modèle de CV.

avec un lien direct vers l'étape.

### 9.2 Modèle désactivé

`active: false` (via override admin) → **retiré de la liste sélectionnable**, mais :
- un CV qui l'utilise **conserve** sa relation et son rendu ;
- la carte du modèle reste affichée, marquée « Modèle retiré du catalogue », non re-sélectionnable
  une fois qu'on l'a quitté ;
- `GET /api/cv-templates?include_current=<id>` renvoie le modèle inactif du CV courant pour que
  l'interface puisse l'afficher.

### 9.3 Modèle inconnu

`resolveTemplate` / `get_template` replient sur `DEFAULT_TEMPLATE_ID` et **loguent** l'anomalie.
Jamais d'exception, jamais de page blanche.

### 9.4 CV créés avant la fonctionnalité

Aucun `template_id` en base → défaut appliqué **à la lecture** (§3.1), donc :
- aucune erreur à l'ouverture ;
- aucune donnée modifiée tant que l'utilisateur n'enregistre rien.

**Point à trancher à l'implémentation** : `DEFAULT_TEMPLATE_ID`.
- `europass_classic` (1 colonne) → les CV existants restent visuellement **identiques** à
  aujourd'hui. Recommandé si la non-régression visuelle prime.
- `executive_classic` (2 colonnes) → meilleure vitrine de la fonctionnalité, mais **change le
  rendu des CV existants** au premier affichage.

Recommandation : **`europass_classic`** comme défaut technique de repli, et mise en avant
d'`executive_classic` par `display_order` dans la bibliothèque. On obtient les deux effets sans
modifier l'apparence des CV déjà produits.

### 9.5 Changement de modèle

Seuls `template_id` et les clés du `design_preset` sont écrits. **Aucune section, aucun champ,
aucune photo n'est supprimé.** Un modèle ATS masque la photo au rendu ; repasser sur un modèle
Exécutif la réaffiche.

---

## 10. Tests

### 10.1 Backend — `backend/tests/test_cv_templates.py` (pytest + mongomock)

| Test | Vérifie |
|---|---|
| `test_list_templates_returns_nine_active` | Le catalogue expose 9 modèles, 3 par famille, triés par `display_order` |
| `test_create_cv_sets_default_template` | Un CV créé porte `DEFAULT_TEMPLATE_ID` |
| `test_legacy_cv_without_template_id_reads_with_default` | Document inséré **sans** `template_id` → `GET /api/cv/{id}` répond 200 avec le défaut (**cas 6**) |
| `test_patch_style_with_template_id_applies_preset` | `template_id` écrit **et** `design_settings` fusionné, en une seule version |
| `test_change_template_preserves_all_sections` | Après passage `executive_modern → ats_canadian_classic` : expériences, formations, compétences, langues, `photo_url` **inchangés** (**cas 4, 12**) |
| `test_unknown_template_id_falls_back` | `template_id` bidon → repli sans exception (§9.3) |
| `test_recommendation_by_country_profile` | `CA`→ famille ATS, `FR`/`DE`→ Europass, `TN`+senior→ `executive_premium` (**cas 7**) |
| `test_inactive_template_still_readable` | Override `active:false` → absent de la liste, mais le CV qui l'utilise reste lisible (§9.2) |

### 10.2 Frontend — vitest

| Fichier | Test |
|---|---|
| `wizardSteps.test.ts` | L'étape `template` existe et se situe **immédiatement avant** `review` (**cas 1**) |
| `CvDocument.test.tsx` | Modèle ATS → **aucun `<img>` de photo** même avec `photo_url` renseigné, une seule colonne, titres de section présents (**cas 5**) ; modèle Exécutif → sidebar rendue ; `template_id` inconnu → rendu de repli sans erreur |
| `TemplateStep.test.tsx` | Les 9 cartes s'affichent ; un clic appelle `applyStyle` avec le bon `template_id` ; le modèle courant porte `✓ Modèle sélectionné` (**cas 3**) ; le badge « Recommandé » se pose sur la carte renvoyée par l'API (**cas 7**) ; un filtre de famille réduit la liste |
| `CvReviewPanel` | Export désactivé + message si aucun modèle (§9.1) |

### 10.3 Vérification manuelle indispensable

Le **cas 2** (« le PDF correspond au modèle sélectionné ») ne peut pas être couvert par les tests
unitaires : il traverse Playwright. Procédure :

1. Sélectionner `ats_canadian_classic`, exporter en PDF → 1 colonne, pas de photo, texte
   sélectionnable (vérifier par copier-coller dans le PDF).
2. Basculer sur `executive_premium`, ré-exporter → sidebar colorée, photo présente, mêmes données.
3. Vérifier que `/cv/{id}/print` affiche le même rendu que l'aperçu de l'éditeur.

### 10.4 Commandes

```
pytest                       # backend
npx tsc --noEmit             # frontend
npm run lint
npm run test
npm run build
```

---

## 11. Ordre d'implémentation

| Lot | Contenu | Vérifiable par |
|---|---|---|
| 1 | `cv_template_catalog.py` (registry + resolve + recommend) + schémas | `pytest -k template_catalog` |
| 2 | Champ `template_id` (modèle, schémas, `create_cv`, backfill) | `pytest -k "legacy or default_template"` |
| 3 | Routeur `cv_templates.py` + extension de `PATCH /style` | `pytest -k "list_templates or patch_style"` |
| 4 | Les 3 layouts + dispatcher `CvDocument` | `npm run test -- CvDocument` |
| 5 | Étape wizard (`editorSections`, `wizardSteps`, `CvEditorShell`) | `npm run test -- wizardSteps` |
| 6 | UI complète (cartes, vignettes SVG, filtres, comparatif, aperçu modal) | `npm run test -- TemplateStep` + revue visuelle |
| 7 | Garde-fous `CvReviewPanel` + vérification manuelle de l'export PDF | §10.3 |

Chaque lot est indépendamment déployable : après le lot 3, l'API est complète et le frontend
continue de fonctionner à l'identique (il ignore simplement `template_id`).

---

## 12. Hors périmètre (assumé)

| Sujet | Raison |
|---|---|
| **Écrans d'administration des modèles** | L'architecture (collection `cv_template_overrides` + fusion à la lecture) les rend possibles sans refonte, mais aucun écran n'est développé maintenant — conforme au §Prompt-18 |
| **Reprise du design dans l'export DOCX** | Limite **existante** de `_build_docx()` (python-docx, mise en forme générique). Non aggravée par ce travail, mais un DOCX ne reflétera pas le modèle choisi. À signaler à l'utilisateur dans l'interface d'export |
| **Images de preview statiques** | Remplacées par des vignettes SVG générées (§8.2) : plus légères, toujours à jour avec les couleurs du preset, et `frontend/public/` reste vide |
| **Traduction des libellés de section selon `cv.language`** | Le rendu est aujourd'hui **en français en dur** dans les composants `Preview*`. Un modèle « Canadien ATS » en anglais afficherait donc des titres français. C'est une limite **préexistante** que ce plan n'aggrave pas, mais qui devient plus visible : à traiter dans un lot séparé (i18n du rendu) |
| **Format Letter (8.5×11 po)** pour les modèles nord-américains | `page_format` est modélisé, mais seul A4 est rendu (`CvDocument.module.css: width: 210mm`). Évolution simple ultérieure |
| **Rendu réel de tous les `show_*`** | Les layouts honorent ceux qui ont un sens pour leur famille ; les autres restent ignorés (comme aujourd'hui) |

---

## 13. Points restant à améliorer (à mentionner dans le compte rendu final)

1. i18n du rendu (libellés de section) — bloquant pour un usage réel des modèles ATS en anglais.
2. Export DOCX ne reflétant pas le modèle.
3. Format Letter non rendu.
4. Écrans d'administration des modèles.
5. `useFitToOnePage` a été conçu pour un flux 1 colonne : son comportement sur les layouts
   sidebar/2 colonnes doit être vérifié (et probablement ajusté) au lot 4.
