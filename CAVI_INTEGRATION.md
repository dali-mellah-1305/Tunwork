# Intégration du créateur Cavi dans TunWork

## Audit et décision d’architecture

Sources examinées : `frontend/`, `backend/` et les sources de `cavi.rar`, extraites dans `.integration-reference/cavi/`. Ce dossier de référence est ignoré par Git ; ni son `.env`, ni ses dépendances installées, ni son bundle compilé ne sont utilisés par TunWork.

TunWork : Next.js 14 / React 18 / TypeScript, CSS Modules et composants UI communs ; FastAPI / Pydantic / MongoDB ; authentification JWT dans un cookie HTTP-only ; proxy same-origin `/api` ; collections utilisateurs, CV et versions. Les CV sont des documents Mongo avec sections embarquées. Les uploads et l’export Playwright existent déjà. L’éditeur est sous `/dashboard/[cvId]`, protégé par la session commune.

Cavi : React / Vite / Tailwind, état React local, backend FastAPI facultatif. Routes `/api/resume/generate`, `/api/resume/improve-text`, `/api/ats/evaluate`. Appels Gemini JSON, rotation de clés et modèles codés en dur. En cas d’échec, le frontend rappelle directement Gemini puis fabrique un CV heuristique. Aucun compte, contrôle de propriété, CRUD persistant ou historique. Export PDF par capture html2canvas/jsPDF, import/export de l’objet ResumeData en JSON.

Les appels navigateur et clés codées en dur de Cavi ne sont pas transférés. Les anciennes clés exposées dans l’archive doivent être révoquées auprès de leur fournisseur. Le secours qui inventait noms, coordonnées, entreprises et résultats est remplacé par une erreur explicite. Le moteur de génération complète conserve le workflow de Cavi et adapte sa sortie au schéma TunWork validé côté serveur.

## Correspondance fonctionnelle

| Fonction Cavi | Intégration native |
| --- | --- |
| Notes libres → CV complet | `POST /api/cv/{id}/compose`, service `cv_workspace_service`, panneau `ComposePanel` |
| Tons professionnel, cadre, créatif, concis, impact | Paramètre validé `tone`, contrôles natifs |
| Français / anglais, concision une page | Paramètres `language` et `one_page_fit` ; conservation du moteur A4 TunWork |
| Reformulation / résumé | Services IA TunWork conservés, micro-actions et espace Améliorer avec l’IA |
| Guides de prompts | Guides sans parcours fictif injecté dans le CV |
| Édition du contenu | Formulaires TunWork réutilisés, accès libre aux sections |
| Vues partagée / édition / aperçu | Nouveau `CvEditorShell`, `CvPreviewStage` et `CvDocument` |
| Design, couleurs, polices, photo, ordre et visibilité | `DesignPanel` existant, ajout d’Outfit/Poppins, catalogue commun |
| Huit modèles | Collection `cavi`, rendu `CaviLayout` et presets serveur |
| Évaluation ATS | Audit natif conservé, ajout de l’heuristique bilingue des verbes d’action de Cavi ; les résultats chiffrés incluent les missions |
| Sauvegarde JSON | Format `tunwork-cv-v1`, photos embarquées, export depuis l’état sauvegardé |
| Import JSON Cavi | `POST /api/cv/{id}/import-json`, mapping validé et aperçu avant écriture |
| PDF / impression | Export serveur Playwright conservé : texte sélectionnable et même rendu que l’aperçu |
| Répartir d’un CV vide | Création d’un nouveau CV via les actions TunWork, sans effacer les anciens |

Fonctions TunWork conservées : authentification, utilisateurs, facturation et quotas, import PDF/DOCX/images avec OCR, dates précises, liens, projets, sections personnalisées, rapprochement d’offres, analyse, propositions d’amélioration, Annuler/Rétablir, sauvegarde automatique et exports Word/PNG/JPEG. Aucun second backend, aucune iframe, aucun stockage Cavi parallèle.

Le bouton « Créer mon CV » de l’accueil ouvre directement le nouvel éditeur pour une session connectée. La création depuis le tableau de bord et la réouverture des CV utilisent toujours les routes existantes. Les seules informations de profil réellement présentes dans le modèle utilisateur sont le nom et l’e-mail : elles sont préremplies, puis restent modifiables.

## Catalogue unifié : 17 modèles

| Origine | Identifiants |
| --- | --- |
| TunWork Exécutif | `executive_classic`, `executive_modern`, `executive_premium` |
| TunWork Canadien ATS | `ats_canadian_classic`, `ats_canadian_modern`, `ats_canadian_minimal` |
| TunWork Européen | `europass_classic`, `europass_modern`, `europass_compact` |
| Cavi | `cavi_modern`, `cavi_executive`, `cavi_creative`, `cavi_ats`, `cavi_nordic`, `cavi_minimalist`, `cavi_tech_dark`, `cavi_compact_pro` |

