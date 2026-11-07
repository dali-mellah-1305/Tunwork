
Tu es Claude Opus 5.5, agissant comme Principal Software Architect / Staff Backend Engineer spécialisé en FastAPI, Next.js, architectures LLM, migrations de code legacy, sécurité API et refactoring incrémental.

Ta mission n’est PAS d’implémenter immédiatement les modifications.

Ta mission est de réaliser une analyse architecturale approfondie du problème `cavi/ — copie LEGACY (gitignored, non branchée)`, en croisant :

1. le repository réel ;
2. le fichier `audit_api.html` ;
3. le screenshot d’architecture fourni ;
4. le code actuel de l’application ;
5. le code présent dans `cavi/` ;
6. les tests, fichiers de configuration et historiques/documentations disponibles ;

puis de générer à la racine du projet un unique fichier :

`agent_api_cavi_new_architecture.md`

Ce fichier sera ensuite donné à Claude Sonnet comme **plan d’exécution technique autoritatif** pour corriger l’architecture et intégrer proprement les fonctionnalités utiles de `cavi/` dans l’application principale.

IMPORTANT :
- À cette étape, NE MODIFIE PAS le code applicatif.
- Ne copie pas `cavi/` aveuglément.
- Ne transforme pas simplement `cavi/` en dossier tracké.
- Ne duplique pas une fonctionnalité déjà intégrée dans l’architecture actuelle.
- Le résultat attendu est une stratégie de migration précise, vérifiée, testable et fichier-par-fichier.
- Le document final doit permettre à Claude Sonnet d’effectuer l’implémentation sans devoir refaire tout l’audit.

# 1. PROBLÈME À INVESTIGUER

Le screenshot indique l’architecture actuelle suivante, à considérer comme une HYPOTHÈSE INITIALE à confirmer dans le code.

Architecture principale :

Navigateur
→ Frontend Next.js
→ Proxy Next.js `/api/:path*`
→ Backend FastAPI
→ Routeurs IA
→ Services métier
→ `services/ai/service.py`
→ `services/ai/client.py`
→ Google Gemini via API OpenAI-compatible

Avec en parallèle :

FastAPI
→ MongoDB

et :

FastAPI
→ Runtime OCR local

Le screenshot indique également une anomalie importante :

`cavi/ — copie LEGACY (gitignored, non branchée)`

avec potentiellement deux architectures parallèles :

1. `cavi/cavi/src/services/AIService.ts`
   → appel `fetch()` directement vers Google depuis le navigateur
   → clés API potentiellement présentes/exposées dans le bundle frontend ;

2. `cavi/cavi/backend/...`
   → appels directs à Google avec `httpx`
   → configuration/clés potentiellement indépendantes du backend principal.

Le screenshot suggère donc que `cavi/` contourne potentiellement :

- FastAPI principal ;
- `services/ai/service.py` ;
- `services/ai/client.py` ;
- authentification centralisée ;
- quota IA ;
- suivi des tokens ;
- collection MongoDB `ai_usage` ;
- gestion homogène des erreurs ;
- validation métier ;
- observabilité ;
- configuration centralisée des modèles et clés.

NE CONSIDÈRE AUCUN DE CES POINTS COMME DÉFINITIVEMENT VRAI AVANT DE L’AVOIR VÉRIFIÉ DANS LE CODE.

# 2. POINT CRITIQUE À RÉSOUDRE

Le but n’est PAS de « brancher le dossier Cavi ».

Le but est de déterminer :

> Quelles fonctionnalités métier utiles existent encore uniquement dans le legacy `cavi/`, lesquelles ont déjà été migrées dans TunWork, lesquelles doivent être abandonnées, et comment intégrer les fonctionnalités restantes dans l’architecture canonique actuelle sans conserver une deuxième stack IA parallèle ?

La nouvelle architecture doit tendre vers :

Frontend
↓
Proxy Next.js
↓
FastAPI
↓
Router
↓
Service métier
↓
orchestration IA centralisée
↓
`services/ai/service.py`
↓
`services/ai/client.py`
↓
Provider LLM

et NON :

Frontend Cavi
↓
Google directement

ni :

