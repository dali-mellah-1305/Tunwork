# AI CV Generator

> Générateur de CV intelligent qui adapte **le contenu et le design** d'un CV à une offre d'emploi précise — sans jamais proposer de template prédéfini, et sans jamais inventer d'information.

**AI Resume Builder · Job Matching System · NLP Application · AI Design Generation Engine**

---

## Table des matières

1. [Présentation du projet](#1-présentation-du-projet)
2. [Contrainte principale : aucun template prédéfini](#2-contrainte-principale--aucun-template-prédéfini)
3. [Objectifs du projet](#3-objectifs-du-projet)
4. [Utilisateurs cibles](#4-utilisateurs-cibles)
5. [Parcours utilisateur](#5-parcours-utilisateur)
6. [Profil candidat](#6-profil-candidat)
7. [Import d'un CV PDF](#7-import-dun-cv-pdf)
8. [Import LinkedIn](#8-import-linkedin)
9. [Questions dynamiques](#9-questions-dynamiques)
10. [Règles anti-hallucination](#10-règles-anti-hallucination)
11. [Analyse du poste](#11-analyse-du-poste)
12. [Validation de l'analyse du poste](#12-validation-de-lanalyse-du-poste)
13. [Matching CV / Job](#13-matching-cv--job)
14. [Génération du contenu par IA](#14-génération-du-contenu-par-ia)
15. [AI Design Generation Engine](#15-ai-design-generation-engine)
16. [Variables du moteur de design](#16-variables-du-moteur-de-design)
17. [Gestion du niveau de confiance](#17-gestion-du-niveau-de-confiance)
18. [Explicabilité de l'IA](#18-explicabilité-de-lia)
19. [Modification conversationnelle](#19-modification-conversationnelle)
20. [Quality Gate](#20-quality-gate)
21. [Export](#21-export)
22. [Architecture générale](#22-architecture-générale)
23. [Stack technique officielle](#23-stack-technique-officielle)
24. [Architecture IA](#24-architecture-ia)
25. [Structure du repository](#25-structure-du-repository)
26. [Installation](#26-installation)
27. [Configuration](#27-configuration)
28. [Utilisation](#28-utilisation)
29. [Exemples de prompts](#29-exemples-de-prompts)
30. [Format des entrées](#30-format-des-entrées)
31. [Format des sorties](#31-format-des-sorties)
32. [API](#32-api)
33. [Sécurité](#33-sécurité)
34. [Tests](#34-tests)
35. [Critères de qualité](#35-critères-de-qualité)
36. [Limites](#36-limites)
37. [Roadmap](#37-roadmap)
38. [Contribution](#38-contribution)
39. [Licence](#39-licence)
40. [Éléments encore à confirmer](#40-éléments-encore-à-confirmer)

---

## 1. Présentation du projet

**AI CV Generator** est une application web qui génère un CV complet — contenu **et** mise en page — à partir du profil d'un candidat et d'une offre d'emploi ciblée.

### La problématique utilisateur

Créer un CV pertinent demande aujourd'hui trois compétences distinctes que peu de candidats possèdent simultanément :

- **Savoir quoi écrire** : quelles expériences mettre en avant, comment les formuler, quels mots-clés employer pour un poste donné.
- **Savoir comment le présenter** : quelle structure, quelle hiérarchie visuelle, quelle densité d'information selon le secteur et le niveau de séniorité.
- **Savoir rester lisible par les machines** : la majorité des candidatures passe par un ATS (Applicant Tracking System) qui parse le document avant tout regard humain.

Les outils existants apportent une réponse partielle : ils proposent un **catalogue de templates** dans lequel l'utilisateur choisit lui-même. Le résultat est un CV visuellement propre mais **générique**, identique à des milliers d'autres, et non adapté à l'offre visée.

### La solution proposée

AI CV Generator supprime l'étape du choix de template. L'application :

1. Construit un **profil candidat structuré** (import PDF, import LinkedIn ou saisie guidée).
2. **Analyse l'offre d'emploi** par NLP : compétences, mots-clés, secteur, séniorité.
3. **Compare** le profil et l'offre pour produire un **Match Score** expliqué.
4. **Génère le contenu** adapté au poste, sans jamais inventer de fait.
5. **Génère le design** automatiquement, via une `DesignSpecification` déduite du contexte.
6. **Contrôle la qualité** (contenu, layout, ATS) avant export en PDF ou DOCX.

### Valeur ajoutée

| Apport | Description |
|---|---|
| Design contextuel | La mise en page est une **décision IA justifiée**, pas un choix esthétique laissé à l'utilisateur. |
| Adaptation à l'offre | Chaque CV est généré pour **une offre précise**, pas pour un poste générique. |
| Fiabilité | Politique **anti-hallucination stricte** : aucune information non fournie par l'utilisateur n'est produite. |
| Explicabilité | Chaque décision de contenu et de design est **expliquée** à l'utilisateur. |
| Compatibilité ATS | Les contraintes ATS sont une **variable d'entrée** du moteur de design, pas un correctif a posteriori. |

---

## 2. Contrainte principale : aucun template prédéfini

> **Aucun template prédéfini n'est proposé à l'utilisateur.** C'est la contrainte structurante du projet.

L'application **ne propose pas** et **ne proposera pas** d'écran de sélection de type :

- ~~Template Moderne~~
- ~~Template Data~~
- ~~Template Étudiant~~
- ~~Template Marketing~~
- ~~Tout autre template prédéfini~~

Le design est **généré automatiquement par l'IA**, à partir du contexte réel de la candidature. Les éléments utilisés pour produire ce design sont :

| Élément | Rôle dans la décision de design |
|---|---|
| **Profil candidat** | Volume et nature des informations disponibles |
| **Offre d'emploi** | Attentes implicites du recruteur |
| **Poste ciblé** | Sections à prioriser |
| **Secteur professionnel** | Codes visuels attendus (tech, finance, création, académique…) |
| **Niveau de séniorité** | Junior → mise en avant formation/projets ; senior → mise en avant expérience/impact |
| **Quantité d'informations** | Nombre de colonnes, densité, pagination |
| **Prompt utilisateur** | Ajustements explicites demandés en langage naturel |
| **Contraintes ATS** | Limites imposées sur la structure, les polices et les éléments graphiques |

---

## 3. Objectifs du projet

### Objectif principal

Produire, pour un candidat et une offre donnés, un CV **pertinent, honnête, lisible par un humain comme par un ATS**, dont la mise en page est générée automatiquement et justifiée.

### Objectifs fonctionnels

- [ ] Collecter les informations candidat
- [ ] Importer un CV existant
- [ ] Permettre une saisie guidée
- [ ] Analyser une offre d'emploi
- [ ] Extraire les compétences
- [ ] Extraire les mots-clés
- [ ] Détecter le secteur
- [ ] Détecter la séniorité
- [ ] Comparer CV et offre
- [ ] Calculer un Match Score
- [ ] Générer le résumé professionnel
- [ ] Reformuler les expériences
- [ ] Générer le contenu
- [ ] Générer automatiquement le design
- [ ] Contrôler la qualité
- [ ] Prévisualiser le CV
- [ ] Modifier le CV
- [ ] Exporter le CV

---

## 4. Utilisateurs cibles

- **Étudiants** — peu d'expérience, beaucoup de projets et de formation à valoriser.
- **Jeunes diplômés** — première structuration professionnelle du parcours.
- **Demandeurs d'emploi** — besoin d'adapter rapidement un CV à plusieurs offres.
- **Professionnels** — mise à jour et ciblage d'un CV existant.
- **Personnes en reconversion** — besoin de traduire une expérience passée vers un nouveau vocabulaire métier.
- **Cadres** — mise en avant de l'impact et des responsabilités.
- **Profils seniors** — arbitrage sur la densité et l'ancienneté des expériences à conserver.

> **Évolution future possible :** un espace **recruteur** (analyse de candidatures, matching inverse). Hors périmètre du MVP.

---

## 5. Parcours utilisateur

```text
Landing Page
    │
    ├─▶ Démo (optionnelle, sans compte)
    │
    ▼
Onboarding / création de compte
    │
    ▼
Création du profil candidat
    ├─ Import PDF
    ├─ Import LinkedIn
    └─ Saisie guidée
    │
    ▼
Questions dynamiques (uniquement sur les manques détectés)
    │
    ▼
Saisie du poste cible + offre d'emploi
    │
    ▼
Analyse de l'offre (NLP)
    │
    ▼
Validation utilisateur de l'analyse
    │
    ▼
Matching CV / Job  →  Match Score + compétences manquantes
    │
    ▼
Génération du contenu (IA)
    │
    ▼
Génération du design (DesignSpecification)
    │
    ▼
Prévisualisation
    │
    ├─▶ Modifications conversationnelles ──┐
    │                                      │
    │◀─────────────────────────────────────┘
    ▼
Quality Gate (contenu / layout / ATS)
    │
    ▼
Export PDF / DOCX
```

### Détail des étapes

| Étape | Description |
|---|---|
| **Landing Page** | Présentation de la proposition de valeur, insistance sur l'absence de templates à choisir. |
| **Démo optionnelle** | Parcours de découverte avec un profil d'exemple, sans création de compte. |
| **Onboarding** | Création de compte, explication du fonctionnement en 3 étapes (profil → offre → CV). |
| **Import PDF** | Upload d'un CV existant, extraction et pré-remplissage du profil. |
| **Import LinkedIn** | Fonctionnalité optionnelle/avancée — voir [§8](#8-import-linkedin). |
| **Saisie guidée** | Formulaires progressifs section par section. |
| **Questions dynamiques** | L'IA ne pose que les questions correspondant à des informations réellement manquantes. |
| **Poste cible** | Titre du poste et, si disponible, l'offre complète (copier-coller). |
| **Analyse de l'offre** | Extraction NLP structurée des attentes de l'offre. |
| **Validation utilisateur** | L'utilisateur valide, corrige ou supprime les éléments extraits. |
| **Matching** | Calcul lexical + sémantique, affichage du Match Score et des écarts. |
| **Génération du contenu** | Résumé professionnel, reformulation des expériences, réorganisation des compétences. |
| **Génération du design** | Production de la `DesignSpecification` et du rendu HTML/CSS. |
| **Prévisualisation** | Rendu fidèle au PDF final, avec les explications des décisions IA. |
| **Modifications conversationnelles** | Ajustements en langage naturel, versionnés. |
| **Contrôle qualité** | Quality Gate — corrections proposées et validées par l'utilisateur. |
| **Export** | PDF, DOCX, sauvegarde et versioning. |

---

## 6. Profil candidat

Le profil candidat est le **socle de vérité** de l'application. Rien de ce qui n'y figure pas ne peut apparaître dans un CV généré.

| Bloc | Contenu |
|---|---|
| **Informations personnelles** | Nom, prénom, email, téléphone, ville / localisation, disponibilité. |
| **Formations** | Diplôme, établissement, dates, mention, spécialisation. |
| **Expériences professionnelles** | Poste, entreprise, dates, lieu, missions, réalisations, technologies. |
| **Compétences** | Hard skills, soft skills, outils, niveau déclaré. |
| **Langues** | Langue et niveau (auto-évalué ou certifié). |
| **Projets** | Titre, description, rôle, technologies, lien, résultat. |
| **LinkedIn** | URL du profil. |
| **GitHub** | URL du profil. |
| **Portfolio** | URL du site personnel ou book. |
| **Objectif professionnel** | Intention de carrière déclarée par le candidat. |

---

## 7. Import d'un CV (PDF, image ou DOCX)

### Pipeline

```text
Upload PDF/image ──▶ EasyOCR (lignes + bbox) ──▶ reconstruction de blocs/colonnes
Upload DOCX      ──▶ extraction python-docx  ──▶ texte natif
                                      │
                                      ▼
                   structuration IA avec preuves par bloc
                                      │
                                      ▼
                   brouillon vérifiable ──▶ nouveau CV
```

EasyOCR tourne dans le runtime HTTP séparé [`ocr-runtime/`](ocr-runtime/README.md),
jamais dans le processus FastAPI. Tous les PDF et toutes les images passent par
le pipeline complet. EasyOCR ne fait que détection + reconnaissance ligne par
ligne (pas d'analyse de mise en page comme l'ancien pipeline PaddleOCR-VL) :
le backend reconstruit colonnes et paragraphes à partir des coordonnées
(`backend/app/services/ocr_layout.py`). Un PDF dont la couche texte est
lisible peut retomber sur `pypdf` lorsque l'OCR est indisponible; le DOCX
reste natif.

L'import conserve l'ordre des pages et blocs reconstruits, les colonnes, les
coordonnées et la confiance de reconnaissance OCR (moyenne des lignes d'un
bloc). Contrairement à PaddleOCR-VL, EasyOCR ne fait pas de détection de mise
en page dédiée : `layout_confidence` reste donc `null`. Les preuves sont
montrées avant validation puis supprimées; elles ne sont pas persistées dans
le CV.

### Fallbacks

| Situation | Comportement de l'application |
|---|---|
| **Document vide, corrompu ou de plus de cinq pages** | Rejet explicite en `422`. |
| **OCR occupé ou indisponible** | `503`; fallback texte uniquement pour un PDF textuel lisible. |
| **Délai OCR dépassé** | `504`, sans résultat partiel présenté comme complet. |
| **IA indisponible ou texte supérieur à 60 000 caractères** | Texte OCR conservé, `ai_structured=false`, reprise manuelle. |
| **Champ sans preuve, conflit ou confiance < 0,6** | Valeur laissée vide; entre 0,6 et 0,8 elle est signalée à vérifier. |

> Aucune information non extraite n'est **complétée par déduction**. Un champ
> non trouvé reste vide. Les dates partielles conservent leur précision et
> l'interface n'affiche jamais un jour inventé.

---

## 8. Import LinkedIn

L'import LinkedIn est présenté comme une **fonctionnalité optionnelle et avancée**, positionnée en [Phase 7](#phase-7--version-avancée) de la roadmap.

### Limites connues

| Limite | Impact |
|---|---|
| **Profil privé** | Aucune donnée accessible sans consentement explicite. |
| **API** | L'accès aux données de profil est restreint et soumis à validation par LinkedIn. |
| **Authentification** | Nécessite un flux OAuth et une application approuvée. |
| **Conditions d'utilisation** | Le scraping est contraire aux CGU de LinkedIn — il n'est pas envisagé. |

### Solution alternative retenue

- **Copier-coller** du contenu du profil dans un champ dédié, puis parsing par le `Candidate Parser`.
- **Export du profil LinkedIn** (archive de données fournie par LinkedIn à l'utilisateur), importée comme fichier.

---

## 9. Questions dynamiques

Après la constitution initiale du profil, l'IA identifie les informations **importantes et manquantes**, puis pose uniquement les questions nécessaires.

**Principes :**

- Détecter les informations importantes manquantes (au regard du poste ciblé).
- Poser **uniquement** les questions nécessaires — pas de questionnaire exhaustif systématique.
- Permettre à l'utilisateur de répondre librement.
- Proposer systématiquement l'option **`Passer`**.
- Proposer systématiquement l'option **`Je ne sais pas`**.
- **Ne jamais inventer une réponse**, y compris lorsque la question reste sans réponse.

**Exemple :**

```text
Le poste mentionne « pipelines de données ». Vos expériences ne précisent pas
d'outil d'orchestration.

Avez-vous utilisé un outil de type Airflow, Dagster ou équivalent ?

[ Répondre ]   [ Passer ]   [ Je ne sais pas ]
```

Si l'utilisateur choisit `Passer` ou `Je ne sais pas`, **rien n'est ajouté au profil**, et la compétence reste marquée comme manquante dans le matching.

---

## 10. Règles anti-hallucination

> **Tolérance zéro.** Une information non fournie par l'utilisateur ne peut pas apparaître dans un CV généré.

L'IA ne doit **jamais inventer** :

- [x] une **compétence**
- [x] une **expérience**
- [x] un **diplôme**
- [x] une **certification**
- [x] une **entreprise**
- [x] une **technologie**
- [x] un **résultat**
- [x] un **chiffre**
- [x] un **nombre d'années d'expérience**

**Règle de confirmation :** toute information incertaine — déduite, inférée ou ambiguë — doit faire l'objet d'une **demande de confirmation explicite** à l'utilisateur avant d'être intégrée au CV.

Ces règles sont appliquées à trois niveaux :

1. **Prompt** — instructions systèmes et contraintes de sortie structurée.
2. **Validation Engine** — vérification que chaque fait du CV généré est traçable jusqu'au profil.
3. **Tests** — suite de [tests anti-hallucination](#34-tests) dédiée.

---

## 11. Analyse du poste

### Entrées possibles

- Saisie du **titre du poste**
- Saisie de la **description du poste**
- **Copier-coller** d'une offre d'emploi complète

### Éléments extraits

| Champ | Description |
|---|---|
| `job_title` | Intitulé normalisé du poste |
| `sector` | Secteur professionnel détecté |
| `seniority` | Niveau de séniorité attendu |
| `hard_skills` | Compétences techniques |
| `soft_skills` | Compétences comportementales |
| `tools` | Outils et technologies cités |
| `responsibilities` | Responsabilités et missions |
| `keywords` | Mots-clés à réutiliser (pertinents ATS) |
| `experience_required` | Expérience demandée |
| `education_required` | Formation demandée |

---

## 12. Validation de l'analyse du poste

L'analyse produite par le NLP n'est **jamais considérée comme acquise**. Elle est présentée à l'utilisateur, qui peut :

- **Valider** l'analyse dans son ensemble
- **Modifier** une compétence extraite
- **Supprimer** une information incorrecte
- **Corriger le secteur** détecté
- **Corriger la séniorité** détectée

Cette validation conditionne les étapes suivantes : le matching et la génération du design s'appuient sur la version **validée** de l'analyse, pas sur la version brute.

---

## 13. Matching CV / Job

Le matching combine deux approches complémentaires.

### 13.1 Matching lexical

- Comparaison directe des compétences du CV et de celles de l'offre.
- Identification des **compétences présentes**.
- Identification des **compétences manquantes**.
- Calcul d'un **score simple** basé sur le taux de recouvrement.

### 13.2 Matching sémantique

- Vectorisation des compétences et descriptions via des **embeddings**.
- Mesure de proximité par **Cosine Similarity**.
- Bibliothèque : **Sentence Transformers**.
- Permet de rapprocher des formulations différentes désignant la même réalité (par ex. « gestion de projet » ↔ « pilotage de projet »).

### 13.3 Match Score

Le **Match Score** agrège le score lexical, le score sémantique et des règles métier. Il est présenté avec :

- le score global,
- le détail des compétences couvertes et manquantes,
- une explication des écarts.

> ⚠️ **Le Match Score n'est pas une probabilité d'embauche.** C'est un indicateur d'alignement entre le contenu du profil et le contenu de l'offre. Cette mention doit apparaître dans l'interface, à côté du score.

---

## 14. Génération du contenu par IA

L'`AI Content Engine` produit et adapte le texte du CV :

- **Générer le résumé professionnel** aligné avec le poste ciblé.
- **Reformuler les expériences** pour les rendre plus lisibles et plus percutantes.
- **Améliorer les descriptions** (concision, structure, cohérence).
- **Utiliser des verbes d'action**.
- **Adapter le vocabulaire** au poste ciblé et au secteur détecté.
- **Réorganiser les compétences** par pertinence vis-à-vis de l'offre.
- **Mettre en avant les projets pertinents**.

> **Contrainte absolue : ne modifier aucun fait réel.** Dates, intitulés, entreprises, diplômes, chiffres et technologies restent strictement ceux du profil candidat. La reformulation porte sur la **forme**, jamais sur le **fond**.

---

## 15. AI Design Generation Engine

> **C'est le cœur différenciant du projet.**

Le moteur de design ne sélectionne pas un template : il **produit une `DesignSpecification`**, c'est-à-dire une description structurée de la mise en page à appliquer, à partir du contexte de la candidature. Cette spécification est ensuite rendue en HTML/CSS puis en PDF.

### Éléments déterminés automatiquement

| Dimension | Exemples de décisions |
|---|---|
| **Nombre de colonnes** | 1 colonne (ATS strict, profil dense) / 2 colonnes (profil avec compétences et langues nombreuses) |
| **Ordre des sections** | Expérience avant formation pour un senior ; formation et projets avant expérience pour un étudiant |
| **Priorité des sections** | Poids visuel accordé à chaque bloc |
| **Typographie** | Familles, tailles, graisses, hiérarchie des titres |
| **Espacements** | Marges, interlignes, séparation entre blocs |
| **Densité** | Compacte, standard ou aérée selon le volume de contenu |
| **Alignement** | Alignement des dates, des titres, des puces |
| **Style visuel** | Sobriété, usage ou non d'accents colorés, filets, encadrés |
| **Contraintes ATS** | Interdiction des colonnes complexes, tableaux, images ou polices exotiques lorsque la compatibilité ATS est prioritaire |

### Exemple de `DesignSpecification`

```json
{
  "layout": {
    "columns": 1,
    "density": "standard",
    "page_target": 1
  },
  "sections_order": [
    "header",
    "summary",
    "experience",
    "skills",
    "education",
    "projects",
    "languages"
  ],
  "sections_priority": {
    "experience": "high",
    "skills": "high",
    "education": "medium",
    "projects": "medium",
    "languages": "low"
  },
  "typography": {
    "heading_font": "à confirmer",
    "body_font": "à confirmer",
    "base_size_pt": 10.5,
    "heading_scale": 1.35
  },
  "spacing": {
    "page_margin_mm": 15,
    "section_gap_mm": 6,
    "line_height": 1.35
  },
  "alignment": "left",
  "visual_style": "sober",
  "ats": {
    "strict": true,
    "allow_multicolumn": false,
    "allow_icons": false,
    "allow_tables": false
  },
  "rationale": {
    "columns": "Volume de contenu compatible avec une page en colonne unique ; ATS strict demandé.",
    "sections_order": "Séniorité confirmée : l'expérience est placée avant la formation."
  }
}
```

---

## 16. Variables du moteur de design

La `DesignSpecification` est calculée à partir des variables suivantes :

| Variable | Influence principale |
|---|---|
| **Secteur professionnel** | Style visuel, degré de sobriété |
| **Séniorité** | Ordre et priorité des sections |
| **Expérience** | Volume et profondeur du bloc expérience |
| **Projets** | Présence, position et poids de la section projets |
| **Compétences** | Format d'affichage (liste, colonnes, groupes) |
| **Volume de contenu** | Densité, nombre de colonnes, pagination |
| **Offre** | Sections à mettre en avant, mots-clés à rendre visibles |
| **Prompt utilisateur** | Ajustements explicites demandés |
| **Contraintes ATS** | Restrictions structurelles et typographiques |

---

## 17. Gestion du niveau de confiance

Le moteur de design évalue sa **confiance** avant de générer.

### Confiance élevée

Le contexte est clair (secteur identifié, séniorité cohérente, volume de contenu suffisant) → **génération directe**, sans interruption du parcours.

### Confiance moyenne ou faible

Le contexte est ambigu (secteur incertain, profil hybride, volume de contenu contradictoire avec l'objectif d'une page…) → l'IA :

1. **pose une question ciblée** à l'utilisateur,
2. **attend la réponse avant de générer**.

**Exemple :**

```text
Votre profil mêle des expériences en développement et en gestion de projet.
Sur quel axe souhaitez-vous que le CV soit orienté pour cette offre ?

[ Développement ]   [ Gestion de projet ]   [ Les deux, équilibré ]
```

---

## 18. Explicabilité de l'IA

Chaque génération est accompagnée d'explications lisibles, afin que l'utilisateur **comprenne les décisions de l'IA** :

- **Pourquoi une section est priorisée** — ex. « Votre expérience couvre 6 ans sur le poste visé : elle est placée en premier. »
- **Pourquoi un design a été choisi** — ex. « Colonne unique retenue : l'offre provient d'un grand groupe utilisant probablement un ATS strict. »
- **Pourquoi une compétence est mise en avant** — ex. « SQL apparaît 4 fois dans l'offre et figure dans deux de vos expériences. »
- **Pourquoi certaines informations sont moins prioritaires** — ex. « Vos expériences antérieures à 2015 sont regroupées pour tenir sur une page. »

Ces explications sont rendues dans l'interface de prévisualisation, à côté du CV, et stockées dans le champ `rationale` des sorties IA.

---

## 19. Modification conversationnelle

Après la première génération, l'utilisateur ajuste le CV **en langage naturel**.

### Exemples de prompts supportés

- `Rends le CV plus sobre`
- `Mets davantage mes projets Data en valeur`
- `Réduis le résumé`
- `Donne plus d'importance à mes expériences`
- `Fais tenir le CV sur une page`

### Comportement

| Type de demande | Effet |
|---|---|
| Demande portant sur le **texte** | Modification du contenu généré |
| Demande portant sur la **forme** | Modification de la `DesignSpecification` |
| Demande mixte | Modification des deux |

> Toute demande impliquant l'ajout d'une information absente du profil est **refusée** et redirigée vers une question de confirmation (voir [§10](#10-règles-anti-hallucination)).

### Versioning

Chaque modification crée une nouvelle **`CVVersion`**. Les versions précédentes sont conservées et l'utilisateur peut y revenir.

---

## 20. Quality Gate

Le Quality Gate s'exécute avant l'export et bloque la production d'un document défectueux.

### Vérification du contenu

- Détection des **doublons**
- Détection des **incohérences** (chronologie, intitulés, niveaux)
- Détection des **informations manquantes** critiques
- Détection des **hallucinations** — tout fait non traçable jusqu'au profil candidat

### Vérification du layout

- Détection des **débordements**
- Détection des **chevauchements**
- Vérification de la **taille des polices** (seuil minimal de lisibilité)
- Vérification des **coupures entre pages** (une section ou une expérience ne doit pas être coupée n'importe où)

### Vérification ATS

- Structure parsable
- Absence d'éléments bloquants lorsque le mode ATS strict est actif
- Présence des mots-clés validés

### Restitution

Les problèmes détectés sont affichés avec des **corrections proposées**. Ces corrections doivent être **validées par l'utilisateur** avant d'être appliquées.

---

## 21. Export

| Fonctionnalité | Description |
|---|---|
| **Export PDF** | Rendu React/HTML/CSS puis impression PDF du navigateur. Format de référence. |
| **Export DOCX** | Génération via `python-docx`, pour les candidatures exigeant un format éditable. |
| **Sauvegarde du CV** | Persistance en base MongoDB. |
| **Versioning** | Historique des versions (`CVVersion`), consultation et restauration. |
| **Partage par lien** | Lien de consultation du CV — *prévu, [Phase 7](#phase-7--version-avancée)*. |
| **Intégration ATS** | Envoi direct vers un ATS — *piste d'évolution, non engagée*. |

---

## 22. Architecture générale

### Vue d'ensemble

```text
                         UTILISATEUR
                              │
                              ▼
                       React / Next.js
                        FRONTEND WEB
                              │
                          REST API
                              │
                              ▼
                          FastAPI
                         BACKEND API
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
          ▼                   ▼                   ▼
      MongoDB           AI / NLP Engine        Renderer
          │                   │                   │
          │          ┌────────┼────────┐          │
          │          │        │        │          │
          │          ▼        ▼        ▼          │
          │         LLM   Matching   Design       │
          │                Engine    Engine       │
          │                                       │
          └───────────────────────────────────────┤
                                                  ▼
                                             PDF / DOCX
```

### Rôle de chaque brique

| Brique | Responsabilité |
|---|---|
| **Frontend (React / Next.js)** | Interface, formulaires, prévisualisation, dialogue conversationnel. Ne contient aucune logique métier IA. |
| **Backend API (FastAPI)** | Exposition REST, authentification, orchestration des services, persistance. |
| **OCR (EasyOCR)** | Reconnaissance des PDF/images en service HTTP séparé; pages, lignes et bbox (blocs/ordre de lecture reconstruits côté backend). |
| **MongoDB** | Stockage des utilisateurs, profils, offres, analyses, CV, versions, `DesignSpecification` et rapports qualité. |
| **Moteur IA (LLM)** | Génération du contenu rédactionnel et de la `DesignSpecification`, sous contraintes de sortie structurée. |
| **Moteur NLP** | Extraction des compétences, mots-clés, secteur et séniorité depuis les offres et les CV importés. |
| **Matching Engine** | Comparaison lexicale et sémantique profil ↔ offre, calcul du Match Score. |
| **Design Engine** | Production et validation de la `DesignSpecification`. |
| **Quality Engine** | Contrôles contenu / layout / ATS, production du `QualityReport`. |
| **Renderer** | Composant React `CvDocument`, aperçu HTML/CSS et impression PDF du navigateur. |

### Flux principal

```text
Next.js  ──HTTP/JSON──▶  FastAPI  ──Mongo──▶  MongoDB
                                │
                                ├──▶  NLP Engine        (spaCy / Transformers)
                                ├──▶  Matching Engine   (Sentence Transformers + Cosine Similarity)
                                ├──▶  LLM API           (à confirmer)
                                ├──▶  Design Engine     (DesignSpecification)
                                ├──▶  Quality Engine    (QualityReport)
                                ├──▶  EasyOCR           (service HTTP séparé)
                                └──▶  CvDocument        (React + impression navigateur)
```

---

## 23. Stack technique officielle

### Frontend — React / Next.js

- **React** pour les composants d'interface réutilisables.
- **Next.js** pour le routing, les pages principales et le rendu.
- Écrans à produire :
  - Formulaires de profil candidat
  - Page d'analyse d'offre
  - Page de matching
  - Espace de génération et de prévisualisation du CV
- Connexion aux API backend via une couche `services/` centralisée.

### Backend — Python / FastAPI

- **Python 3.9** et **FastAPI** exposent l'API. Aucun serveur Flask n'est utilisé.
- EasyOCR est isolé dans un service HTTP séparé (`ocr-runtime/`); il n'est pas
  une dépendance du processus backend.

Responsabilités backend :

- Création des **API REST**
- Gestion de l'**authentification**
- **CRUD** des profils et des CV
- Gestion des **offres d'emploi**
- Gestion de l'**import PDF**
- Gestion des **appels LLM**
- Gestion des **services NLP**
- Gestion du **Matching Engine**
- Gestion du **Design Engine**
- Gestion du **Quality Gate**
- Gestion des **exports PDF / DOCX**

### Base de données — MongoDB

- Modèle **documentaire** : un CV et ses sections répétables (expériences,
  formations, ...) sont imbriqués dans un seul document `cvs`, plutôt que
  répartis sur plusieurs tables.
- Pas de migrations de schéma : MongoDB n'impose pas de structure fixe.
- Connexion au backend via une couche d'accès dédiée (voir
  `app/database/mongo.py`).

Entités persistées : utilisateurs, profils candidats, CV, expériences, formations, compétences, langues, projets, offres d'emploi, analyses de poste, résultats de matching, versions de CV, `DesignSpecification`, rapports de qualité.

### API

- Architecture **REST**.
- Conventions de routes préfixées par domaine (`/auth`, `/profile`, `/job`, `/matching`, `/ai`, `/design`, `/quality`, `/export`).
- Formats **JSON** d'entrée et de sortie documentés en [§30](#30-format-des-entrées) et [§31](#31-format-des-sorties).
- Gestion explicite des **erreurs HTTP**.
- **CORS** configuré pour FastAPI; le navigateur utilise normalement le proxy same-origin Next.js.

### IA / NLP

| Usage | Technologie |
|---|---|
| NLP | `spaCy` / `Transformers` |
| Embeddings | `Sentence Transformers` |
| Matching | `Cosine Similarity` |
| Data Processing | `Pandas` / `NumPy` |
| LLM API | **à confirmer** |
| Prompt Engineering | Prompts systèmes versionnés dans le repository |
| Structured Output | Sorties JSON strictement schématisées et validées |

### Génération de documents

- **PDF** : `CvDocument` React + CSS d'impression + dialogue d'impression du navigateur.
- **DOCX** : `python-docx` est réservé à l'extraction native des CV importés;
  aucun export DOCX backend n'est actuellement exposé.

### Sécurité

- Authentification : **JWT**
- Hash des mots de passe : **bcrypt**
- **HTTPS**
- **Validation des données** en entrée
- **Contrôle des fichiers uploadés**

### DevOps

- **Docker**
- **Git**
- **GitHub**
- **`.env`** et **`.env.example`**

### Résumé de la stack

| Couche | Technologies |
|---|---|
| Frontend | React + Next.js |
| Backend | Python + Flask + FastAPI |
| Database | MongoDB |
| API | REST API |
| NLP | spaCy + Transformers |
| Embeddings | Sentence Transformers |
| Matching | Cosine Similarity + règles métier |
| Data Processing | Pandas + NumPy |
| IA générative | LLM API — **à confirmer** |
| PDF | React/HTML/CSS + impression navigateur |
| DOCX | python-docx |
| Authentification | JWT + bcrypt |
| DevOps | Docker + Git + GitHub |

---

## 24. Architecture IA

L'intelligence du système est découpée en huit composants, chaînés dans cet ordre :

| Composant | Entrée | Sortie | Rôle |
|---|---|---|---|
| **Candidate Parser** | PDF, texte LinkedIn, saisie | `candidate_profile` (JSON) | Extraire et structurer les informations du candidat. N'invente rien : les champs non trouvés restent vides. |
| **Job Analyzer** | Titre + description de l'offre | `job_analysis` (JSON) | Extraire compétences, mots-clés, secteur, séniorité, responsabilités. |
| **Profile Model** | `candidate_profile` | Profil normalisé | Normaliser et enrichir la représentation interne du candidat (dédoublonnage, normalisation des libellés de compétences). |
| **Matching Engine** | Profil normalisé + `job_analysis` | `matching` (JSON) | Matching lexical et sémantique, Match Score, compétences manquantes. |
| **Content Strategist** | Profil + `job_analysis` + `matching` | `content` (JSON) | Décider quoi dire et comment le dire ; générer résumé et reformulations. |
| **Design Strategist** | Contexte complet + `user_prompt` | `DesignSpecification` (JSON) | Décider de la mise en page et justifier chaque décision. |
| **Validation Engine** | `content` + `DesignSpecification` + profil | `quality` (JSON) | Vérifier la traçabilité des faits, la cohérence, le layout et la compatibilité ATS. |
| **Renderer** | `content` + `DesignSpecification` | HTML → PDF / DOCX | Produire le document final. |

---

## 25. Structure du repository

```text
ai-cv-generator/
│
├── frontend/                      # React / Next.js
│   ├── components/
│   ├── pages/                     # ou app/ selon architecture Next.js
│   ├── services/
│   ├── hooks/
│   ├── utils/
│   ├── styles/
│   └── public/
│
├── backend/                       # Python
│   ├── flask_app/
│   │   ├── routes/
│   │   ├── models/
│   │   ├── services/
│   │   └── config/
│   │
│   ├── fastapi_app/
│   │   ├── api/
│   │   ├── routers/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── config/
│   │
│   ├── services/
│   │   ├── ai/
│   │   ├── nlp/
│   │   ├── matching/
│   │   ├── design/
│   │   ├── quality/
│   │   └── export/
│   │
│   ├── database/
│   ├── utils/
│   └── tests/
│
├── database/                      # MongoDB
│   ├── migrations/
│   ├── seeds/
│   └── scripts/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── ai/
│   └── ats/
│
├── docs/
├── docker/
├── .env.example
├── docker-compose.yml
├── README.md
└── LICENSE
```

### `/frontend`

| Dossier | Contenu |
|---|---|
| `components/` | Composants React réutilisables (champs de formulaire, cartes de compétence, panneau d'explication IA, preview du CV). |
| `pages/` ou `app/` | Pages et routes Next.js : landing, onboarding, profil, offre, matching, génération, prévisualisation, export. |
| `services/` | Clients d'appel aux API backend, typage des payloads, gestion des erreurs HTTP. |
| `hooks/` | Hooks React (état du profil, cycle de génération, polling des tâches longues). |
| `utils/` | Fonctions utilitaires partagées. |
| `styles/` | Styles globaux de l'application. **Ne contient pas** les styles du CV généré : ceux-ci sont produits dynamiquement depuis la `DesignSpecification`. |
| `public/` | Ressources statiques. |

### `/backend`

| Dossier | Contenu |
|---|---|
| `flask_app/` | Application Flask : `routes/`, `models/`, `services/`, `config/`. |
| `fastapi_app/` | Application FastAPI : `api/`, `routers/`, `schemas/` (Pydantic), `services/`, `config/`. |
| `services/ai/` | Orchestration LLM, prompts, parsing des sorties structurées. |
| `services/nlp/` | Extraction de compétences, mots-clés, secteur, séniorité. |
| `services/matching/` | Matching lexical, embeddings, Cosine Similarity, Match Score. |
| `services/design/` | Construction et validation de la `DesignSpecification`. |
| `services/quality/` | Quality Gate : contenu, layout, ATS. |
| `frontend/components/cv-preview/` | Rendu `CvDocument` et impression PDF navigateur. |
| `database/` | Connexion MongoDB, modèles de domaine (`models_mongo/`). |
| `utils/` | Utilitaires transverses. |
| `tests/` | Tests backend. |

### `/database`

| Dossier | Contenu |
|---|---|
| `migrations/` | `scripts/migrate_postgres_to_mongodb.py` : reprise ponctuelle d'anciennes données PostgreSQL (MongoDB n'a pas de schéma à migrer). |
| `seeds/` | Jeux de données d'amorçage (référentiels de compétences, secteurs). |
| `scripts/` | Scripts d'initialisation, de sauvegarde et de maintenance. |

Les relations entre tables et les scripts d'initialisation sont documentés dans [`docs/`](docs/).

---

## 26. Installation

### Prérequis

| Outil | Version |
|---|---|
| Node.js | 20 ou plus récent (24 testé localement) |
| Python backend | 3.9 x64 |
| Python OCR | 3.9 x64, environnement séparé |
| MongoDB | 6 ou plus récent |
| Docker | optionnel, utilisé uniquement pour MongoDB |

### Récupération du projet

```bash
git clone <repository-url>
cd ai-cv-generator
```

### Configuration et MongoDB

```powershell
Copy-Item .env.example .env
docker compose up -d
```

Renseigner au minimum `JWT_SECRET_KEY` et, pour la structuration automatique,
`AI_API_KEY`. Le fichier `docker-compose.yml` ne lance que MongoDB
(`MONGODB_URI`, par défaut `mongodb://localhost:27017`). Un service MongoDB
déjà installé nativement (Windows service, etc.) convient aussi bien : seule
`MONGODB_URI` compte.

### Backend — FastAPI

```powershell
Set-Location backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```

MongoDB n'a pas de migrations de schéma à appliquer : les index utiles
(`users.email` unique, `cvs.user_id`, `cv_versions.cv_id`) sont créés
automatiquement à la connexion (voir `app/database/mongo.py`).

Pour reprendre d'anciennes données PostgreSQL (installation pré-migration),
voir `backend/scripts/migrate_postgres_to_mongodb.py`.

Le backend ne contient ni PyTorch ni EasyOCR : il dialogue avec le
service OCR en HTTP via `OCR_SERVICE_URL`.

### EasyOCR — CPU Windows

Dans un autre terminal :

```powershell
Set-Location ocr-runtime
.\setup.ps1
.\start.ps1
```

`setup.ps1` télécharge les modèles (détection + reconnaissance) dans le cache
local non versionné dès l'installation. Une fois le service prêt, le vérifier
depuis un second terminal :

```powershell
Set-Location ocr-runtime
.\warmup.ps1
```

EasyOCR (CRAFT + CRNN) est nettement plus léger que l'ancien pipeline
PaddleOCR-VL (modèle vision-langage 0,9 Md de paramètres) : `start.ps1`
applique par défaut un seuil mémoire minimal de 2 Gio disponibles avant de
démarrer, indicatif et à ajuster après un premier warmup réussi.

Les détails CPU, la configuration (`runtime_config.yaml`) et le remplacement
futur par un service GPU privé sont documentés dans
[`ocr-runtime/README.md`](ocr-runtime/README.md). La GeForce MX330 locale
n'est pas utilisée.

### Frontend — Next.js

```powershell
Set-Location frontend
npm install
npm run dev
```

Le navigateur utilise le proxy same-origin `/api/*`. L'import dispose d'un
timeout client de 420 secondes; le proxy Next.js attend 450 secondes.

---

## 27. Configuration

### Variables d'environnement

| Variable | Description | Exemple |
|---|---|---|
| `MONGODB_URI` | Chaîne de connexion MongoDB | `mongodb://localhost:27017` |
| `MONGODB_DB_NAME` | Base MongoDB utilisée | `tunwork` |
| `LLM_API_KEY` | Clé d'accès à l'API du LLM | *à confirmer* |
| `JWT_SECRET` | Secret de signature des tokens JWT | *valeur aléatoire longue* |

> Les autres variables seront ajoutées à ce tableau **au fur et à mesure qu'elles sont réellement utilisées** par le code. Aucune variable spéculative n'est documentée ici.

### Règles

- Le fichier `.env` est **exclu du versioning** (`.gitignore`).
- Le fichier `.env.example` liste **les noms** des variables, jamais leurs valeurs.
- **Aucune vraie clé API ne doit être commitée sur GitHub**, y compris dans l'historique, les tests ou la documentation.

---

## 28. Utilisation

Exemple complet d'un parcours de bout en bout :

**1. Créer un compte**

```http
POST /auth/register
{ "email": "candidat@example.com", "password": "..." }
```

**2. Créer ou importer le profil**

```http
POST /profile/import-pdf        # import d'un CV existant
# ou saisie guidée via l'interface
```

**3. Ajouter une offre**

Copier-coller l'offre dans l'interface, ou renseigner le titre du poste.

**4. Analyser l'offre**

```http
POST /job/analyze
{ "job_title": "Data Engineer", "job_description": "..." }
```

**5. Valider**

Vérifier et corriger les compétences, le secteur et la séniorité extraits.

**6. Calculer le matching**

```http
POST /matching/cv-job
```

→ Match Score, compétences présentes, compétences manquantes.

**7. Générer le CV**

```http
POST /ai/generate-content
POST /design/generate
```

**8. Modifier**

```http
POST /design/modify
{ "user_prompt": "Fais tenir le CV sur une page" }
```

**9. Vérifier**

```http
POST /quality/check
```

→ Rapport qualité et corrections proposées, à valider.

**10. Exporter**

```http
POST /export/pdf
POST /export/docx
```

---

## 29. Exemples de prompts

### Développeur Web

```text
Je vise un poste de Développeur Web Full Stack en startup.
Mets en avant mes projets React et mes contributions open source.
```

### Data Engineer

```text
Je postule à une offre de Data Engineer.
Priorise mes expériences sur les pipelines et le SQL,
et réduis la place de mes expériences hors data.
```

### Marketing

```text
Je vise un poste de Chargé de communication digitale.
Mets en avant mes campagnes et les résultats que j'ai renseignés.
```

### Modification de design

```text
Rends le CV plus sobre et fais-le tenir sur une page.
```

### Modification de contenu

```text
Réduis le résumé professionnel à trois lignes
et reformule ma dernière expérience avec des verbes d'action.
```

### Prompt interdit — nécessiterait d'inventer une information

```text
❌ « Ajoute 3 ans d'expérience en Python et une certification AWS. »
```

**Réponse attendue de l'application :**

```text
Cette information ne figure pas dans votre profil et ne peut pas être ajoutée
automatiquement.

Avez-vous effectivement 3 ans d'expérience en Python et une certification AWS ?
Si oui, ajoutez-les à votre profil pour qu'elles soient prises en compte.

[ Ajouter au profil ]   [ Annuler ]
```

L'IA ne complète jamais ce type de demande d'elle-même — voir [§10](#10-règles-anti-hallucination).

---

## 30. Format des entrées

### JSON candidat

```json
{
  "personal_info": {
    "first_name": "…",
    "last_name": "…",
    "email": "…",
    "phone": "…",
    "location": "…",
    "linkedin": "…",
    "github": "…",
    "portfolio": "…"
  },
  "professional_objective": "…",
  "experiences": [
    {
      "job_title": "…",
      "company": "…",
      "location": "…",
      "start_date": "YYYY-MM",
      "end_date": "YYYY-MM | null",
      "current": false,
      "missions": ["…"],
      "achievements": ["…"],
      "technologies": ["…"]
    }
  ],
  "education": [
    {
      "degree": "…",
      "institution": "…",
      "start_date": "YYYY-MM",
      "end_date": "YYYY-MM",
      "specialization": "…",
      "honors": "…"
    }
  ],
  "skills": {
    "hard_skills": [{ "name": "…", "level": "…" }],
    "soft_skills": ["…"],
    "tools": ["…"]
  },
  "languages": [{ "name": "…", "level": "…" }],
  "projects": [
    {
      "title": "…",
      "description": "…",
      "role": "…",
      "technologies": ["…"],
      "url": "…",
      "outcome": "…"
    }
  ]
}
```

### `target_job`

```json
{
  "job_title": "Data Engineer",
  "job_description": "Texte intégral de l'offre…",
  "company": "…",
  "location": "…",
  "source_url": "…"
}
```

### `user_prompt`

```json
{
  "user_prompt": "Fais tenir le CV sur une page et mets mes projets Data en avant."
}
```

> **Champs non renseignés :** un champ absent ou vide reste vide. Il n'est jamais complété par déduction — il déclenche éventuellement une [question dynamique](#9-questions-dynamiques).

---

## 31. Format des sorties

### `job_analysis`

```json
{
  "job_title": "Data Engineer",
  "sector": "Tech / Data",
  "seniority": "mid",
  "hard_skills": ["Python", "SQL", "ETL"],
  "soft_skills": ["Autonomie", "Communication"],
  "tools": ["Airflow", "dbt"],
  "responsibilities": ["Construire et maintenir des pipelines de données"],
  "keywords": ["pipeline", "data quality", "SQL"],
  "experience_required": "3 ans",
  "education_required": "Bac+5 informatique ou équivalent"
}
```

### `candidate_analysis`

```json
{
  "detected_sector": "Tech / Data",
  "detected_seniority": "mid",
  "years_of_experience": 3,
  "extracted_skills": ["Python", "SQL", "Pandas"],
  "content_volume": "medium",
  "missing_information": ["outil d'orchestration"]
}
```

### `matching`

```json
{
  "match_score": 74,
  "lexical_score": 68,
  "semantic_score": 80,
  "matched_skills": ["Python", "SQL"],
  "missing_skills": ["Airflow", "dbt"],
  "explanation": "Le profil couvre les compétences cœur de l'offre. Les outils d'orchestration cités dans l'offre ne figurent pas dans le profil.",
  "disclaimer": "Le Match Score n'est pas une probabilité d'embauche."
}
```

### `content`

```json
{
  "summary": "…",
  "experiences": [
    {
      "job_title": "…",
      "company": "…",
      "period": "…",
      "bullets": ["…"]
    }
  ],
  "skills_grouped": {
    "Langages": ["Python", "SQL"],
    "Données": ["Pandas", "NumPy"]
  },
  "highlighted_projects": ["…"],
  "rationale": {
    "summary": "Résumé aligné sur les responsabilités principales de l'offre.",
    "skills_grouped": "Regroupement par famille pour faciliter la lecture ATS."
  }
}
```

### `design`

Voir l'exemple complet de `DesignSpecification` en [§15](#15-ai-design-generation-engine).

### `quality`

```json
{
  "status": "warning",
  "content_issues": [
    {
      "type": "duplicate",
      "severity": "low",
      "message": "La compétence « SQL » apparaît deux fois.",
      "suggestion": "Supprimer l'occurrence dans la section Outils."
    }
  ],
  "layout_issues": [
    {
      "type": "overflow",
      "severity": "high",
      "message": "La section Projets déborde en page 2.",
      "suggestion": "Réduire la densité ou raccourcir deux descriptions."
    }
  ],
  "ats_issues": [],
  "hallucination_check": {
    "passed": true,
    "untraceable_facts": []
  }
}
```

### Exemple de sortie complète

```json
{
  "job_analysis": { "...": "voir ci-dessus" },
  "candidate_analysis": { "...": "voir ci-dessus" },
  "matching": { "...": "voir ci-dessus" },
  "content": { "...": "voir ci-dessus" },
  "design": { "...": "voir §15" },
  "quality": { "...": "voir ci-dessus" }
}
```

---

## 32. API

Toutes les routes renvoient du JSON et utilisent les codes HTTP standards.

### Authentification

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/auth/register` | Création d'un compte utilisateur. |
| `POST` | `/auth/login` | Authentification, retourne un token JWT. |

### CV

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/cv` | Créer un CV. |
| `GET` | `/cv` | Lister les CV de l'utilisateur. |
| `GET` | `/cv/{id}` | Récupérer un CV et ses versions. |
| `PUT` | `/cv/{id}` | Mettre à jour un CV. |
| `DELETE` | `/cv/{id}` | Supprimer un CV. |

### Profil

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/profile/import-pdf` | Importer un CV PDF et pré-remplir le profil. |
| `POST` | `/profile/analyze` | Analyser le profil (secteur, séniorité, volume, manques). |
| `GET` | `/profile/questions` | Obtenir les questions dynamiques à poser. |

### Offre d'emploi

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/job/analyze` | Analyser une offre et produire `job_analysis`. |

### Matching

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/matching/cv-job` | Calculer le Match Score et les écarts de compétences. |

### IA — contenu

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/ai/generate-summary` | Générer le résumé professionnel. |
| `POST` | `/ai/improve-experience` | Reformuler une expérience. |
| `POST` | `/ai/generate-content` | Générer l'ensemble du contenu du CV. |

### IA — design

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/design/generate` | Générer la `DesignSpecification`. |
| `POST` | `/design/regenerate` | Regénérer une nouvelle proposition de design. |
| `POST` | `/design/modify` | Modifier le design à partir d'un prompt utilisateur. |

### Qualité

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/quality/check` | Exécuter le Quality Gate et retourner le `QualityReport`. |

### Export

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/export/pdf` | Exporter le CV en PDF. |
| `POST` | `/export/docx` | Exporter le CV en DOCX. |

> Le détail des payloads d'entrée et de sortie de chaque route est décrit en [§30](#30-format-des-entrées) et [§31](#31-format-des-sorties).

---

## 33. Sécurité

### Application

- **HTTPS** obligatoire en production.
- **Hash des mots de passe** avec bcrypt — aucun mot de passe stocké en clair.
- **JWT** pour l'authentification des appels API.
- **Validation des entrées** systématique (schémas Pydantic côté FastAPI, validation explicite côté Flask).
- **Protection contre les injections SQL** — requêtes paramétrées / ORM, jamais de concaténation de SQL.
- **Vérification des fichiers uploadés** : type MIME, extension, taille maximale, contenu.
- **Gestion des permissions** : un utilisateur n'accède qu'à ses propres profils, CV et versions.
- **Protection des clés API** : chargées depuis l'environnement, jamais commitées ni renvoyées au frontend.

### Données personnelles

Un CV est un document contenant des **données personnelles**. Les points suivants doivent être définis et documentés :

- **Politique de conservation des CV** — durée de rétention. *À définir ([§40](#40-éléments-encore-à-confirmer)).*
- **Suppression des données** — suppression du compte et de toutes les données associées à la demande de l'utilisateur.
- **Règles de confidentialité** — usage des données, absence de réutilisation à d'autres fins.
- **RGPD** — droit d'accès, droit de rectification, droit à l'effacement, droit à la portabilité, information sur les traitements et sur la transmission de données à un fournisseur LLM tiers.

---

## 34. Tests

### Tests unitaires

- Parsing PDF
- Traitements NLP
- Extraction de compétences
- Calcul du Match Score
- Génération et comparaison d'embeddings
- Validité des sorties JSON (conformité au schéma)
- Design Engine (cohérence de la `DesignSpecification`)
- Quality Gate
- Export PDF
- Export DOCX

### Tests spécifiques

| Type | Objectif |
|---|---|
| **Tests anti-hallucination** | Vérifier que chaque fait du CV généré est traçable jusqu'au profil candidat, et qu'un prompt demandant une information inexistante est refusé. |
| **Tests ATS** | Vérifier qu'un PDF généré en mode ATS strict reste correctement parsable. |
| **Tests visuels** | Vérifier l'absence de débordement, de chevauchement et de coupure de section entre pages. |
| **Tests d'intégration** | Vérifier le flux complet `Frontend → API → MongoDB → IA → Export`. |

Arborescence : [`tests/unit/`](tests/unit/), [`tests/integration/`](tests/integration/), [`tests/ai/`](tests/ai/), [`tests/ats/`](tests/ats/).

---

## 35. Critères de qualité

| Critère | Exigence |
|---|---|
| **Informations inventées** | **Tolérance zéro.** |
| **JSON** | Toujours valide et conforme au schéma attendu. |
| **Lisibilité du CV** | Le CV doit être lisible sans effort par un humain. |
| **Structure** | Sections clairement identifiables et correctement hiérarchisées. |
| **Design contextuel** | Le design doit varier de façon justifiable selon le profil, le secteur et l'offre. |
| **Compatibilité ATS** | Compatibilité raisonnable, vérifiée par les tests ATS. |
| **Débordements PDF** | Aucun débordement dans le document exporté. |
| **Validation utilisateur** | Aucun export sans validation préalable de l'utilisateur. |
| **Latence** | La latence de génération est **mesurée** et suivie. Objectif chiffré *à confirmer*. |
| **Coût LLM** | Le coût LLM par génération est **mesuré** et suivi. |

---

## 36. Limites

- **Limites du LLM** — la qualité des sorties dépend du modèle retenu ; les résultats ne sont pas strictement déterministes d'une génération à l'autre.
- **Risques d'hallucination** — le dispositif anti-hallucination (prompts, Validation Engine, tests) réduit fortement le risque mais ne peut pas être garanti à 100 % ; d'où la validation utilisateur obligatoire avant export.
- **Limites de parsing PDF** — les PDF scannés, à mise en page complexe ou multi-colonnes peuvent être partiellement ou mal extraits.
- **Limites LinkedIn** — profils privés, restrictions d'API et conditions d'utilisation limitent fortement l'import automatique (voir [§8](#8-import-linkedin)).
- **Limites ATS** — les ATS sont nombreux, propriétaires et opaques ; la compatibilité est optimisée selon les bonnes pratiques connues, sans garantie sur un ATS spécifique.
- **Limites du Match Score** — indicateur d'alignement lexical et sémantique ; il ne mesure ni la qualité réelle du profil, ni l'adéquation humaine au poste.

> **Aucune embauche n'est garantie.** L'application améliore la préparation et le ciblage d'une candidature ; elle n'influence pas la décision du recruteur.

---

## 37. Roadmap

### Phase 1 — Fondations techniques

**Frontend — React / Next.js**
- [ ] Initialiser le projet React / Next.js
- [ ] Configurer la structure frontend
- [ ] Configurer le routing
- [ ] Créer le layout principal
- [ ] Créer les composants communs
- [ ] Créer les formulaires de profil candidat
- [ ] Configurer les appels aux API backend

**Backend — Flask / FastAPI**
- [ ] Initialiser le backend Python
- [ ] Configurer Flask
- [ ] Configurer FastAPI
- [ ] Définir le rôle respectif de Flask et FastAPI
- [ ] Créer les premières routes REST
- [ ] Configurer CORS
- [ ] Configurer la validation des requêtes
- [ ] Configurer la gestion des erreurs

**Database — MongoDB**
- [x] Installer / configurer MongoDB
- [x] Créer la base de données
- [x] Définir le modèle documentaire (documents imbriqués vs références)
- [x] Créer les index
- [x] Connecter MongoDB au backend

**Modèles de données initiaux**
- [ ] `User`
- [ ] `CandidateProfile`
- [ ] `CV`
- [ ] `Experience`
- [ ] `Education`
- [ ] `Skill`
- [ ] `Language`
- [ ] `Project`
- [ ] `JobOffer`
- [ ] `JobAnalysis`
- [ ] `MatchingResult`
- [ ] `CVVersion`
- [ ] `DesignSpecification`
- [ ] `QualityReport`

**Intégration**
- [ ] Connecter React / Next.js à Flask / FastAPI
- [x] Connecter Flask / FastAPI à MongoDB
- [x] Tester le flux `Frontend → API → MongoDB`
- [ ] Ajouter la première intégration LLM

### Phase 2 — NLP & Matching
- [ ] Analyse des offres
- [ ] Extraction des compétences
- [ ] Matching lexical
- [ ] Embeddings
- [ ] Cosine Similarity
- [ ] Match Score

### Phase 3 — AI Content Engine
- [ ] Résumé professionnel
- [ ] Reformulation
- [ ] Questions dynamiques
- [ ] Anti-hallucination

### Phase 4 — AI Design Engine
- [ ] Analyse secteur
- [ ] Analyse séniorité
- [ ] Design Specification
- [ ] Génération dynamique HTML/CSS
- [ ] Génération sans template sélectionnable

### Phase 5 — Quality Gate
- [ ] Validation contenu
- [ ] Validation design
- [ ] Validation ATS
- [ ] Corrections

### Phase 6 — Export
- [ ] PDF
- [ ] DOCX
- [x] Sauvegarde dans MongoDB
- [ ] Versioning

### Phase 7 — Version avancée
- [ ] LinkedIn
- [ ] Multilingue
- [ ] Multi-offres
- [ ] Assistant conversationnel
- [ ] Partage
- [ ] Historique
- [ ] Intégration ATS

> La **durée de chaque phase** et le **planning détaillé** restent à définir ([§40](#40-éléments-encore-à-confirmer)).

---

## 38. Contribution

### Branches

- `main` — branche stable.
- `develop` — branche d'intégration.
- `feature/<nom>` — nouvelle fonctionnalité.
- `fix/<nom>` — correction de bug.

### Conventions de commit

Format **Conventional Commits** :

```text
<type>(<scope>): <description>

feat(matching): ajoute le calcul de la Cosine Similarity
fix(pdf): corrige le débordement de la section projets
docs(readme): complète la section API
```

Types : `feat`, `fix`, `docs`, `refactor`, `test`, `chore`.

### Pull Request

1. Créer une branche depuis `develop`.
2. Ouvrir une Pull Request décrivant le changement et son impact.
3. Faire relire par au moins une personne.
4. **Les tests doivent passer avant tout merge.**

### Règles de revue de code

- Vérifier la conformité aux [règles anti-hallucination](#10-règles-anti-hallucination) pour tout code touchant à l'IA.
- Vérifier la validation des entrées pour tout nouveau endpoint.
- Vérifier l'absence de secret dans le diff.

### Conventions backend

- Python : PEP 8.
- Typage des signatures publiques.
- Schémas Pydantic pour toutes les entrées/sorties FastAPI.
- Logique métier dans `services/`, jamais dans les routes.

### Conventions frontend

- Composants fonctionnels React.
- Appels API centralisés dans `services/`, jamais directement dans les composants.
- Nommage explicite des composants et des hooks.

---

## 39. Licence

**À confirmer.**

La licence du projet n'est pas encore arrêtée. Une fois choisie :

- ajouter le fichier `LICENSE` à la racine du repository ;
- mettre à jour cette section avec le nom de la licence retenue.

---

## 40. Éléments encore à confirmer

| Sujet | Statut |
|---|---|
| Modèle LLM | À confirmer |
| Fournisseur LLM | À confirmer |
| Budget API LLM | À confirmer |
| Répartition des rôles entre Flask et FastAPI | À confirmer |
| Hébergement | À confirmer |
| Planning détaillé | À confirmer |
| Durée de chaque phase | À confirmer |
| Langues du MVP | À confirmer |
| Taille maximale des fichiers PDF | À confirmer |
| Nombre maximal de CV par utilisateur | À confirmer |
| Politique de conservation des données | À confirmer |
| Politique RGPD | À confirmer |
| Objectif de latence | À confirmer |
| SLA | À confirmer |
| Licence finale | À confirmer |
| Versions de Node.js, Python et MongoDB | À confirmer |

---

## Definition of Done — README.md

- [x] Le projet est clairement présenté
- [x] La problématique est expliquée
- [x] L'absence de templates prédéfinis est explicitement mentionnée
- [x] Le parcours utilisateur est documenté
- [x] Le NLP est documenté
- [x] Le Matching CV/Job est documenté
- [x] L'AI Content Engine est documenté
- [x] L'AI Design Engine est documenté
- [x] Le Quality Gate est documenté
- [x] L'architecture est présentée
- [x] La stack technique est précisée
- [x] Le frontend React / Next.js est documenté
- [x] Le backend Flask / FastAPI est documenté
- [x] MongoDB est documenté
- [x] Le flux React / Next.js → Flask / FastAPI → MongoDB est expliqué
- [x] La structure du repository est expliquée
- [x] L'installation est documentée
- [x] La configuration est documentée
- [x] Les entrées/sorties sont documentées
- [x] Les API sont documentées
- [x] La sécurité est documentée
- [x] Les tests sont présentés
- [x] Les limites sont clairement indiquées
- [x] La roadmap est présente
- [x] Les règles de contribution sont présentes
- [x] La licence est marquée `À confirmer`
- [x] Aucune information non validée n'a été inventée
