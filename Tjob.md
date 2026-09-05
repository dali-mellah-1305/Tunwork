# Tjob.md — Analyse et préparation de l'intégration TunisieTravail + Keejob + TunisJob

> **Statut : ANALYSE UNIQUEMENT — aucun code applicatif modifié.**
> Date d'analyse : 2026-08-30
> Seul fichier créé par cette étape : `Tjob.md`.

---

## 1. Résumé exécutif

### État actuel

Le module de scraping du projet est **déjà construit, complet et fonctionnel**. Il repose sur une
architecture à registre de sources (`SOURCE_REGISTRY`) conçue explicitement pour l'extension :
ajouter une source consiste à implémenter une classe et à l'enregistrer, **sans toucher au reste du
pipeline** (normalisation, déduplication, persistance, runs, API, UI).

Deux sources sont actuellement enregistrées :

| Source | Slug | État réel |
|---|---|---|
| TuniJobs | `tunijobs` | ✅ Opérationnelle, sélecteurs vérifiés sur HTML réel, fixtures de test présentes |
| EmploiTunisie | `emploi_tunisie` | ⚠️ Non fonctionnelle — site bloqué par Cloudflare, sélecteurs jamais validés (placeholders marqués `# A VERIFIER`) |

### Contenu utile de l'archive

⚠️ **Le fichier demandé s'appelle `Tjob.rar` dans la consigne, mais il n'existe pas sous ce nom.**
L'archive réellement trouvée est `C:\Users\user\Downloads\TtjoB.rar`, déjà décompressée dans
`C:\Users\user\Downloads\TtjoB\TtjoB\kjob\`. C'est cette archive qui a été analysée ici (elle contient
bien les scrapers TunisieTravail et Keejob attendus, ce qui confirme qu'il s'agit du bon fichier).

L'archive contient un **projet autonome et séparé** (FastAPI + SQLAlchemy + Streamlit/dashboard),
dont seuls 4 fichiers présentent un intérêt réel : la logique d'extraction de **Keejob** et de
**TunisieTravail** (URLs, pagination, sélecteurs CSS, parsing des dates françaises).

### État de TunisJob — point le plus important de cette analyse

**`TunisJob présent dans Tjob.rar (TtjoB.rar) : NON`** — vérifié par recherche exhaustive
(`tunisjob`, `tunis-job`, `tunis_job`) sur toute l'archive : **zéro occurrence**.

**En revanche, une implémentation existe déjà dans le projet** : `TuniJobsSource`
(`backend/app/services/scraping/sources/tunijobs.py`, 235 lignes), ciblant `https://www.tunijobs.com`.