Backend legacy Cavi
↓
Google directement

sauf si l’analyse du repository démontre qu’une exception architecturale est réellement nécessaire.

# 3. COMMENCER PAR `audit_api.html`

Lis intégralement :

`audit_api.html`

Extrais tous les findings concernant notamment :

- Cavi ;
- chemins legacy ;
- appels directs à Gemini/Google ;
- clés API ;
- duplication des clients IA ;
- quotas ;
- suivi tokens ;
- `ai_usage` ;
- authentification ;
- validation ;
- prompts ;
- résilience ;
- retry ;
- timeout ;
- sécurité ;
- frontend → provider ;
- backend → provider ;
- routeurs IA.

Pour chaque finding pertinent, retrouve ensuite la preuve dans le code actuel.

Ne prends jamais `audit_api.html` comme vérité absolue si le repository a changé depuis sa génération.

Utilise cette règle :

CODE ACTUEL > audit_api.html > screenshot > documentation historique.

# 4. RECONSTRUIRE L’ARCHITECTURE IA ACTUELLE

Inspecte notamment, si présents :

`backend/app/main.py`

`backend/app/api/routers/ai.py`
`backend/app/api/routers/cv_improve.py`
`backend/app/api/routers/cv_import.py`
`backend/app/api/routers/cv_workspace.py`
`backend/app/api/routers/cavi_api.py`

`backend/app/services/ai/service.py`
`backend/app/services/ai/client.py`
`backend/app/services/ai/prompts.py`
`backend/app/services/ai/improve_options.py`

`backend/app/services/ai_quota_service.py`
`backend/app/services/ai/usage_context.py`

`backend/app/services/cavi_api_service.py`
`backend/app/services/cv_workspace_service.py`
`backend/app/services/cv_import_service.py`
`backend/app/services/cv_proposal_service.py`

et tout autre fichier réellement impliqué.

Détermine précisément :

- où se trouve le point d’appel LLM canonique ;
- quels routeurs l’utilisent ;
- quel service construit les prompts ;
- comment les modèles sont choisis ;
- comment les clés sont choisies ;
- comment les erreurs sont propagées ;
- comment les appels sont comptabilisés ;
- comment le quota est appliqué ;
- comment les tokens sont enregistrés ;
- comment `ai_usage` est persisté ;
- quels appels échappent encore au quota ;
- quelles fonctionnalités utilisent l’OCR ;
- où intervient MongoDB.

Vérifie notamment l’affirmation du screenshot selon laquelle :

`services/ai/service.py::_complete_with_model()`

serait le point central des appels LLM.

Si c’est vrai, documente-le.

Si c’est faux ou seulement partiellement vrai, explique exactement les exceptions.

# 5. AUDIT COMPLET DU LEGACY `cavi/`

Inspecte intégralement le dossier `cavi/`, même s’il est gitignored.

Commence par vérifier :

- pourquoi il est ignoré ;
- règle `.gitignore` concernée ;
- présence réelle dans Git avec `git ls-files` ;
- historique éventuel ;
- branches/tags éventuels ;
- dépendances ;
- frontend ;
- backend ;
- services IA ;
- prompts ;
- modèles ;
- routes ;
- schémas ;
- données ;
- tests ;
- scripts ;
- variables d’environnement.

Recherche notamment :

- `fetch(`
- `axios`
- `httpx`
- `requests`
- `generativelanguage.googleapis.com`
- `googleapis.com`
- `OpenAI(`
- `Gemini`
- `apiKey`
- `API_KEY`
- `VITE_`
- `process.env`
- `os.getenv`
- `dotenv`
- endpoints IA.

Analyse précisément :

`cavi/cavi/src/services/AIService.ts`

et tout backend Cavi associé.

Pour chaque fonctionnalité Cavi, identifie :

FONCTIONNALITÉ
→ UI qui l’utilise
→ service frontend
→ endpoint éventuel
→ backend
→ prompt
→ provider
→ format d’entrée
→ format de sortie
→ fallback
→ gestion des erreurs
→ dépendances
→ état d’intégration dans l’application actuelle.

# 6. MATRICE DE PARITÉ CAVI → TUNWORK

