# Plan — Scraping d'offres d'emploi (EmploiTunisie + sources additionnelles)

> **Mise à jour post-implémentation (2026-09-01)** : EmploiTunisie, décrite dans tout ce document comme
> livrée mais jamais fonctionnelle (Cloudflare, cf. §0/§4 ci-dessous), a depuis été **supprimée** du
> projet plutôt que corrigée — le site n'a jamais permis de valider ses sélecteurs sur du HTML réel.
> Elle est remplacée par **TunisieTravailSource** et **KeejobSource**, toutes deux vérifiées sur HTML
> réel (voir `Tjob.md`, seule référence à jour pour l'architecture des sources). Le corps de ce document
> est **conservé tel quel comme constat historique** de l'architecture et des arbitrages d'origine
> (registre de sources, contrat `ScrapingSource`, pipeline de normalisation/dédup/persistance -
> ceux-ci restent inchangés et valides) ; seules les mentions d'EmploiTunisie elle-même sont obsolètes.
>
> Statut : **implémenté** (2026-08-29). Ce fichier reste la documentation de référence de
> l'architecture du scraping — même convention que `plan_admin.md` pour l'espace admin.
> Prérequis : `plan_admin.md` (rôle ADMIN, `get_current_admin`, shell `/admin/scraping`) — déjà en place avant ce chantier.
>
> **Écarts entre ce plan et le code livré** (arbitrages tranchés en cours de route, cf. §19) :
> - Les trois options recommandées en §19 ont été retenues : sources **EmploiTunisie + TuniJobs**,
>   repli navigateur **livré** (`app/services/scraping/browser.py::BrowserFetcher`/`FallbackFetcher`,
>   désactivé par défaut), `job_matching.py` **laissé tel quel** (toujours sur `job_db/tunijobs_jobs.json`).
> - Dépendance de sanitization : **`nh3`** (liaison Rust du sanitizer Ammonia) plutôt qu'un filtrage
>   HTML manuel avec `selectolax` — une allow-list écrite à la main est un terrain classique de
>   contournement XSS ; voir `app/services/scraping/sanitize.py`.
> - `selectolax` installé en `0.4.11` (dernière version disponible au moment de l'implémentation,
>   pas `0.3.27` comme indiqué plus bas dans la section dépendances).
>
> **Corrections suite à `scraping_audit_report.md` (2026-08-29)** — l'audit a comparé ce plan au code
> réellement livré et trouvé des écarts, corrigés depuis :
> - **Filtrage par période** : le premier jet n'excluait pas réellement les offres hors période (seul
>   un arrêt anticipé de pagination existait). `runner.py::_within_requested_period` filtre désormais
>   chaque offre normalisée avant persistance ; le compteur `offers_out_of_range` a été ajouté au modèle
>   `ScrapingRun` pour le rendre observable (testé : `test_offers_outside_requested_period_are_not_persisted`,
>   `test_early_stop_pagination_after_consecutive_old_pages` dans `test_scraping_run.py`).
> - **Notifications admin** : une interface de consultation (liste + marquage lu + badge non-lu sur
>   `AdminSidebar`) a été ajoutée sur `/admin/scraping` — le backend seul ne suffisait pas.
> - **`SCRAPING_ENABLED`** : lu désormais dans `admin_scraping.py::start_scraping` (503 si désactivé) ;
>   ce n'était qu'une déclaration sans effet dans le premier jet.
> - **Routes de notifications** : `/admin/scraping/notifications` (imbriquées sous le router scraping),
>   pas `/admin/notifications` comme décrit en §11 ci-dessous — le code n'a pas changé, seule cette
>   incohérence de documentation est corrigée ici.
> - **Composants frontend** : `components/admin/DataTable.tsx` et `ScrapingRunBadge.tsx` (§12/§15)
>   n'ont jamais été créés — les tableaux et badges de statut sont codés inline dans les pages
>   (`app/admin/scraping/page.tsx`, `app/admin/jobs/page.tsx`) avec un seul composant partagé,
>   `components/ui/Pagination.tsx`. `components/jobs/JobFilters.tsx` n'existe pas non plus (filtres
>   inline dans `app/jobs/page.tsx`).
> - Tests ajoutés suite à l'audit : `test_admin_jobs_api.py` (sécurité + fonctionnel, absent du premier
>   jet), `test_scraping_http.py` (retry/backoff/détection de challenge testés directement via
>   `httpx.MockTransport`, plutôt que seulement à travers `FakeFetcher`).
>
> Voir `scraping_audit_report.md` pour le détail complet de l'audit et son verdict avant correction.

---

## 0. Résumé exécutif

