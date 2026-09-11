# Plan d'amélioration — Choix des modèles CV

> Document d'analyse et de planification, établi le 5 septembre 2026. Aucun changement applicatif n'est réalisé dans cette tâche. Les chemins sont relatifs à la racine du repository `D:/Travail Individuelle/Stage/AI_Cv_Genarator`.
>
> **Niveaux de preuve :** **[Code]** = comportement directement établi par les fichiers lus ; **[Exécution]** = observation dans l'environnement local ; **[Risque]** = conséquence plausible à reproduire ; **[Proposition]** = décision d'implémentation future. Les commentaires historiques des fichiers ne priment pas sur leur implémentation.

## 1. Résumé exécutif

La fonctionnalité possède déjà une base exploitable : neuf modèles, trois moteurs React de rendu, un catalogue Python centralisé, deux catégories de profils, des filtres, une comparaison descriptive, une prévisualisation sans écriture et une sélection versionnée. La refonte doit prolonger cette base, sans remplacer Next.js, React, CSS Modules, FastAPI, MongoDB ni Playwright.

Les changements prioritaires sont les suivants :

1. Fiabiliser l'application d'un modèle et l'export face aux sauvegardes en attente.
2. Corriger les problèmes de rendu : colonne principale exécutive trop étroite, confusion points/pixels, photo non pilotée par son réglage et styles de CV héritant des couleurs de l'application.
3. Remplacer la compression systématique sur une page par une politique de longueur explicite, lisible et paginée.
4. Présenter clairement **CV Étudiant** et **CV Professionnel**, avec des objectifs facultatifs, sans confondre statut professionnel, expérience et style graphique.
5. Faire de la grille illustrée et de l'aperçu réel les outils de décision ; conserver le modèle appliqué indépendamment du modèle examiné.
6. Vérifier les promesses ATS sur les exports réels, puis seulement afficher les badges correspondants.

**Périmètre :** bibliothèque, filtre de profil, cartes, comparaison, aperçu, layouts, réglages qui affectent ce rendu et export associé. Aucun chantier OCR, offres d'emploi, authentification, paiement ou refonte générale du dashboard.

**Limites de l'audit :** l'URL locale a répondu HTTP 200, mais le navigateur Chromium sans session a finalement été redirigé vers `/login`. Le contenu et le rendu authentifiés du CV nº 23 n'ont donc pas été vus. L'ouverture interactive de CVTounsi a échoué avec `ERR_NETWORK_ACCESS_DENIED` ; son contenu public indexé est accessible. Les constats visuels ci-dessous reposent sur le CSS et le JSX, sans prétendre être une inspection par captures du CV nº 23. Les vérifications qui nécessitent une session sont inscrites aux phases et critères de validation.

## 2. État actuel

### 2.1. Inspection effectuée et état du repository

- **[Exécution]** `http://localhost:3000/dashboard/23?section=template` : réponse HTTP 200 ; navigation Chromium puis redirection vers `http://localhost:3000/login`. Aucun compte créé, aucun jeton fabriqué, aucune modification du CV.
- **[Exécution]** plusieurs fichiers concernés sont déjà modifiés ou non suivis dans Git, notamment `TemplateAudienceFilter`, `CvPreviewStage`, `TemplateStep`, `TemplateCard` et `TemplatePreviewModal`. Ce plan décrit leur contenu de travail actuel, pas uniquement le dernier commit.
- **[Code]** aucune arborescence `frontend/src` : les sources se trouvent directement dans `frontend/app`, `frontend/components`, `frontend/context`, etc.
- **[Code]** frontend : Next.js `14.2.35`, React `18.3.1`, TypeScript `5.6.3`, CSS Modules et CSS global ; `@dnd-kit` pour les listes ; Vitest et Testing Library disponibles. Ces versions sont celles de `frontend/package.json`, pas une recommandation de mise à jour.
- **[Code]** backend : routes FastAPI, validation Pydantic, documents MongoDB ; catalogue de modèles versionné en Python. Export navigateur Playwright et export Word via `python-docx`.

Ne pas réinitialiser les modifications locales lors de l'implémentation. Réaliser des patches ciblés et relire les différences sur les fichiers effectivement touchés.

### 2.2. Chemin de rendu de la page

| Niveau | Fichier existant | Responsabilité observée |
| --- | --- | --- |
| Protection | `frontend/app/dashboard/layout.tsx` | Enveloppe les routes dans `ProtectedRoute`. |
| Session | `frontend/components/auth/ProtectedRoute.tsx` | Attend l'authentification puis redirige vers `/login` si nécessaire. |
| Route | `frontend/app/dashboard/[cvId]/page.tsx` | Valide l'identifiant numérique, monte `CvEditorProvider` et `CvEditorShell`. |
| État CV | `frontend/context/CvEditorContext.tsx` | Charge le CV, sauvegarde les champs, expose application de style et historique. |
| Composition | `frontend/components/cv-editor/CvEditorShell.tsx` | Lit `section=template`, affiche `TemplateStep`, le stepper et les actions. |
| Navigation | `frontend/components/cv-editor/wizardSteps.ts`, `frontend/components/cv-editor/editorSections.ts` | Définissent les étapes et sections reconnues. |
| Bibliothèque | `frontend/components/cv-editor/template/TemplateStep.tsx` | Charge catalogue/recommandation/groupes et orchestre filtres, sélection et aperçu. |
| Aperçu temporaire | `frontend/components/cv-editor/template/TemplatePreviewModal.tsx` | Charge le preset fusionné sans écriture, rend le CV avec le modèle examiné. |
| Scène A4 | `frontend/components/cv-preview/CvPreviewStage.tsx` | Zoom, ajustement à la largeur, feuille, chargement, erreurs, plein écran optionnel. |
| Document | `frontend/components/cv-preview/CvDocument.tsx` | Variables CSS de design, ajustement une page et dispatch vers le layout. |
| Revue finale | `frontend/components/cv-editor/CvReviewPanel.tsx` | Réutilise scène et document, propose export et finalisation. |
| Impression | `frontend/app/cv/[id]/print/page.tsx` | Affiche le même `CvDocument` à partir du CV sauvegardé. |

Le layout de l'éditeur est une grille `240px 1fr`, avec sidebar et éditeur défilants. L'éditeur a 32 px de padding. À 900 px et moins, la sidebar passe au-dessus, le shell retrouve une hauteur automatique et le padding devient 20 px. La sélection n'a actuellement **pas d'aperçu permanent juxtaposé** : celui-ci se trouve dans une modale.

La bibliothèque possède une grille `repeat(auto-fill, minmax(240px, 1fr))`, espacée de 16 px. Les catégories utilisent un composant distinct ; elles passent en une colonne à 640 px. Le dimensionnement doit être contrôlé à partir de l'espace utile dans l'éditeur, et non de la seule largeur de fenêtre.

### 2.3. Catalogue réel : neuf modèles, trois architectures

Source : `backend/app/services/cv_template_catalog.py`. Les états actifs et l'ordre ci-dessous sont les valeurs du registre ; les overrides MongoDB n'ont pas été interrogés dans une session authentifiée.

| ID existant | Nom | Moteur / structure | Publics inscrits au catalogue | ATS déclaré |
| --- | --- | --- | --- | --- |
| `executive_classic` | Exécutif Classique | `executive`, deux colonnes | expert, manager, recherche d'emploi | `risk` |
| `executive_modern` | Exécutif Moderne | `executive`, sidebar, timeline | expert, manager, freelance | `risk` |
| `executive_premium` | Exécutif Premium | `executive`, sidebar, densité spacious | senior, expert, manager | `risk` |
| `ats_canadian_classic` | Canadien Classique ATS | `ats`, une colonne | recherche d'emploi, expert, international | `safe` |
| `ats_canadian_modern` | Canadien Moderne ATS | `ats`, une colonne | recherche d'emploi, expert, international | `safe` |
| `ats_canadian_minimal` | Canadien Minimal ATS | `ats`, une colonne compacte | étudiant, stage, diplômé, junior | `safe` |
| `europass_classic` | Europass Classique | `europass`, une colonne | étudiant, stage, diplômé, alternant | `ok` |
| `europass_modern` | Europass Moderne | `europass`, bandeau | étudiant, diplômé, junior, freelance | `ok` |
| `europass_compact` | Europass Compact | `europass`, une colonne compacte | expert, recherche d'emploi, senior, international | `ok` |

Tous annoncent A4 et les langues `fr`/`en`. Les titres des sections effectivement lus sont en français : les métadonnées de langues ne démontrent pas à elles seules une localisation complète du rendu.

Le défaut est `europass_classic`, déclaré dans `frontend/types/cv.ts` et `backend/app/models_mongo/cv.py`. Le frontend garde un petit mapping synchrone ID → renderer dans `frontend/components/cv-preview/layouts/templateRenderer.ts`. Le reste du catalogue vient du serveur.

Les overrides administratifs autorisés dans `cv_template_overrides` portent sur `active`, `display_order`, `name`, `description`. Ne pas transformer les presets ou les composants React en données éditables arbitrairement en base.

### 2.4. Catégorisation et filtres existants

Deux groupes existent déjà :

- `early_career` : « Étudiants / Freelancers / Stagiaires », avec `student`, `intern`, `graduate`, `apprentice`, `junior`, `freelance`.
- `experienced` : « Experts / Job Seekers », avec `expert`, `manager`, `senior`, `job_seeker`, `international`.

Les groupes d'un modèle sont dérivés de ses tags. Dans le registre courant, le premier groupe contient quatre modèles et le second six ; `executive_modern` appartient aux deux. Ce total suppose tous les modèles actifs.

`TemplateAudienceFilter` utilise de vrais boutons, `aria-pressed`, des compteurs, une coche et « Voir tous les modèles ». Cliquer à nouveau sur le groupe actif remet le filtre à `null`.

Les filtres secondaires sont famille, ATS, sans photo, marché. Le code les affiche lorsque **le catalogue total dépasse six modèles**, pas selon le nombre restant après filtre, malgré le commentaire mentionnant les modèles visibles. « Compatible ATS » filtre uniquement `safe`, alors que les cartes nomment `ok` « Compatible ATS » : contradiction de vocabulaire.

### 2.5. Données, état et persistance

`TemplateStep` conserve localement : `templates`, `audienceGroups`, `recommendation`, `loadError`, `activeTab`, `audienceGroupId`, `filters`, `applyingId`, `previewId`. Il n'existe pas de store Redux/Zustand pour cette fonctionnalité ; le CV est dans le contexte React.

Séquence actuelle :

1. `GET /cv-templates?include_id=…` : inclut le modèle actuel même s'il a été désactivé.
2. `GET /cv-templates/recommendation?cv_id=…` : recommandation déterministe, principalement par marché et séniorité en Tunisie.
3. `GET /cv-templates/audience-groups` : définition des groupes ; son échec seul est toléré.
4. Aperçu : `GET /cv/{id}/style/preview?template_id=…` ; le serveur fusionne le preset avec les réglages sauvegardés du CV.
5. Sélection : `applyStyle({ template_id, label })` → `PATCH /cv/{id}/style` → version enregistrée → réponse CV complète → `setCv(updated)` → rafraîchissement des possibilités Annuler/Rétablir.

La sélection est persistée ; les filtres et le modèle examiné sont seulement locaux au composant. Un changement de catégorie ne modifie pas le CV. Si le modèle appliqué sort du filtre, un message le signale déjà : conserver ce comportement.

Le catalogue et la recommandation sont chargés dans le même `Promise.all`. L'échec de la recommandation masque actuellement toute la bibliothèque. L'erreur ne propose pas de bouton de reprise dans cette étape.

Le cache de la modale est un `Map<templateId, DesignSettings>`. Un second effet le vide lorsque `cv.id` ou `cv.design_settings` change, mais cet effet ne relance pas la requête affichée. De plus, une réponse annulée est ajoutée au cache avant le test `cancelled`. Ces interactions doivent être corrigées avant de réutiliser ce chargement dans un panneau permanent.

### 2.6. Aperçu et exports réels

`CvPreviewStage` possède déjà : feuille blanche 210 mm × au moins 297 mm, fond légèrement pointillé, ombre, facteur `transform: scale`, conteneur compensant les dimensions après scale, zoom manuel 25–150 % par pas de 10 points, bouton Ajuster, observation de taille et boundary d'erreur. L'ajustement actuel est **à la largeur**, limité à 100 %, pas à toute la hauteur de l'écran.

La modale borne le viewport à `70vh` et n'active pas `allowFullscreen`. La revue active le plein écran. Le stage affiche un document continu, pas plusieurs feuilles paginées. `PreviewPane.tsx` possède encore un ancien compteur `ceil(height / PAGE_HEIGHT_PX)` et un zoom différent, mais aucune utilisation de ce composant n'a été trouvée dans les imports JSX du frontend audité.

`useFitToOnePage` est exécuté pour tout CV : il réduit les espaces jusqu'à 55 %, les polices jusqu'à 90 %, puis applique un `zoom` CSS global **sans borne minimale**. Il ne consulte pas `target_length`, bien que le schéma accepte `one_page`, `two_pages` et `auto`.

Le backend attend `#cv-print-root[data-cv-fit-status="done"]`, puis produit le PDF par `page.pdf(format="A4", print_background=True)` ou les images par capture `full_page`. Le Word est construit séparément et ne reprend pas fidèlement le design ; il ne parcourt pas `sections_order` ni `hidden_sections` pour les sections standards. Un réglage visuel de masquage peut donc différer du contenu du DOCX.

### 2.7. Données métier déjà disponibles

`frontend/types/cv.ts` contient déjà identité, titre, résumé, objectif, expérience totale, poste ciblé, photo, coordonnées, liens GitHub/LinkedIn/portfolio/site et liens personnalisés. Les données riches comprennent :

- expériences : poste, employeur, contrat dont stage/alternance/freelance, dates avec précision, missions, réalisations, technologies ;
- formations : diplôme, établissement, spécialité, distinctions, description, projets ;
- projets : rôle, dates, description, résultats, technologies, URL et repository ;
- compétences catégorisées, niveau et ancienneté facultatifs ;
- langues avec échelles descriptives ou CECRL ;
- certifications : organisme, dates, identifiant et lien ;
- sections personnalisées : activités, associations, publications, bénévolat et autres.

Il n'existe pas de section PFE/PFA dédiée ni de champ `project_kind` dans le type projet lu. Réutiliser les projets et expériences existants avant de créer un nouveau sous-domaine. Aucun contenu académique ou résultat chiffré ne doit être inventé lors d'un changement de modèle.