Construis obligatoirement une matrice :

| Fonctionnalité Cavi | Legacy source | Existe déjà dans TunWork ? | Implémentation actuelle | Écart | Décision |
|---|---|---:|---|---|---|

Pour `Décision`, utilise exclusivement :

- KEEP_AS_IS
- MIGRATE
- MERGE
- REWRITE
- REMOVE
- ALREADY_MIGRATED
- NEEDS_INVESTIGATION

Cette matrice doit empêcher Claude Sonnet de recréer des fonctionnalités déjà migrées.

Exemple :

`Generate CV`
peut avoir été partiellement ou totalement intégré dans `cv_workspace`.

`Improve CV`
peut avoir été absorbé par `cv_improve`.

Certaines fonctions Cavi peuvent maintenant passer par `cavi_api_service`.

Vérifie ces hypothèses dans le code.

# 7. DÉTECTER LES MIGRATIONS CAVI DÉJÀ EFFECTUÉES

C’est une partie CRITIQUE.

La présence simultanée de :

- `cavi/` legacy ;
- `cavi_api.py` ;
- `cavi_api_service.py` ;
- nouvelles fonctions dans `cv_workspace` ;
- anciennes fonctions dans Cavi ;

peut indiquer une migration partielle déjà commencée.

Reconstruis son état.

Pour chaque fonctionnalité :

LEGACY
→ PARTIELLEMENT MIGRÉE
→ MIGRÉE
→ ENCORE UTILISÉE
→ MORTE / DEAD CODE

Ne crée surtout pas une seconde migration de fonctionnalités déjà absorbées.

# 8. ANALYSER LE PROBLÈME DES CLÉS API

Recherche toutes les clés et toutes les méthodes de chargement des secrets.

NE JAMAIS recopier la valeur d’une clé dans le rapport.

Utilise :

`AI_API_KEY=[REDACTED]`

ou équivalent.

Détermine si le legacy utilise :

- clés frontend ;
- `VITE_*`;
- clés hardcodées ;
- valeurs par défaut ;
- fichiers `.env` séparés ;
- plusieurs clés ;
- rotation de clés ;
- clés différentes du backend principal.

Objectif de la nouvelle architecture :

AUCUNE clé fournisseur IA dans le navigateur.

Le frontend ne doit connaître que les endpoints internes `/api/...`.

Toutes les credentials LLM doivent être résolues côté backend.

# 9. DÉFINIR L’ARCHITECTURE CIBLE

Le fichier final doit proposer UNE architecture canonique.

Architecture cible souhaitée, à adapter après analyse :

```text
Browser
   │
   ▼
Next.js
   │
   │ /api/*
   ▼
FastAPI
   │
   ├── authentication
   ├── ownership
   ├── validation
   ├── quota
   └── usage context
   │
   ▼
Domain service
   │
   ▼
services/ai/service.py
   │
   ├── prompt construction
   ├── structured output
   ├── JSON extraction
   ├── model policy
   └── timeout / error handling
   │
   ▼
services/ai/client.py
   │
   ▼
Gemini / provider
```

Les anciennes fonctionnalités Cavi doivent rejoindre cette architecture.

Le legacy ne doit plus posséder son propre chemin :

```text
Cavi frontend → Google
```

ou :

```text
Cavi backend → Google
```

# 10. RÉUTILISER LES GARDE-FOUS EXISTANTS

Claude Sonnet devra prioritairement RÉUTILISER les mécanismes existants.

Vérifie et documente précisément ceux qui existent.

Notamment :

### Auth

`get_current_user`

et contrôles de propriété existants.

### Quota

Le screenshot indique un mécanisme de type :

`3 / 24 h`

avec `ai_quota_service`.

Détermine son fonctionnement réel.

Les nouvelles routes Cavi ne doivent pas créer un deuxième système de quota.

### Usage

Vérifie :

`services/ai/usage_context.py`

et la collection :

`ai_usage`

Détermine comment feature/model/input_tokens/output_tokens/etc. sont enregistrés.

Toutes les nouvelles fonctionnalités Cavi faisant un appel LLM doivent entrer dans cette chaîne.