**Architecture détectée.** FastAPI + MongoDB (PyMongo **synchrone**, pas d'ODM, pas de migrations), services = modules de fonctions prenant `db: Database` en 1er argument, exceptions métier traduites en `HTTPException` dans des routers fins. Front Next.js 14 App Router, CSS Modules, `fetch` maison (`services/apiClient.ts`), toasts maison. **Aucun worker, aucune queue, aucun scheduler, aucun système de notifications.** L'espace admin, le garde `get_current_admin` et la page `/admin/scraping` existent déjà, volontairement laissés en coquille vide (`ScrapingStatus.configured = False`).

**Constat bloquant sur EmploiTunisie (vérifié, pas supposé).** Le site est intégralement protégé par un **Cloudflare managed challenge**. Mesures effectuées le 2026-08-29 :

```
GET https://www.emploitunisie.com/recherche-jobs-tunisie      → 403  (Cf-Mitigated: challenge)
GET /sitemap.xml  /sitemap_index.xml  /feed  /rss  /wp-json   → 403
GET /recherche-jobs-tunisie?page=2                            → 403
GET /robots.txt                                               → 200  (seule ressource servie)
```

Corps de la réponse : `<title>Just a moment...</title>` + `window._cf_chl_opt = { cType: 'managed', ... }` + `script-src https://challenges.cloudflare.com`.

Conséquences directes :

1. **Je ne peux pas observer le DOM d'EmploiTunisie.** Écrire aujourd'hui des sélecteurs CSS pour ce site reviendrait à coder à partir d'hypothèses — ce que la consigne interdit explicitement.
2. **Franchir ce challenge est hors périmètre.** La consigne interdit de contourner CAPTCHA et protections d'accès. Aucun `cf-clearance` harvesting, aucun plugin stealth, aucun FlareSolverr, aucun solveur tiers.
3. Le `robots.txt` autorise `User-agent: *` → `Allow: /`, mais pose `Content-Signal: ai-train=no, use=reference`. L'accès n'est donc pas interdit *par robots* ; il est bloqué *techniquement* par Cloudflare.

**Stratégie retenue.** Ne pas faire de ce blocage un échec projet, mais **un cas nominal de première classe** — la spec exige déjà (§11/§12) que « site inaccessible » produise un run `failed` + une notification admin. Concrètement :

- Une architecture **multi-sources** où EmploiTunisie est *une* implémentation de `ScrapingSource` parmi d'autres, pas le cœur du système.
- Extraction **JSON-LD `JobPosting` d'abord**, sélecteurs DOM en repli. C'est la donnée structurée stable que la consigne demande de privilégier.
- La source **EmploiTunisie est livrée**, avec détection explicite du challenge → `SourceBlockedError` → run `failed` + notification admin lisible. Ses sélecteurs DOM vivent dans un **dictionnaire déclaratif versionné**, validés par des **fixtures HTML** et non par le site live ; un script de capture permet de les figer dès que l'accès est possible.
- Une seconde source, **TuniJobs**, est livrée pour que la chaîne complète (crawl → normalisation → dédup → Mongo → admin → candidat) soit réellement exécutable et testable de bout en bout **aujourd'hui**.

Cette seconde source n'est pas un substitut arbitraire : c'est déjà l'origine du corpus `job_db/tunijobs_jobs.json` que consomme `job_matching.py`, et j'ai vérifié qu'elle est accessible et structurée :

```
GET https://www.tunijobs.com/                → 200
GET .../company/gtsimmo/jobs/gtsimmo-...     → 200, avec <script type="application/ld+json"> @type: JobPosting
```

Payload réel obtenu (tronqué) :

```json
{ "@type": "JobPosting",
  "title": "Recrutement Conseiller Immobilier Commercial (H/F)",
  "description": "<p><strong>À propos de nous</strong></p>...",     // ← HTML brut : sanitization obligatoire
  "datePosted": "2026-08-20T12:54:11.891Z",
  "validThrough": "2026-09-19T12:54:11.891Z",
  "hiringOrganization": { "name": "gtsimmo", "logo": "https://..." },
  "skills": ["Négociation B2B"],
  "jobLocation": { "address": { "addressLocality": "Montplaisir", "addressRegion": "tunis", "addressCountry": "TN" } } }
```

À noter : `employmentType`, `category`, niveau d'expérience et niveau d'études **ne sont pas** dans le JSON-LD → ils viennent du listing/DOM. Le normaliseur doit donc fusionner deux origines, pas en choisir une.

**Fichiers principaux.** ~14 nouveaux fichiers backend (`app/services/scraping/**`, `app/models_mongo/job_offer.py`, `scraping_run.py`, `admin_notification.py`, `app/schemas/job_offer.py`, `scraping.py`, routers `admin_scraping.py` / `admin_jobs.py` / `jobs.py`), ~10 fichiers front (`app/jobs/**`, `app/admin/jobs/**`, refonte de `app/admin/scraping/page.tsx`, `services/jobs.ts`, `types/jobOffer.ts`), 4 fichiers modifiés (`main.py`, `routers/__init__.py`, `config.py`, `database/mongo.py`), ~8 fichiers de tests + fixtures HTML.

---

## 1. Architecture détectée (état réel du dépôt)

| Élément | Réalité constatée |
|---|---|
| Backend | FastAPI 0.115.6, `app/main.py`, routers montés sous `settings.API_PREFIX = "/api"` |
| Base | **MongoDB via PyMongo 4.17 synchrone**. Pas de Beanie/Motor, pas de SQLAlchemy, pas d'Alembic |
| Migrations | **Aucune.** Index créés dans `_ensure_indexes()` de [mongo.py](backend/app/database/mongo.py). Évolution de schéma par défauts dans `from_document()` |
| Modèles | Pydantic v2 nus dans [models_mongo/](backend/app/models_mongo/) + mappers manuels `from_document()` / `to_document()` |
| IDs | Entiers auto-incrémentés via `next_id(db, "<collection>")` ([counters.py](backend/app/models_mongo/counters.py)) |
| Services | Modules de fonctions, `db` en 1er argument, hiérarchie d'exceptions par service ([cv_service.py](backend/app/services/cv_service.py)) |
| Auth | JWT PyJWT, cookie httpOnly `tunwork_access_token` puis repli `Bearer` ([deps.py](backend/app/api/deps.py)) |
| RBAC | `role: str` sur `User`, `USER_ROLE`/`ADMIN_ROLE`, garde **`get_current_admin`** → 403 |
| Workers / queue / scheduler | **Aucun.** Seule concurrence : `threading` dans [ocr_service.py](backend/app/services/ocr_service.py) et [job_matching.py](backend/app/services/job_matching.py) |
| Notifications | **Aucune** (ni mail, ni in-app) |
| Logs | `logging` stdlib, logger dédié `"tunwork"`, enfants `tunwork.<domaine>`, non structuré |
| Erreurs | 3 handlers globaux dans `main.py`. Contrat client : `{"message": str}` (+ `{"errors": {...}}`) |
| Tests backend | pytest + **mongomock**, `TestClient`, auth réelle via register+login ([conftest.py](backend/tests/conftest.py)) |
| HTTP client | **httpx 0.28.1** déjà présent (utilisé par `ocr_service`) |
| Navigateur | **Playwright 1.60 + Chromium installés et fonctionnels** (vérifié : `chromium launched OK`), utilisés pour l'export CV |
| Parsing HTML | **Aucune dépendance** (ni bs4, ni lxml, ni scrapy) |
| Front | Next.js 14.2 App Router, CSS Modules (pas de Tailwind), `fetch` maison, toasts maison, vitest |
| Admin existant | `/admin`, `/admin/users`, `/admin/profile`, `/admin/scraping` (coquille), `AdminRoute`, `AdminSidebar` |

**Conventions à respecter** : `datetime.now(timezone.utc)` partout, bump manuel de `updated_at`, `find_one_and_update(..., ReturnDocument.AFTER)`, filtre d'appartenance dans la query, snake_case identique entre backend et types TS.

---

## 2. Dépendances ajoutées

Minimum viable, cohérent avec la sobriété du projet :

```
selectolax==0.3.27      # parsing HTML : ~5x plus rapide que bs4, une seule dépendance C, API CSS
```

- **httpx** : déjà présent → client HTTP, session persistante, retry/backoff.
- **Playwright** : déjà présent → repli « vrai navigateur » optionnel, désactivé par défaut.
- **Crawl4AI : écarté.** Il tire Playwright + LiteLLM + une pile ML lourde pour un besoin (2 sources, pagination simple, JSON-LD) que 200 lignes couvrent. Sur une machine 8 Go déjà contrainte, et alors que la doctrine du projet est justement d'isoler les dépendances lourdes (cf. `ocr-runtime/`), l'ajouter au backend serait une régression architecturale. Le point d'extension existe si le besoin change : `ScrapingSource.fetch()` est une abstraction.
- **Pas de Redis, pas de Celery** (§22 : disproportionné ici).

Nouvelles variables d'environnement (`.env.example` + `backend/.env.example`) :

```
SCRAPING_ENABLED=true
SCRAPING_USER_AGENT=TunWorkBot/1.0 (+contact@exemple.tn)
SCRAPING_REQUEST_TIMEOUT_SECONDS=20
SCRAPING_MAX_RETRIES=3
SCRAPING_DELAY_SECONDS=1.5          # cadence entre 2 requêtes vers une même source
SCRAPING_MAX_CONCURRENCY=2
SCRAPING_MAX_PAGES=30               # garde-fou dur anti-boucle
SCRAPING_BROWSER_FETCH_ENABLED=false  # repli Playwright (voir §4)
```

---

## 3. Architecture du scraper

```
app/services/scraping/
├── __init__.py
├── errors.py          # ScrapingError + NetworkError, TimeoutError, RateLimitError,
│                      #   ParsingError, SourceUnavailableError, SourceBlockedError,
│                      #   UnexpectedStructureError, DatabaseError
├── http.py            # HttpFetcher : httpx.Client partagé, UA, retry + backoff exponentiel,
│                      #   throttling, détection challenge Cloudflare
├── browser.py         # BrowserFetcher optionnel (Playwright), même interface que HttpFetcher
├── jsonld.py          # extract_job_posting(html) -> dict | None  (schema.org JobPosting)
├── base.py            # ScrapingSource (ABC) + RawOffer (dataclass)
├── normalizer.py      # JobNormalizer : espaces, HTML, dates, lieux, entreprises, URLs
├── sanitize.py        # sanitize_html() : allow-list de balises pour la description
├── dedup.py           # DuplicateDetector : clé stable ou fingerprint sha256
├── repository.py      # ScrapingRepository : upsert offres, CRUD runs (PyMongo)
├── notifications.py   # AdminNotificationService
├── runner.py          # ScrapingService : orchestration + exécution en thread
└── sources/
    ├── __init__.py    # SOURCE_REGISTRY = {"emploi_tunisie": ..., "tunijobs": ...}
    ├── emploi_tunisie.py
    └── tunijobs.py
```

### `ScrapingSource` (contrat)

```python
class ScrapingSource(ABC):
    slug: str                      # "emploi_tunisie"
    label: str                     # "EmploiTunisie"
    base_url: str

    @abstractmethod
    def iter_listing_pages(self, fetcher, max_pages: int) -> Iterator[ListingPage]: ...

    @abstractmethod
    def parse_listing(self, html: str) -> List[RawOffer]: ...

    @abstractmethod
    def needs_detail(self, offer: RawOffer) -> bool: ...

    @abstractmethod
    def parse_detail(self, html: str, offer: RawOffer) -> RawOffer: ...
```

`RawOffer` est volontairement **tout-optionnel sauf `title` + `source_url`** : une source qui ne fournit pas le niveau d'études ne doit pas faire échouer le parsing.

### Ordre d'extraction (par offre détail)

1. `jsonld.extract_job_posting(html)` → `JobPosting` schema.org si présent (**chemin nominal**).
2. Champs manquants complétés par les sélecteurs DOM déclaratifs de la source.
3. Champs manquants complétés par ce qui était déjà lisible sur le **listing** (évite une requête).

Ce choix répond directement à « privilégier les données structurées stables plutôt que des sélecteurs DOM fragiles » et **réduit la surface de code spécifique à un site à quelques sélecteurs de repli**.

### Sélecteurs déclaratifs

Chaque source expose ses sélecteurs dans un dict en tête de module, pas dispersés dans la logique :

```python
SELECTORS = {
    "listing_card":   "article.job-card",
    "card_title":     "h2 a",
    "card_company":   ".company-name",
    "card_location":  ".location",
    "card_date":      "time[datetime]",
    "next_page":      "a[rel=next]",
    # ...
}
```

Pour **EmploiTunisie**, ces valeurs sont marquées `# À VÉRIFIER : DOM non observable (Cloudflare, cf. plan_scraping.md §0)`. Elles ne sont **jamais** la source de vérité des tests : les tests tournent sur fixtures. Un utilitaire `backend/scripts/capture_source_fixture.py <url> <destination>` permet d'enregistrer une page réelle en fixture le jour où l'accès est possible — c'est le seul geste nécessaire pour figer les vrais sélecteurs.

---

## 4. Gestion du blocage EmploiTunisie

`HttpFetcher` détecte le challenge sans le contourner :

```python
def _is_challenge(response) -> bool:
    return (
        response.status_code in (403, 503)
        and (response.headers.get("cf-mitigated") == "challenge"
             or "_cf_chl_opt" in response.text[:4096])
    )
```

→ lève `SourceBlockedError` immédiatement, **sans retry** (réessayer un challenge est du bruit inutile pour le site source), ce qui produit :

- run `failed`, `last_error = "Source protégée par un challenge anti-bot (Cloudflare)."` ;
- une notification admin explicite ;
- côté UI, un message actionnable plutôt qu'une erreur opaque.

**Repli navigateur (`SCRAPING_BROWSER_FETCH_ENABLED=true`, désactivé par défaut).** Chromium via Playwright déjà installé, navigation normale, user-agent honnête, JS et cookies activés — **aucun plugin stealth, aucun spoofing d'empreinte, aucun solveur de CAPTCHA**. Un managed challenge laisse parfois passer un vrai navigateur ; s'il ne passe pas, le comportement est identique (`SourceBlockedError`). C'est une option d'exploitation documentée, pas un contournement, et elle reste `false` par défaut parce qu'elle coûte ~300 Mo de RAM par run sur une machine déjà contrainte.

**Si l'accès reste impossible**, EmploiTunisie demeure une source déclarée, testée sur fixtures, prête à fonctionner — et TuniJobs assure que la fonctionnalité livrée est réellement utilisable.

---

## 5. Modèle de données

### Collection `job_offers`

`_id` entier via `next_id(db, "job_offers")` (convention maison).

```
_id, title, company_name, description_html, description_text, category, location,
contract_type, experience_level, education_level, skills[],
publication_date, expiration_date,
source, source_url, source_reference, external_id, dedup_key,
status ("ACTIVE" | "INACTIVE" | "EXPIRED"),
admin_locked_fields[],       # champs édités à la main : jamais écrasés par un scraping
last_seen_at, scraped_at, created_at, updated_at
```

`description_html` (sanitizée) **et** `description_text` (texte plat) sont stockés : le premier pour l'affichage, le second pour la recherche et pour alimenter le matching TF-IDF existant sans re-parser.

### Collection `scraping_runs`

```
_id, source, status ("running"|"success"|"partial_success"|"failed"),
started_at, finished_at, requested_start_date, requested_end_date, period_mode ("today"|"custom"),
pages_processed, offers_found, offers_created, offers_updated, offers_unchanged,
duplicates_found, offers_failed, error_count, last_error, errors_sample[] (max 20),
created_by (user_id)
```

### Collection `admin_notifications`

```
_id, level ("error"|"warning"|"info"), title, message, context {source, run_id, error_type},
is_read, created_at
```

`message` est un texte destiné à l'humain — **jamais de stack trace** (elle part dans `logger.exception`).

### Index (ajoutés dans `_ensure_indexes()`)

```python
db.job_offers.create_index([("source", 1), ("dedup_key", 1)], unique=True)
db.job_offers.create_index([("status", 1), ("publication_date", -1)])
db.job_offers.create_index([("category", 1)])
db.job_offers.create_index([("title", "text"), ("company_name", "text"), ("description_text", "text")])
db.scraping_runs.create_index([("started_at", -1)])
db.scraping_runs.create_index(
    [("source", 1)], unique=True,
    partialFilterExpression={"status": "running"},   # ← anti-concurrence atomique
)
db.admin_notifications.create_index([("is_read", 1), ("created_at", -1)])
```

> ⚠️ `partialFilterExpression` n'est pas supporté par mongomock. Le service fait donc **aussi** un contrôle applicatif `find_one({"source": ..., "status": "running"})` avant insertion (défense en profondeur), et les tests de concurrence portent sur ce contrôle. L'index reste la garantie réelle en production.

---

## 6. Déduplication

Priorité décroissante, calculée par `DuplicateDetector.compute_key(raw_offer)` :

1. `external_id` fourni par la source (identifiant dans l'URL ou le JSON-LD) ;
2. `source_reference` (référence d'offre affichée) ;
3. **URL canonique** normalisée (schéma forcé en https, host en minuscules, query de tracking `utm_*` retirée, slash final retiré) ;
4. à défaut, `sha256("|".join([normalized_title, normalized_company, normalized_location, publication_date_iso]))`.

Le titre seul n'est **jamais** une clé. La clé retenue est persistée dans `dedup_key`, l'unicité est garantie par l'index `(source, dedup_key)`, et l'upsert gère `DuplicateKeyError` comme un `duplicate`, pas comme une erreur.

Chaque offre traitée est classée : `new` | `updated` | `unchanged` | `duplicate` | `failed`.

### Mise à jour d'une offre existante

- `_id` interne conservé ;
- comparaison champ par champ ; si rien ne change → `unchanged` (pas d'écriture inutile, seul `last_seen_at` est bumpé) ;
- **les champs listés dans `admin_locked_fields` ne sont jamais écrasés** (§7 de la consigne) ;
- `scraped_at`, `last_seen_at`, `updated_at` mis à jour.

---

## 7. Filtre par période

**Interface admin** : `period_mode = "today"` ou `"custom"` + `start_date` / `end_date`.

**Validation double** : côté front (bornes, `start <= end`, pas de futur) **et** côté backend via un `model_validator` Pydantic sur `ScrapingStartRequest` — la donnée du front n'est jamais crue sur parole. Plage maximale bornée (90 jours) pour éviter un crawl illimité.

**Application** : si la source expose un filtre de date en query, il est utilisé. Sinon (cas attendu ici), le scraper parcourt les listings triés par date décroissante et filtre sur `publication_date`, avec **arrêt anticipé** : après `EARLY_STOP_TOLERANCE = 2` pages consécutives ne contenant que des offres antérieures à `start_date`, le crawl s'arrête. La tolérance évite qu'une offre « épinglée » ou mal datée interrompe le crawl trop tôt.

Garde-fou dur : `SCRAPING_MAX_PAGES`.

---

## 8. Exécution asynchrone

Pas de Celery, pas de Redis (§22). Le run s'exécute dans un **`threading.Thread` démon**, dans la lignée de ce que fait déjà `ocr_service` :

```
POST /api/admin/scraping/start
   → validation payload
   → verrou : un seul run "running" par source (index unique + contrôle applicatif)
   → insertion du run (status="running")
   → thread démarré
   → 202 { run_id, status: "running" }        ← réponse immédiate

Front : polling GET /api/admin/scraping/runs/{id} toutes les 3 s tant que status == "running"
```

Le thread ouvre sa **propre connexion Mongo** (`get_database()`), jamais celle injectée par la requête FastAPI, qui n'est pas garantie valide au-delà du cycle de vie de la requête.

Sécurité d'arrêt : `try/except/finally` global dans le thread → un run se termine **toujours** avec `finished_at` et un statut final, même sur exception inattendue. Au démarrage de l'app (lifespan), les runs restés `running` (crash serveur) sont marqués `failed` avec `last_error = "Interrompu par un redémarrage du serveur."` — sans quoi le verrou anti-concurrence resterait bloqué indéfiniment.

Le scraping reste **manuel** (déclenché par l'admin). Pas de scheduler : `next_run_at` reste `null`.

---

## 9. Erreurs, retry, backoff

Hiérarchie (`errors.py`) : `ScrapingError` → `NetworkError`, `ScrapingTimeoutError`, `RateLimitError`, `ParsingError`, `SourceUnavailableError`, `SourceBlockedError`, `UnexpectedStructureError`, `DatabaseError`.

**Retry** : 3 tentatives max, backoff exponentiel `1s → 2s → 4s` + jitter, uniquement sur `NetworkError` / `ScrapingTimeoutError` / HTTP 5xx / 429 (en respectant `Retry-After`). **Jamais** de retry sur 404 ni sur `SourceBlockedError`.

**Cadence** : `SCRAPING_DELAY_SECONDS` entre deux requêtes vers une même source, concurrence ≤ `SCRAPING_MAX_CONCURRENCY` (2), session httpx persistante.

**Granularité de l'échec** : une offre invalide n'interrompt pas le run — elle est comptée `failed`, son erreur ajoutée à `errors_sample`, et le crawl continue.

**Statut final** :

| Condition | Statut |
|---|---|
| Aucune erreur | `success` |
| Des offres importées **et** des erreurs | `partial_success` |
| Source inaccessible / bloquée / 0 offre extraite sur des pages non vides | `failed` |

**Validation de succès (§31)** : un HTTP 200 ne suffit pas. Si une page de listing renvoie 200 mais que 0 carte est extraite alors que le HTML dépasse un seuil de taille plausible, on lève `UnexpectedStructureError` — c'est la signature d'un changement de DOM, pas d'une page vide.

---

## 10. Notifications admin

Aucun système n'existe → création d'un système in-app minimal (`admin_notifications`), volontairement simple.

Déclencheurs : source inaccessible/bloquée, timeouts répétés, `UnexpectedStructureError`, sélecteurs invalides, pagination cassée, 0 offre sur page apparemment normale, échec complet, ou `error_count` dépassant un seuil sur un `partial_success`.

Rendu admin :

```
⚠ Scraping EmploiTunisie échoué
Date : 2026-08-29 14:32
Erreur : Source protégée par un challenge anti-bot (Cloudflare).
Type : SourceBlockedError
```

Détails techniques complets → `logger.exception` sur le logger `tunwork.scraping`. **Jamais de stack trace en réponse HTTP.**

Un badge de compteur non-lu est ajouté à `AdminSidebar`.

---

## 11. API

Conventions du projet : préfixe `/api`, routers fins, `get_current_admin` sur tout ce qui est admin.

| Méthode | Route | Accès | Rôle |
|---|---|---|---|
| POST | `/api/admin/scraping/start` | ADMIN | Démarre un run → **202** `{run_id, status}` ; **409** si run déjà actif |
| GET | `/api/admin/scraping/status` | ADMIN | **Contrat existant conservé**, `configured` devient `true` |
| GET | `/api/admin/scraping/runs` | ADMIN | Historique paginé |
| GET | `/api/admin/scraping/runs/{id}` | ADMIN | Détail d'un run (polling) |
| GET | `/api/admin/scraping/sources` | ADMIN | Sources déclarées dans le registry |
| GET | `/api/admin/notifications` | ADMIN | Notifications (filtre `unread_only`) |
| PATCH | `/api/admin/notifications/{id}` | ADMIN | Marquer lue |
| GET | `/api/admin/jobs` | ADMIN | Offres paginées + filtres (search, category, source, status, dates) |
| GET | `/api/admin/jobs/{id}` | ADMIN | Détail |
| PATCH | `/api/admin/jobs/{id}` | ADMIN | Édition (alimente `admin_locked_fields`) |
| DELETE | `/api/admin/jobs/{id}` | ADMIN | Suppression |
| GET | `/api/jobs` | **public** | Offres `ACTIVE` uniquement, paginées + filtres |
| GET | `/api/jobs/{id}` | **public** | Détail d'une offre `ACTIVE` |
| GET | `/api/job-categories` | **public** | Catégories distinctes **dérivées de la base** (`distinct`), jamais codées en dur |

Pagination exécutée côté MongoDB (`count_documents` + `skip`/`limit`), comme `admin_service.list_users`. Recherche via `re.escape()` ou index texte — pas d'injection de regex coûteuse.

`GET /api/admin/scraping/status` est **conservé tel quel** : c'était l'intention explicite de `plan_admin.md` §7 (« le moteur remplira ces champs sans changer le contrat d'API ni l'interface »). Il devient un agrégat du dernier run.

---

## 12. Interface admin

**`/admin/scraping`** — refonte de la coquille existante, mêmes primitives `components/ui/` :

- carte **source + période** : `Select` source, `Tabs` (Aujourd'hui / Période personnalisée), deux `Input type="date"` conditionnels, `Button isLoading`;
- carte **run en cours** : statut, pages, trouvées, nouvelles, mises à jour, doublons, erreurs — rafraîchie par polling 3 s ;
- **historique** : tableau `Date | Source | Période | Statut | Nouvelles | MàJ | Doublons | Erreurs`, badge de statut coloré, ligne cliquable → détail.

Le tableau et la pagination reprennent le pattern de [app/admin/users/page.tsx](frontend/app/admin/users/page.tsx) (`tableWrap` + `overflow-x: auto`, debounce 300 ms, flag `cancelled` anti-réponse obsolète). Ce pattern étant maintenant utilisé deux fois, il est extrait en `components/admin/DataTable.tsx` + `Pagination.tsx` — extraction ciblée, pas un refactoring de fond.

**`/admin/jobs`** (nouveau) — liste paginée, recherche debouncée, filtres catégorie/source/statut/dates, `Menu` d'actions par ligne (voir / éditer / activer-désactiver / supprimer), `Modal` d'édition, `Modal` de confirmation pour la suppression.

**Retours utilisateur** via le `ToastContext` existant :

```
✓ Scraping terminé — 31 nouvelles offres, 14 mises à jour, 97 doublons ignorés
⚠ Scraping terminé avec des erreurs — 126 offres importées, 3 non traitées
⚠ Scraping échoué — impossible d'accéder au site source. Consultez le détail du run.
```

Convention respectée : toast pour le feedback d'action, `<Alert variant="error">` pour les échecs de chargement de page.

**Correctifs d'accès** (petits, nécessaires pour que la fonctionnalité soit atteignable) : lien `/admin` conditionnel au rôle dans `Navbar`, et redirection post-login vers `/admin` si `user.role === "ADMIN"`.

---

## 13. Interface candidat

**`/jobs`** (nouvelle page publique) — offres `ACTIVE` uniquement :

- recherche plein texte, filtres catégorie / localisation / type de contrat, pagination serveur ;
- navigation par catégories, alimentée par `GET /api/job-categories` (**dynamique**, jamais de liste codée en dur) ;
- carte d'offre réutilisant le style de `components/dashboard/RecommendedJobCard.tsx`.

**`/jobs/[id]`** — titre, entreprise, localisation, catégorie, dates, contrat, expérience, formation, description, et lien externe explicite :

```tsx
<a href={offer.source_url} target="_blank" rel="noopener noreferrer">
  Voir l'offre originale sur {sourceLabel} ↗
</a>
```

**Sécurité XSS.** La description vient d'un site tiers et contient du HTML (confirmé dans le JSON-LD réel). Double barrière :

1. **Backend** — `sanitize.sanitize_html()` applique une allow-list stricte (`p, br, ul, ol, li, strong, em, b, i, h3, h4, a[href]`) : tout le reste est supprimé, `href` non-`http(s)` rejeté, attributs `on*` supprimés. C'est cette version assainie qui est stockée dans `description_html`.
2. **Frontend** — `dangerouslySetInnerHTML` n'est utilisé **que** sur `description_html`, avec un commentaire renvoyant à la sanitization backend. Aucun autre champ scrapé n'est rendu en HTML.

---

## 14. Tests

**Backend** (pytest + mongomock, jamais dépendants du site live) :

| Fichier | Couvre |
|---|---|
| `tests/fixtures/scraping/*.html` | Listing + détail réels capturés (TuniJobs), + un HTML volontairement cassé |
| `test_scraping_parsing.py` | Listing → N offres ; détail → JSON-LD correctement mappé ; HTML inattendu → `UnexpectedStructureError` |
| `test_scraping_normalizer.py` | Espaces, entités HTML, dates FR/ISO, URLs sans schéma, casse entreprise |
| `test_scraping_sanitize.py` | `<script>`, `onerror=`, `javascript:` neutralisés ; balises légitimes conservées |
| `test_scraping_dedup.py` | 2 scrapings identiques → 1 document ; offre modifiée → `updated`, `_id` inchangé ; `admin_locked_fields` non écrasés |
| `test_scraping_dates.py` | `today` ; plage custom ; `start > end` → 422 ; arrêt anticipé déclenché |
| `test_scraping_errors.py` | Erreur réseau → run `failed` + notification ; challenge Cloudflare → `SourceBlockedError` sans retry ; 1 offre KO sur 3 → `partial_success` |
| `test_scraping_concurrency.py` | 2e run identique pendant un run actif → 409 |
| `test_admin_scraping_api.py` | Candidat → 403 ; anonyme → 401 ; admin → 202 |
| `test_jobs_public_api.py` | Seules les `ACTIVE` sont exposées ; pagination ; filtres ; catégories dynamiques |

Le fetcher est injecté (`ScrapingService(fetcher=...)`) → un `FakeFetcher` servant les fixtures rend tout le pipeline testable hors réseau.

**Frontend** (vitest) : `app/admin/scraping/page.test.tsx` (états idle/running/success/failed, polling, bouton désactivé pendant un run) et `app/jobs/page.test.tsx` (rendu liste, filtres). Mocks `next/navigation` + module service, providers montés à la main — pattern de `DashboardSidebar.test.tsx`.

---

## 15. Manifeste des fichiers

**Backend — créés**
```
app/models_mongo/job_offer.py, scraping_run.py, admin_notification.py
app/schemas/job_offer.py, scraping.py, notification.py
app/services/scraping/{__init__,errors,http,browser,jsonld,base,normalizer,sanitize,dedup,repository,notifications,runner}.py
app/services/scraping/sources/{__init__,emploi_tunisie,tunijobs}.py
app/services/job_offer_service.py
app/api/routers/{admin_scraping,admin_jobs,jobs}.py
scripts/capture_source_fixture.py
tests/... (cf. §14) + tests/fixtures/scraping/*.html
```

**Backend — modifiés**
```
app/main.py                      # 3 routers + reprise des runs orphelins au lifespan
app/api/routers/__init__.py      # exports
app/core/config.py               # variables SCRAPING_*
app/database/mongo.py            # index (§5)
app/models_mongo/__init__.py     # exports
app/api/routers/admin.py         # /scraping/status alimenté par le dernier run
requirements.txt                 # selectolax
.env.example, backend/.env.example
```

**Frontend — créés**
```
app/jobs/page.tsx + .module.css
app/jobs/[id]/page.tsx + .module.css
app/admin/jobs/page.tsx + .module.css
components/jobs/JobCard.tsx, JobFilters.tsx (+ .module.css)
components/admin/DataTable.tsx, Pagination.tsx, ScrapingRunBadge.tsx (+ .module.css)
services/jobOffers.ts
types/jobOffer.ts, types/scraping.ts
utils/errorMessage.ts            # extraction du genericErrorMessage dupliqué 7x
```

**Frontend — modifiés**
```
app/admin/scraping/page.tsx      # coquille → interface réelle
services/admin.ts                # start/runs/notifications
types/admin.ts                   # ScrapingStatus enrichi
components/admin/AdminSidebar.tsx  # entrée "Offres d'emploi" + badge notifications
components/layout/Navbar.tsx     # lien /admin conditionnel au rôle
app/login/page.tsx               # redirection admin
styles/globals.css               # tokens --color-success / --color-success-soft manquants
```

---

## 16. Ordre d'implémentation

1. Modèles + index + schémas Pydantic.
2. `errors.py`, `http.py` (retry/backoff/throttle/détection challenge), `jsonld.py`.
3. `base.py`, `normalizer.py`, `sanitize.py`, `dedup.py` — **testés isolément sur fixtures avant tout crawl réel**.
4. `repository.py` (upsert + runs), `notifications.py`.
5. `runner.py` (orchestration, thread, statuts).
6. Source `tunijobs` → première chaîne verte de bout en bout.
7. Source `emploi_tunisie` (sélecteurs déclaratifs + fixtures + détection de blocage).
8. Routers admin (start / runs / notifications / jobs) + tests d'autorisation.
9. Router public `/api/jobs` + catégories.
10. Front admin : `/admin/scraping` puis `/admin/jobs`.
11. Front candidat : `/jobs` et `/jobs/[id]`.
12. Tests front, documentation, passe lint/typecheck/build.

---

## 17. Vérification

```powershell
# Backend
cd backend
venv\Scripts\python.exe -m pytest -q
venv\Scripts\python.exe -m pytest tests/test_scraping_dedup.py -v

# Front
cd frontend
npx tsc --noEmit          # pas de script "typecheck" dans package.json
npm run test
npm run build
```

> `npm run lint` est **cassé aujourd'hui** (`next lint` déclaré, mais aucun fichier de config ESLint et `eslint`/`eslint-config-next` absents de `node_modules`). Ce n'est pas causé par ce chantier ; le plan ne le corrige pas, mais le signale — les nombreux `// eslint-disable-next-line` du code ne sont actuellement vérifiés par rien.

**Vérification manuelle de bout en bout** (rappel : le serveur de dev ne recharge pas toujours de façon fiable sur cette machine — comparer la mtime du fichier à l'heure de démarrage du process avant de conclure) :

1. `docker compose up -d` ; `python -m scripts.seed_admin` ; backend + frontend lancés.
2. Se connecter en admin → `/admin/scraping`.
3. Source **TuniJobs**, période « Aujourd'hui » → *Démarrer* → statut passe `running` → `success`, compteurs cohérents.
4. Relancer immédiatement le même scraping → **409**, message clair.
5. Relancer après la fin → offres classées `unchanged`/`duplicate`, **aucun doublon créé**.
6. `/admin/jobs` → filtrer, éditer une offre, la désactiver.
7. Se déconnecter → `/jobs` → l'offre désactivée **n'apparaît pas**, les catégories sont peuplées, le détail s'affiche, le lien externe s'ouvre en `noopener`.
8. Source **EmploiTunisie** → run `failed`, notification admin lisible, aucune stack trace côté client.

---

## 18. Hors périmètre / limites assumées

- **Contournement de Cloudflare** : hors périmètre, par consigne. Aucun stealth, aucun solveur, aucun proxy résidentiel.
- **Sélecteurs DOM EmploiTunisie non validés sur données réelles** — c'est la limite principale et elle est explicite. Le JSON-LD-first et les fixtures limitent l'exposition ; `capture_source_fixture.py` est le geste de correction prévu.
- **Pas de scheduler** : scraping manuel uniquement, `next_run_at` reste `null`. Un cron viendra dans une phase ultérieure si le besoin est confirmé.
- **Pas d'expiration automatique agressive** : une offre absente d'un run ne change pas de statut. Seul `validThrough`/`expiration_date` dépassé bascule en `EXPIRED`, via une passe explicite en fin de run. `last_seen_at` est enregistré pour permettre une politique plus fine plus tard, une fois qu'on aura des données pour la calibrer.
- **Double stockage des offres, assumé pour cette phase.** `job_matching.py` continue de lire `job_db/tunijobs_jobs.json` (cache indexé sur la mtime) tandis que le scraping écrit dans Mongo. Basculer le matching sur Mongo est un changement à part entière, qui touche une fonctionnalité qui marche — le faire ici serait le « refactoring massif sans rapport » que la consigne interdit. **Point de décision à trancher** (cf. §19).
- **Pas de réécriture de l'authentification, pas de `middleware.ts`** — cohérent avec `plan_admin.md` §11.

---

## 19. Points tranchés (décisions prises le 2026-08-29)

1. **Périmètre des sources → EmploiTunisie + TuniJobs**, les deux livrées.
2. **Repli navigateur → livré**, désactivé par défaut (`SCRAPING_BROWSER_FETCH_ENABLED=false`).
3. **Matching → laissé tel quel**, `job_matching.py` continue de lire `job_db/tunijobs_jobs.json`.