## 3. Problèmes identifiés

P0 = critique pour intégrité/export ; P1 = important pour compréhension ou lisibilité ; P2 = amélioration ; P3 = optionnel. Un P0 marqué « risque » est un scénario à reproduire, pas une perte de données déjà observée sur le CV nº 23.

| ID | Problème et preuve | Impact utilisateur | Impact technique | Priorité |
| --- | --- | --- | --- | --- |
| M01 | **[Code/Risque]** `applyStyle` ne vide pas l'autosave avant de remplacer le CV local par la réponse serveur. Le payload de sauvegarde générale contient aussi les réglages et le modèle. | Dernière saisie momentanément perdue à l'écran ou ancien modèle réappliqué par une requête tardive. | Courses entre canaux et snapshots complets ; `CvEditorContext.tsx`. | P0 |
| M02 | **[Code/Risque]** `CvReviewPanel.handleDownload` exporte sans `flushPending`. | Téléchargement pouvant omettre les dernières modifications. | Export basé sur l'état serveur ; course avec debounce. | P0 |
| M03 | **[Code]** Réduction une page obligatoire, `target_length` ignoré, zoom final non borné. | CV long potentiellement illisible, choix « 2 pages » sans effet. | Moteur preview/export couplé à une hypothèse invalide. | P1 |
| M04 | **[Code]** `ExecutiveLayout` place `.main` avant `.sidebar`, mais sa grille vaut `30% 1fr`. | Expériences et descriptions longues dans la petite colonne ; compétences dans la grande. | Inversion structurelle ; la somme 30 % + gap réduit encore l'espace restant. | P1 |
| M05 | **[Code]** `body_size_pt` est injecté dans une variable suffixée `px`; plusieurs descendants utilisent leur propre taille fixe. | Réglage 10 pt rendu comme 10 px pour les éléments qui héritent ; réglage partiellement sans effet ailleurs. | Unités incohérentes, contrat de densité incomplet. | P1 |
| M06 | **[Code]** `show_photo` n'est pas consulté par les layouts Executive/Europass avant `PreviewHeader`. | Photo encore visible malgré un réglage de masquage. | Le header ne reçoit que `photo_url`; ATS force correctement `null`. | P1 |
| M07 | **[Code]** Titres secondaires, tags et headline utilisent des couleurs globales ; le headline force aussi une police serif italique. | Preset monochrome/ATS pas réellement monochrome ; identité des variantes brouillée. | `PreviewShared.module.css` et `PreviewHeader.module.css` contournent les variables de CV. | P1 |
| M08 | **[Code]** Catégories mélangent étudiant/freelance et expert/recherche d'emploi. | Freelance professionnel mal classé, junior professionnel peu identifiable. | Modèle de tags utilisé comme mélange d'axes. | P1 |
| M09 | **[Code]** Échec recommandation = échec bibliothèque ; erreur sans retry. | Impossible de choisir alors que le catalogue pourrait fonctionner. | Couplage `Promise.all`, état d'erreur persistant à réinitialiser. | P1 |
| M10 | **[Code/Risque]** Cache modale invalidé sans recalcul affiché ; réponses annulées pouvant repeupler le cache. | Aperçu correspondant à des réglages antérieurs. | Clé de cache trop étroite et cycle des effets fragile. | P1 |
| M11 | **[Code]** Pas de vraie pagination, marqueurs de fond seulement. | Aucun contrôle fiable des ruptures, du nombre de pages ou des pages vides. | `ceil(height / A4)` ne tient pas compte des blocs reportés en impression. | P1 |
| M12 | **[Code/Risque]** Deux badges absolus opposés en haut de carte. | « Recommandé » et « sélectionné » susceptibles de se chevaucher à petite largeur. | Pas de réservation de ligne commune ; reproduire sur carte à 240 px. | P2 |
| M13 | **[Code]** SVG de vignette schématique, pas un rendu de `CvDocument`. | Difficile de distinguer des variantes proches ; sidebars et police non fidèles. | Deux représentations à maintenir. | P1 |
| M14 | **[Code]** Comparaison statique de trois familles. | Impossible de comparer son CV avec deux modèles précis. | Tableau découplé du catalogue et de ses overrides. | P2 |
| M15 | **[Code]** Boutons de zoom 26 px ; aides dans `title`, textes de badges 10,5 px. | Lecture/toucher difficiles ; aides peu découvrables sur mobile. | Styles particuliers divergent des boutons partagés. | P1 |
| M16 | **[Code]** `Tabs` a `role=tab` mais pas de roving tabindex, flèches ou relations panneaux. | Interaction incomplète au clavier et au lecteur d'écran. | Correction du composant partagé avec vérification des consommateurs. | P1 |
| M17 | **[Code/Calcul]** `#8a8578` sur blanc : contraste 3,68:1 ; sur `#f5f3ed` : 3,32:1. | Petits textes de marché, dates et compteurs insuffisamment contrastés. | Token `--color-text-subtle` utilisé pour de l'information utile. | P1 |
| M18 | **[Code/Risque]** `justify-content:center` dans un viewport horizontalement scrollable. | Au fort zoom, bord gauche susceptible d'être inaccessible. | Débordement négatif du flex-item plus large ; tester/passer au centrage par marges auto. | P1 |
| M19 | **[Code]** `break-inside:avoid` sur section entière et entrée. | En mode multipage futur, grands blancs ou bloc trop long mal fragmenté. | La règle doit distinguer section, entrée et paragraphes fractionnables. | P1 |
| M20 | **[Code]** `@import` des polices placé après `:root`; plusieurs polices des presets ne sont pas chargées explicitement dans les sources lues. | Fallbacks et différences typographiques possibles entre machines/export. | Import CSS invalide à cet emplacement s'il arrive tel quel au navigateur ; sortie compilée à vérifier. | P1 |
| M21 | **[Code]** Métadonnées ATS statiques ; route de recommandation ne tient pas compte des overrides actifs. | Recommandation indisponible ou assurance ATS exagérée après personnalisation. | Recommandation et badges doivent consulter catalogue effectif et rendu. | P1 |
| M22 | **[Code]** Masquage/ordre standards non repris en DOCX. | Des sections volontairement cachées peuvent ressortir dans Word. | Projection de contenu différente entre export structuré et rendu React. | P0 |
| M23 | **[Code]** « Modifier mes informations » et « Changer [modèle] » utilisent le même `onEdit`, relié à l'étape précédente. | Depuis la revue, le bouton d'informations renvoie au choix de modèle. | Séparer les callbacks de navigation dans shell/revue. | P2 |
| M24 | **[Code]** Ordre ATS fixe expériences avant formation, indépendant de `sections_order`. | Priorités étudiantes impossibles à appliquer dans le modèle minimal existant. | L'ordre ne doit pas être verrouillé par une règle ATS non démontrée. | P1 |
| M25 | **[Code/Risque]** Boundary d'erreur non réinitialisé sur changement de modèle ; callbacks de fermeture instables peuvent relancer l'effet de focus de `Modal`. | Nouvel aperçu encore en erreur ou focus réinitialisé pendant un changement. | Clés de rendu et stabilité des callbacks à traiter. | P2 |

Ne pas traiter tous les P1 comme un unique gros refactoring. Les lots des sections 20–22 ordonnent les dépendances.

## 4. Architecture UX proposée

### 4.1. Structure retenue

**[Proposition]** Conserver l'étape « Modèle » du parcours actuel. À l'intérieur :

1. Titre « Choisissez la présentation de votre CV » et phrase courte sur la conservation des informations.
2. Rappel permanent « Modèle actuel : … » avec accès à son aperçu.
3. Deux sélecteurs principaux **CV Étudiant** et **CV Professionnel**, puis un accès discret « Tous les modèles ».
4. Sous-filtres facultatifs adaptés au groupe, plus « Filtres » pour les critères de mise en page.
5. Grille de modèles avec miniatures fidèles, description courte et états non ambigus.
6. Aperçu du modèle examiné à droite lorsque la largeur utile le permet ; modale dédiée sinon.
7. Action explicite « Utiliser ce modèle », puis navigation « Voir l'aperçu final ».

Le profil est un filtre de recherche. Le modèle examiné est une simulation. Seule l'action Utiliser écrit le choix. Changer de groupe, ouvrir l'aperçu, zoomer et comparer ne sauvegardent pas de style.

### 4.2. Choix du mode de présentation

| Option | Décision | Justification pour ce catalogue |
| --- | --- | --- |
| Grille de cartes avec miniatures | Retenue | Neuf modèles consultables sans navigation cachée ; facilite le balayage visuel. |
| Catégories principales | Retenues | Répondent au besoin de profil avec un vocabulaire compréhensible. |
| Objectifs/sous-filtres | Facultatifs | PFE, freelance et séniorité ne sont pas tous des étapes obligatoires. |
| Carousel principal | Écarté | Cache des possibilités ; navigation plus lente et comparaison difficile. |
| Aperçu réel interactif | Retenu | Permet d'évaluer ses propres descriptions, liens et volumes. |
| Comparaison simultanée A/B | P2 | Utile après stabilisation du rendu ; deux modèles maximum. |
| Recherche textuelle | P3 | Peu utile à neuf modèles ; reconsidérer au-delà d'environ vingt modèles distincts. |
| Favoris et tri par popularité | P3 | Nécessitent usage réel et persistance supplémentaire ; aucune donnée de popularité disponible. |

### 4.3. Modèle de décision

Le premier choix porte sur la priorité du contenu, le deuxième sur l'objectif, le troisième sur la présentation. Un étudiant peut utiliser un modèle professionnel et inversement. Aucun filtre ne rend le CV déjà enregistré invalide.

« Recommandé » doit être une indication contextualisée avec motif consultable. « Modèles recommandés pour… » ne doit pas nommer toute une liste simplement filtrée : remplacer par « Modèles adaptés à… ». Ne pas imposer Europass à toute candidature européenne ni Exécutif à toute candidature tunisienne.

## 5. Parcours utilisateur proposé

### 5.1. Étudiant

Dashboard → ouvrir le CV → étape Modèle → **CV Étudiant** → objectif facultatif PFE/PFA/Stage/Alternance/Premier emploi/Freelance étudiant → examiner une carte → aperçu avec ses informations → éventuellement « Mettre la formation et les projets en premier » → **Utiliser ce modèle** → aperçu final → téléchargement.

Exemple : une personne possède une formation, trois projets et un stage. Le filtre PFE propose une présentation qui rend les projets et liens techniques visibles. Aucune expérience n'est fabriquée et aucune rubrique vide n'est imprimée. Si l'utilisateur accepte la proposition d'ordre, formation et projets passent devant les expériences ; cela reste une modification de présentation, versionnée et annulable.

### 5.2. Professionnel

Dashboard → ouvrir le CV → étape Modèle → **CV Professionnel** → niveau facultatif Junior/Confirmé/Senior/Expert et objectif Emploi/Freelance → template → aperçu → **Utiliser ce modèle** → aperçu final.

Exemple : une personne avec huit expériences choisit Senior. Le système conserve descriptions et réalisations ; deux pages sont admises si nécessaires. L'aperçu annonce le nombre effectivement calculé et propose un format sobre si la candidature nécessite une extraction automatisée.

### 5.3. Comparer sans perdre son choix

1. Le modèle A est appliqué ; l'utilisateur ouvre l'aperçu B.
2. « Modèle actuel : A » et « Aperçu : B — non appliqué » restent distincts.
3. Il revient à A ou examine C sans écriture ni nouvelle version.
4. Utiliser B déclenche une seule requête de style après sauvegarde réussie des informations en attente.
5. Après succès : badge déplacé, toast « Modèle appliqué », historique actualisé ; filtres conservés.
6. En cas d'échec : A reste appliqué, B reste visible avec un bouton Réessayer.

### 5.4. Cas limites et navigation

- Modèle sélectionné hors filtre : afficher son nom et « Voir le modèle actuel » sans réinitialisation forcée.
- Aucun résultat : message spécifique aux filtres actifs, effacement d'un critère ou remise à zéro ; ne jamais remplacer automatiquement le CV.
- Modèle retiré : lecture et export conservés ; carte signalée, réapplication interdite si elle n'est plus permise par le serveur.
- Fermeture de l'aperçu non appliqué : retour à la carte et au défilement précédents, sans dialogue de confirmation inutile.
- Changement de profil après candidature ciblée : conserver le modèle et réinitialiser uniquement les sous-filtres qui ne sont plus valides.
- Retour navigateur : synchroniser les paramètres de navigation ; l'effet initial unique de `CvEditorShell` ne suffit pas si les nouveaux filtres utilisent l'URL.
- « Modifier mes informations » depuis la revue mène à `personal` ou à une section explicitement choisie ; « Changer de modèle » mène à `template`.

## 6. Design détaillé de la page

### 6.1. Principes et tokens

Conserver le fond papier chaud, les surfaces blanches, l'accent vert, Manrope avec fallback système, les rayons 10/16 px et les boutons arrondis du design system. L'aspect plus soigné doit venir de la hiérarchie, de la place donnée aux documents et de la cohérence des états.

| Élément | Spécification proposée |
| --- | --- |
| Largeur utile | `min-width: 0` sur les cellules du shell ; grille pilotée par l'espace restant. |
| Padding page | 24–32 px desktop, 20 px tablette, 16 px mobile. |
| Rythme | 4/8/12/16/24/32 px ; limiter les valeurs isolées hors typographie du document. |
| Titre de zone | 24 px desktop, 22 px mobile, graisse 700–800. |
| Texte explicatif | 14–16 px, interligne 1,5, largeur maximale environ 65 caractères. |
| Cartes | Surface blanche, bordure 1 px, rayon 16 px ; état appliqué à 2 px sans déplacement du contenu. |
| Hover | Bordure renforcée et `--shadow-md`; mouvement éventuel limité à 1–2 px. |
| Transition | 120–180 ms ; aucune animation en `prefers-reduced-motion`. |
| Focus | Outline opaque 2–3 px, offset 2–3 px, contraste contrôlé ; ne pas utiliser uniquement le glow transparent. |
| Textes secondaires utiles | `--color-text-muted` plutôt que `--color-text-subtle` dans cette fonctionnalité. |

### 6.2. En-tête

Aligner titre et rappel du modèle courant ; placer les explications sur une deuxième ligne. Éviter le paragraphe dense actuel. Texte proposé : « Explorez les modèles avec vos informations. Votre CV change uniquement lorsque vous utilisez un modèle. »