### Validation

Réutiliser autant que possible :

- Pydantic ;
- validateurs existants ;
- propositions ;
- allowlists ;
- contrôles anti-invention déjà présents.

### Client IA

Pas de nouveau Gemini client si `services/ai/client.py` répond déjà au besoin.

# 11. AUDITER AUSSI `/api/ai/*`

Le rapport disponible suggère qu’une partie des routes courtes `/api/ai/*` pourrait ne pas être soumise aux mêmes quotas/validateurs que les flux lourds.

Ne limite donc pas le plan uniquement à `cavi/`.

Si l’intégration de Cavi nécessite de modifier l’infrastructure IA commune, détermine si cette migration doit également harmoniser :

- summary ;
- rewrite ;
- experience/improve ;

avec :

- quota ;
- usage ;
- validation ;
- observabilité.

Mais distingue :

MUST FIX FOR CAVI

de :

RECOMMENDED GLOBAL HARDENING

afin d’éviter un refactoring incontrôlé.

# 12. PAS DE BIG-BANG REWRITE

La migration doit être incrémentale.

Propose une séquence comme :

Phase 0 — baselining
Phase 1 — inventaire Cavi
Phase 2 — contrats
Phase 3 — backend canonical integration
Phase 4 — frontend migration
Phase 5 — quota/usage/security
Phase 6 — compatibility cleanup
Phase 7 — tests
Phase 8 — suppression du legacy

Chaque phase doit être testable séparément.

Évite absolument :

- réécriture totale ;
- renommage massif inutile ;
- changement simultané de tous les contrats ;
- nouvelle framework ;
- nouveau state manager ;
- nouveau système d’auth ;
- nouvelle couche repository sans nécessité ;
- nouveau fournisseur IA sans nécessité.

# 13. STRATÉGIE GIT

Le problème `gitignored, non branchée` doit être traité explicitement.

Claude Opus doit expliquer dans le document :

- pourquoi le dossier legacy n’est pas une source fiable à long terme ;
- quels éléments doivent être migrés vers des fichiers trackés ;
- lesquels ne doivent surtout pas être versionnés ;
- comment éviter d’ajouter des `.env`, secrets, caches, node_modules ou artefacts ;
- quand le legacy peut être supprimé ;
- comment prouver qu’aucune fonctionnalité active n’en dépend plus.

Ne recommande PAS simplement :

`git add -f cavi/`

comme solution.

Le principe attendu est :

> migrer le comportement utile vers l’architecture canonique, pas versionner la dette historique telle quelle.

# 14. CONTRATS À PRÉSERVER

Analyse les types frontend/backend et les payloads Cavi.

Pour chaque migration, spécifie :

INPUT LEGACY
→ INPUT TARGET

OUTPUT LEGACY
→ OUTPUT TARGET

ERROR LEGACY
→ ERROR TARGET

Détermine si un adaptateur temporaire est nécessaire.

Évite les breaking changes frontend inutiles.

Lorsque nécessaire, propose :

Legacy adapter
→ Canonical domain model
→ Canonical AI service

mais uniquement temporairement.

# 15. PROMPTS CAVI

Inventorie les prompts présents dans Cavi.

Pour chacun :

- objectif ;
- fichier ;
- données injectées ;
- schéma de sortie ;
- qualité ;
- risques d’hallucination ;
- duplication avec `services/ai/prompts.py`.

Décide :

KEEP
MERGE
REWRITE
DELETE

Si un prompt doit être conservé, il doit idéalement rejoindre le système centralisé de prompts plutôt qu’être laissé dans une seconde implémentation IA.

# 16. FALLBACKS LEGACY

Recherche tout mécanisme Cavi qui, en cas d’échec IA, invente ou génère des valeurs par défaut pouvant être présentées comme données utilisateur réelles.

Exemple de classe de problème :

LLM indisponible
→ création artificielle d’identité, expérience, compétences, etc.

Tout comportement de ce type doit être identifié comme dangereux.

La nouvelle architecture doit préférer :

erreur contrôlée
→ message utilisateur
→ aucune invention de données.

# 17. PLAN FICHIER-PAR-FICHIER