Les noms « Exécutif » et « ATS » ne désignent pas des doublons exacts entre les deux sources : les compositions diffèrent. Tous les modèles sont conservés. Les compositions Cavi sont adaptées aux sections natives (aucune perte des champs TunWork), en CSS Modules sans ajouter Tailwind ni lucide-react. Catalogue, filtres, sélection, changement de modèle, aperçu et export utilisent les mêmes identifiants. Le format DOCX conserve son rendu Word natif textuel, comme avant cette intégration.

## Données et validation

Aucune migration destructive des documents Mongo n’est nécessaire : le schéma CV historique reste canonique, les neuf anciens identifiants restent valides. Le seul champ de section ajouté est `skills[].category_label`, optionnel, pour préserver les groupes libres de Cavi. Les photos embarquées sont validées (format et taille), puis transférées au stockage TunWork lors de l’application. Une photo liée à une URL externe n’est pas téléchargée par le serveur ; l’interface demande de la réajouter. Les fichiers JSON sont limités à 8 Mo, les photos à 5 Mo et aux limites configurées du serveur.

Mapping : `personalInfo` → champs personnels ; `experiences[].bullets` → missions ; `education` → `education_entries` ; `skillCategories` → compétences avec groupe ; niveaux de langues → CECRL/descriptif ; certifications/projets → sections natives ; intérêts → section personnalisée `interets` ; `customSections` → sections et entrées. Les dates annuelles/mensuelles conservent leur précision. Un format incompatible est refusé avec un message explicite, sans modifier le CV.

`compose` et `import-json` retournent une proposition, sans modifier le CV. `PUT /api/cv/{id}/content` applique les champs validés en une écriture Mongo. Les champs absents restent inchangés ; les métadonnées de propriétaire et identifiants ne sont jamais importées. `expected_updated_at` protège contre un aperçu périmé. Les endpoints vérifient tous le propriétaire et renvoient 404 pour un CV privé d’un autre utilisateur. Une version avant/après permet Annuler/Rétablir ; la restauration supprime désormais les champs qui n’existaient pas dans la version précédente.

## Configuration et nettoyage

Aucun nouveau paquet npm/Python, aucune nouvelle clé et aucune infrastructure supplémentaire. Les appels passent par la chaîne de fournisseurs serveur existante (`services/ai/client.py`, `services/ai/service.py`) et les variables déjà documentées dans `.env.example`. Les polices restent auto-hébergées par Next au build ; le premier build doit pouvoir accéder à Google Fonts. L’export demande Chromium Playwright, déjà requis par TunWork.

Supprimés : ancien `AiAssistantModal`, `CvWizardStepper`, `StepNavigation`, `wizardSteps`, `cvStepValidation` et styles/tests propres au parcours retiré ; ancien endpoint `/api/ai/generate`, son orchestration `generate_suggestions`, ses schémas et son appel frontend. Les endpoints d’amélioration ciblée restent utilisés par l’éditeur.

## Routes du backend Cavi servies par TunWork

Les trois routes de `cavi/backend` existent dans le backend TunWork avec les mêmes chemins et le même contrat JSON (camelCase, `ResumeData`) : `POST /api/resume/generate`, `POST /api/resume/improve-text`, `POST /api/ats/evaluate` (`/api/health` existait déjà). Code : `schemas/cavi_api.py`, `services/cavi_api_service.py`, `api/routers/cavi_api.py`, tests `tests/test_cavi_api.py`.

Différences volontaires avec Cavi :

- session TunWork obligatoire (401 sinon) ; `/resume/generate` consomme le même quota de générations que `/cv/{id}/compose` ;
- appels IA via la chaîne Gemini commune : pool `GEMINI_API_KEYS` (repris de Cavi), modèles de repli, budget de 170 s, suivi des tokens ; plus aucune clé dans le code ;
- un échec IA renvoie 503 : le moteur heuristique de Cavi, qui inventait un CV, n'est pas repris ; les valeurs par défaut fabriquées (« Avancé », « Courant / C1 », « Organisme Agréé », « 2023 ») sont remplacées par des chaînes vides ;
- le prompt de génération interdit d'inventer coordonnées, employeurs ou chiffres ;
- aucune route n'écrit dans un CV ; l'ATS reste déterministe et partage la liste de verbes d'action de l'audit natif.

Pour appeler ces routes depuis l'application Vite de Cavi, celle-ci doit passer par le proxy Next.js ou envoyer le cookie de session (`credentials: "include"`, origine ajoutée à `CORS_ORIGINS`).

## Mise à jour du 2026-10-03 (gouvernance IA des routes Cavi)