✅ **Divergence de nommage résolue (2026-09-01, lors de l'implémentation)** : l'archive `TtjoB.rar`
contient en réalité DEUX dossiers distincts — `kjob/` (analysé ci-dessus) et un second, `Tjob/`,
jamais ouvert lors de l'analyse initiale. `Tjob/` s'est avéré être une itération antérieure du
**même** outil (il contient `kjob.rar` en son sein, l'archive ancêtre de `kjob/`) : un script
autonome `tunisietravail_scraper.py` et des exports de données historiques
(`data/latest_unified_*.json/csv/xlsx`). Le champ `source` de ces 6 fichiers d'export ne contient
**que** `"TunisieTravail"` et `"Keejob"` — jamais un troisième site nommé « TunisJob ». Confirmation
définitive : « **TunisJob** » ≡ « **TuniJobs** » (tunijobs.com), et « Tjob »/« TtjoB » n'était que le
nom de code personnel du développeur pour cet outil, sans rapport avec un site tiers.

Nous sommes donc dans le **Cas 2** de la consigne : TunisJob absent de l'archive, présent dans le
projet → **conserver l'implémentation actuelle**, qui est de surcroît la seule source validée sur du
HTML réel. Aucune duplication à craindre : il n'existe pas de seconde implémentation concurrente.

### Suppression prévue d'EmploiTunisie

29 références réparties sur 10 fichiers (dont 1 seule dans le frontend, et uniquement dans un test).
Un point de vigilance métier majeur : `PUBLIC_SOURCE_PRIORITY` dans `job_offer_service.py` — voir §6.

### Sources finales attendues

```
TunisieTravail + Keejob + TunisJob (= TuniJobs, existant)
EmploiTunisie = complètement supprimé
```

### Verdict d'ensemble

L'effort réel est **modéré et bien cerné** : l'architecture d'accueil existe déjà et n'a pas besoin
d'être créée. Le travail consiste à écrire **2 nouvelles classes de source** (en portant la
connaissance des sélecteurs depuis l'archive, pas le code lui-même — voir §14), à supprimer une
source, et à ajuster une règle métier d'affichage. **Aucune dépendance nouvelle n'est requise.**

---

## 2. Architecture actuelle du projet

Observée réellement, pas supposée.

| Couche | Réalité |
|---|---|
| Backend | FastAPI (Python 3.9), routeurs dans `backend/app/api/routers/`, enregistrés dans `routers/__init__.py` puis `app/main.py` sous le préfixe `/api` |
| Base de données | **MongoDB via PyMongo synchrone** — pas d'ORM, schéma implicite ; index créés par `_ensure_indexes()` dans `app/database/mongo.py` |
| Identifiants | Entiers auto-incrémentés (collection `counters`, `app/models_mongo/counters.py::next_id`) |
| Modèles | Pydantic dans `app/models_mongo/` avec sérialisation manuelle `from_document()` / `to_document()` |
| Schémas API | Pydantic v2 dans `app/schemas/` |
| Authentification | JWT (PyJWT) en cookie httpOnly ; garde admin `get_current_admin` (`app/api/deps.py`) → 401 / 403 |
| Frontend | Next.js 14 App Router, TypeScript, **CSS Modules** (pas de Tailwind), primitives dans `components/ui/` |
| Client HTTP frontend | `services/apiClient.ts` unique, proxy `/api/*` same-origin (`next.config.mjs`) |
| Tests backend | pytest + **mongomock** (base en mémoire), `tests/conftest.py` |
| Tests frontend | vitest + @testing-library |

---

## 3. Architecture actuelle du scraping

### Backend — `backend/app/services/scraping/`

| Fichier | Rôle réel |
|---|---|
| `base.py` | Contrat `ScrapingSource` (ABC) + dataclasses `RawOffer` / `ListingPage` |
| `sources/__init__.py` | `SOURCE_REGISTRY`, `get_source(slug)`, `list_source_slugs()` |
| `sources/tunijobs.py` | Source TuniJobs (`TuniJobsSource`) |
| `sources/emploi_tunisie.py` | Source EmploiTunisie (`EmploiTunisieSource`) |
| `http.py` | `HttpFetcher` — politesse, retries, détection de challenge anti-bot (`_looks_like_challenge`) |
| `browser.py` | Repli navigateur Playwright (désactivé par défaut, `SCRAPING_BROWSER_FETCH_ENABLED=false`) |
| `jsonld.py` | `extract_job_posting()` / `extract_all_job_postings()` — schema.org `JobPosting` |
| `normalizer.py` | `normalize_offer()`, `parse_flexible_date()`, `html_to_text()`, `normalize_url()` |
| `sanitize.py` | `sanitize_html()` (nh3/Ammonia) — assainit le HTML externe |
| `dedup.py` | `compute_dedup_key()` — cascade external_id → reference → url → fingerprint |
| `repository.py` | Persistance des runs et offres, verrou anti-concurrence par source |
| `runner.py` | `ScrapingService` — orchestration complète d'un run |
| `notifications.py` | Notifications admin (échec / succès partiel) |
| `errors.py` | `SourceBlockedError`, `SourceUnavailableError`, `ParsingError`, `UnexpectedStructureError` |

### Backend — modèles, schémas, routes

- Modèles : `app/models_mongo/job_offer.py`, `scraping_run.py`, `admin_notification.py`
- Schémas : `app/schemas/job_offer.py`, `scraping.py`, `notification.py`
- Routes : `app/api/routers/admin_scraping.py`, `admin_jobs.py`, `jobs.py`
- Service métier : `app/services/job_offer_service.py`

### Endpoints réellement exposés

| Méthode | Route | Rôle |
|---|---|---|
| `GET` | `/api/admin/scraping/sources` | Liste les sources (`ScrapingSourceInfo{slug, label}`) — **alimente la UI dynamiquement** |
| `POST` | `/api/admin/scraping/start` | Démarre un run |
| `GET` | `/api/admin/scraping/runs` | Historique paginé |
| `GET` | `/api/admin/scraping/runs/{run_id}` | Détail d'un run (polling) |
| `GET` | `/api/admin/scraping/notifications` | Notifications admin |
| `PATCH` | `/api/admin/scraping/notifications/{id}` | Marquer comme lue |
| `GET` | `/api/admin/scraping/status` | État agrégé (dashboard) |
| `GET/PATCH/DELETE` | `/api/admin/jobs...` | Gestion admin des offres |
| `GET` | `/api/jobs...` | Listing public candidat |

### Frontend

| Fichier | Rôle |
|---|---|
| `frontend/app/admin/scraping/page.tsx` | Interface de scraping (sélection source, période, lancement, polling, historique, notifications) |
| `frontend/app/admin/scraping/page.module.css` | Styles |
| `frontend/app/admin/jobs/page.tsx` | Gestion admin des offres |
| `frontend/app/jobs/page.tsx` | Listing public |
| `frontend/services/admin.ts` | `listScrapingSources`, `startScraping`, `listScrapingRuns`, `getScrapingRun`, ... |
| `frontend/types/scraping.ts` | `ScrapingSourceInfo`, `ScrapingRun`, `PeriodMode`, ... |

### 🔑 Point d'architecture décisif pour ce projet

Le sélecteur de sources de l'interface est **alimenté dynamiquement** par
`GET /api/admin/scraping/sources`, lui-même dérivé de `SOURCE_REGISTRY` :

```
frontend/app/admin/scraping/page.tsx
  → adminService.listScrapingSources()
    → GET /api/admin/scraping/sources
      → SOURCE_REGISTRY  (backend/app/services/scraping/sources/__init__.py)
```

**Conséquence majeure** : retirer `EmploiTunisieSource` du registre le fait disparaître de l'UI
automatiquement, et ajouter TunisieTravail/Keejob les fait apparaître automatiquement. **Aucune
modification du composant React n'est nécessaire** (hors le fichier de test, voir §6/§18). C'est
exactement le bénéfice recherché par l'architecture en place — il faut s'appuyer dessus plutôt que
de coder en dur une liste de sources côté frontend.

---

## 4. Sources de scraping actuellement disponibles

| Source | Présente | Backend | Frontend | État |
|---|---|---|---|---|
| **TuniJobs** (`tunijobs`) | ✅ Oui | `sources/tunijobs.py` (235 l.), enregistrée | Dynamique via `/sources` ; fixtures de test | ✅ **Opérationnelle** — sélecteurs vérifiés sur HTML réel (2026-08-29), fixtures `tunijobs_listing.html` / `tunijobs_detail.html` |
| **EmploiTunisie** (`emploi_tunisie`) | ✅ Oui | `sources/emploi_tunisie.py` (179 l.), enregistrée | Dynamique via `/sources` | ⚠️ **Non fonctionnelle** — Cloudflare "managed" 403 systématique ; sélecteurs = placeholders `# A VERIFIER` ; aucune fixture réelle |
| **TunisieTravail** | ❌ Non | — | — | À créer (connaissance disponible dans l'archive) |
| **Keejob** | ❌ Non | — | — | À créer (connaissance disponible dans l'archive) |

### Détail par source existante

**TuniJobs** — `slug="tunijobs"`, `label="TuniJobs"`, `base_url="https://www.tunijobs.com"`,
`LISTING_PATH="/jobs"`, pagination `?page=N`. `needs_detail()` retourne **toujours `True`** (le
listing ne donne qu'une date approximative type « il y a 9 jours » ; la date exacte vient du JSON-LD
`datePosted` de la page détail). Format retourné : `RawOffer` → `normalize_offer()` → document
`job_offers`. Intégration UI : via le registre dynamique.

**EmploiTunisie** — `slug="emploi_tunisie"`, `label="EmploiTunisie"`,
`base_url="https://www.emploitunisie.com"`, `LISTING_PATH="/recherche-jobs-tunisie"`. Stratégie
JSON-LD d'abord, repli DOM. `HttpFetcher` lève `SourceBlockedError` avant même d'atteindre le
parsing. Même format de sortie.

---

## 5. Analyse d'EmploiTunisie

### Fichier principal

`backend/app/services/scraping/sources/emploi_tunisie.py` (179 lignes) — classe
`EmploiTunisieSource(ScrapingSource)`.

Contenu : dictionnaire `SELECTORS` (10 entrées, toutes des placeholders documentés `# A VERIFIER`),
helpers `_text_or_none()` / `_first_datetime()`, méthodes `iter_listing_pages()`, `parse_listing()`,
`_offer_from_json_ld()`, `_parse_listing_dom()`, `needs_detail()`, `parse_detail()`.

### Limitation connue et documentée

Le site est protégé par un challenge anti-bot **Cloudflare "managed"** sur l'intégralité de ses
pages publiques (403 systématique, vérifié le 2026-08-29). Cette source **n'a jamais pu être validée
sur du HTML réel**. Le docstring du module le documente explicitement, et
`scraping_audit_report.md` la classe « partiellement implémentée / non corrigible ».

**Cela renforce la décision de suppression** : on ne supprime pas une fonctionnalité qui marche, on
supprime du code mort qui ne peut pas fonctionner en l'état.

### Inventaire exhaustif des références (29 occurrences / 10 fichiers)

Recherche effectuée sur `emploi_tunisie|EmploiTunisie|emploitunisie|EMPLOI_TUNISIE`, hors
`node_modules`, `__pycache__`, `venv`.

**Code applicatif backend (5 fichiers)**
- `app/services/scraping/sources/emploi_tunisie.py` — l. 1, 66, 67, 68, 69, 142 (le fichier entier)
- `app/services/scraping/sources/__init__.py` — l. 11 (import), l. 15 (entrée du registre)
- `app/services/job_offer_service.py` — l. 33 (commentaire), **l. 38 `PUBLIC_SOURCE_PRIORITY`** ⚠️
- `app/models_mongo/job_offer.py` — l. 3 (commentaire d'exemple dans le docstring)
- `app/services/scraping/jsonld.py` — l. 68 (renvoi en commentaire)

**Outillage backend (1 fichier)**
- `scripts/capture_source_fixture.py` — l. 7, 13, 14, 19 (exemple d'usage dans le docstring)

**Tests backend (3 fichiers)**
- `tests/test_scraping_parsing.py` — l. 6 (import), l. 53-55 (test dédié)
- `tests/test_admin_scraping_api.py` — l. 41 (assertion sur les slugs du registre)
- `tests/test_jobs_public_api.py` — l. 109, 111, 122, 123, 130, 136, 142, 147, 160, 165, 170 (**11 occurrences**, tests de la règle de priorité)

**Tests frontend (1 fichier)**
- `frontend/app/admin/scraping/page.test.tsx` — l. 20 (fixture de sources simulées)

**Documentation / scripts de vérification (2 fichiers)**
- `scraping_audit_report.md` — l. 24, 100, 115, 154, 175, 379, 463
- `verification_scraping.py` — l. 11, 71 (`BLOCKED_SOURCE = "emploi_tunisie"`), 228, 231

**⚠️ Aucune référence dans le code applicatif frontend** (uniquement dans un test). Confirmé par
grep sur `frontend/` hors `node_modules`.

### Le piège métier à ne pas manquer

`backend/app/services/job_offer_service.py` l. 38 :

```python
PUBLIC_SOURCE_PRIORITY = ("tunijobs", "emploi_tunisie")
```

Cette constante pilote `resolve_public_source()` : **côté candidat, une seule source est affichée à
la fois** — la première de ce tuple qui possède au moins une offre `ACTIVE`. Ce n'est pas une simple
liste décorative, c'est une **règle métier d'affichage public**.

Supprimer naïvement `"emploi_tunisie"` de ce tuple sans réfléchir à la place de TunisieTravail et
Keejob produirait un comportement surprenant : les offres des deux nouvelles sources seraient
**invisibles pour les candidats** tant que TuniJobs a la moindre offre active. Voir §6 et §21.

---

## 6. Plan de suppression d'EmploiTunisie

| Chemin | Élément | Action future | Impact |
|---|---|---|---|
| `backend/app/services/scraping/sources/emploi_tunisie.py` | Fichier entier (`EmploiTunisieSource`) | **Supprimer le fichier** | Aucun — plus aucun appelant après retrait du registre |
| `backend/app/services/scraping/sources/__init__.py` | l. 11 import, l. 15 entrée `SOURCE_REGISTRY` | **Supprimer les 2 lignes** | ✅ Disparaît automatiquement de `/api/admin/scraping/sources` **et donc de l'UI** |
| `backend/app/services/job_offer_service.py` | l. 38 `PUBLIC_SOURCE_PRIORITY` | **Redéfinir** — décision produit requise (voir ci-dessous) | ⚠️ **Élevé** — pilote la visibilité candidat |
| `backend/app/services/job_offer_service.py` | l. 31-37 commentaire explicatif | Réécrire selon la nouvelle règle | Documentaire |
| `backend/app/models_mongo/job_offer.py` | l. 3 docstring | Remplacer l'exemple par une source conservée | Cosmétique |
| `backend/app/services/scraping/jsonld.py` | l. 68 commentaire | Repointer vers une source conservée | Cosmétique |
| `backend/scripts/capture_source_fixture.py` | l. 7, 13, 14, 19 docstring | Réécrire l'exemple (ex. TunisieTravail) | Cosmétique — l'outil reste utile |
| `backend/tests/test_scraping_parsing.py` | l. 6 import, l. 53-55 test | **Supprimer** ; ajouter les tests équivalents pour les 2 nouvelles sources | Perte de couverture compensée |
| `backend/tests/test_admin_scraping_api.py` | l. 41 assertion | Remplacer par `{"tunijobs", "tunisietravail", "keejob"}` | Test doit refléter le nouveau registre |
| `backend/tests/test_jobs_public_api.py` | 11 occurrences | **Réécrire** avec une source conservée comme second choix | ⚠️ Le plus gros chantier de test |
| `frontend/app/admin/scraping/page.test.tsx` | l. 20 fixture | Remplacer par TunisieTravail ou Keejob | Faible |
| `scraping_audit_report.md` | 7 occurrences | Mettre à jour ou marquer comme historique | Documentaire |
| `verification_scraping.py` | l. 11, 71, 228, 231 (`BLOCKED_SOURCE`) | **Décision requise** — le scénario « source bloquée » perd son sujet | Voir note ci-dessous |

### Décision produit requise — `PUBLIC_SOURCE_PRIORITY`

Trois options, à trancher **avant** l'implémentation :

1. **Priorité étendue** — `("tunijobs", "tunisietravail", "keejob")` : conserve la sémantique
   actuelle (une seule source visible), mais les nouvelles sources restent masquées tant que
   TuniJobs produit des offres. Changement minimal, comportement possiblement contre-intuitif.
2. **Multi-sources** — supprimer le mécanisme de priorité et afficher les 3 sources simultanément
   côté candidat. Plus logique une fois qu'on dispose de 3 sources fonctionnelles, mais modifie le
   comportement public et impacte `list_offers_public()`, `resolve_public_source()` et ses tests.
3. **Statu quo technique** — `("tunijobs",)` seul : suppression stricte sans arbitrage, à
   re-trancher plus tard.

→ **Recommandation : option 2.** La règle de priorité n'existait que pour masquer une source de
qualité incertaine derrière une source fiable. Avec trois sources réellement fonctionnelles, ce
masquage prive les candidats de la majorité des offres. `À vérifier : validation produit requise
avant implémentation.`

### Note sur `verification_scraping.py`

Ce script utilise EmploiTunisie comme **cas de test réel du chemin « source bloquée par
Cloudflare »** (RUN 3). En le supprimant, on perd le seul cas concret exerçant `SourceBlockedError`
en conditions réelles. Le code de détection (`http.py::_looks_like_challenge`) reste utile pour
n'importe quelle source future. → Adapter le script pour simuler le blocage, ou documenter la
perte de ce scénario de vérification.

---

## 7. Analyse de TunisJob existant

**TunisJob (= TuniJobs) est PRÉSENT dans le projet actuel.**

Fichier : `backend/app/services/scraping/sources/tunijobs.py` (235 lignes) — classe
`TuniJobsSource(ScrapingSource)`.

| Aspect | Implémentation réelle |
|---|---|
| Slug / label / base | `tunijobs` / `TuniJobs` / `https://www.tunijobs.com` |
| Listing | `/jobs?page=N` — rendu côté serveur (Next.js + Tailwind, classes utilitaires stables) |
| Pagination | `iter_listing_pages()` — boucle 1..`max_pages`, arrêt sur page vide ; ≥500 → `SourceUnavailableError` ; ≥400 en page 1 → `SourceUnavailableError` ; ≥400 après → fin normale ; page 1 sans offre → `UnexpectedStructureError` |
| Sélecteurs listing | `a[href*="/company/"] h3` (titre), `_card_container()` (remontée 3 niveaux vers la carte), `p.text-gray-700` (entreprise), `_extract_card_meta()` (paires label/valeur), `_extract_card_skills()` (`div.flex.flex-wrap div`), `_extract_card_publication_raw()` (span commençant par « publi ») |
| Détail | `needs_detail()` → **toujours `True`** ; `parse_detail()` lit le JSON-LD `JobPosting` via `extract_job_posting()` + `_extract_detail_meta()` pour les champs hors schema.org |
| Champs extraits | title, source_url, company_name, description_html, contract_type, experience_level, education_level, skills, location (via `_location_from_json_ld`), publication_date_raw (`datePosted`), expiration_date_raw (`validThrough`) |
| Normalisation | Déléguée à `normalizer.normalize_offer()` — la source ne normalise pas elle-même (dates laissées en `*_raw`) |
| Gestion d'erreurs | JSON-LD absent → `ParsingError` ; carte cassée → `logger.warning` + `continue` (une carte ne casse pas le listing) ; helper `_clean_meta_value()` neutralise `-`, `—`, `n/a`, « non précisé » |
| Tests / fixtures | `tests/fixtures/scraping/tunijobs_listing.html`, `tunijobs_detail.html` ; `tests/test_scraping_parsing.py` |
| Intégration UI | Dynamique via `SOURCE_REGISTRY` → `/api/admin/scraping/sources` |

### Verdict

**À conserver telle quelle.** C'est la seule source du projet validée sur du HTML réel, elle
respecte parfaitement le contrat `ScrapingSource`, elle est testée avec des fixtures, et **aucune
implémentation concurrente n'existe** (ni dans le projet, ni dans l'archive). Il n'y a donc **aucun
risque de duplication** et aucune fusion à opérer.

Le seul point ouvert est la question de nommage (§1) : si « TunisJob » désigne une plateforme
*différente* de tunijobs.com, alors un scraper supplémentaire serait à créer — mais rien dans le
projet ni dans l'archive ne suggère cela.

---

## 8. Analyse de `Tjob.rar` (fichier réel : `TtjoB.rar`)

### Localisation

- Archive : `C:\Users\user\Downloads\TtjoB.rar`
- Décompressée : `C:\Users\user\Downloads\TtjoB\TtjoB\kjob\`
- Contient aussi `TtjoB\TtjoB\Tjob.zip` et un dossier `TtjoB\TtjoB\Tjob\` — d'où le nom `Tjob` de la consigne.

### Arborescence utile (hors `node_modules`, `__pycache__`, `venv`)

```
kjob/
├── app.py                          # Point d'entrée (dashboard)
├── keejob_scraper.py               # (351 l.) version standalone ancienne
├── keejob_scraper_final.py         # (419 l.) version standalone ancienne
├── test_scraper.py
├── scraper/                        # ⭐ PACKAGE CŒUR
│   ├── __init__.py                 # exporte BaseScraper, KeejobScraper, TunisieTravailScraper
│   ├── base.py         (42 l.)     # ABC BaseScraper
│   ├── core.py         (363 l.)    # ⭐ KeejobScraper
│   ├── parser.py       (182 l.)    # ⭐ parseurs Keejob (listing + détail + dates FR)
│   ├── tunisietravail_core.py   (176 l.)  # ⭐ TunisieTravailScraper
│   ├── tunisietravail_parser.py (214 l.)  # ⭐ parseurs TunisieTravail
│   ├── database.py     (207 l.)    # SQLite/SQLAlchemy — non pertinent
│   ├── exporter.py     (47 l.)     # export Excel — non pertinent
│   └── mailer.py       (818 l.)    # emailing — non pertinent
├── backend/                        # Projet FastAPI + SQLAlchemy autonome (non pertinent)
│   └── app/{api,core,database,exceptions,models,schemas,services}/
├── dashboard/                      # UI Streamlit (charts, interface, theme) — non pertinent
├── frontend/                       # Front séparé (dist + node_modules) — non pertinent
├── sendmail/                       # API d'envoi d'emails — non pertinent
└── scratch/                        # Scripts de debug — non pertinent
```

### Contrat de l'archive (`scraper/base.py`)

```python
class BaseScraper(ABC):
    @property
    @abstractmethod
    def source_name(self) -> str: ...
    @abstractmethod
    def scrape(self, pages=3, date_filter=None, detail_mode=True,
               on_progress=None) -> list[dict]: ...
    @abstractmethod
    def stop(self) -> None: ...
```

**Incompatible avec le contrat du projet.** L'archive expose une méthode `scrape()` monolithique
qui gère elle-même sa pagination, ses requêtes HTTP, son filtrage par date et sa progression, et
retourne des `list[dict]` bruts. Le projet, lui, sépare `iter_listing_pages()` / `parse_listing()` /
`needs_detail()` / `parse_detail()`, et confie HTTP, dates, dédup et persistance au pipeline.

### Dépendances de l'archive

`requests`, `beautifulsoup4`, `lxml`, `sqlalchemy`, `pandas`, `openpyxl`, `fastapi`, `uvicorn`,
`python-multipart`.

**Le projet n'en a besoin d'aucune** : il utilise `httpx` (via `HttpFetcher`) au lieu de `requests`,
et `selectolax` au lieu de `BeautifulSoup`/`lxml`. → **Aucune dépendance à installer** (§14).

---

## 9. Analyse du scraper TunisieTravail (archive)

Fichiers : `scraper/tunisietravail_core.py` (176 l.) + `scraper/tunisietravail_parser.py` (214 l.).

| Aspect | Détail |
|---|---|
| URL de base | `https://www.tunisietravail.net` |
| Pagination | `f"{BASE_URL}/page/{page_num}/"` si `page_num > 1`, sinon `f"{BASE_URL}/"` — **schéma WordPress** |
| Récupération | `requests.Session` + `Retry(total=3, backoff_factor=1.5, status_forcelist=[429,500,502,503,504])` ; `_get()` applique `time.sleep(delay + random.uniform(0, 0.3))` (délai 1.0 s + jitter) ; force `resp.encoding = "utf-8"` |
| Listing | `parse_listing_page_tt(html, page_url, base_url)` — `soup.find_all("article")`, repli sur `div` par regex de classe, puis repli sur les liens matchant `tunisietravail\.net/[^/]+-\d+/?$` |
| Filtrage d'URL | Exclut `/category/`, `/page/`, `/recruiter/`, `/users/`, `/contact` ; déduplication via `seen_urls` |
| Détail | `parse_detail_page_tt(html, url)` — catégories via liens `/category/`, nettoyage des blocs `sidebar\|related\|share\|comment\|footer\|navigation\|pagination` |
| Dates | `parse_french_date_tt()` → retourne un **dict** `{year, month, day}` (≠ Keejob qui retourne un `datetime`) |
| Erreurs | `raise_for_status()` + `Retry` de urllib3 ; pas d'exceptions métier typées |

**Points d'attention pour le portage** : le repli en cascade (article → div → regex de liens)
suggère un HTML peu structuré ; l'`encoding = "utf-8"` forcé indique un site qui déclare mal son
encodage ; le délai de 1 s + jitter suggère une source sensible à la charge.

---

## 10. Analyse du scraper Keejob (archive)

Fichiers : `scraper/core.py` (363 l.) + `scraper/parser.py` (182 l.).
(Les fichiers racine `keejob_scraper.py` / `keejob_scraper_final.py` sont des versions antérieures
redondantes — voir §14.)

| Aspect | Détail |
|---|---|
| URL de base | `https://www.keejob.com/offres-emploi/` |
| Récupération | `requests.Session` + `Retry(total=3, backoff_factor=0.3, status_forcelist=(500,502,504))` ; délai 0.3 s |
| Stratégie | **4 modes** : `_scrape_two_phase` (listing rapide puis détails des seules offres correspondant à la date), `_scrape_listing_only`, `_scrape_all_details` |
| Listing | `parse_listing_page(html, base_url)` — `soup.find_all("article")` |
| Sélecteurs listing | `h2 a` (titre + URL + id via regex `/offres-emploi/(\d+)/`), `p a[href*="/companies/"]` (entreprise), `span.inline-flex.items-center` (tags), `div.flex.items-center.whitespace-nowrap` (date + lieu) |
| Classification des tags | Heuristique par mots-clés : contrat (`cdi, cdd, sivp, stage, freelance, interim, saisonnier, pfe`), salaire (`tnd` ou tiret + chiffres), sinon secteur |
| Détail | `parse_detail_page(html, url)` — `h1` (titre), `a[href*="/companies/"]` (entreprise, avec repli sur le motif « X **recrute** Y » dans le titre) |
| Mapping détail | 9 libellés → clés : Date de publication, Lieu de travail, Type de contrat, Salaire proposé, Expérience requise, Niveau d'études, Référence, Disponibilité, Secteur d'activité — lus via `find(string=...)` puis `find_next_sibling()`, avec replis partiels anti-accents |
| Description | `h2` contenant « Description » → `parent.find_next_sibling()` → agrégation de `p, li, h3, h4, strong, em` |
| Dates | `parse_french_date()` → gère « aujourd'hui », « hier », et `JJ mois AAAA` via `MONTHS_FR` ; `remove_accents()` pour la robustesse |

**Points d'attention** : `id` numérique extrait de l'URL → **excellent candidat pour `external_id`**
(dédup stable, cf. §19) ; `Référence` → candidat pour `source_reference` ; les champs `salary`,
`availability`, `industry` n'ont **pas d'équivalent** dans le modèle du projet (voir §19).

---

## 11. Analyse du scraper TunisJob dans `Tjob.rar`

# `TunisJob présent dans Tjob.rar : NON`

**Méthode de vérification** — recherche insensible à la casse sur l'intégralité de l'archive
(`grep -ril "tunisjob\|tunis-job\|tunis_job"`, hors `node_modules` / `__pycache__`) :
**0 fichier correspondant**.

Recherche complémentaire des sources mentionnées dans les `.py` de l'archive :

| Terme | Occurrences |
|---|---|
| Keejob / keejob / KEEJOB | 68 |
| TunisieTravail / tunisietravail | 45 |
| tunisjob / tunis-job / tunis_job | **0** |
| emploitunisie / EmploiTunisie | **0** |

L'archive ne contient **que** TunisieTravail et Keejob. (Elle ne contient pas non plus EmploiTunisie,
ce qui est cohérent avec l'objectif de suppression.)

### Stratégie recommandée

Nous sommes dans le **Cas 2** de la consigne : **conserver l'implémentation TuniJobs du projet**
(§7), qui est complète, testée, validée sur HTML réel et déjà intégrée au pipeline. Elle n'a besoin
d'**aucune adaptation** — les deux nouvelles sources viendront s'aligner sur le même contrat
`ScrapingSource` qu'elle respecte déjà.

Aucun risque de double implémentation : il n'existe qu'un seul scraper TunisJob/TuniJobs dans
l'ensemble projet + archive.

---

## 12. Comparaison des implémentations

### Matrice de décision

| Élément | Projet actuel | `Tjob.rar` (TtjoB) | Décision recommandée |
|---|---|---|---|
| **EmploiTunisie** | ✅ Présent (`emploi_tunisie.py`, non fonctionnel — Cloudflare) | ❌ Absent | 🗑️ **Supprimer** |
| **TunisJob / TuniJobs** | ✅ Présent (`tunijobs.py`, opérationnel, testé) | ❌ **Absent** | ✅ **Conserver tel quel** — aucune adaptation |
| **TunisieTravail** | ❌ Absent | ✅ Présent (`tunisietravail_core.py` + `_parser.py`) | ➕ **Ré-implémenter** au contrat `ScrapingSource` en portant les sélecteurs |
| **Keejob** | ❌ Absent | ✅ Présent (`core.py` + `parser.py`) | ➕ **Ré-implémenter** au contrat `ScrapingSource` en portant les sélecteurs |

### Différences structurelles

| Axe | Projet actuel | Archive | Implication |
|---|---|---|---|
| **Contrat** | `ScrapingSource` : 4 méthodes granulaires, le pipeline pilote | `BaseScraper` : `scrape()` monolithique auto-pilotée | ❌ Incompatible — **réécriture obligatoire**, pas de copier-coller |
| **Client HTTP** | `httpx` via `HttpFetcher` (politesse, retries, détection anti-bot, concurrence) | `requests.Session` + `Retry` urllib3, `time.sleep` interne | Supprimer toute la couche HTTP de l'archive |
| **Parsing HTML** | `selectolax` (liaison C, rapide) | `BeautifulSoup` + `lxml` | Traduire les sélecteurs BS4 → selectolax |
| **Base de données** | MongoDB / PyMongo, `repository.py` | SQLite / SQLAlchemy (`database.py`) | Ignorer entièrement |
| **Format de sortie** | `RawOffer` (dataclass typée) → `normalize_offer()` | `list[dict]` bruts hétérogènes | Mapper vers `RawOffer` |
| **Dates** | `*_raw` en `str`, parsées par `normalizer.parse_flexible_date()` | Parsées dans le scraper (`datetime` pour Keejob, `dict` pour TunisieTravail) | ⚠️ **Ne pas porter le parsing de date** — laisser en brut |
| **Pagination** | Générateur `iter_listing_pages()`, arrêt anticipé piloté par `runner.py` | Boucle interne `for page in range(pages)` | Réécrire en générateur |
| **Filtrage par date** | Géré par `runner.py` (`_within_requested_period`) | `date_filter` interne, stratégie 2 phases | Supprimer — redondant |
| **Erreurs** | Exceptions typées (`SourceBlockedError`, `SourceUnavailableError`, `ParsingError`, `UnexpectedStructureError`) | `raise_for_status()` générique | Adopter les exceptions du projet |
| **Progression** | `ScrapingRun` en base + polling frontend | Callback `on_progress` | Supprimer |
| **Assainissement HTML** | `sanitize_html()` (nh3) obligatoire | Absent | Automatique via le pipeline |
| **Déduplication** | `compute_dedup_key()` en cascade | Absent (dédup partielle par `seen_urls`) | Automatique via le pipeline |
| **Arrêt** | Verrou en base + `reset_orphaned_running_runs()` | `stop()` + flag `_is_stopped` | Supprimer |

### Conclusion de la comparaison

> **Rien du code de l'archive ne peut être intégré tel quel.** Ce qui a de la valeur, c'est la
> **connaissance du terrain** : URLs, schémas de pagination, sélecteurs CSS, libellés de champs,
> heuristiques de classification. Le code lui-même appartient à une architecture différente et
> incompatible, et le porter mécaniquement introduirait une couche HTTP parallèle, un second
> système de dates et une pagination hors contrôle du `runner`.

---

## 13. Éléments à récupérer depuis `Tjob.rar`

| Chemin dans l'archive | Rôle | Raison de l'intégration | Adaptation nécessaire |
|---|---|---|---|
| `scraper/tunisietravail_core.py` | Scraper TunisieTravail | URL de base, schéma de pagination `/page/N/`, exclusions d'URL | Extraire **uniquement** : `BASE_URL`, motif de pagination, filtres d'URL. Réécrire en `iter_listing_pages()` avec `HttpFetcher` |
| `scraper/tunisietravail_parser.py` | Parseurs TunisieTravail | Sélecteurs listing/détail, regex de lien `[^/]+-\d+/?$`, nettoyage des blocs parasites | Traduire BS4 → selectolax. **Ne pas porter** `parse_french_date_tt()` |
| `scraper/core.py` | Scraper Keejob | URL de base `/offres-emploi/`, extraction de l'`id` numérique | Extraire URL + regex d'id. **Ne pas porter** les 4 stratégies ni la session HTTP |
| `scraper/parser.py` | Parseurs Keejob | Sélecteurs (`h2 a`, `p a[href*="/companies/"]`, `span.inline-flex.items-center`, `div.flex.items-center.whitespace-nowrap`), mapping des 9 libellés détail, heuristique de classification des tags | Traduire BS4 → selectolax ; mapper les libellés vers les champs `RawOffer`. **Ne pas porter** `parse_french_date()` (déjà couvert par `normalizer.parse_flexible_date()`) |

### Ce qui est réellement récupéré

**De la connaissance, pas des fichiers.** Concrètement : 2 URLs de base, 2 schémas de pagination,
~15 sélecteurs CSS, 1 regex d'identifiant, 1 mapping de 9 libellés, 1 heuristique de classification
de tags, 1 liste d'exclusions d'URL.

---

## 14. Éléments à NE PAS intégrer

| Élément | Raison |
|---|---|
| `keejob_scraper.py`, `keejob_scraper_final.py` (racine) | **Doublons obsolètes** de `scraper/core.py` — deux versions antérieures du même scraper |
| `scraper/base.py` (`BaseScraper`) | Contrat concurrent et incompatible avec `ScrapingSource` — l'introduire créerait **deux abstractions rivales** |
| `scraper/database.py` | SQLite/SQLAlchemy — le projet est sur MongoDB avec `repository.py` |
| `scraper/exporter.py` | Export Excel — hors périmètre |
| `scraper/mailer.py` (818 l.) | Emailing — hors périmètre, le projet a ses propres notifications |
| `backend/` (archive) | Projet FastAPI + SQLAlchemy **complet et autonome** — dupliquerait toute l'application |
| `dashboard/`, `frontend/` (archive) | Streamlit / front séparé — le projet a son propre frontend Next.js |
| `sendmail/` | API d'emailing tierce |
| `scratch/`, `test_*.py`, `check_*.py`, `run_diagnostics.py` | Scripts de debug jetables |
| `requirements.txt` (archive) | `requests`, `beautifulsoup4`, `lxml`, `sqlalchemy`, `pandas`, `openpyxl` — **aucune n'est nécessaire** : le projet a déjà `httpx` et `selectolax` |
| `parse_french_date()` / `parse_french_date_tt()` | **Redondants** — `normalizer.parse_flexible_date()` gère déjà les dates françaises. En porter une créerait un second système de dates incohérent |
| Sessions HTTP, `Retry`, `time.sleep`, `on_progress`, `stop()`, `date_filter` | Tous déjà assurés par `HttpFetcher` / `runner.py` / `ScrapingRun` |
| `node_modules/`, `__pycache__/`, `dist/` | Artefacts de build |

> ⚠️ **Piège principal à éviter** : copier le dossier `scraper/` tel quel dans le projet. Cela
> introduirait `BaseScraper` en concurrence de `ScrapingSource`, une couche `requests` parallèle à
> `HttpFetcher`, et un parsing de dates doublonnant `normalizer.py` — soit exactement les
> duplications que la consigne demande d'éviter.

---

## 15. Architecture cible du scraping

Aucun fichier de pipeline n'est créé ou déplacé : seul le contenu de `sources/` change.

```
backend/app/services/scraping/
├── base.py                     (inchangé)
├── http.py                     (inchangé)
├── browser.py                  (inchangé)
├── jsonld.py                   (commentaire l.68 à repointer)
├── normalizer.py               (inchangé)
├── sanitize.py                 (inchangé)
├── dedup.py                    (inchangé)
├── repository.py               (inchangé)
├── runner.py                   (inchangé)
├── notifications.py            (inchangé)
├── errors.py                   (inchangé)
└── sources/
    ├── __init__.py             ✏️  SOURCE_REGISTRY = 3 sources
    ├── tunijobs.py             ✅ INCHANGÉ
    ├── tunisietravail.py       ➕ NOUVEAU  (TunisieTravailSource)
    ├── keejob.py               ➕ NOUVEAU  (KeejobSource)
    └── emploi_tunisie.py       🗑️  SUPPRIMÉ
```

Registre cible :

```python
SOURCE_REGISTRY = {
    TuniJobsSource.slug: TuniJobsSource,              # "tunijobs"
    TunisieTravailSource.slug: TunisieTravailSource,  # "tunisietravail"
    KeejobSource.slug: KeejobSource,                  # "keejob"
}
```

Fixtures cibles (`backend/tests/fixtures/scraping/`) :

```
tunijobs_listing.html      (existant)
tunijobs_detail.html       (existant)
broken_listing.html        (existant)
tunisietravail_listing.html   ➕ à capturer
tunisietravail_detail.html    ➕ à capturer
keejob_listing.html           ➕ à capturer
keejob_detail.html            ➕ à capturer
```

→ à produire avec `backend/scripts/capture_source_fixture.py` (outil déjà présent).

---

## 16. Stratégie d'intégration TunisJob

Les trois cas prévus par la consigne, appliqués au constat réel :

| Cas | Applicable ? | Conséquence |
|---|---|---|
| 1. Présent dans `Tjob.rar` | ❌ Non — 0 occurrence (§11) | — |
| 2. **Absent de l'archive, présent dans le projet** | ✅ **OUI** | **Conserver `TuniJobsSource` telle quelle** |
| 3. Absent des deux | ❌ Non | — |

### Stratégie retenue

`TuniJobsSource` (`sources/tunijobs.py`) est **conservée sans modification**. Elle respecte déjà le
contrat `ScrapingSource`, elle est déjà enregistrée, testée et validée sur HTML réel — c'est même
la **référence de qualité** sur laquelle les deux nouvelles sources doivent s'aligner.

- ✅ Une seule implémentation conservée — pas de duplication possible
- ✅ Aucune adaptation, aucun refactoring
- ✅ Même flux que TunisieTravail et Keejob (même contrat, même pipeline)
- ✅ Elle reste la source la plus fiable des trois

**Seule réserve** : la question de nommage (§1). `À vérifier : confirmer que "TunisJob" désigne bien
tunijobs.com.` Si une autre plateforme était visée, ce serait un **Cas 3** déguisé et il faudrait
créer un scraper supplémentaire — mais rien ne le suggère.

---

## 17. Modifications backend futures

| Fichier | État actuel | Modification future | Raison |
|---|---|---|---|
| `app/services/scraping/sources/tunijobs.py` | 235 l., opérationnel | **AUCUNE** | Déjà conforme (§16) |
| `app/services/scraping/sources/tunisietravail.py` | ❌ Inexistant | **CRÉER** `TunisieTravailSource` (slug `tunisietravail`, label `TunisieTravail`, base `https://www.tunisietravail.net`) | Source cible §9 |
| `app/services/scraping/sources/keejob.py` | ❌ Inexistant | **CRÉER** `KeejobSource` (slug `keejob`, label `Keejob`, base `https://www.keejob.com`) | Source cible §10 |
| `app/services/scraping/sources/emploi_tunisie.py` | 179 l., non fonctionnel | **SUPPRIMER** | Objectif de la consigne + code mort (Cloudflare) |
| `app/services/scraping/sources/__init__.py` | 2 sources | Retirer l'import + l'entrée EmploiTunisie ; ajouter les 2 nouvelles | Registre = 3 sources → propage à l'API et à l'UI |
| `app/services/job_offer_service.py` | `PUBLIC_SOURCE_PRIORITY = ("tunijobs", "emploi_tunisie")` | **Redéfinir** — décision produit §6 | ⚠️ Pilote la visibilité candidat |
| `app/models_mongo/job_offer.py` | Docstring l.3 cite `emploi_tunisie` | Remplacer l'exemple | Cohérence documentaire |
| `app/services/scraping/jsonld.py` | Commentaire l.68 | Repointer vers une source conservée | Cohérence documentaire |
| `scripts/capture_source_fixture.py` | Exemple EmploiTunisie | Réécrire l'exemple (TunisieTravail) | L'outil servira à capturer les nouvelles fixtures |
| `tests/test_scraping_parsing.py` | Teste TuniJobs + EmploiTunisie | Retirer EmploiTunisie ; **ajouter** les tests des 2 nouvelles sources | Couverture des nouvelles sources |
| `tests/test_admin_scraping_api.py` | `assert {"tunijobs", "emploi_tunisie"} <= slugs` (l.41) | `{"tunijobs", "tunisietravail", "keejob"}` | Refléter le nouveau registre |
| `tests/test_jobs_public_api.py` | 11 occurrences EmploiTunisie | Réécrire selon la décision `PUBLIC_SOURCE_PRIORITY` | ⚠️ Le plus gros chantier de test |
| `tests/fixtures/scraping/` | 3 fixtures | Ajouter 4 fixtures (listing + détail × 2 sources) | Tests sur HTML réel |
| `verification_scraping.py` | `BLOCKED_SOURCE = "emploi_tunisie"` | Adapter ou documenter la perte du scénario | §6 |
| `requirements.txt` | `httpx`, `selectolax`, `nh3`, `playwright`... | **AUCUNE** | Aucune dépendance nouvelle (§14) |
| `app/database/mongo.py` | Index `job_offers`, `scraping_runs` | **AUCUNE** | Index indépendants de la source |
| `app/api/routers/admin_scraping.py` | Routes dérivées de `SOURCE_REGISTRY` | **AUCUNE** | Générique par construction |
| `runner.py`, `normalizer.py`, `dedup.py`, `repository.py`, `http.py` | Pipeline | **AUCUNE** | Agnostiques de la source — c'est tout l'intérêt de l'architecture |

---

## 18. Modifications frontend / UI futures

### 🎯 Constat central : le frontend n'a (presque) rien à changer

Grep exhaustif sur `frontend/` (hors `node_modules`) : **une seule occurrence** d'EmploiTunisie,
dans `frontend/app/admin/scraping/page.test.tsx` l. 20 — un **fichier de test**, pas du code
applicatif.

| Élément | Action |
|---|---|
| **Suppression visuelle d'EmploiTunisie** | ✅ **Automatique** — le `<Select>` de sources est peuplé par `adminService.listScrapingSources()` → `/api/admin/scraping/sources` → `SOURCE_REGISTRY`. Retirer la source du registre suffit |
| **Conservation de TunisJob** | ✅ **Automatique** — reste dans le registre |
| **Intégration de TunisieTravail** | ✅ **Automatique** — apparaît dès son enregistrement |
| **Intégration de Keejob** | ✅ **Automatique** — idem |
| `frontend/app/admin/scraping/page.tsx` | **AUCUNE modification** — sélection, période (`today`/`custom`), lancement, polling 3 s, historique, notifications, badges de statut, loaders, erreurs : tout est agnostique de la source |
| `frontend/app/admin/scraping/page.module.css` | **AUCUNE** |
| `frontend/services/admin.ts` | **AUCUNE** |
| `frontend/types/scraping.ts` | **AUCUNE** |
| `frontend/app/admin/jobs/page.tsx` | **AUCUNE** — le filtre `source` est dynamique |
| `frontend/app/jobs/page.tsx` | **AUCUNE** — sauf si l'option 2 de §6 (multi-sources) impose un affichage de la source |
| `frontend/app/admin/scraping/page.test.tsx` l. 20 | ✏️ **Seule modification** : remplacer la fixture `{ slug: "emploi_tunisie", label: "EmploiTunisie" }` |

### Comportements UI à préserver (vérifiés dans `page.tsx`)

Sélecteur de source · modes de période (`today` / `custom` avec validation début ≤ fin ≤ aujourd'hui) ·
bouton de lancement avec `isStarting` · polling 3 s jusqu'au statut final · toasts de résultat
(succès / succès partiel / échec) · reprise du suivi d'un run déjà actif au rechargement · historique
paginé · notifications avec badge de non-lues · `Skeleton` de chargement · `Alert` d'erreur ·
gestion du 409 (« scraping déjà en cours pour cette source »).

**Aucun de ces comportements n'est affecté** par le changement de sources.

---

## 19. Contrat de données commun

### Cible : `RawOffer` → `normalize_offer()` → document `job_offers`

Champs de `RawOffer` (`base.py`) : `title` et `source_url` **obligatoires** ; tous les autres
optionnels (une source qui ne fournit pas un champ laisse `None` plutôt que d'échouer).

### Correspondance par source

| Champ `RawOffer` | TuniJobs (existant) | TunisieTravail (archive) | Keejob (archive) |
|---|---|---|---|
| `title` | `h3` dans `a[href*="/company/"]`, puis JSON-LD `title` | Lien listing / `h1` détail | `h2 a` listing / `h1` détail |
| `source_url` | `urljoin(base, href)` | `urljoin(base, href)`, filtré | `base + href` |
| `source` | `"tunijobs"` | `"tunisietravail"` | `"keejob"` |
| `company_name` | `p.text-gray-700` + JSON-LD `hiringOrganization.name` | Détail | `a[href*="/companies/"]` + repli « X recrute Y » |
| `description_html` | JSON-LD `description` | Article nettoyé | Bloc après `h2` « Description » |
| `description_text` | Dérivé par `html_to_text()` | Idem | Idem |
| `category` | — | Liens `/category/` | `Secteur d'activité` |
| `location` | JSON-LD `jobLocation.address` | Détail | `div.flex.items-center...` / `Lieu de travail` |
| `contract_type` | Meta « type d'emploi » | Détail | Tag heuristique / `Type de contrat` |
| `experience_level` | Meta « experience » | Détail | `Expérience requise` |
| `education_level` | Meta « niveau d'etude » | Détail | `Niveau d'études` |
| `skills` | Chips `div.flex.flex-wrap div` + JSON-LD `skills` | — | — |
| `publication_date_raw` | JSON-LD `datePosted` (ISO) | Texte FR (« 23 avril 2026 ») | Texte FR / « aujourd'hui » / « hier » |
| `expiration_date_raw` | JSON-LD `validThrough` | — | — |
| `source_reference` | — | — | ⭐ `Référence` |
| `external_id` | — | Id numérique de l'URL (`-\d+$`) | ⭐ Id via `/offres-emploi/(\d+)/` |

### ⚠️ Trois points de vigilance

**1. Formats de date hétérogènes.** TuniJobs fournit de l'ISO 8601 (JSON-LD) ; TunisieTravail et
Keejob fournissent du texte français, dont des valeurs relatives (« aujourd'hui », « hier »).
`normalizer.parse_flexible_date()` gère déjà `_FRENCH_MONTHS` et le format `JJ mois AAAA`.
→ `À vérifier : confirmer que parse_flexible_date() gère « aujourd'hui » / « hier », sinon l'étendre
(côté normalizer, JAMAIS dans les sources — la règle du projet est que les sources laissent les
dates en *_raw).`

**2. Champs sans équivalent.** L'archive Keejob extrait `salary`, `availability`, `industry`.
`JobOffer` n'a **ni `salary` ni `availability`**. Options : les ignorer (recommandé pour cette
phase), les fusionner dans la description, ou étendre le modèle (hors périmètre).
→ `industry` peut raisonnablement alimenter `category`.

**3. Qualité de la déduplication.** `compute_dedup_key()` applique la cascade
`external_id` → `source_reference` → `source_url` → empreinte SHA-256. Keejob fournit **à la fois**
un id numérique et une `Référence` → dédup optimale. TunisieTravail peut fournir un id via l'URL.
Extraire ces identifiants est donc **fortement recommandé** : sans eux, on retombe sur l'URL (fragile
aux paramètres) ou sur l'empreinte (fragile aux reformulations de titre).

---

## 20. Flux final attendu

```
Interface admin  (frontend/app/admin/scraping/page.tsx)
      │
      │  GET /api/admin/scraping/sources  ──►  SOURCE_REGISTRY
      │        (peuple dynamiquement le <Select> : 3 sources)
      ▼
Sélection source + période (today | custom)
      │
      │  POST /api/admin/scraping/start   ──►  admin_scraping.py (get_current_admin → 401/403)
      ▼
repository.start_run()   [verrou anti-concurrence par source → 409]
      ▼
ScrapingService.run()    (runner.py)
      │
      ├─► get_source(slug)  ──►  TuniJobsSource | TunisieTravailSource | KeejobSource
      │
      ├─► source.iter_listing_pages(fetcher, max_pages)
      │        └─ HttpFetcher : politesse, retries, détection anti-bot
      │           (SourceBlockedError / SourceUnavailableError)
      │
      ├─► source.parse_listing(html)            ──►  List[RawOffer]
      │
      ├─► si source.needs_detail(offer) :
      │        fetcher.get(offer.source_url)
      │        └─► source.parse_detail(html, offer)   ──►  RawOffer enrichie
      │
      ├─► normalizer.normalize_offer(raw)
      │        └─ sanitize_html() · html_to_text() · parse_flexible_date() · normalize_url()
      │
      ├─► dedup.compute_dedup_key(normalized)
      │        └─ external_id → source_reference → source_url → fingerprint
      │
      ├─► repository.upsert_offer()   ──►  collection `job_offers` (MongoDB)
      │        └─ compteurs du run : found / created / updated / unchanged / duplicates / failed
      │
      └─► repository.finish_run()  +  notifications (échec | succès partiel)
                │
                ▼
        Polling frontend (3 s)  ──►  GET /api/admin/scraping/runs/{id}
                │
                ▼
        Toast de résultat · historique paginé · badge de notifications
                │
                ▼
        Consultation :  GET /api/admin/jobs   (admin, toutes sources)
                        GET /api/jobs         (candidat, selon PUBLIC_SOURCE_PRIORITY §6)
```

**Le pipeline est strictement identique pour les 3 sources.** Seules les 4 méthodes de la classe
`ScrapingSource` diffèrent.

---

## 21. Risques et points de vigilance

### 🔴 Risque élevé

| Risque | Détail | Mitigation |
|---|---|---|
| **`PUBLIC_SOURCE_PRIORITY` mal ajustée** | Une seule source visible côté candidat. Mal reconfiguré → les offres TunisieTravail/Keejob restent **invisibles** malgré un scraping réussi. Panne silencieuse : aucune erreur, aucun log | Trancher §6 **avant** de coder ; test explicite « les 3 sources sont visibles » |
| **Sélecteurs de l'archive périmés** | Les sélecteurs datent de la capture de l'archive. Keejob (`span.inline-flex.items-center`) et TuniJobs sont des classes utilitaires Tailwind, **très volatiles** | **Valider sur HTML réel avant d'écrire les tests** via `capture_source_fixture.py`. Ne jamais présumer qu'un sélecteur de l'archive fonctionne encore |
| **Régression des tests publics** | `test_jobs_public_api.py` : 11 occurrences, toute la logique de priorité | Réécrire en même temps que la décision §6, pas après |

### 🟠 Risque moyen

| Risque | Détail | Mitigation |
|---|---|---|
| **Duplication d'architecture** | Copier `scraper/` de l'archive introduirait `BaseScraper` vs `ScrapingSource`, `requests` vs `HttpFetcher`, un 2ᵉ parseur de dates | **Ne porter que la connaissance** (§13/§14). Revue de code sur ce point précis |
| **Doublons d'offres inter-sources** | Une même annonce publiée sur 2 sites → 2 documents (dédup non transverse : URLs et ids différents) | Comportement **actuel et assumé** (dédup par source). Une dédup transverse serait un chantier distinct |
| **Dates « aujourd'hui »/« hier »** | Si `parse_flexible_date()` ne les gère pas → `publication_date = None` → filtrage par période cassé | Vérifier ; étendre le **normalizer** si besoin, jamais les sources |
| **Pagination WordPress TunisieTravail** | `/page/N/` peut renvoyer 200 avec une page vide au lieu de 404 | `parse_listing()` vide après page 1 → fin normale (déjà géré par le contrat) |
| **Volume et durée** | 3 sources × N pages × requêtes détail. TuniJobs visite **toujours** le détail | `SCRAPING_MAX_PAGES=30`, `SCRAPING_DELAY_SECONDS=1.5`, `SCRAPING_MAX_CONCURRENCY=2` déjà en place. Un run = **une** source |
| **Mémoire (machine 8 Go)** | Playwright désactivé par défaut, mais TunisieTravail/Keejob pourraient le déclencher | Garder `SCRAPING_BROWSER_FETCH_ENABLED=false` ; activer seulement si un blocage réel l'exige |

### 🟡 Risque faible

| Risque | Détail | Mitigation |
|---|---|---|
| **Anti-bot sur les nouvelles sources** | Keejob/TunisieTravail pourraient déployer un Cloudflare comme EmploiTunisie | `HttpFetcher` détecte déjà et lève `SourceBlockedError` → run `failed` + notification. Comportement propre |
| **Suppression incomplète d'EmploiTunisie** | Références résiduelles en commentaires/docs | Grep global final (checklist §23) |
| **Encodage TunisieTravail** | L'archive force `resp.encoding = "utf-8"` → le site déclare mal son encodage | Vérifier le comportement d'`httpx` ; forcer si besoin dans `HttpFetcher` ou la source |
| **UI** | Aucune modification applicative frontend | Risque quasi nul (§18) |
| **API** | Contrats inchangés | Aucun impact |
| **Dépendances** | Aucune ajoutée | Aucun impact |
| **Perte du scénario « source bloquée »** | `verification_scraping.py` perd son sujet | §6 |

### Fonctionnalités à ne pas casser

Lancement · suivi/polling · chargement · erreurs · résultats · filtres · stockage · statistiques ·
historique · notifications · API admin et publique · dashboard admin · recommandations d'offres
(`job_matching.py`, `recommended-jobs`).

---

## 22. Plan d'implémentation futur

Adapté à l'architecture réellement observée.

**Phase 0 — Décisions préalables (avant toute ligne de code)**
1. Confirmer « TunisJob » ≡ « TuniJobs » (tunijobs.com) — §1/§16
2. Trancher `PUBLIC_SOURCE_PRIORITY` — §6 (recommandation : option 2, multi-sources)
3. Vérifier que `parse_flexible_date()` gère « aujourd'hui » / « hier » — §19

**Phase 1 — Reconnaissance terrain (avant d'écrire les sources)**

4. Capturer les fixtures réelles avec `scripts/capture_source_fixture.py` :
   `tunisietravail_listing.html`, `tunisietravail_detail.html`, `keejob_listing.html`,
   `keejob_detail.html`
5. **Comparer** les sélecteurs de l'archive au HTML capturé et corriger les écarts
   → *étape non négociable : les sélecteurs de l'archive ne sont pas fiables a priori*

**Phase 2 — TunisieTravail**

6. Créer `sources/tunisietravail.py` (`TunisieTravailSource`) au contrat `ScrapingSource`
7. Enregistrer dans `SOURCE_REGISTRY`
8. Tests de parsing sur fixtures (`test_scraping_parsing.py`)
9. Run réel de bout en bout via l'UI admin

**Phase 3 — Keejob**

10. Créer `sources/keejob.py` (`KeejobSource`) — extraire `external_id` (id numérique) et
    `source_reference` (« Référence ») pour une dédup optimale (§19)
11. Enregistrer · 12. Tests de parsing · 13. Run réel

**Phase 4 — TunisJob**

14. **Aucune action** — `TuniJobsSource` conservée telle quelle (§16)
15. Vérifier par un run de non-régression qu'elle fonctionne toujours

**Phase 5 — Suppression d'EmploiTunisie**

16. Retirer l'import + l'entrée du registre (`sources/__init__.py`)
17. Supprimer `sources/emploi_tunisie.py`
18. Ajuster `PUBLIC_SOURCE_PRIORITY` selon la décision de l'étape 2
19. Nettoyer les commentaires (`job_offer.py` l.3, `jsonld.py` l.68,
    `capture_source_fixture.py`)
20. Mettre à jour `verification_scraping.py` (`BLOCKED_SOURCE`)
21. Mettre à jour `scraping_audit_report.md`

**Phase 6 — Tests**

22. `test_scraping_parsing.py` : retirer EmploiTunisie, ajouter les 2 nouvelles sources
23. `test_admin_scraping_api.py` l.41 : nouveau jeu de slugs
24. `test_jobs_public_api.py` : réécrire les 11 occurrences
25. `frontend/app/admin/scraping/page.test.tsx` l.20 : nouvelle fixture

**Phase 7 — Vérification**

26. `pytest` (suite backend complète)
27. `npx tsc --noEmit` · `npx vitest run` · `npm run build`
28. **Vérification manuelle réelle** : lancer un run pour **chacune** des 3 sources depuis l'UI et
    contrôler offres créées, historique, notifications, listing public
29. **Grep global final** : `grep -ri "emploi_tunisie\|emploitunisie\|EmploiTunisie"` hors
    `node_modules`/`__pycache__` → ne doit rester que d'éventuelles mentions historiques assumées
30. Non-régression : dashboard admin, gestion des offres, recommandations, export CV, import CV

---

## 23. Checklist finale

- [ ] TunisieTravail intégré
- [ ] Keejob intégré
- [ ] TunisJob intégré et fonctionnel *(déjà le cas — vérifier la non-régression)*
- [ ] Une seule implémentation cohérente de TunisJob conservée *(garanti : une seule existe)*
- [ ] EmploiTunisie supprimé du backend
- [ ] EmploiTunisie supprimé du frontend *(automatique via le registre)*
- [ ] EmploiTunisie supprimé de l'interface *(automatique)*
- [ ] Imports EmploiTunisie supprimés
- [ ] Routes inutiles supprimées *(aucune — les routes sont génériques)*
- [ ] Configurations inutiles nettoyées
- [ ] Données des trois scrapers normalisées *(via `normalize_offer()`)*
- [ ] UI existante préservée
- [ ] Loading préservé
- [ ] Gestion des erreurs préservée
- [ ] Résultats correctement affichés
- [ ] Aucun doublon de scraper *(ne pas importer `BaseScraper` de l'archive)*
- [ ] Aucun impact sur les autres fonctionnalités
- [ ] Recherche globale `EmploiTunisie` effectuée après implémentation
- [ ] Tests de non-régression effectués

**Points ajoutés au vu de l'analyse :**

- [ ] `PUBLIC_SOURCE_PRIORITY` décidée et testée *(risque le plus élevé — §6/§21)*
- [ ] Nommage « TunisJob » ≡ « TuniJobs » confirmé *(§1)*
- [ ] Fixtures réelles capturées pour TunisieTravail et Keejob *(§22 phase 1)*
- [ ] Sélecteurs de l'archive **validés contre du HTML réel** *(non négociable — §21)*
- [ ] `external_id` / `source_reference` extraits pour Keejob *(qualité de dédup — §19)*
- [ ] « aujourd'hui » / « hier » gérés par `parse_flexible_date()` *(§19)*
- [ ] Aucune dépendance ajoutée *(`requests`/`bs4`/`lxml` inutiles — §14)*
- [ ] `verification_scraping.py` adapté *(perte du scénario bloqué — §6)*

---

## Annexe A — Points à vérifier

> **Tous résolus lors de l'implémentation (2026-09-01)** — voir le rapport de mission livré avec le code.

| # | Point | Raison | Résolution |
|---|---|---|---|
| 1 | « TunisJob » ≡ « TuniJobs » (tunijobs.com) ? | Divergence de nommage consigne / code (§1, §16) | ✅ Confirmé — voir §1. L'archive contient un dossier `Tjob/` distinct de `kjob/` (jamais ouvert lors de l'analyse), qui n'est qu'une itération antérieure du même outil (exports historiques `source ∈ {TunisieTravail, Keejob}` uniquement, jamais « TunisJob ») |
| 2 | Nouvelle valeur de `PUBLIC_SOURCE_PRIORITY` | Décision produit, pas technique (§6) | ✅ Tranché — option conservatrice retenue : `("tunijobs", "tunisietravail", "keejob")`, même mécanisme qu'avant (une seule source affichée), juste substitué |
| 3 | `parse_flexible_date()` gère-t-elle « aujourd'hui » / « hier » ? | Formats Keejob/TunisieTravail (§19) | ✅ Oui, déjà géré (`_RELATIVE_RE`/`_RELATIVE_UNIT_DAYS` dans `normalizer.py`) — aucune modification nécessaire |
| 4 | Sélecteurs de l'archive encore valides ? | Classes Tailwind volatiles (§21) | ✅ Vérifiés sur HTML réel (fetch direct des deux sites) avant écriture du code — tous valides, quelques structures de détail différentes de l'archive (voir rapport de mission) |
| 5 | Que faire de `salary` / `availability` (Keejob) ? | Sans équivalent dans `JobOffer` (§19) | ✅ Tranché — laissés non mappés (aucun champ correspondant forcé), documenté dans `sources/keejob.py` |
| 6 | Devenir du scénario « source bloquée » de `verification_scraping.py` | EmploiTunisie en était le sujet (§6) | ✅ Scénario RUN 3 retiré (plus de sujet honnête), documenté dans le script |
| 7 | Encodage TunisieTravail sous `httpx` | L'archive forçait `utf-8` (§21) | ✅ Aucun problème constaté sur les runs réels (accents français corrects dans les données persistées) |

## Annexe B — Note sur le nom de l'archive

La consigne demande d'analyser `Tjob.rar`. Aucun fichier de ce nom n'existe sur la machine.
L'archive analysée est `C:\Users\user\Downloads\TtjoB.rar` (décompressée dans
`C:\Users\user\Downloads\TtjoB\TtjoB\kjob\`), qui contient bien les scrapers TunisieTravail et Keejob
annoncés — ainsi qu'un sous-dossier `Tjob\` et un `Tjob.zip`, ce qui explique la confusion de nommage.
Elle est donc considérée comme l'archive visée par la consigne.