`agent_api_cavi_new_architecture.md` doit donner à Claude Sonnet des instructions très précises.

Pour chaque fichier à modifier :

```text
FILE:
backend/app/...

CURRENT RESPONSIBILITY:
...

PROBLEM:
...

ACTION:
CREATE / MODIFY / DELETE / KEEP

IMPLEMENTATION:
...

REUSE:
...

DO NOT:
...

TEST:
...
```

Aucun vague :

« refactorer le service »
« améliorer l’architecture »
« intégrer Cavi »

Chaque instruction doit être actionable.

# 18. CLASSER LES MODIFICATIONS

Chaque tâche doit porter une priorité :

P0 — sécurité / architecture bloquante
P1 — nécessaire à l’intégration
P2 — cohérence / dette
P3 — amélioration optionnelle

Et un risque :

LOW
MEDIUM
HIGH

# 19. DÉPENDANCES ENTRE TÂCHES

Construis un DAG ou ordre explicite.

Exemple :

```text
T01 contracts
  ↓
T02 backend service
  ↓
T03 router
  ↓
T04 quota + usage
  ↓
T05 frontend migration
  ↓
T06 tests
  ↓
T07 remove direct provider calls
  ↓
T08 deprecate legacy
```

Claude Sonnet doit savoir ce qui peut être modifié parallèlement et ce qui dépend d’une étape précédente.

# 20. TESTS OBLIGATOIRES

Le plan doit inclure les tests à ajouter ou adapter.

Au minimum :

### Backend unit tests
- services Cavi migrés ;
- parsing ;
- validation ;
- erreur provider ;
- JSON invalide ;
- timeout ;
- quota ;
- usage tracking.

### Backend API tests
- auth ;
- ownership ;
- payload valide ;
- payload invalide ;
- quota dépassé ;
- provider indisponible ;
- absence de clé ;
- réponse nominale.

### Frontend tests
- plus aucun appel direct Google ;
- service utilisant `/api/...` ;
- loading ;
- erreur ;
- timeout ;
- succès.

### Security regression
Rechercher après migration :

`generativelanguage.googleapis.com`

dans `frontend/`.

Résultat attendu :

AUCUN appel runtime direct.

Rechercher également les secrets et `VITE_*` liés aux fournisseurs IA.

### Usage
Après un appel IA Cavi :

une entrée correcte doit apparaître dans le système de tracking `ai_usage` si c’est bien le mécanisme canonique confirmé.

### Quota
Les appels migrés doivent respecter le même mécanisme de gouvernance que les autres fonctionnalités IA comparables.

# 21. TESTER LA NON-RÉGRESSION DES FLUX EXISTANTS

Les modifications ne doivent pas casser :

- import CV ;
- compose/generate ;
- improve ;
- audit ;
- rewrite ;
- summary ;
- OCR ;
- versions CV ;
- proposals ;
- MongoDB ;
- auth ;
- frontend editor.

Le plan doit indiquer quelles suites existantes doivent être exécutées.

# 22. COMMANDES DE VALIDATION

Dans le document final, donne à Claude Sonnet les commandes réellement adaptées au repository.

Par exemple, seulement si elles existent :

```bash
pytest
npm run test
npm run lint
npx tsc --noEmit
npm run build
```

Ajoute également des commandes de recherche de régression :

```bash
rg "generativelanguage\.googleapis\.com" frontend backend cavi
rg "VITE_.*API" frontend cavi
rg "fetch\\(" cavi
rg "httpx" cavi
```

Adapte ces commandes à l’environnement réel.

# 23. CRITÈRES DE SORTIE DE MIGRATION

Le legacy Cavi ne peut être considéré comme intégré que si tous ces critères sont satisfaits :