Conserver l'indicateur de sauvegarde de l'éditeur. Lors d'une application, le statut doit distinguer « Enregistrement des informations… » de « Application du modèle… » si le délai devient perceptible.

### 6.3. Sélecteurs de profil

Deux boutons de largeur équivalente placés avant les autres filtres. Libellés exacts : **CV Étudiant**, **CV Professionnel**. Description d'une ligne : « Formation, projets et premiers stages » / « Expérience, résultats et expertise ». Compteur sur une ligne réservée, sans comprimer le titre.

Actif : fond d'accent clair, bordure verte opaque, coche et `aria-pressed=true`. Hover : bordure renforcée. Recliquer le groupe actif le conserve ; « Tous les modèles » sert explicitement à annuler le filtre. Cette règle réduit les désactivations accidentelles.

### 6.4. Barre de filtres

Afficher les objectifs sous forme de chips, avec retour à la ligne. Sur mobile, garder une ligne de résumé et ouvrir les options avancées dans un panneau de bas d'écran. Le bouton indique « Filtres (2) » quand deux critères secondaires sont actifs.

Le seuil de visibilité porte sur le catalogue et la valeur utile des critères : avec neuf modèles, les filtres avancés peuvent être repliés par défaut, mais doivent rester accessibles même quand le résultat tombe à zéro. Ne pas les masquer précisément lorsque l'utilisateur doit les corriger.

### 6.5. Grille et panneau d'aperçu

En mode juxtaposition, prévoir environ 500–600 px pour deux cartes et au moins 440 px pour la scène. Avec sidebar et espacements, cela demande environ 1 000 px d'espace utile dans l'éditeur, souvent une fenêtre d'au moins 1 400 px. Utiliser un seuil de conteneur si l'infrastructure le permet ; sinon un breakpoint mesuré sur le shell.

Le panneau d'aperçu est sticky dans la zone utile ; sa toolbar et son bouton Utiliser restent hors du scroll documentaire. Une grille de trois colonnes est pertinente seulement lorsque le panneau est fermé et chaque carte conserve au moins 240 px.

### 6.6. Configuration

Ne pas ajouter un troisième grand panneau permanent. Réutiliser `frontend/components/cv-editor/design/DesignPanel.tsx`, actuellement accessible depuis `AiImprovementHub.tsx`, dans un accès secondaire « Personnaliser » après sélection. Dans l'aperçu candidat, limiter les options initiales à celles dont la simulation est fiable : photo autorisée, couleur autorisée et ordre suggéré.

Ne pas afficher un contrôle qui ne modifie pas réellement le rendu. La correction de `show_photo`, des unités et de `target_length` précède leur mise en avant.

## 7. Système de catégories

### 7.1. Séparer les axes

| Axe | Valeurs de départ | Rôle |
| --- | --- | --- |
| Audience | étudiant / professionnel | Deux choix principaux de recherche. |
| Objectif étudiant | PFE, PFA, stage, premier stage, alternance, premier emploi, freelance étudiant | Conseiller des priorités de contenu ; sélection facultative et unique. |
| Niveau professionnel | junior, confirmé, senior, expert | Affiner les suggestions ; ne pas déduire du seul âge. |
| Objectif professionnel | emploi, freelance | « Job seeker » devient « Recherche d'emploi » ou « Emploi » ; ce n'est pas un niveau. |
| Style | sobre une colonne, contemporain, exécutif, européen | Critère visuel secondaire, actuellement adossé aux familles. |
| Contraintes | ATS, photo, langue, marché, longueur souhaitée | Ne pas les présenter comme des catégories de personnes. |

Premier emploi peut être pertinent dans les deux audiences. Freelance doit être disponible dans les deux avec un contexte distinct. PFE/PFA ne nécessitent pas deux moteurs visuels : ils peuvent partager la même architecture avec une priorité de projets.

### 7.2. Transition depuis les groupes existants

Préserver les IDs `early_career` et `experienced` pour la première livraison. Modifier leurs libellés en « CV Étudiant » et « CV Professionnel ». Ajouter un champ sémantique `audience_kind: "student" | "professional"` au contrat de groupe pour distinguer l'ID historique de sa signification produit.

Le frontend continue de comparer les IDs reçus dans `audience_groups`. Ne pas coder `group.id === "student"` tant que le serveur émet les IDs historiques. Aucun identifiant de modèle existant n'est renommé et aucun CV sauvegardé n'est migré pour ce seul changement de vocabulaire.

Ajouter `junior` et `freelance` au groupe professionnel ; compléter les audiences des modèles utiles plutôt que forcer tous les modèles dans tous les groupes. À terme, les facettes structurées proposées en section 17 prennent le relais pour les nouveaux objectifs. Ne pas tenter de déduire PFA/PFE à partir de `intern` seul.

### 7.3. Ordre et filtrage

Logique : audience choisie ET objectif choisi s'il existe ET contraintes secondaires. Le niveau professionnel et l'objectif emploi/freelance sont deux facettes distinctes. Les champs absents d'un ancien catalogue ne deviennent pas des correspondances inventées.

Les compteurs des deux audiences sont calculés avant les sous-filtres, avec un libellé stable. Le compteur « résultats » représente tous les filtres appliqués. Les modèles retirés conservés pour le CV actuel ne gonflent pas le nombre de modèles disponibles à choisir.

Une sous-catégorie sans variante spécialisée peut proposer des modèles généraux explicitement compatibles ; éviter sept chips qui conduisent toutes à la même liste sans explication. Commencer par PFE/PFA, Stage, Alternance, Premier emploi, Freelance ; distinguer Premier stage dans l'aide contextuelle tant qu'il ne change pas la sélection.

### 7.4. Recommandation

Ordre proposé : intention explicitement choisie → contraintes de candidature déclarées → contenu disponible → préférences visuelles. Un signal manquant produit une suggestion prudente ou aucune suggestion. Ne pas inférer qu'une recherche d'emploi signifie un profil expert.

Réutiliser la recommandation déterministe Python. Élargir son contrat avec des paramètres facultatifs d'audience/objectif/niveau si le besoin de classement contextualisé est livré ; la requête reste une lecture. Consulter `list_templates` et les overrides avant de recommander un ID. Retourner un motif court tel que « Une colonne et projets en évidence pour une candidature de stage ».

## 8. Design des Template Cards

### 8.1. Anatomie

1. Zone de statut dans le flux : « Modèle actuel », puis « Recommandé » si applicable ; wrap autorisé.
2. Miniature A4 complète, ratio exact `210 / 297`, fond de scène neutre.
3. Nom en 16 px et une phrase expliquant la différence utile.
4. Deux badges maximum visibles sans détail : orientation ATS/design et photo ; informations de colonnes/longueur dans les caractéristiques.
5. Actions alignées en bas : **Aperçu** et **Utiliser** ; l'action courante affiche « Modèle actuel » et ne crée pas de version supplémentaire.

La miniature peut être un bouton d'aperçu, mais la carte entière ne doit pas être un bouton contenant d'autres boutons. Structure conseillée : `article` nommé par un `h3`, bouton de miniature avec libellé accessible, actions séparées.

### 8.2. Fidélité des miniatures

Phase rapide : corriger les SVG actuels, clairement qualifiés de représentations schématiques, notamment l'orientation sidebar. Phase cible : générer des miniatures statiques à partir de `CvDocument` et des presets réels avec un CV de démonstration fictif, stable et sans donnée utilisateur.

Un seul CV de référence par audience permet de comparer des mises en page sur un contenu identique. Préparer deux volumes de référence pour la QA, mais ne pas charger deux images par carte dans la bibliothèque. Mettre en cache par `template_id + preset_version + fixture_version`. Réserver la taille avant chargement, utiliser lazy loading pour les cartes hors écran et un fallback SVG en cas d'image indisponible.

Ne pas monter neuf documents React riches et neuf hooks de mesure dans les cartes. La preview personnalisée reste réservée au candidat examiné. Aucun besoin d'ImageGen : les miniatures doivent reproduire le moteur de CV.

### 8.3. États et badges

| État | Rendu | Comportement |
| --- | --- | --- |
| Normal | Bordure neutre, texte net | Aperçu et Utiliser accessibles. |
| Survol/focus | Accent léger, focus distinct | Aucune sélection automatique. |
| Examiné | Petit libellé « Dans l'aperçu » | Ne pas utiliser la coche du modèle appliqué. |
| Appliqué | Bordure, coche et texte « Modèle actuel » | Réapplication désactivée. |
| Recommandé | Badge dans le flux + bouton d'explication | Motif disponible au clic et au clavier, pas seulement via `title`. |
| Application en cours | Spinner nommé sur la carte concernée | Toutes les actions Utiliser sont désactivées ; aperçu/navigation en lecture restent possibles selon contexte. |
| Échec | Message proche de l'action + toast | Choix précédent conservé ; retry. |
| Retiré | Notice lisible sans opacité sur tout le texte | Aperçu/lecture conservés selon droits ; choix interdit. |

« 1 page / 2 pages » n'est pas une propriété garantie par le nom du modèle. Carte : « Adapté aux CV courts » ou « Mise en page multipage ». Aperçu : « Votre CV : 2 pages », seulement après mesure finale. Si la longueur souhaitée est dépassée : « 3 pages nécessaires à cette taille de texte ».

## 9. Amélioration du CV Preview

### 9.1. Conserver et corriger `CvPreviewStage`

Conserver sa séparation entre document, transformation visuelle et conteneur dimensionné. Le scaling ne doit jamais modifier le texte ou les colonnes internes. Uniformiser ses usages dans modale et revue ; ne pas créer un `CVPreview` concurrent.

Corrections immédiates : cibles de zoom 44 × 44 px, focus opaque, centrage sans débordement négatif, boundary réinitialisé par clé du candidat, callbacks stables de fermeture, réessai sur chargement échoué. Le stage doit exposer un état « calcul de mise en page » distinct d'une erreur réseau.

### 9.2. Géométrie et modes de zoom

- A4 : 210 × 297 mm ; à la référence CSS 96 dpi, environ 793,70 × 1 122,52 px. Réutiliser `frontend/utils/pageDimensions.ts`.
- Marges de document initiales : 16–18 mm latérales et 16–20 mm verticales ; variantes compactes contrôlées, sans descendre arbitrairement avec le volume.
- Corps cible : 10,5–11 pt ; minimum produit 10 pt pour le texte principal, 9 pt pour les métadonnées secondaires. C'est une cible de lisibilité interne, pas une certification ATS.
- Fond de travail : `--color-surface-sunken`, motif facultatif très discret ; feuille blanche, ombre unique portée par la feuille, rayon écran 0–2 px.
- Espacement entre feuilles : 24 px écran avant adaptation éventuelle ; aucune ombre ni espacement extérieur dans le PDF.
- Zoom manuel : 25–150 % initialement, pas de 10 points ; plus grande amplitude seulement si les tests d'usage la justifient.

Deux commandes explicitement nommées :

```text
Ajuster à la largeur : min(1, largeur_utile / largeur_A4)
Afficher la page entière : min(1, largeur_utile / largeur_A4, hauteur_utile / hauteur_A4)
```

Mesurer le viewport après retrait des paddings réellement calculés. Si une très petite largeur exige moins de 25 %, le mode fit peut descendre sous le minimum manuel pour montrer la page entière ; le pourcentage ne doit pas être présenté comme une taille de lecture confortable. Proposer l'agrandissement.

Toolbar fixée au cadre, viewport défilant, zoom conservé pendant l'examen de plusieurs modèles. En zoom manuel, permettre de rejoindre les quatre bords. Lors d'un changement de modèle, revenir à la page 1 si le document a moins de pages, sans déplacer le focus.

### 9.3. Politique de longueur

Le champ existant `target_length` devient effectif :

- `auto` : autant de pages que nécessaire aux marges et tailles lisibles choisies.
- `one_page` : essayer une densité compacte bornée ; si le contenu reste trop long, afficher deux pages et expliquer que la cible d'une page n'est pas atteinte. Ne pas couper ni rendre microscopique.
- `two_pages` : cible de deux pages maximum si possible, pas obligation d'ajouter une page vide. Si trois sont nécessaires, les conserver et avertir.

Supprimer le dernier recours de réduction globale sans limite. Espaces et interligne ont des bornes indépendantes ; ne pas multiplier tout l'interligne par 0,55. Une commande « Condenser » peut agir sur les espacements dans ces bornes, avec résultat visible et annulation possible.

### 9.4. Pagination : décision technique

**Cible retenue : un plan de pages partagé par aperçu et impression, rendu par `CvDocument`.** Le CSS de ruptures seul n'offre pas une preview écran exacte des sauts de page imprimés ; une simple division de hauteur non plus. Ne pas annoncer une pagination exacte tant que ces deux rendus n'utilisent pas les mêmes frontières.

Procéder d'abord sur le layout une colonne :

1. Extraire des blocs sémantiques mesurables : header, titre de section associé au début d'entrée, entrée courte, paragraphe, liste de réalisations, groupe de compétences.
2. Mesurer à largeur A4 non transformée, avec les polices et images stabilisées. Le conteneur de mesure reste rendu mais hors flux visible ; pas de `display:none` et aucun ID d'impression dupliqué.
3. Remplir la hauteur utile `297mm - marges - pied de page éventuel`. Un titre ne reste jamais seul en bas de page ; réserver au minimum deux lignes de contenu après lui.
4. Garder une entrée courte ensemble si elle peut tenir sur une page neuve. Si elle dépasse une page, fragmenter par paragraphes ou éléments de liste. Un paragraphe exceptionnellement plus long qu'une page exige un découpage par lignes mesurées, sans perdre ni dupliquer de mots ; ce cas fait partie du prototype obligatoire.
5. Les fragments conservent `client_id`, type de section et index de fragment. Les titres de continuation sont distincts du contenu source.
6. Rendre la liste de pages dans un unique `#cv-print-root`, chaque feuille de taille A4, sans overflow masquant un contenu non affecté. Le découpage ne modifie pas les données du CV.
7. En impression : une rupture après chaque feuille sauf la dernière, aucune ombre, aucun gap ; marges gérées à un seul niveau pour éviter leur double application.
8. Utiliser ce résultat dans la modale, la revue et `/cv/[id]/print`. Le nombre de pages vient de ce plan, pas d'une estimation du scrollHeight.