- `/api/resume/generate`, `/api/resume/improve-text` et `/api/ats/evaluate` sont marquées `deprecated` dans OpenAPI : elles n'ont aucun client dans ce dépôt. Leur suppression reste soumise à décision.
- `/api/resume/improve-text` est limitée en débit par utilisateur (`AI_TEXT_RATE_LIMIT_PER_MINUTE`, 20/min par défaut, 0 = désactivé) sans consommer d'essai de génération, et renvoie un champ optionnel `warnings` (chiffres, dates ou éléments absents du texte d'origine).
- Les services issus de Cavi passent par l'API publique du cœur IA (`complete_text`, `complete_json`) ; leurs prompts sont dans `services/ai/prompts.py`.
- Le test `tests/test_no_direct_provider_calls.py` interdit tout appel fournisseur ou secret IA dans `frontend/` et `backend/app/`.
- **À faire par un humain** : révoquer les clés Gemini présentes dans l'ancienne copie Cavi (identiques à celles du pool serveur), puis retirer le dossier `cavi/` du workspace. Le dossier `.integration-reference/` cité plus haut n'est pas présent dans le dépôt.

## Vérification reproductible

Depuis `backend/` :

```powershell
.\venv\Scripts\python.exe -m pytest
```

Depuis `frontend/` :

```powershell
npm test -- --maxWorkers=2
npx tsc --noEmit
npm run build
```

Tests ciblés : `tests/test_cv_workspace.py` couvre proposition sans mutation, application, réouverture, annulation/rétablissement, conflit 409, propriété, validation JSON/URL/photo, préremplissage et import des sections. Les tests existants des modèles, sections, quotas et exports restent utilisés.

Test navigateur isolé, sans données réelles (trois terminaux) :

```powershell
# backend/
.\venv\Scripts\python.exe -m tests.workspace_smoke_server
# frontend/
$env:API_URL='http://127.0.0.1:8101'
npm run dev -- --port 3101
# backend/
.\venv\Scripts\python.exe -m tests.browser_workspace_smoke
```

Ce scénario utilise une vraie session et les vrais endpoints/services avec Mongo en mémoire ; seul le fournisseur IA est déterministe. Il vérifie les deux tailles d’écran, l’édition, la sauvegarde/réouverture, les 17 rendus et PDF, et l’aller-retour JSON. Captures et fichiers de test dans `.integration-reference/qa/`.

Test optionnel du fournisseur IA réellement configuré, avec un profil fictif et sans écriture dans la base réelle :

```powershell
# backend/
.\venv\Scripts\python.exe -m tests.workspace_live_ai_smoke
```

Ce test a obtenu une réponse réelle conforme au schéma. Sa réussite dépend de l’accès réseau, des clés serveur et de la disponibilité du fournisseur au moment de l’exécution.

### Résultats de cette intégration

Correction du classement des technologies : la génération doit respecter le rattachement aux expériences et projets. Les nouvelles compétences générales provenant uniquement de ces contextes sont contrôlées ; une tentative de correction est demandée au fournisseur, puis la proposition est refusée si le contrôle échoue encore. Les compétences générales déjà saisies et les demandes explicites restent préservées. Le test réel `workspace_live_ai_smoke --laravel` confirme Laravel dans les technologies de l’expérience, Python dans les compétences explicitement demandées, sans ajout de Laravel aux compétences générales. Ce contrôle ciblé ne constitue pas une validation sémantique exhaustive de tous les textes libres.

Les flèches d’ordre des sections mettent maintenant à jour immédiatement l’état de l’éditeur et utilisent sa sauvegarde automatique. Deux clics rapprochés sont cumulés, et le catalogue de design n’est plus rechargé à chaque modification du CV. Validation de ce correctif : 18 tests backend du créateur, 17 tests frontend ciblés, TypeScript et scénario Laravel avec fournisseur réel réussis.

Compléments de conformité : la limite JSON de 8 Mo est vérifiée en octets UTF-8 côté serveur, comme avec `File.size` dans le navigateur. L’import conserve l’ordre relatif des centres d’intérêt et des sections personnalisées à l’intérieur du groupe natif commun. Les tests du panneau de génération couvrent l’acceptation, le refus, l’échec de sauvegarde préalable et le conflit de modification.

Les tests unitaires neutralisent les quatre fournisseurs IA par défaut ; les scénarios de quotas et d’amélioration configurent explicitement leurs doubles. Ils ne nécessitent aucune clé locale et ne contactent aucun fournisseur réel. Le test IA réel reste un script distinct, lancé explicitement.

- Frontend : 173 tests réussis (29 fichiers), vérification TypeScript réussie.
- Backend complet : 555 tests réussis, 5 tests d’intégration PaddleOCR ignorés car ils nécessitent le service externe lancé explicitement. Les 65 tests ciblés de `test_cv_workspace`, `test_cv_improve` et `test_ai_quota` passent également après les derniers ajustements.
- Build Next.js de production réussi, y compris les contrôles de types et la génération des pages.
- Parcours navigateur complet réussi sur ordinateur et mobile, y compris le bouton de création de l’accueil et l’aller-retour JSON.
- Les 17 modèles ont chacun produit un PDF lisible avec texte sélectionnable. Le fournisseur IA réel a répondu avec un contenu conforme au schéma lors du test isolé.
- La suite backend globale est maintenant terminée sans échec. Son journal local est disponible dans `.integration-reference/qa/backend-full.log`.