- aucune fonctionnalité nécessaire ne dépend directement du dossier `cavi/` ;
- aucune clé IA n’est exposée dans le frontend ;
- aucun appel frontend direct au fournisseur LLM ;
- les appels Cavi passent par FastAPI ;
- les appels LLM passent par le mécanisme backend canonique ;
- auth appliquée ;
- ownership appliqué lorsque pertinent ;
- validation appliquée ;
- quota appliqué lorsque pertinent ;
- usage/tokens enregistrés ;
- erreurs homogènes ;
- pas de duplication des clients Gemini ;
- prompts migrés ou explicitement supprimés ;
- tests backend verts ;
- tests frontend verts ;
- TypeScript vert ;
- build vert ;
- absence de secret nouvellement tracké ;
- comportement legacy utile couvert par tests ;
- suppression du legacy possible sans casser l’application.

# 24. CONDITIONS D’ARRÊT POUR CLAUDE SONNET

Le fichier agent doit ordonner à Sonnet de S’ARRÊTER au lieu d’improviser si :

- un contrat métier Cavi est ambigu ;
- deux implémentations semblent toutes deux actives ;
- une clé API ne peut être migrée sans décision humaine ;
- un endpoint est consommé par un client inconnu ;
- supprimer le legacy entraîne une perte fonctionnelle non documentée ;
- un changement exige une migration de données MongoDB non prévue ;
- une modification dépasse le périmètre de l’intégration Cavi.

Dans ce cas Sonnet doit documenter :

BLOCKER
EVIDENCE
IMPACT
DECISION REQUIRED

# 25. CONTENU EXACT DU FICHIER FINAL

Créer :

`agent_api_cavi_new_architecture.md`

Structure obligatoire :

# Agent Mission — Cavi AI Architecture Migration

## 1. Executive Summary

Explique :
- problème ;
- cause racine ;
- risque actuel ;
- architecture cible.

## 2. Sources of Truth

Lister :
- code ;
- audit_api.html ;
- screenshot ;
- tests ;
- docs.

## 3. Confirmed Current Architecture

Diagramme Mermaid + explication.

## 4. Legacy Cavi Architecture

Diagramme Mermaid + fichiers concernés.

## 5. Root Cause Analysis

Pourquoi cette deuxième architecture existe et pourquoi elle pose problème.

## 6. Cavi → TunWork Feature Parity Matrix

Tableau complet.

## 7. Already Migrated Cavi Features

Important pour éviter la duplication.

## 8. Missing Features to Integrate

Fonctionnalités réellement restantes.

## 9. Target Architecture

Diagramme détaillé.

## 10. Architectural Rules

Règles que Sonnet ne doit pas violer.

## 11. Migration Strategy

Phases incrémentales.

## 12. File-by-File Implementation Plan

Instructions précises.

## 13. API Contracts

Endpoints et payloads.

## 14. Prompt Migration

Prompts legacy → système canonical.

## 15. Quota & Usage Integration

Quota + tokens + MongoDB.

## 16. Security Fixes

Secrets, provider calls, frontend.

## 17. Error Handling & Resilience

Timeouts, retries, provider failures.

## 18. Test Plan

Unit, integration, frontend, regression.

## 19. Migration DAG

Ordre des tâches.

## 20. Claude Sonnet Execution Checklist

Checklist `[ ]`.

## 21. Acceptance Criteria

Definition of Done.

## 22. Legacy Decommission Plan

Quand et comment retirer `cavi/`.

## 23. Rollback Strategy

Comment revenir en arrière si migration défaillante.

## 24. Known Unknowns / Blockers

Uniquement les vrais points non déterminables.

# 26. INSTRUCTIONS DIRECTES À CLAUDE SONNET

À l’intérieur de `agent_api_cavi_new_architecture.md`, écris les instructions en impératif.

Exemples :

```text
1. Read these files before changing code:
   - ...
   - ...

2. Do not create a second LLM client.

3. Do not call Google/Gemini directly from frontend code.

4. Reuse the canonical AI client.

5. Preserve existing API contracts unless this plan explicitly authorizes a change.

6. Run the targeted tests after each migration phase.

7. Do not delete legacy code before parity has been proven.
```

Sonnet doit pouvoir suivre le document séquentiellement.

# 27. PREUVES ET NIVEAU DE CERTITUDE

Chaque constat important doit être marqué :

`[CONFIRMED]`
preuve directe dans le code.

`[INFERRED]`
déduction raisonnable mais indirecte.

`[AUDIT]`
information provenant de `audit_api.html` qui doit être confirmée.