Pour Executive, définir deux files de blocs avec colonnes **principale 68 % / latérale 32 % de l'espace hors gap**, principale en premier dans le DOM. Chaque page avance les files sans couper de bloc court. Un contenu latéral surabondant continue sur une nouvelle page avec son titre, sans duplication artificielle des compétences. Lorsqu'une colonne est vide, la stratégie de continuation doit être explicite et stable ; préférer une page de suite une colonne pour le contenu restant, signalée par le template, plutôt qu'une colonne de 32 % remplie seule. Tester le résultat extrait du PDF ; classer cette famille Design Focused.

Le header complet n'apparaît que sur la première page ; une continuation peut afficher nom et pagination discrets. Ne pas répéter toutes les coordonnées sur chaque page. La première version multipage une colonne doit être validée avant la déclinaison Executive ; les anciens modèles restent utilisables pendant cette étape, mais aucune promesse multipage n'est publiée pour une famille non validée.

### 9.5. Synchronisation et readiness de l'export

Remplacer progressivement le contrat `data-cv-fit-status="done"` par un état de rendu `data-cv-render-status="ready"`, accompagné d'une révision de contenu/style. Pendant la transition, écrire les deux attributs seulement après stabilisation complète. Retirer l'ancien attribut uniquement dans le même lot que l'attente backend et les tests associés.

Invalider immédiatement readiness à chaque changement de contenu, police, photo ou preset. Attendre `document.fonts.ready`, le décodage des images pertinentes avec fallback d'erreur, puis les mesures et la pagination finales. Appliquer le média d'impression **avant** l'attente finale côté backend si ses styles changent les métriques ; ou garantir et tester des métriques strictement identiques écran/impression. Une génération périmée n'a pas le droit de marquer le nouveau rendu prêt.

Une image qui échoue ne doit pas bloquer indéfiniment ; produire un rendu déterministe sans l'image et un état compréhensible. Un timeout de pagination donne une erreur d'export, pas un PDF partiellement calculé.

### 9.6. Export multipage et formats

PDF : document complet, texte sélectionnable, nombre de pages identique à l'aperçu pour une même révision et un même moteur/polices.

PNG/JPEG : l'API actuelle renvoie un seul fichier. Première livraison : conserver une image verticale contenant toutes les pages et afficher clairement « Image longue — toutes les pages ». Éviter toute limite de capture non gérée ; si les dimensions maximales supportées sont dépassées, proposer le PDF. Un ZIP de pages séparées est une extension P3, avec contrat et nom de fichier distincts.

DOCX : libellé « Word — mise en page simplifiée ». Aligner ordre et visibilité des sections, champs riches et liens ; ne pas promettre une reproduction identique ni un nombre de pages identique à celui du PDF.

## 10. Amélioration des templates CV

### 10.1. Analyse et correction des architectures existantes

| Architecture | Points à conserver | Problèmes établis / risques | Travail attendu |
| --- | --- | --- | --- |
| ATS (`AtsLayout.tsx`) | Flux DOM une colonne, photo supprimée du rendu sans effacement en base, titres textuels, sections partagées | Ordre fixe peu adapté aux étudiants ; tags encore colorés ; styles partagés indépendants du preset ; très petits textes | Autoriser un ordre lisible formation/projets en premier ; remplacer les tags par texte/listes dans ce mode ; harmoniser typo et extraction. |
| Executive (`ExecutiveLayout.tsx`) | Répartition contenus longs vs compétences/langues/certifications ; timeline décorative ; possibilité de flux une colonne | Grille inversée, sidebar déclarée même si ses sections ne rendent rien, photo non pilotée, multipage complexe | Corriger largeur principale ; tester contenu effectivement non vide avant sidebar ; photo effective ; pagination des deux files. |
| Europass (`EuropassLayout.tsx`) | Flux une colonne, bandeau facultatif, ordre fourni par le CV | L'étiquette étudiante ne modifie pas l'ordre ; variante compacte seulement différente par preset ; photo non pilotée | Priorités étudiantes explicites, bandeau sobre, densité lisible, transparence « style européen ». |

Les trois variantes de chaque famille ne constituent pas neuf moteurs. Éviter neuf composants copiés : les différences de couleur, police et densité restent des presets tant que la structure réelle reste commune.

### 10.2. Traitement de chaque modèle actuel

| Modèle | Ajustement recommandé |
| --- | --- |
| Exécutif Classique | Corriger la largeur de la colonne principale ; réduire le décor ; expériences et résultats prioritaires ; continuations sobres. |
| Exécutif Moderne | Corriger orientation vignette/rendu ; timeline facultative ; usages freelance et professionnel ; liens de projets lisibles. |
| Exécutif Premium | Distinguer par typo réellement chargée et rythme, pas par multiplication d'effets ; aucune promesse de bandeau non implémenté ; accepter deux pages. |
| Canadien Classique ATS | Monochrome réel, hiérarchie simple, coordonnées textuelles cliquables, extraction ordonnée. |
| Canadien Moderne ATS | Différence de police et séparateurs perceptible ; une colonne stricte ; contrôler que les couleurs restent contrastées. |
| Canadien Minimal ATS | Retirer la contrainte implicite « tout doit tenir » ; proposer ordre étudiant si choisi ; priorité au texte lisible. |
| Europass Classique | Donner réellement la possibilité de placer formation et langues/projets selon le profil ; éviter le qualificatif officiel. |
| Europass Moderne | Bandeau compact et photo facultative ; nom/titre restent prioritaires ; liens de portfolio visibles. |
| Europass Compact | Espaces maîtrisés mais corps lisible ; gérer multipage ; ne pas assimiler densité à réduction globale. |

### 10.3. Spécification des sections partagées

- **Header :** nom 22–26 pt, titre 11–13 pt, deux niveaux distincts ; photo facultative d'environ 22–26 mm hors ATS, emplacement stable, pas d'espace fantôme sans photo. Traiter `show_photo=false` avant de construire le header. L'absence du réglage conserve le comportement antérieur, sauf interdiction du template.
- **Coordonnées :** deux ou trois lignes naturelles, liens ancrés avec libellé visible et URL valide, email/téléphone identifiables. Actuellement les liens sont essentiellement du texte joint ; leur éventuelle détection automatique dans un viewer PDF ne remplace pas des ancres explicites.
- **Titre et cible :** éviter de répéter le même poste dans deux lignes ; utiliser les champs existants sans reformulation automatique.
- **Résumé/objectifs :** privilégier un paragraphe court ; conserver le texte fourni ; une aide peut conseiller de raccourcir sans le tronquer dans le document.
- **Expériences :** poste/employeur et dates sur une ligne quand possible ; retour à la ligne sans collision ; localisation et contrat secondaires ; missions et résultats en listes distinctes seulement si cela apporte de la clarté.
- **Formation :** diplôme, établissement, spécialité, dates, distinction ; projets académiques gardés s'ils ne sont pas déjà présentés ailleurs. Ne pas supprimer automatiquement un doublon supposé.
- **Projets :** nom, rôle, contexte, deux à quatre résultats si renseignés, technologies et liens. PFE/PFA qualifiés par l'utilisateur ; pas de déduction opaque depuis le titre.
- **Compétences :** regrouper les catégories synonymes pour l'affichage si nécessaire (`outil`/`outils`, `soft_skill`/`soft_skills`) ; ne pas inventer de niveau ; éviter jauges/pourcentages décoratifs.
- **Langues :** libellé textuel et niveau déclaré ; ne pas convertir approximativement une échelle descriptive en CECRL.
- **Certifications :** nom, organisme, date, lien ; identifiant secondaire si utile ; wraps contrôlés pour les identifiants longs.
- **Activités/personnel :** réutiliser les sections personnalisées, visibilité explicite, aucun placeholder imprimé.
- **Dates :** conserver la précision année/mois/jour déjà gérée par `formatDateRange.ts`; ne pas transformer une année en une date complète inventée.

### 10.4. Peu ou beaucoup de contenu

Peu de contenu : une page équilibrée avec espace blanc assumé, marges standards et header modéré. Ne pas gonfler la photo, afficher des rubriques vides ou agrandir artificiellement les polices jusqu'à remplir la feuille.

Contenu moyen : une page si le texte tient aux bornes lisibles ; contrôler particulièrement la fin de page, la dernière entrée et les URLs longues.

Contenu abondant : pagination explicite ; titres accompagnés de contenu, paragraphes fractionnables, entrées courtes non coupées ; aucune donnée retirée pour atteindre un nombre de pages. Les conseils de synthèse restent des actions éditoriales séparées du choix de modèle.

### 10.5. Familles éditoriales étudiantes proposées

Ces noms sont des pistes de catalogue, **pas des composants existants**. Commencer par deux variantes distinctes et étendre seulement si la différence de structure est visible.

| Famille proposée | Objectif / profil | Structure et sections prioritaires | Style | Avantages | Limites |
| --- | --- | --- | --- | --- | --- |
| Minimal Student | Premier stage ou premier emploi | Identité, objectif, formation, projets, compétences, stages, langues | Une colonne, sobre | Bon point de départ, extraction simple | Peu différenciant visuellement |
| Academic | Dossier académique ou parcours universitaire | Formation, travaux/projets, publications si présentes, compétences, langues | Une colonne, hiérarchie académique | Valorise les acquis sans expériences fictives | Peut dépasser une page ; pas destiné à un CV de recherche exhaustif |
| PFE / Engineering | Candidature PFE/PFA ingénierie | Formation, projets détaillés, outils, stage, certifications, liens techniques | Une colonne, accents limités | Rend lisibles rôle, technologies et livrables | Dépend de projets réellement renseignés |
| Modern Graduate | Jeune diplômé généraliste | Objectif, formation ou expérience selon acquis, projets, compétences | Bandeau léger, photo facultative | Équilibre modernité et lecture | Vérifier couleur et espace du header |
| Internship | Premier stage / alternance | Disponibilité si fournie, formation, compétences, projets et activités | Compact lisible | Adapté à un contenu court | Ne justifie pas forcément un modèle supplémentaire |
| Tech Student | Étudiant développement/data | Projets, formation, compétences techniques regroupées, GitHub/portfolio | Une colonne, liens explicites | Valorise les preuves techniques | Éviter l'accumulation de tags et de liens bruts |

Première extension recommandée : **Minimal Student** et **PFE / Engineering**. Les autres restent des presets potentiels ou usages éditoriaux tant qu'ils ne présentent pas une différence démontrable. Pas de création automatique des treize noms évoqués dans la demande.

### 10.6. Familles professionnelles proposées

| Famille proposée | Objectif / profil | Structure et sections prioritaires | Style | Avantages | Limites |
| --- | --- | --- | --- | --- | --- |
| Professional | Junior à confirmé | Synthèse, expériences, compétences, formation, certifications | Une colonne structurée | Polyvalent, lecture rapide | Différence à justifier par rapport à ATS Moderne |
| Executive | Senior, manager, direction | Synthèse, réalisations et responsabilités, expériences, expertise | Colonnes corrigées et sobres | Hiérarchie forte pour parcours riche | Extraction et pagination plus sensibles |
| Modern | Confirmé et métiers numériques | Expériences, résultats, projets, compétences | Bandeau léger | Présentation contemporaine | Décor doit rester secondaire |
| Minimal ATS | Candidature automatisée | Coordonnées, synthèse, expériences, formation, compétences | Une colonne sans décoration porteuse d'information | Facile à contrôler à l'extraction | Compatibilité universelle non garantie |
| Tech | Développeur, data, ingénieur confirmé | Expériences, réalisations techniques, projets, outils, certifications | Une colonne ; groupes de compétences textuels | Permet une lecture métier | Technologies trop nombreuses peuvent dominer |
| Corporate | Fonction structurée/encadrement | Expérience, responsabilités, résultats, formation | Typographie classique, palette limitée | Sobre, réutilise les presets actuels | Ne nécessite pas toujours un nouveau renderer |
| Creative | Métiers créatifs et freelance | Expériences/projets choisis, portfolio, compétences | Visuel plus marqué, toujours texte réel | Met les preuves de travail en évidence | Design Focused ; éviter de transformer le CV en affiche |

## 11. Responsive design

| Contexte | Sélection | Aperçu | Configuration et navigation |
| --- | --- | --- | --- |
| Grand desktop, éditeur ≥ ~1 000 px utiles | Deux cartes par ligne avec preview ; trois sans preview | Panneau latéral avec scroll documentaire | Sidebar actuelle conservée ; Personnaliser secondaire |
| Desktop intermédiaire | Deux ou trois cartes selon espace | Modale large ; pas de panneau trop étroit | Stepper conservé ; filtres repliables |
| Tablette 768–1 023 px | Deux cartes seulement si chacune ≥ 240 px ; sinon une | Modale presque plein écran ; fit largeur/page | Sidebar supérieure existante rendue compacte ; filtres accessibles |
| Mobile 320–767 px | Une carte pleine largeur ; profils empilés si les libellés ne tiennent pas | Dialogue occupant `100dvh`, toolbar et footer fixes, feuille zoomable | Filtres dans bottom sheet ; actions sticky et safe-area |

Les seuils de fenêtre ci-dessus sont des repères de recette ; le critère final est l'espace utile. À 320 px, utiliser `minmax(0, 1fr)` pour la grille mobile, ne pas conserver le minimum rigide 240 px si des paddings l'empêchent de tenir.

Sur mobile : afficher le modèle et son action avant les détails ; aperçu ouvert par une action explicite, bouton Fermer toujours accessible, pas de geste swipe obligatoire. En zoom, autoriser un scroll dans les deux axes du document sans déplacer horizontalement la page entière. La page A4 ne change pas sa structure interne selon les media queries du téléphone.

Le bottom sheet de filtres peut réutiliser le comportement de `Modal` avec une variante de présentation : titre, Fermer, Réinitialiser et Voir les résultats. Prévoir focus contenu et retour au déclencheur. Ne pas ouvrir une seconde modale par-dessus la preview pour un réglage simple.

La barre sticky réserve sa hauteur dans le contenu, avec `env(safe-area-inset-bottom)`. Tester orientation paysage, clavier virtuel, barres de navigateur mobiles et zoom navigateur 200 %. Remplacer les hypothèses `100vh` par `100dvh` avec fallback là où nécessaire.

## 12. Accessibilité

### 12.1. Sémantique et interaction