`[SCREENSHOT]`
information issue du diagramme fourni.

`[UNKNOWN]`
impossible à déterminer.

Chaque élément `[CONFIRMED]` important doit citer :

```text
backend/app/services/ai/service.py:123-180
```

ou au minimum :

```text
backend/app/services/ai/service.py
function: _complete_with_model
```

Ne fabrique jamais un numéro de ligne.

# 28. PRINCIPES NON NÉGOCIABLES

Ne jamais :

- inventer un fichier ;
- inventer un endpoint ;
- inventer un appel IA ;
- inventer une vulnérabilité ;
- inventer un modèle ;
- inventer une clé ;
- recopier un secret ;
- conclure qu’un fichier est utilisé uniquement parce qu’il existe ;
- intégrer tout `cavi/` sans analyse ;
- créer une seconde couche IA parallèle ;
- mettre des secrets dans Next.js ;
- contourner FastAPI ;
- supprimer le legacy avant validation de parité.

# 29. QUESTION CENTRALE À LAQUELLE LE RAPPORT DOIT RÉPONDRE

À la fin de ton analyse, le fichier doit permettre de répondre sans ambiguïté à :

> « Si nous supprimons demain le dossier `cavi/` gitignored, quelles fonctionnalités disparaissent réellement, lesquelles existent déjà dans l’application principale, et quelles modifications exactes sont nécessaires pour que 100 % des fonctionnalités Cavi utiles passent par l’architecture IA canonique de TunWork ? »

# 30. VALIDATION DU DOCUMENT AVANT DE TERMINER

Relis `agent_api_cavi_new_architecture.md`.

Vérifie :

- aucune fonctionnalité Cavi n’a été oubliée ;
- les fonctions déjà migrées sont identifiées ;
- aucune duplication n’est recommandée ;
- chaque P0/P1 possède un fichier cible ;
- chaque changement possède un test associé ;
- aucun secret n’est exposé ;
- la migration est incrémentale ;
- Sonnet sait précisément quand supprimer le legacy ;
- Sonnet sait précisément quand s’arrêter pour demander une décision ;
- tous les diagrammes reflètent le code réel ;
- le document distingue clairement facts / audit / screenshot / inference.

# 31. SORTIE FINALE

Crée réellement :

`agent_api_cavi_new_architecture.md`

Ne modifie aucun autre fichier.

Dans ta réponse finale, affiche uniquement :

✓ Audit Cavi + architecture IA terminé
✓ Plan d’intégration généré : agent_api_cavi_new_architecture.md
✓ Legacy Cavi analysé
✓ Architecture cible définie
✓ Plan prêt pour Claude Sonnet

Puis ajoute au maximum 5 lignes avec :

- nombre de fonctionnalités Cavi identifiées ;
- nombre déjà migré ;
- nombre restant à migrer ;
- nombre de risques P0/P1 ;
- principal changement architectural recommandé.
```

Cette version est plus sûre que de demander simplement « intégrer `cavi/` ». Le point essentiel est de faire produire à Opus une **matrice de parité** avant toute migration : les éléments disponibles indiquent déjà que l’application principale possède une orchestration IA centralisée dans `ai/service.py` et `ai/client.py`, tandis que certaines fonctionnalités issues de Cavi semblent avoir déjà été intégrées dans les flux actuels. :chatgpt-content-reference{index="0"} :chatgpt-content-reference{index="1"}

J’ai également intégré un point important révélé par l’audit disponible : l’architecture possède déjà plusieurs routeurs IA et des flux gouvernés, mais certaines routes `/api/ai/*` sont signalées comme échappant au quota. Le prompt demande donc de **séparer la correction obligatoire de Cavi du durcissement global recommandé**, afin que Sonnet ne transforme pas la migration en refonte complète du backend. :chatgpt-content-reference{index="2"}

Enfin, la cible imposée reste cohérente avec l’architecture documentée du projet : **Next.js → FastAPI → services → client LLM**, avec MongoDB et un runtime OCR séparé, plutôt qu’un deuxième chemin IA parallèle depuis Cavi. :chatgpt-content-reference{index="3"}