Les deux profils filtrent une même bibliothèque : conserver un groupe nommé de boutons `aria-pressed`, avec une action explicite Tous, plutôt que leur attribuer des rôles d'onglets sans panneaux distincts. Les onglets Bibliothèque/Comparaison, s'ils restent, doivent avoir `tablist`, `tab`, `tabpanel`, IDs uniques, `aria-controls`, `aria-labelledby`, un seul tabindex actif, flèches gauche/droite et activation cohérente. Référence : [W3C, modèle d'onglets ARIA](https://www.w3.org/WAI/ARIA/apg/patterns/tabs/).

Cartes : nom de modèle dans le label de chaque action ; le modèle courant annoncé textuellement ; aucune information uniquement au survol. Le compteur de résultats utilise `aria-live="polite"`, sans annoncer tout le CV à chaque filtrage.

Preview : région nommée, contrôles de zoom accessibles au clavier, focus visible et non caché par les barres fixes ; le pourcentage est lisible mais les annonces évitent le bruit continu. La navigation de pages change la position du document, pas le focus utilisateur sans raison.

### 12.2. Contraste, tailles et reflow

Viser WCAG 2.2 AA : texte normal 4,5:1, grand texte 3:1, composants/indicateurs utiles 3:1 selon les critères applicables. Le minimum AA de cible est 24 × 24 px sous conditions et exceptions ; la cible produit est **44 × 44 px**, plus confortable au toucher. Ces deux nombres ne sont pas équivalents. Vérifier reflow, navigation clavier et focus non masqué. Référence : [W3C, critères WCAG 2.2](https://www.w3.org/WAI/WCAG22/quickref/).

Les calculs de l'audit donnent 3,68:1 pour `--color-text-subtle` sur blanc, insuffisant pour les petites informations actuelles. `--color-text-muted` sur blanc donne environ 7,66:1. Réserver les tons subtils aux éléments non essentiels, et contrôler les badges/coloris réellement composités.

Ne pas neutraliser le focus des boutons secondaires. `Button.module.css` ne définit actuellement un focus personnalisé que pour le bouton primaire ; vérifier le focus natif puis harmoniser explicitement toutes les variantes.

### 12.3. Dialogues

`Modal.tsx` possède déjà portail, Escape, boucle Tab et restauration du focus : conserver et fiabiliser ces fonctions. Générer un ID de titre unique, stabiliser `onClose`, restaurer l'ancien overflow du body plutôt que supposer sa valeur vide, filtrer les éléments réellement focusables si des panneaux sont cachés. Le contenu arrière doit être inerte pendant la modale ; `aria-modal` seul ne bloque pas toutes les interactions réelles.

La fermeture après application ramène le focus vers le statut/action du modèle désormais courant. Si la carte n'est plus dans le filtre, revenir au rappel du modèle actuel.

### 12.4. Document exporté

Conserver de vrais titres et paragraphes dans React. Le PDF sélectionnable ne garantit pas à lui seul un PDF accessible balisé : vérifier séparément les capacités de balisage de la version Playwright installée et le résultat. Ne pas annoncer une conformité PDF/UA sans validation spécifique.

## 13. Compatibilité ATS

### 13.1. Ce que le code démontre et ce qu'il ne démontre pas

**Démontré :** ATS rendu sur une colonne ; pas de photo dans ce layout ; texte en DOM ; titres de sections ; listes ; export PDF par Chromium plutôt que capture raster insérée dans un PDF.

**Non démontré :** extraction correcte du PDF exporté du CV nº 23, conservation de tous les liens, ordre de lecture dans des ATS réels, conformité universelle. Les tests React existants contrôlent notamment l'absence de photo ; ils ne constituent pas des tests d'intégration avec des logiciels ATS.

Un éditeur d'ATS documente des difficultés avec images, colonnes, tableaux complexes et sections peu claires. Cela justifie les choix sobres et des tests d'extraction, sans transformer ces conseils en règles universelles. Un `<header>` HTML dans le flux n'est pas, par lui-même, un en-tête de page Word/PDF séparé. Référence : [Greenhouse, causes d'échec d'analyse d'un CV](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse).

### 13.2. Classification proposée

| Famille / état | Label utilisateur | Conditions |
| --- | --- | --- |
| ATS une colonne validé | `ATS Friendly` avec aide « Structure sobre, texte extractible » | Export PDF testé, contenu dans un ordre logique, aucune donnée uniquement graphique. |
| Europass actuel `ok` | « Structure standard — extraction à vérifier » avant qualification | Ne pas transformer `ok` en garantie ; retester par variante après corrections. |
| Executive / Creative | `Design Focused` ou « Priorité au design » | Présentation visuelle assumée ; expliquer qu'une version une colonne est disponible. |
| Modèle personnalisé | Label recalculé ou qualification suspendue | Le preset catalogue ne suffit pas si le rendu et les options effectives changent. |

Garder `ats_level: safe | ok | risk` pour compatibilité du contrat. Ajouter un état de validation distinct si l'application affiche la qualification : version du preset, date de vérification, checks effectués. Ne pas remplacer tout cela par un booléen `atsFriendly` indépendant et susceptible de dériver.

### 13.3. Règles de rendu vérifiables

- Nom, email, téléphone et liens présents comme texte réel ; liens cliquables ne remplaçant pas leur libellé.
- Ordre DOM cohérent avec la lecture ; formation avant expérience autorisée pour un étudiant, titres standard conservés.
- Pas de tableaux de mise en page dans les modèles ATS ; aucune donnée dans pseudo-éléments, images, canvas ou SVG.
- Compétences en texte/liste, sans jauges porteuses d'information ; décors masqués à l'extraction sans emporter le contenu.
- Titres de section explicites dans la langue du CV ; ne pas traduire automatiquement le contenu utilisateur lors d'une sélection.
- PDF texte extrait vérifié avec au moins un extracteur local ; conserver aussi un contrôle manuel copier/coller.
- PNG/JPEG clairement identifiés comme images, sans badge laissant croire à un CV texte pour l'analyse automatique.
- DOCX simplifié testé sur visibilité/ordre et présence des informations, indépendamment de sa pagination dans Word.

## 14. Architecture technique proposée

### 14.1. Conserver les responsabilités actuelles

Le serveur reste la source de vérité du catalogue et des presets. Les types TypeScript restent des miroirs du contrat Pydantic. Le contexte reste la source de vérité du CV appliqué. `TemplateStep` reste l'orchestrateur du choix ; `CvDocument` reste l'unique racine de rendu pour aperçu et impression.

Ne pas créer une nouvelle route de builder ni déplacer toutes les sources dans `src`. Ne pas adopter un nouveau système de styles. Ne pas remplacer le moteur PDF par un deuxième ensemble de templates backend.

### 14.2. Fiabiliser les écritures avant de changer l'interface

Dans `CvEditorContext.applyStyle` : verrou synchrone pour éviter deux actions concurrentes ; attendre `flushPending()` et **vérifier le booléen** ; interrompre l'application si une sauvegarde échoue ; envoyer le patch ; mettre à jour l'état seulement pour le CV/révision encore concerné.

Une simple attente ne suffit pas si la saisie continue pendant la requête : soit désactiver temporairement les contrôles de présentation/contenu concernés pendant l'application, soit conserver les modifications locales plus récentes par révision de canal. Pour cette étape, l'éditeur de contenu n'est pas visible : retenir un verrou bref partagé des mutations de style/historique, avec tests pour une navigation simultanée. Ne pas écraser un nouveau CV si l'utilisateur change de route avant la réponse.

Dans le téléchargement : `flushPending` réussi → export. Un échec de sauvegarde laisse le bouton de reprise accessible et ne télécharge pas une ancienne version en silence. Annuler/Rétablir, s'ils sont utilisés pour les templates, doivent également respecter les échecs de flush.

### 14.3. Chargement et prévisualisation

Extraire seulement lorsque la preview latérale est ajoutée un hook `useTemplatePreview` : récupération du preset, cache, génération de requête, erreurs/retry. Clé de cache : `cv.id + révision de design + template_id + version catalogue`. Le contenu local du CV peut être rendu immédiatement ; les réglages reçus du serveur doivent correspondre à la base utilisée pour appliquer.

À court terme, invalider/recharger lors de tout changement de réglages sauvegardés. Ne jamais peupler le cache avec une réponse annulée ou appartenant à une ancienne clé. Prévoir un `requestId` monotone ou `AbortController` si `apiClient` accepte le signal. Le hook retourne un état discriminé, pas un ancien document présenté comme le nouveau.

Pour les réglages non sauvegardés, deux solutions ne doivent pas coexister silencieusement : dans cette étape retenir une base sauvegardée avant application et signaler la sauvegarde en cours ; ultérieurement, si la configuration candidate devient riche, étendre l'API de simulation pour recevoir explicitement cette base, sans écrire de CV.

Séparer chargement catalogue et recommandation : seule l'erreur du catalogue empêche la grille. Groupes/recommandation dégradent leur aide propre. Réinitialiser les erreurs sur retry et changement de CV ; annuler les réponses obsolètes.

### 14.4. État de consultation et configuration persistée

```text
CvEditorContext : cv.template_id, cv.design_settings, sections_order, historique
TemplateStep    : audience, objectif, niveau, filtres, candidateId, comparaison A/B
Preview hook    : preset candidat, clé/révision, statut réseau
CvPreviewStage : zoom, mode fit, page active, état plein écran
CvDocument     : projection visible + plan de pages + readiness de rendu
```

Persister les filtres de consultation dans `sessionStorage` sous une clé par CV et version de schéma si la reprise est souhaitée. Valeurs inconnues → remise à zéro. Ne pas écrire les filtres dans le CV à chaque clic ; aucune donnée personnelle dans la clé. Conserver `?section=template` ; ne pas ajouter des paramètres d'URL avant de corriger la synchronisation du shell.

### 14.5. Ordre suggéré sans perte d'intention

Ajouter `suggested_section_order` au catalogue, renseigné par modèle. Dans l'aperçu, une option explicite « Adapter l'ordre à ce profil » projette cet ordre sur le CV temporaire. Utiliser la même projection lors de l'application en passant `sections_order` avec `template_id` au endpoint de style existant, dans une seule version.

Par défaut, un CV existant garde l'ordre choisi par l'utilisateur. Une suggestion n'active pas de section cachée. Le layout ATS doit cesser d'ignorer cet ordre, tout en validant des clés connues et un ordre DOM déterministe. Cette stratégie évite d'introduire un nouveau champ obligatoire d'audience dans chaque CV.

### 14.6. Design settings, migration et contrats

- Corriger l'unité de `body_size_pt` dans une migration de rendu explicite. Les valeurs existantes du schéma 9–12 représentent des points malgré le bug ; leur correction agrandit légitimement certains éléments. Ne pas convertir silencieusement les valeurs en base comme si les utilisateurs avaient saisi des pixels.
- Documenter les changements de pagination résultants ; conserver un baseline des anciens CV avant déploiement, et faire valider visuellement les exemples. Si une compatibilité visuelle stricte est requise, un champ de version de rendu optionnel et une transition explicite sont préférables à des heuristiques sur les valeurs.
- Définir le corps et les descendants avec variables sémantiques cohérentes en pt ; les espaces UI restent en px et le papier en mm.
- Les presets doivent préciser les options structurantes utiles au lieu d'hériter accidentellement d'un modèle précédent ; distinguer les choix conservés, comme une couleur explicitement personnalisée si le produit l'autorise, des valeurs réellement réinitialisées par un nouveau preset.
- Le endpoint de style vérifie le modèle **effectivement actif** au moment de l'application. Autoriser la lecture et l'export du modèle retiré déjà appliqué, sans ouvrir une réapplication arbitraire d'un ID retiré.

## 15. Modifications fichier par fichier

**Actions ci-dessous à réaliser ultérieurement.** « Créer » indique un fichier absent, proposé ; les autres chemins ont été observés dans le repository. Les tests ajoutés servent des comportements à risque, pas des détails de mise en œuvre.

| Fichier | Action | Modification | Priorité |
| --- | --- | --- | --- |
| `frontend/components/cv-editor/template/TemplateStep.tsx` | Refactoriser | États réseau indépendants, groupes clarifiés, candidat distinct, verrou de sélection, preview adaptative, reprise des filtres. | P1 |
| `frontend/components/cv-editor/template/TemplateStep.module.css` | Modifier | Hiérarchie, grille sans overflow mobile, mode juxtaposition selon espace utile. | P1 |
| `frontend/components/cv-editor/template/TemplateAudienceFilter.tsx` | Modifier | Nouveaux libellés serveur, clic actif idempotent, compteurs et Tous explicites. | P1 |
| `frontend/components/cv-editor/template/TemplateAudienceFilter.module.css` | Modifier | Deux choix lisibles, responsive et focus contrasté. | P1 |
| `frontend/components/cv-editor/template/TemplateFilters.tsx` | Étendre | Objectif/niveau facultatifs, vocabulaire ATS cohérent, critères utiles même sans résultat. | P1 |
| `frontend/components/cv-editor/template/TemplateFilters.module.css` | Modifier | Chips et présentation mobile repliée. | P2 |
| `frontend/components/cv-editor/template/TemplateCard.tsx` | Refactoriser | Statuts dans le flux, label ATS qualifié, nom sémantique, actions globalement verrouillées. | P1 |
| `frontend/components/cv-editor/template/TemplateCard.module.css` | Modifier | Éviter chevauchements, cibles tactiles, densité et contraste. | P1 |
| `frontend/components/cv-editor/template/TemplateThumb.tsx` | Étendre | Image de miniature réelle avec fallback SVG ; aucune donnée personnelle. | P1 |
| `frontend/components/cv-editor/template/TemplateThumb.module.css` | Modifier | Ratio A4 exact et espace réservé. | P2 |
| `frontend/components/cv-editor/template/TemplatePreviewModal.tsx` | Refactoriser | Hook partagé, retry, fermeture/focus stable, utilisation explicite, état non appliqué. | P1 |
| `frontend/components/cv-editor/template/TemplatePreviewModal.module.css` | Modifier | Dialogue mobile plein écran, footer visible. | P1 |
| `frontend/components/cv-editor/template/TemplateComparison.tsx` | Refactoriser | D'abord comparaison issue du catalogue ; ensuite A/B réel limité à deux. | P2 |
| `frontend/components/cv-editor/template/TemplateComparison.module.css` | Modifier | Tableau lisible tablette ; présentation adaptée mobile. | P2 |
| `frontend/components/cv-editor/template/useTemplatePreview.ts` | Créer | État réseau et cache par révision, partagé entre modale et panneau. | P1 |
| `frontend/components/cv-editor/template/TemplatePreviewPanel.tsx` | Créer si juxtaposition livrée | Enveloppe de preview candidate hors modale, actions explicites. | P2 |
| `frontend/components/cv-editor/template/TemplatePreviewPanel.module.css` | Créer avec le panneau | Dimensionnement sticky desktop uniquement. | P2 |
| `frontend/context/CvEditorContext.tsx` | Corriger | Flush vérifié, sérialisation des mutations de style/historique, réponse obsolète ignorée. | P0 |
| `frontend/hooks/useDebouncedAutosave.ts` | Vérifier/adapter si nécessaire | Assurer que flush couvre la requête en vol et la valeur suivante ; préserver les erreurs. | P0 |
| `frontend/components/cv-editor/CvEditorShell.tsx` | Modifier | Callbacks distincts informations/modèle ; dimensions adaptées ; navigation synchronisée si nécessaire. | P2 |
| `frontend/components/cv-editor/CvEditorShell.module.css` | Modifier | `min-width:0`, hauteur utile, transition tablette/mobile sans rognage. | P1 |
| `frontend/components/cv-editor/CvReviewPanel.tsx` | Corriger | Flush avant téléchargement ; labels formats ; pagination réelle ; callbacks distincts. | P0 |
| `frontend/components/cv-editor/CvReviewPanel.module.css` | Modifier | Actions sticky accessibles, espace réservé, safe-area. | P1 |
| `frontend/components/cv-preview/CvPreviewStage.tsx` | Étendre | Fit largeur/page, scroll sûr, page active, contrôles accessibles, reset erreur. | P1 |
| `frontend/components/cv-preview/CvPreviewStage.module.css` | Modifier | Feuilles multiples, toolbar, zoom, centrage et mobile. | P1 |
| `frontend/components/cv-preview/CvDocument.tsx` | Refactoriser | Unités pt cohérentes, rendu paginé partagé, readiness versionnée, ID paramétrable pour A/B. | P1 |
| `frontend/components/cv-preview/CvDocument.module.css` | Modifier | Papier/marges, séparation page/flux, suppression réduction globale, print stable. | P1 |
| `frontend/components/cv-preview/useFitToOnePage.ts` | Remplacer progressivement | Retirer compression illimitée après mise en place du moteur de pages et mise à jour backend. | P1 |
| `frontend/components/cv-preview/pagination/useCvPagination.ts` | Créer | Mesure et stabilisation des pages ; invalidation sur ressources/révision. | P1 |
| `frontend/components/cv-preview/pagination/paginateBlocks.ts` | Créer | Algorithme pur de placement/continuations sur mesures. | P1 |
| `frontend/components/cv-preview/pagination/types.ts` | Créer | Blocs, fragments, pages, statut de mesure. | P1 |
| `frontend/components/cv-preview/layouts/AtsLayout.tsx` | Modifier | Ordre explicite étudiant/pro accepté ; flux sobre. | P1 |
| `frontend/components/cv-preview/layouts/AtsLayout.module.css` | Modifier | Styles texte monochromes et absence de tags décoratifs. | P1 |
| `frontend/components/cv-preview/layouts/ExecutiveLayout.tsx` | Modifier | Détection sidebar réellement remplie, photo effective, adaptation pagination. | P1 |
| `frontend/components/cv-preview/layouts/ExecutiveLayout.module.css` | Corriger | Colonne principale large, gap calculé, styles de continuation. | P1 |
| `frontend/components/cv-preview/layouts/EuropassLayout.tsx` | Modifier | Photo effective, ordre préservé/suggéré, intégration pages. | P1 |
| `frontend/components/cv-preview/layouts/EuropassLayout.module.css` | Modifier | Bandeau, styles de continuation et contraste. | P2 |
| `frontend/components/cv-preview/layouts/sectionRenderer.tsx` | Étendre | Projection des sections vraiment visibles et blocs de rendu sans duplication. | P1 |
| `frontend/components/cv-preview/layouts/templateRenderer.ts` | Étendre seulement aux nouveaux IDs | Mapping synchrone aligné au registre, fallback maintenu. | P1 |
| `frontend/components/cv-preview/sections/PreviewHeader.tsx` | Modifier | Liens ancrés, données photo filtrées en amont, blocs mesurables. | P1 |
| `frontend/components/cv-preview/sections/PreviewHeader.module.css` | Modifier | Variables de CV, typo pt, wraps, suppression couleur/police UI forcée. | P1 |
| `frontend/components/cv-preview/sections/PreviewShared.module.css` | Modifier | Contraste, unités, espacements, règles de fractionnement ciblées. | P1 |
| `frontend/components/cv-preview/sections/PreviewExperiences.tsx` | Étendre | Blocs de paragraphes/listes pour pagination sans perte. | P1 |
| `frontend/components/cv-preview/sections/PreviewEducation.tsx` | Étendre | Priorités académiques et fractionnement conservant les champs riches. | P1 |
| `frontend/components/cv-preview/sections/PreviewProjects.tsx` | Modifier | Liens explicites et blocs paginables, aucun tronquage. | P1 |
| `frontend/components/cv-preview/sections/PreviewSkills.tsx` | Modifier | Variante textuelle ATS et groupes paginables. | P1 |
| `frontend/components/cv-preview/sections/PreviewLanguages.tsx` | Vérifier/adapter | Niveaux lisibles et fragmentation de listes. | P2 |
| `frontend/components/cv-preview/sections/PreviewCertifications.tsx` | Vérifier/adapter | Dates/liens/identifiants longs et fragmentation. | P2 |
| `frontend/components/cv-preview/sections/PreviewCustomSections.tsx` | Adapter | Visibilité, titres et blocs longs préservés. | P1 |
| `frontend/components/cv-preview/PreviewPane.tsx` | Déprécier puis supprimer si absence d'usage confirmée | Éviter deux systèmes de zoom et un compteur trompeur ; suppression non nécessaire au premier lot. | P3 |
| `frontend/components/cv-preview/PreviewPane.module.css` | Supprimer avec composant seulement | Nettoyage associé sans chantier indépendant. | P3 |
| `frontend/components/ui/Tabs.tsx` | Corriger | Comportement ARIA complet sans casser les consommateurs. | P1 |
| `frontend/components/ui/Tabs.module.css` | Modifier | Focus et états. | P1 |
| `frontend/components/ui/Modal.tsx` | Fiabiliser | ID unique, gestion du focus stable, arrière-plan inerte et overflow restauré. | P1 |
| `frontend/components/ui/Modal.module.css` | Étendre | Variante mobile de preview/filtres si nécessaire. | P1 |
| `frontend/components/ui/Button.module.css` | Modifier de façon ciblée | Focus de toutes les variantes ; vérifier régressions globales. | P1 |
| `frontend/styles/globals.css` | Corriger de façon ciblée | Ordre import polices, impression paginée, pas de refonte de palette. | P1 |
| `frontend/utils/pageDimensions.ts` | Conserver/étendre | Constantes A4, conversions documentées, marges utiles si partagées. | P1 |
| `frontend/types/cvTemplate.ts` | Étendre | Facettes et miniatures/version, ordre suggéré, validation ATS additive. | P1 |
| `frontend/types/cv.ts` | Préciser | `target_length` typé, éventuelle version de rendu optionnelle. | P1 |
| `frontend/services/cvTemplates.ts` | Étendre | Normalisation champs facultatifs, paramètres recommandation contextualisée. | P1 |
| `frontend/services/cvImprove.ts` | Vérifier/étendre | Simulation et patch d'ordre cohérents ; annulation de requête si supportée. | P1 |
| `frontend/components/cv-editor/design/DesignPanel.tsx` | Adapter | Contrôles conformes au rendu, longueur et qualification ATS effective. | P1 |
| `frontend/app/cv/[id]/print/page.tsx` | Modifier | Monter le rendu paginé exact et exposer ses erreurs/readiness. | P1 |
| `backend/app/services/cv_template_catalog.py` | Étendre | Libellés, facettes, suggestions, presets complets, modèles étudiants limités. | P1 |
| `backend/app/schemas/cv_template.py` | Étendre | Contrat additif avec valeurs par défaut. | P1 |
| `backend/app/api/routers/cv_templates.py` | Modifier | Recommandation utilisant le catalogue actif et paramètres validés. | P1 |
| `backend/app/api/routers/cv_improve.py` | Corriger | Contrôle modèle actif et application atomique style/ordre dans le versionnement existant. | P1 |
| `backend/app/schemas/cv.py` | Préciser | Unités et version de rendu si retenue ; conserver les CV historiques lisibles. | P1 |
| `backend/app/schemas/cv_improve.py` | Adapter si contrat élargi | Validation stricte des nouveaux paramètres de simulation/style. | P1 |
| `backend/app/services/cv_style_catalog.py` | Modifier | Densité, longueur et options décrivant les vrais effets. | P1 |
| `backend/app/services/cv_export_service.py` | Corriger/étendre | Readiness, média print, exports multipages ; visibilité/ordre DOCX. | P0/P1 |
| `backend/app/models_mongo/cv.py` | Modifier seulement si version persistée ajoutée | Défaut rétrocompatible ; ne pas migrer les IDs de modèles. | P2 |
| `frontend/components/cv-editor/template/TemplateStep.test.tsx` | Étendre | Erreurs partielles, choix/filtres, verrou, groupes renommés. | P1 |
| `frontend/components/cv-editor/template/TemplatePreviewModal.test.tsx` | Étendre | Courses cache/révision, annulation et retry. | P1 |
| `frontend/services/cvTemplates.test.ts` | Étendre | Contrats ancien/nouveau serveur. | P1 |
| `frontend/components/cv-preview/CvDocument.test.tsx` | Étendre | Photo, ordre, unités/configuration et contenu conservé. | P1 |
| `frontend/components/cv-editor/CvEditorShell.test.tsx` | Étendre | Navigation modèle/informations et application pendant changement de route. | P1 |
| `backend/tests/test_cv_templates.py` | Étendre | Groupes, facettes, actifs, presets, simulation/application et conservation des champs. | P1 |
| `frontend/components/cv-preview/pagination/paginateBlocks.test.ts` | Créer | Placement, blocs trop longs, aucune perte/duplication, dernière page non vide. | P1 |
| `backend/tests/test_cv_export_rendering.py` | Créer | PDF réel, texte, pages, marges, médias et ressources tardives. | P1 |
| `backend/tests/test_cv_export_content.py` | Créer | DOCX : visibilité, ordre, champs riches et liens. | P0 |
| `frontend/scripts/generate-template-thumbnails.ts` | Créer au lot miniatures | Génération reproductible sur fixtures fictives et presets serveur. | P2 |
| `frontend/public/template-previews/` | Créer au lot miniatures | Assets générés versionnés, pas d'uploads de CV réels. | P2 |

## 16. Nouveaux composants éventuels

### 16.1. Composants à ne pas dupliquer

`TemplateCard`, `TemplateFilters`, `TemplateAudienceFilter`, `TemplatePreviewModal`, `CvPreviewStage` et `CvDocument` existent déjà. Ne pas créer respectivement un deuxième Card, un nouveau Selector global, un `TemplateCategoryTabs` redondant ou un `CVPreview` parallèle.

`TemplateGrid` ne mérite un composant que si la grille acquiert une responsabilité autonome réutilisée ; pour une boucle et quelques classes, la laisser dans `TemplateStep`. Les badges peuvent rester du JSX local tant qu'aucune logique de qualification n'est réutilisée ailleurs.

### 16.2. Ajouts justifiés

| Élément proposé | Responsabilité | Props / contrat | Interactions | Dépendances |
| --- | --- | --- | --- | --- |
| `useTemplatePreview` (hook) | Préparer le CV candidat sans mutation | `{ cv, templateId, catalogVersion }` → état discriminé, retry, CV candidat | Rechargement sur clé, réponses tardives ignorées | `cvImproveService`, types CV |
| `TemplatePreviewPanel` | Présenter la simulation desktop hors modale | `{ previewState, currentTemplateId, isApplying, onApply, onClose }` | Utiliser, fermer, consulter statut | Hook partagé, `CvPreviewStage`, `CvDocument`, `Button` |
| `PreviewToolbar` (extraction facultative) | Contrôles de consultation réutilisés | `{ zoom, fitMode, pageIndex, pageCount, onZoom, onFit, onPageChange, onFullscreen }` | Zoom, ajustement, navigation pages | Boutons existants ; aucune API ni store CV |
| `useCvPagination` (hook) | Mesurer et stabiliser un plan de pages | CV projeté, métriques du layout, révision → pages/statut/erreur | Recalcule sur contenu et ressources | Références DOM, fonts/images, algorithme pur |
| `paginateBlocks` (fonction) | Affecter les fragments mesurés aux pages | Blocs mesurés + hauteur utile + règles de conservation → plan | Aucune interaction UI | Types locaux, aucun réseau |

La navigation A/B reste dans `TemplateComparison`. Deux documents simultanés exigent des IDs uniques : ajouter un `documentId` optionnel à `CvDocument`, valeur par défaut `cv-print-root` uniquement pour l'usage principal/export. Les copies de comparaison et de mesure n'utilisent pas cet ID ; adapter les styles qui ciblent aujourd'hui strictement cet identifiant.

## 17. Modèle de données

### 17.1. Ne pas recréer un catalogue TypeScript indépendant

Le catalogue Python possède déjà `id`, `name`, `slug`, `family`, `audiences`, `audience_groups`, `ats_level`, `layout_type`, `columns`, `page_format`, couleurs de miniature, renderer et ordre. Réutiliser ces champs ; ne pas ajouter `pageLayout`, `atsFriendly` et `recommended` comme doublons non synchronisés.

`recommended` dépend du CV et du contexte de recherche : rester dans `TemplateRecommendation`. `page_format` décrit A4 ; le nombre de pages effectif appartient au rendu d'un CV, pas au template.

### 17.2. Extension typée proposée

Extrait de contrat cible, à ajouter aux types existants avec champs facultatifs pendant la transition :

```ts
type CVAudience = "student" | "professional";

type StudentCVType =
  | "pfe" | "pfa" | "internship" | "first-internship"
  | "apprenticeship" | "first-job" | "student-freelance";

type ProfessionalLevel = "junior" | "confirmed" | "senior" | "expert";
type ProfessionalGoal = "job-seeker" | "professional-freelance";

type TemplateAudienceFacet =
  | { audience: "student"; goals: StudentCVType[] }
  | { audience: "professional"; levels: ProfessionalLevel[]; goals: ProfessionalGoal[] };

interface TemplateCatalogExtensions {
  preset_version?: number;
  audience_facets?: TemplateAudienceFacet[];
  suggested_section_order?: CvSectionKey[];
  thumbnail?: { src: string; width: number; height: number; version: string };
  length_guidance?: "short" | "flexible";
  color_options?: string[];
  ats_validation?: {
    status: "not_tested" | "verified";
    preset_version: number;
    checked_at?: string;
    checks: ("text_extractable" | "reading_order" | "contacts_present")[];
  };
}

// Extension additive de TemplateAudienceGroup, ID historique préservé.
interface AudienceGroupExtension {
  audience_kind?: CVAudience;
}

type PreviewState =
  | { status: "idle" }
  | { status: "loading"; key: string }
  | { status: "ready"; key: string; cv: Cv }
  | { status: "error"; key: string; message: string };
```

Les nouveaux sous-types séparent volontairement niveau et objectif professionnel ; reprendre la liste de l'exemple utilisateur sous une seule union mélangerait à nouveau séniorité et recherche d'emploi. Les noms `student-freelance` et `professional-freelance` distinguent l'intention, sans dupliquer un même modèle visuel.

### 17.3. Exemple de nouvelle variante, non encore existante

```text
id: student_engineering
name: PFE / Engineering
renderer: ats
family: ats_canadian (famille technique conservée au premier lot)
audience_facets: student → pfe, pfa, internship, apprenticeship
suggested_section_order:
  summary, education, projects, skills, experiences, certifications, languages, custom
ats_level: safe
ats_validation.status: not_tested (jusqu'à validation réelle)
page_format: A4
length_guidance: flexible
design_preset:
  layout: single
  show_photo: false
  target_length: auto
  body_size_pt: 10.5
```

`family: ats_canadian` est aujourd'hui un identifiant technique hérité. Pour cette nouvelle variante, le label public de famille doit pouvoir être « Sobre / ATS » ; ne pas laisser croire que le modèle étudiant est réservé au Canada. Décider ce renommage d'affichage au même lot que l'ajout, sans changer les IDs existants ni propager une nouvelle famille technique partout pour un simple libellé.

### 17.4. Compatibilité et validation

- Pydantic : valeurs par défaut pour champs absents, union discriminée pour facettes ; clés d'ordre connues, sans doublons, avec stratégie d'ajout des sections manquantes.
- Frontend : normalisation à la frontière dans `cvTemplates.ts`; un serveur ancien laisse les objectifs avancés indisponibles mais la bibliothèque utilisable.
- IDs groupes inconnus : affichables depuis leurs labels et métadonnées, pas déduits du nom.
- Nouvel ID de template : registre Python, mapping renderer, miniature, tests contrat dans le même lot.
- Ancien template retiré : garder son renderer et preset pour lecture historique ; ne pas supprimer son entrée pour nettoyer le catalogue.
- Valeurs de `target_length` : typer l'union déjà acceptée par le backend, défaut explicite `auto` pour les nouvelles variantes ; décision de migration des anciens CV documentée.
- `color_options` décrit des choix supportés, pas un nouveau système de palette ; réutiliser les validations de `cv_style_catalog.py`.
- Une qualification ATS est invalidée si le preset change sans nouvelle vérification.

## 18. Inspirations retenues de CVTounsi

**Portée de la source :** le contenu public de [CVTounsi](https://www.cvtounsi.com/) présente deux types de parcours, trois familles, des variantes et un aperçu annoncé comme direct. Le [builder demandé](https://www.cvtounsi.com/?builder=true) n'a pas pu être parcouru ici ; placement exact des commandes, zoom, sauvegarde et ergonomie mobile restent non observés.

| Idée documentée publiquement | Intérêt | Adaptation proposée |
| --- | --- | --- |
| Distinguer parcours étudiant et expérimenté | Relier le CV aux informations réellement disponibles | Nos deux sélecteurs, avec junior et freelance traités explicitement. |
| Regrouper les modèles en familles lisibles | Réduire la difficulté du choix | Garder les trois renderers, enrichir les usages et montrer les différences utiles. |
| Associer modèle et exemple de document | Donner une preuve visuelle | Miniatures issues de notre propre moteur et données fictives originales. |
| Mettre en avant aperçu et A4 | Relier le choix au résultat téléchargeable | Renforcer notre scène existante puis sa fidélité multipage. |

Ces adaptations sont des propositions pour TunWork, pas des descriptions d'interactions observées chez CVTounsi. Conserver notre palette, typographie, navigation et composants ; ne reprendre aucun texte de démonstration, asset, logo ou composition visuelle exacte.

## 19. Éléments à ne pas reproduire

Le contenu public de CVTounsi emploie des qualifications de certification ATS et de caractère officiel européen. Ne pas reprendre ces garanties sans preuve applicable à nos fichiers. Notre catalogue possède déjà neuf variantes ; en multiplier les noms sans différence visible n'améliorerait pas le choix. [Source publique CVTounsi](https://www.cvtounsi.com/).

Autres décisions propres au projet, sans les attribuer à des défauts observés du builder de référence :

- Ne pas cantonner les étudiants aux modèles compacts ou les professionnels aux deux colonnes.
- Ne pas transformer la nationalité ou le marché en choix automatique irréversible.
- Ne pas imposer un CV d'une page à un parcours long.
- Ne pas mélanger les titres de profils français avec « Job Seeker » et « Freelancer » si le reste de l'interface est français.
- Ne pas adopter un carousel ou une interface mobile desktop miniaturisée faute d'avoir validé l'usage.
- Ne pas annoncer cinq langues parce que le site de référence en affiche : le rendu local doit réellement traduire ses titres et formats avant d'élargir ses promesses.

**À vérifier ultérieurement sur le builder réel si accessible :** nombre d'actions pour examiner puis appliquer un modèle, conservation du texte après changement, retour à la liste, traitement mobile et distinction zoom/pagination. Ces observations pourront affiner le plan ; elles ne bloquent pas les correctifs démontrés par le code local.

## 20. Roadmap d'implémentation

### Phase 1 — Audit reproductible et fondations de fiabilité

**Objectif :** sécuriser la sauvegarde et établir un baseline avant toute variation de rendu.

**Fichiers :** `frontend/context/CvEditorContext.tsx`, `frontend/hooks/useDebouncedAutosave.ts`, `frontend/components/cv-editor/CvReviewPanel.tsx`, `backend/app/services/cv_export_service.py`, tests de contenu export et shell.

**Composants :** contexte, revue, indicateur de sauvegarde existant. **Dépendances :** session locale autorisée pour vérifier le CV nº 23 ; fixtures fictives pour les tests automatisés. Les tests de données synthétiques peuvent avancer sans session.

**Travail :** reproduire M01/M02, corriger flush/retours tardifs ; aligner visibilité/ordre DOCX ; relever screenshots et PDF avant changements sur petits/moyens/grands CV ; documenter les versions de navigateur/polices. Ne pas écraser les fichiers locaux en cours.

**Validation :** une saisie immédiatement suivie de l'application puis du téléchargement apparaît partout ; échec de sauvegarde bloque l'action dépendante ; section cachée absente du Word ; pas de requête de mutation à l'ouverture d'un aperçu.

### Phase 2 — Catégorisation Étudiant / Professionnel

**Objectif :** livrer les deux profils demandés avec un contrat rétrocompatible.

**Fichiers :** `backend/app/services/cv_template_catalog.py`, `backend/app/schemas/cv_template.py`, `backend/app/api/routers/cv_templates.py`, `frontend/types/cvTemplate.ts`, `frontend/services/cvTemplates.ts`, `TemplateAudienceFilter.tsx`, `TemplateFilters.tsx`, `TemplateStep.tsx` et tests associés.

**Composants :** catégories et filtres existants. **Dépendance :** phase 1 pour toute action de choix ; renommage et filtrage peuvent être développés séparément des layouts.

**Travail :** renommer les groupes en gardant leurs IDs ; rendre freelance/junior professionnel accessibles ; ajouter facettes et états vides ; découpler recommandation du catalogue ; contrôler modèle actif.

**Validation :** les deux labels exacts sont présents ; filtres sans écriture ; modèle appliqué conservé hors filtre ; anciens payloads normalisés ; recommandation en erreur n'empêche pas la liste ; motif non trompeur.

### Phase 3 — Sélection, cartes et découverte

**Objectif :** rendre les modèles distincts et l'application explicite.

**Fichiers :** `TemplateCard.tsx/.module.css`, `TemplateThumb.tsx/.module.css`, `TemplateStep.tsx/.module.css`, `TemplateComparison.tsx/.module.css`, `TemplatePreviewModal.tsx`, futur `useTemplatePreview.ts`.

**Composants :** cartes existantes, hook partagé. **Dépendances :** phases 1–2 ; les vraies miniatures finales attendent les correctifs de rendu phase 5, sinon elles seront régénérées.

**Travail :** statuts dans le flux, état candidat distinct, images/fallback préparés, erreur/retry, cache par révision ; comparaison descriptive alimentée par le catalogue.

**Validation :** aucun chevauchement à 240 px ; sélection+recommandation coexistent ; retour modale restaure focus et position ; un seul patch par utilisation ; preview annulée ne pollue pas le cache.

### Phase 4 — Scène A4 et prototype de pagination

**Objectif :** améliorer la consultation et prouver la faisabilité du rendu multipage commun.

**Fichiers :** `CvPreviewStage.tsx/.module.css`, `CvDocument.tsx/.module.css`, `useFitToOnePage.ts`, futurs fichiers `pagination/*`, `frontend/utils/pageDimensions.ts`, `frontend/app/cv/[id]/print/page.tsx`, `backend/app/services/cv_export_service.py`.

**Composants :** scène conservée ; pagination nouvelle ; toolbar extraite seulement si utile. **Dépendance :** phase 1 ; les unités et polices de phase 5 doivent être fixées avant le baseline définitif.

**Travail :** zoom largeur/page, scroll intégral, plein écran mobile de dialogue ; prototype une colonne sur plusieurs pages ; readiness associée aux ressources ; test entrée/paragraphe dépassant une page. Désactiver l'ancien fit uniquement sur le chemin validé pendant la transition.

**Validation :** texte inchangé, aucune page vide ; ordre extrait correct ; pages preview/PDF identiques ; zoom sans effet sur export ; une réponse/mesure périmée ne marque pas le rendu prêt.

**Point de passage obligatoire :** ne pas généraliser aux trois familles ni lancer la création de nombreux templates avant succès du prototype. Si le découpage des blocs très longs échoue, garder le chantier en cours et corriger l'algorithme ; ne pas substituer une estimation de pages en la présentant comme exacte.

### Phase 5 — Lisibilité et templates adaptés

**Objectif :** corriger les trois architectures et proposer deux vrais modèles étudiants supplémentaires au maximum au premier lot.

**Fichiers :** `layouts/*`, `sections/*`, `CvDocument.tsx`, `frontend/styles/globals.css`, `backend/app/services/cv_template_catalog.py`, `backend/app/services/cv_style_catalog.py`, schémas de design et mapping renderer.

**Composants :** layouts et sections existants. **Dépendances :** phase 4 pour pagination, phase 2 pour métadonnées. Les corrections simples M04–M07 et polices peuvent précéder le prototype ; leur géométrie finale doit être stabilisée avant les captures de référence.

**Travail :** principale Executive large ; photo effective ; unités pt et variables sémantiques ; polices réellement disponibles ; ordre étudiant explicite ; pagination Executive/Europass ; variantes Minimal Student et PFE/Engineering ; régénération des miniatures.

**Validation :** les neuf IDs existants fonctionnent ; deux nouveaux IDs ont un mapping et des fixtures ; tous les champs riches restent présents ; aucun changement automatique de contenu ; CV long lisible ; photo conservée en base lorsqu'elle est masquée.

### Phase 6 — Desktop, tablette et mobile

**Objectif :** adapter la consultation à l'espace disponible.

**Fichiers :** shell CSS, step/card CSS, `TemplatePreviewModal`, `Modal`, stage CSS, éventuel `TemplatePreviewPanel`, revue CSS.

**Composants :** panneau desktop conditionnel, dialogue mobile et filtres repliés. **Dépendances :** preview stable phase 4 et cartes phase 3 ; ne pas rendre plusieurs exemplaires lourds cachés avec le CSS.

**Travail :** seuil par largeur utile, une/deux/trois cartes, footer sticky avec espace réservé, safe-area, contrôle des barres navigateur ; aucune modification responsive de la feuille elle-même.

**Validation :** parcours complet à 320/390/768/1 024/1 440 px ; pas de rognage dissimulé par `overflow-x:hidden` global ; actions atteignables en portrait/paysage ; aperçu réellement plus lisible en plein écran.

### Phase 7 — ATS et accessibilité

**Objectif :** qualifier les promesses du catalogue et compléter les interactions accessibles.

**Fichiers :** `Tabs`, `Modal`, `Button.module.css`, cartes, filtres, sections/layouts, catalogue et tests d'export.

**Composants :** composants UI partagés existants. **Dépendances :** rendu final des phases 4–5 ; les contrastes et la navigation clavier sont appliqués au fil des phases, pas retardés jusqu'ici.

**Travail :** extraction texte, liens, ordre ; règles de badges fondées sur une version ; parcours clavier, lecteur d'écran, focus, contraste ; différence explicite PDF/Word/images.

**Validation :** qualification ATS uniquement sur variantes vérifiées ; lecteur d'écran identifie modèle courant/candidat ; aucun piège clavier ; aucune information essentielle uniquement colorée ou dans `title`.

### Phase 8 — Tests, régression et finition

**Objectif :** livrer une feature vérifiable sur l'état réel du projet.

**Fichiers :** tests existants listés section 15, nouveaux tests de pagination/export, fixtures et plan de recette.

**Composants :** ensemble du parcours, sans refactoring additionnel. **Dépendances :** lots fonctionnels achevés.

**Travail :** exécuter matrice section 21, comparer exports et images de référence, revoir messages/chargements, mesurer performances sur neuf modèles et CV long, tester reprise historique et déploiement backend/frontend décalé.

**Validation :** checklist section 22 signée ; régression restante documentée avec scénario et propriétaire ; aucune mention de validation visuelle authentifiée si elle n'a pas effectivement eu lieu.

**Ordonnancement pratique :** 1 → 2 → 3 ; corrections géométriques simples de 5 → prototype 4 → fin de 5 → 6 → 7 → 8. La comparaison A/B simultanée et les variantes supplémentaires restent P2/P3 et ne doivent pas retarder la correction de la lisibilité/export.

## 21. Tests à effectuer

### 21.1. État des tests observés

Les fichiers `TemplateStep.test.tsx`, `TemplatePreviewModal.test.tsx`, `CvDocument.test.tsx`, `CvEditorShell.test.tsx`, `cvTemplates.test.ts` et `backend/tests/test_cv_templates.py` existent. Ils couvrent déjà notamment liste de modèles, catégories, modèle sélectionné, recommandation, filtres, aperçu avec preset et absence de photo ATS.

Les tests existants ont été **lus, pas exécutés dans cette tâche documentaire**. Aucun résultat de test applicatif n'est revendiqué. Les tests DOM jsdom ne peuvent pas valider les dimensions réelles, la pagination Chromium ou le rendu des polices ; compléter avec navigateur réel.

### 21.2. Matrice fonctionnelle

| Scénario | Attendu | Niveau |
| --- | --- | --- |
| Étudiant PFE/PFA puis Stage | Résultats cohérents avec facettes, aucun patch de CV | Composant/API |
| Junior professionnel | Accessible dans CV Professionnel, pas classé étudiant par défaut | Catalogue/composant |
| Freelance étudiant vs professionnel | Les deux chemins existent, modèles partageables | Catalogue/composant |
| Modèle actuel hors filtre | Nom et état conservés ; action Voir le modèle actuel | Composant |
| Catalogue OK, recommandation 500 | Bibliothèque utilisable ; aide absente ou en erreur locale | Composant |
| Groupes indisponibles / ancien serveur | Tous les modèles visibles, facettes indisponibles sans crash | Contrat/composant |
| Application après saisie récente | Dernière valeur et nouveau modèle conservés après rechargement | Intégration |
| Flush en erreur | Aucun patch de style ni export envoyé | Intégration |
| Double clic et deux cartes rapides | Une seule mutation/version, boutons verrouillés | Intégration |
| Réponse après changement de CV | Aucun état de l'ancien CV appliqué au nouveau | Intégration |
| Aperçu B puis C, réponse B tardive | C reste affiché ; cache correct | Composant |
| Réglages modifiés pendant aperçu | Ancienne preview invalidée, nouvelle génération attendue | Composant/navigateur |
| Fermeture aperçu sans utilisation | Aucune écriture/version ; focus rendu à la carte | Composant/navigateur |
| Annuler puis Rétablir le modèle | ID, couleurs, ordre et visibilité rétablis ensemble | Intégration |
| Modèle retiré après chargement | Application refusée proprement ; modèle courant conservé | API/composant |
| Option d'ordre étudiant refusée | Ordre existant inchangé | Intégration |
| Option d'ordre acceptée | Aperçu et patch ont exactement le même ordre, sans réactiver les sections cachées | Intégration |

### 21.3. Fixtures de contenu

Créer des profils fictifs plausibles, avec données fixes, jamais des copies du CV nº 23 dans les assets ou tests publics :

- **S0 vide :** aucune expérience/projet/formation ; header incomplet ; pas de crash ni section vide imprimée.
- **S1 premier stage :** une formation, deux projets, huit compétences, deux langues, aucune expérience.
- **S2 PFE technique :** deux formations, quatre projets riches avec URLs et repositories, un stage, certifications.
- **P1 junior :** deux expériences, deux projets, formation courte.
- **P2 confirmé :** cinq expériences et réalisations, trois certifications, deux pages attendues après calibration de la fixture.
- **P3 senior dense :** dix expériences, longues descriptions, nombreuses compétences et langues ; pagination au-delà de deux pages autorisée.
- **L1 contenu limite :** fin de bloc à quelques pixels d'une frontière ; nom de 80 caractères ; URL de 200 caractères ; entrée plus haute qu'une page ; paragraphe sans séparation ; caractères accentués et apostrophes.
- **L2 ressources :** photo lente/cassée, polices lentes/indisponibles, dates année seule/mois seul, sections toutes cachées.

Appliquer les neuf modèles existants à S1, P2 et L1 au minimum. Étendre aux nouveaux modèles et aux cas critiques spécifiques Executive.

### 21.4. Pagination et export

- Dimensions PDF A4 : MediaBox autour de 595,28 × 841,89 points, avec tolérance d'arrondi explicitée.
- Nombre de pages issu du PDF égal au plan de pages pour la même révision.
- Aucun mot manquant ou dupliqué après extraction normalisée ; ignorer uniquement les éléments de continuation identifiés, pas des écarts arbitraires.
- Titres non orphelins ; entrées courtes conservées ; blocs très longs fragmentés proprement.
- Aucune dernière page vide ; aucune marge doublée ; contenu latéral non coupé.
- Zoom écran 25/75/100/150 % sans modification du PDF, vérifié par géométrie/texte et non par égalité binaire de fichiers contenant des métadonnées variables.
- `one_page` et `two_pages` sont des objectifs lisibles ; `auto` n'applique aucune compression illimitée.
- Image exportée contient toutes les pages annoncées ou produit une erreur/action explicite si dimensions non supportées.
- DOCX respecte masquage et ordre, contient réalisations, projets/liens selon projection, annonce sa mise en page simplifiée.
- Styles d'impression activés avant capture finale ; polices/images tardives ne changent pas la pagination après readiness.

### 21.5. Responsive, accessibilité et performances

Résolutions : 320×568, 390×844, 768×1 024, 1 024×768, 1 440×900, 1 920×1 080. Tester aussi zoom navigateur 200 % et navigation exclusivement clavier.

Mesurer débordement au niveau des conteneurs, pas seulement `body.scrollWidth`, car `overflow-x:hidden` global peut dissimuler un contenu rogné. Tester les quatre bords de la feuille à fort zoom, focus derrière les sticky bars, scroll de modale et retour à la carte.

Relecture avec lecteur d'écran : groupe de profils, résultats, modèle courant, candidat non appliqué, statut d'application, changement de pages. Audit de contraste sur les couleurs compositées et revue des noms accessibles des actions répétées.

Cibles produit à mesurer sur machine/environnement de référence documentés : filtrage de neuf modèles sans tâche longue perceptible ; une seule preview personnalisée montée en mode normal ; deux maximum en A/B ; absence de requête au simple changement de filtre local ; pas de recalcul de pagination provoqué par le seul zoom ; miniatures mises en cache et chargées progressivement.

### 21.6. Commandes et portée de validation future

Dans `frontend`, commencer par les tests existants concernés :

```powershell
npm run test -- components/cv-editor/template/TemplateStep.test.tsx components/cv-editor/template/TemplatePreviewModal.test.tsx components/cv-preview/CvDocument.test.tsx services/cvTemplates.test.ts
npx tsc --noEmit
```

Depuis la racine, tests catalogue existants :

```powershell
& 'backend/venv/Scripts/python.exe' -m pytest backend/tests/test_cv_templates.py
```

Adapter ensuite aux nouveaux fichiers de tests livrés. Exécuter build/lint selon la configuration effective du projet ; ne pas présenter un script `lint` déclaré comme une configuration ESLint déjà vérifiée. Un navigateur réel et un backend de test sont nécessaires à la recette d'export ; l'authentification du CV nº 23 est nécessaire uniquement à sa validation spécifique, pas aux fixtures fictives.

## 22. Critères d'acceptation

- [ ] Seul le document de planification est créé à l'issue de la présente tâche.
- [ ] Lors de l'implémentation, les modifications locales préexistantes sont préservées.
- [ ] Les boutons **CV Étudiant** et **CV Professionnel** apparaissent avec les libellés demandés.
- [ ] Junior, confirmé, senior, expert, stage/PFE/PFA, alternance, premier emploi et les deux contextes freelance ont un parcours défini.
- [ ] Les sous-filtres sont facultatifs et ne modifient jamais le CV par eux-mêmes.
- [ ] Le modèle actuel reste identifiable même hors filtre ; le modèle candidat est explicitement non appliqué.
- [ ] Ouvrir/fermer une preview, comparer ou zoomer ne crée aucune version.
- [ ] Une utilisation réussie crée une seule mutation de style/ordre et un historique cohérent.
- [ ] Une sauvegarde échouée empêche l'application ou le téléchargement dépendants.
- [ ] Après rechargement, le modèle et les dernières informations correspondent au choix confirmé.
- [ ] Les neuf IDs de modèles historiques restent lisibles et exportables.
- [ ] Les modèles retirés sont gérés par le serveur autant que par l'interface.
- [ ] Les cartes n'ont aucun badge superposé ni texte utile illisible ; les miniatures reflètent le vrai moteur.
- [ ] Executive réserve effectivement la grande colonne aux contenus longs.
- [ ] `show_photo=false` masque la photo partout où cette option est pertinente, sans effacer le fichier ni son URL.
- [ ] `body_size_pt` est rendu en points avec descendants cohérents ; les changements de rendu historiques sont documentés.
- [ ] Les couleurs/polices de l'application ne remplacent pas arbitrairement celles du CV.
- [ ] Les modes de longueur sont effectifs ; aucun texte n'est comprimé sous les bornes produit pour atteindre une page.
- [ ] Aperçu et PDF partagent des frontières de page vérifiées ; aucun contenu perdu, dupliqué ou rogné.
- [ ] Les pages sont A4 et l'export ne contient aucune dernière page vide.
- [ ] Le zoom change uniquement la consultation ; fit largeur et page entière sont compréhensibles.
- [ ] PDF, Word et images sont présentés avec leurs différences réelles.
- [ ] Word respecte la visibilité et l'ordre des informations.
- [ ] Le badge ATS est fondé sur une variante/version testée et ne prétend pas à une certification universelle.
- [ ] Les interactions sont utilisables à 320 px, en tablette et sur grand desktop sans actions masquées.
- [ ] Clavier, focus, labels, contraste et dialogues répondent aux spécifications de la section 12.
- [ ] Les erreurs de catalogue, recommandation, preset et rendu ont une reprise adaptée.
- [ ] Les ressources tardives et réponses obsolètes ne rendent pas un ancien document comme s'il était actuel.
- [ ] La page authentifiée du CV nº 23 a été revue dans une session disponible avant de déclarer sa validation visuelle finale.
- [ ] Les limites d'observation de CVTounsi restent distinguées des choix de design propres au projet.

## 23. Risques techniques

| Risque | Probabilité / conséquence | Réponse prévue |
| --- | --- | --- |
| Sources locales déjà modifiées pendant l'audit | Élevée / écrasement ou mauvais point de départ | Patches ciblés, diff avant lot, ne pas restaurer les fichiers sans raison. |
| API et frontend déployés à des versions différentes | Moyenne / filtres vides ou crash | Contrat additif, normalisation, absence de facettes tolérée. |
| Compression retirée avant pagination prête | Élevée / CV longs débordants et export différent | Prototype une colonne, readiness et export livrés ensemble, qualification par famille. |
| Points/pixels corrigés | Élevée / variation de densité et nombre de pages sur anciens CV | Baselines, décision explicite de version de rendu si nécessaire, aucune migration heuristique. |
| Polices non disponibles | Élevée / reflow différent selon machine | Chargement fiable et fallback stable ; vérification `document.fonts` et rendu export. |
| Mesure avant images/polices ou après changement média | Élevée / pages supplémentaires ou coupures | Invalidation par génération, readiness après ressources et styles définitifs. |
| Pagination de très gros blocs et deux colonnes | Élevée / blanc excessif, fragment perdu | Tests de fragments, pas de découpe raster, algorithme pur vérifiable. |
| ID `cv-print-root` dupliqué en A/B/mesure | Moyenne / sélecteur d'export ambigu | ID paramétrable et racine unique pour impression. |
| Cache candidat périmé | Moyenne / preview différente de l'application | Clé révisionnée, réponse annulée ignorée avant insertion, tests de courses. |
| Personnalisation conservée accidentellement entre presets | Moyenne / variantes incohérentes | Documenter les options réinitialisées/conservées ; presets structurants complets. |
| Modification de Modal/Tabs/Button partagés | Moyenne / régression hors bibliothèque | Extensions compatibles et vérification des usages existants, pas de refonte globale. |
| Qualification ATS trop optimiste | Moyenne / promesse non tenue | Badge lié au rendu/version, extraction réelle, wording prudent. |
| PNG/JPEG multipage trop volumineux | Moyenne / mémoire/capture limite | Mesurer dimensions, fallback PDF explicite, ZIP séparé hors premier lot. |
| État local remplacé après une nouvelle saisie | Élevée / perte apparente ou persistée | Flush vérifié, verrou de mutation et gestion des réponses par révision/CV. |
| Session authentifiée indisponible | Actuel / pas de validation visuelle du CV nº 23 | Audit source précis et fixtures ; inscrire la recette authentifiée comme condition non encore satisfaite. |

L'import de polices CSS doit respecter l'ordre prévu par le langage : `@import` avant les règles de style, sauf les exceptions admises. La sortie Next.js compilée doit être contrôlée avant d'affirmer que les polices ne chargent effectivement pas en production. [Référence MDN, règle `@import`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@import).

## 24. Recommandations finales

La meilleure amélioration n'est pas d'ajouter immédiatement une grande quantité de modèles. Le projet a déjà les éléments nécessaires à une sélection convaincante ; il faut d'abord les rendre fiables, lisibles et réellement cohérents avec l'export.

Conserver les trois moteurs, les composants partagés, le catalogue Python, le contexte d'édition et le système de versionnement. Livrer d'abord sauvegarde/export fiables, deux profils clairs, cartes compréhensibles et corrections de rendu. Puis introduire la pagination partagée, les variantes étudiantes réellement distinctes et la comparaison personnalisée.

Les décisions fermes de ce plan sont : deux audiences principales ; sous-filtres facultatifs ; aucune mutation lors de l'exploration ; ordre étudiant explicitement accepté ; grille plutôt que carousel principal ; scène A4 existante étendue ; longueur lisible plutôt que compression illimitée ; qualification ATS vérifiée ; préservation des technologies et IDs existants.

Les points restant à constater à l'écran sont explicitement limités : rendu authentifié du CV nº 23, interactions réelles du builder CVTounsi, géométrie compilée des polices et des risques CSS identifiés. Ils ne doivent pas être présentés comme déjà testés. Les chemins, contrats, règles d'interaction, dépendances et critères de ce document permettent de commencer les lots démontrés par le code sans reprendre l'analyse de toute la fonctionnalité.
