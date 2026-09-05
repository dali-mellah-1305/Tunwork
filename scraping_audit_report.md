# Audit technique — Web Scraping

> ## Mise à jour post-audit (2026-08-29, même jour)
>
> Tous les éléments **CRITICAL** et **HIGH** de la section 7 ci-dessous, ainsi que la quasi-totalité des
> `MEDIUM`, ont été corrigés suite à cet audit. Le corps du rapport ci-dessous est **conservé tel quel
> comme constat historique** (ce qui a été trouvé, et comment) ; cette section documente ce qui a changé
> depuis, avec preuve à l'appui.
>
> | # | Constat de l'audit | Statut | Preuve |
> |---|---|---|---|
> | CRITICAL | Filtrage par date : seule la pagination s'arrêtait, aucune offre n'était exclue | ✅ Corrigé | `runner.py::_within_requested_period` appelé dans `_process_offer` avant toute persistance ; nouveau compteur `ScrapingRun.offers_out_of_range` ; testé (`test_offers_outside_requested_period_are_not_persisted`, `test_offer_without_date_is_never_excluded_by_period_filter`) |
> | HIGH | Zéro test pour `admin_jobs.py` (sécurité + fonctionnel) | ✅ Corrigé | `tests/test_admin_jobs_api.py` (18 tests : 401/403 sur les 4 routes, list/filter/pagination, get, update + `admin_locked_fields`, toggle statut, sanitization à l'édition, delete, 404) |
> | HIGH | Notifications admin sans interface de consultation | ✅ Corrigé | Section "Notifications" ajoutée à `/admin/scraping` (liste, marquer lu, pagination) + badge de compteur non-lu sur `AdminSidebar` (sondage 30s) ; testé (`page.test.tsx`, 2 nouveaux tests) |
> | MEDIUM | `HttpFetcher` sans test direct (retry/backoff/détection de challenge) | ✅ Corrigé | `tests/test_scraping_http.py` (12 tests via `httpx.MockTransport` : succès, retry puis succès, épuisement des tentatives, blocage sans retry, `Retry-After` respecté, erreurs réseau/timeout, pas de retry sur 404) — `HttpFetcher` accepte désormais un `client` injectable pour les tests |
> | MEDIUM | Sanitization non testée sur le chemin d'édition admin | ✅ Corrigé | `test_admin_edit_sanitizes_description_html` dans `test_admin_jobs_api.py` (vérifie la réponse ET le document persisté en base) |
> | MEDIUM | `SCRAPING_ENABLED` déclaré mais jamais lu | ✅ Corrigé | `admin_scraping.py::start_scraping` renvoie 503 si `settings.SCRAPING_ENABLED` est faux ; testé (`test_start_scraping_returns_503_when_disabled`) |
> | LOW | Déduplication intra-run jamais testée | ✅ Corrigé | `test_within_run_duplicate_offer_is_counted_and_not_persisted_twice` |
> | LOW | Arrêt anticipé (`EARLY_STOP_TOLERANCE`) jamais testé | ✅ Corrigé | `test_early_stop_pagination_after_consecutive_old_pages` (vérifie que la page 3 n'est jamais demandée) |
> | LOW | Test `test_description_html_is_never_raw_dangerous_markup` tautologique | ✅ Corrigé | Réécrit en `test_public_read_path_does_not_sanitize_it_relies_on_write_time_guarantee` : insère du HTML dangereux directement en base et documente explicitement que la garantie est côté écriture |
> | LOW | `plan_scraping.md` désynchronisé du code (routes, composants non créés, noms de tests) | ✅ Corrigé | Note de correction ajoutée en tête de `plan_scraping.md` |
> | LOW | Normalisation entreprise/lieu limitée à trim + unescape | ⏸️ Non traité (délibéré) | Jugé P2 par l'audit lui-même ("si besoin") ; le fingerprint de dédup applique déjà `strip_accents` + lowercase, donc le risque résiduel est faible |
> | LOW | Format des logs différent de celui décrit dans le plan | ⏸️ Non traité (délibéré) | Jugé P2 par l'audit lui-même ; le logger `tunwork.scraping` reste fonctionnellement suffisant |
> | — | `EmploiTunisieSource` : sélecteurs DOM non vérifiés | ✅ Résolu (2026-09-01) | Source **supprimée** du projet (jamais fonctionnelle, cf. ligne ci-dessus) plutôt que corrigée ; remplacée par `TunisieTravailSource` et `KeejobSource`, toutes deux vérifiées sur HTML réel. Voir `Tjob.md` pour l'analyse complète et le plan de migration |
>
> **Nouveaux résultats après correction** (exécutés, pas estimés) :
> ```
> backend : pytest -q                                → 357 passed, 5 skipped (opt-in EasyOCR), 0 failed
> backend : tests scraping+jobs+admin_jobs uniquement → 95 passed
> frontend: npx tsc --noEmit                          → 0 erreur
> frontend: npm run test                              → 82 passed
> frontend: npm run build                             → succès
> ```
> **Progression réestimée** (même méthode de pondération que la section 1) : **96 %** (37 ✅ + 3 🟡 sur 40
> items — seuls les 3 items volontairement différés ou structurellement non corrigibles restent partiels).
>
> ---
>
> ## Rapport original (avant correction)

Date : 2026-08-29. Auditeur : revue de code statique + exécution réelle des suites de tests et du build.
Source de vérité des exigences : `plan_scraping.md` (extrait intégralement avant l'audit). Toutes les
conclusions ci-dessous sont basées sur une lecture directe du code dans `backend/app/services/scraping/`,
`backend/app/api/routers/`, `backend/app/services/job_offer_service.py`, `backend/tests/`,
`frontend/app/admin/`, `frontend/app/jobs/`, `frontend/services/`, et sur l'exécution de :

```
backend : pytest -q                    → 322 passed, 5 skipped (opt-in EasyOCR), 0 failed
frontend: npx tsc --noEmit             → 0 erreur
frontend: npm run test                 → 80 passed
frontend: npm run build                → succès
```

---

## 1. Résumé exécutif

```
Progression globale estimée : 77 %   (25 ✅ pleins + 7 🟡 (0.5) + 3 🔍 (0.4) + 2 ⚠️ (0.6) + 3 ❌ (0) sur 40 items pondérés)

Fonctionnalités prévues (items vérifiables extraits du plan) : 40
Implémentées (✅)      : 25
Partielles (🟡)         : 7
Manquantes (❌)         : 3
Problématiques (⚠️)     : 2
Indéterminées (🔍)      : 3
```

Le pipeline central (fetch → JSON-LD/DOM → normalisation → sanitization → déduplication → persistance →
run → notification d'échec) est **réellement implémenté, connecté et testé** — ce n'est pas une coquille.
Mais l'audit a confirmé trois écarts significatifs par rapport au plan, vérifiés dans le code (pas
supposés) :

1. **Le filtre par période ne filtre pas réellement les offres individuelles** — seul un arrêt anticipé
   de pagination existe ; une offre hors période est quand même importée si elle apparaît sur une page
   traitée.
2. **Le système de notifications admin n'a aucune interface** — le backend crée et stocke les
   notifications, l'API existe, mais rien dans `AdminSidebar.tsx` ni `app/admin/scraping/page.tsx` ne les
   affiche. Seul un toast éphémère (visible uniquement si l'admin regarde l'écran au bon moment) existe.
3. **`backend/app/api/routers/admin_jobs.py` (gestion des offres par l'admin) n'a aucun test** — ni de
   sécurité (401/403), ni fonctionnel — alors que c'est une surface avec suppression destructive.

Le reste de l'écart est constitué de tests manquants sur des chemins de code par ailleurs corrects
(retry/backoff HTTP, doublon intra-run, sanitization du chemin d'édition admin) et d'une variable de
configuration (`SCRAPING_ENABLED`) déclarée mais jamais lue nulle part.

---

## 2. Architecture actuelle

**Flux réel confirmé par lecture de code** :

```
Admin (frontend, /admin/scraping)
  → POST /api/admin/scraping/start   (admin_scraping.py, protégé get_current_admin)
  → ScrapingStartRequest validé (Pydantic : start<=end, pas de futur, ≤90 jours)
  → repository.start_run() : verrou anti-concurrence (find_one + index partiel unique)
  → threading.Thread démon → ScrapingService._execute() (runner.py)
      → FallbackFetcher (HttpFetcher, puis BrowserFetcher si bloqué ET flag activé)
      → source.iter_listing_pages() (TuniJobsSource | EmploiTunisieSource)
      → source.parse_listing() → RawOffer[]
      → source.parse_detail() si needs_detail() (JSON-LD prioritaire, DOM en repli)
      → normalize_offer() (normalizer.py, appelle sanitize_html() en interne)
      → compute_dedup_key() (dedup.py)
      → repository.upsert_offer() (PyMongo direct, collection job_offers)
      → repository.increment_run_counters() / append_run_error()
  → finish_run() → statut final (success/partial_success/failed)
  → notifications.notify_run_failed()/notify_run_partial_success() SI échec/partiel
Frontend (polling GET /api/admin/scraping/runs/{id} toutes les 3s) → affichage suivi + toast
Admin (/admin/jobs) → CRUD via job_offer_service.py (PATCH ajoute a admin_locked_fields)
Candidat (/jobs, /jobs/[id]) → job_offer_service.list_offers_public()/get_offer_public() (status=ACTIVE forcé)
```

**Technologies confirmées en usage réel** (pas juste dans `requirements.txt`) :
`selectolax` (parsing HTML, import vérifié dans `jsonld.py`/`tunijobs.py`/`emploi_tunisie.py`/`normalizer.py`),
`nh3` (sanitization, import vérifié dans `sanitize.py`, testé 6x), `httpx` (déjà présent, réutilisé),
`playwright.sync_api` (repli navigateur, `browser.py`), `threading` (pas de Celery/Redis — confirmé absent
de `requirements.txt` et `docker-compose.yml`).

**Modèles réels** : `JobOffer`, `ScrapingRun`, `AdminNotification` (`app/models_mongo/`), Pydantic nus avec
`from_document`/`to_document`, cohérents avec `User`/`Cv`. Pas de migrations (confirmé : convention Mongo
du projet, index créés dans `_ensure_indexes()` de `app/database/mongo.py`, y compris l'index composé
unique `(source, dedup_key)` et l'index partiel unique `scraping_runs.uniq_running_source` — **les deux
vérifiés présents dans le fichier réel, pas seulement documentés**).

**Endpoints réels** (vérifiés par lecture des 3 fichiers routers, tous montés dans `main.py`) :
`POST /admin/scraping/start`, `GET /admin/scraping/{sources,runs,runs/:id,notifications}`,
`PATCH /admin/scraping/notifications/:id`, `GET/PATCH/DELETE /admin/jobs[/:id]`, `GET /jobs[/:id]`,
`GET /job-categories`. **Écart avec le plan** : le plan (§11) documente `GET/PATCH /admin/notifications`
(préfixe court) ; le code réel utilise `/admin/scraping/notifications` (préfixe imbriqué sous le router
scraping). Le code est cohérent en interne (frontend et backend s'accordent sur `/admin/scraping/notifications`)
— c'est la documentation du plan qui est obsolète sur ce point précis, pas le code.

**Composants frontend réels** : `app/admin/scraping/page.tsx` (démarrage, suivi par polling, historique),
`app/admin/jobs/page.tsx` (liste, filtres, `Modal` d'édition, `Modal` de suppression, `Menu` d'actions),
`app/jobs/page.tsx` + `app/jobs/[id]/page.tsx` (public), `components/jobs/JobCard.tsx`,
`components/ui/Pagination.tsx`. **Écart avec le plan** : le plan (§12/§15) annonce
`components/admin/DataTable.tsx`, `ScrapingRunBadge.tsx`, `components/jobs/JobFilters.tsx` — **aucun des
trois n'existe** (`Glob` confirmé). Ce n'est pas une régression fonctionnelle (les filtres et badges sont
codés inline dans les pages), mais c'est une divergence documentation/code que l'audit doit signaler
puisque la consigne interdit de faire confiance à la documentation.

---

## 3. Checklist complète `plan_scraping.md`

```markdown
# Checklist plan_scraping.md

## Architecture du scraper

- [x] `ScrapingSource` (ABC) + `RawOffer` (dataclass) — Implémenté
  - Fichiers : `backend/app/services/scraping/base.py`
  - Preuve : `TuniJobsSource`/`EmploiTunisieSource` héritent et implémentent les 4 méthodes.

- [x] Registre multi-sources (`SOURCE_REGISTRY`) — Implémenté
  - Fichiers : `backend/app/services/scraping/sources/__init__.py`
  - Preuve : utilisé par `runner.py::get_source`, `admin_scraping.py::list_sources`, testé (`test_admin_can_list_sources`).

- [x] `HttpFetcher` (retry/backoff/throttle/détection challenge) — Implémenté
  - Fichiers : `backend/app/services/scraping/http.py`
  - Preuve : code lu intégralement, logique de retry exponentiel + jitter + `Retry-After` présente.
  - ⚠️ **Aucun test direct** n'exerce `HttpFetcher` lui-même (voir section 8) : tous les tests
    passent par `FakeFetcher`. La correction du retry/backoff n'est vérifiée que par lecture, pas par exécution.

- [x] `BrowserFetcher`/`FallbackFetcher` (repli navigateur) — Implémenté
  - Fichiers : `backend/app/services/scraping/browser.py`
  - Preuve : 4 tests dans `test_scraping_browser_fallback.py` (désactivé par défaut, escalade uniquement
    sur `SourceBlockedError`, jamais sur panne réseau simple).

- [x] Extraction JSON-LD `JobPosting` — Implémenté
  - Fichiers : `backend/app/services/scraping/jsonld.py`
  - Preuve : testé via `test_tunijobs_parse_detail_merges_json_ld_and_dom`, utilisé par les deux sources.

- [~] `EmploiTunisieSource` — Partiellement implémenté
  - Présent : détection du challenge Cloudflare (délègue à `HttpFetcher`, jamais de contournement),
    JSON-LD-first, structure de code identique à `TuniJobsSource`.
  - Manquant : sélecteurs DOM (`SELECTORS` dict) jamais validés sur du HTML réel (site inaccessible,
    documenté et assumé). Aucun test ne peut prouver leur exactitude — seule `UnexpectedStructureError`
    sur page 1 vide est testée.

- [x] `TuniJobsSource` — Implémenté
  - Fichiers : `backend/app/services/scraping/sources/tunijobs.py`
  - Preuve : fixtures reconstituant la structure réelle observée (`tunijobs_listing.html`,
    `tunijobs_detail.html`), 3 tests de parsing verts.

- [~] Pagination — Partiellement implémenté
  - Présent : incrément `?page=N`, arrêt naturel sur page vide (non-première page), `SCRAPING_MAX_PAGES`
    comme garde-fou dur.
  - Manquant : aucun test ne fait réellement traverser plusieurs pages avec un arrêt anticipé déclenché
    (voir item suivant) — seule 1 page est exercée dans les tests d'orchestration.

## Normalisation

- [x] Espaces / entités HTML — Implémenté et testé (`test_scraping_normalizer.py`)
- [x] URLs (schéma, host, tracking params, slash final) — Implémenté et testé
- [x] Dates (ISO, français, relatif "il y a X") — Implémenté et testé
- [~] Catégories / localisation / entreprises — Partiellement implémenté
  - Présent : collapse d'espaces + unescape HTML uniquement (`normalize_whitespace`).
  - Manquant : aucune normalisation sémantique (casse, accents, canonicalisation de nom d'entreprise) —
    le plan promettait une normalisation plus riche que "trim + unescape".
- [x] Sanitization HTML (XSS) — Implémenté et testé
  - Fichiers : `backend/app/services/scraping/sanitize.py` (nh3), `test_scraping_sanitize.py` (6 tests :
    `<script>`, `onerror`, `javascript:`, balises autorisées conservées).

## Déduplication

- [x] Priorité external_id > source_reference > URL canonique > fingerprint — Implémenté et testé
  - Fichiers : `backend/app/services/scraping/dedup.py`, `test_scraping_dedup.py` (5 tests dédiés à la clé)
- [x] Contrainte UNIQUE base de données — Implémenté et vérifié
  - Fichiers : `backend/app/database/mongo.py` (`db.job_offers.create_index([("source",1),("dedup_key",1)], unique=True)`)
  - Preuve : vérifié fonctionnel contre mongomock (comportement testé indirectement via `upsert_offer`).
- [x] new / updated / unchanged — Implémenté et testé (`test_scraping_dedup.py`, `test_scraping_run.py`)
- [~] duplicate (intra-run) — Partiellement implémenté
  - Présent : `runner.py::_process_offer` maintient un `seen_keys` et incrémente `duplicates_found` si
    déjà vu dans le run courant.
  - Manquant : **aucun test n'exerce ce chemin** — aucune fixture ne contient une offre dupliquée dans le
    même run (le compteur `duplicates_found` n'a jamais été observé à une valeur > 0 par un test).
- [x] `admin_locked_fields` (protection édition manuelle) — Implémenté et testé
  - Fichiers : `repository.py::upsert_offer`, `test_upsert_offer_respects_admin_locked_fields`

## Filtrage par dates

- [x] Validation backend (`start_date <= end_date`, pas de futur, ≤90 jours) — Implémenté et testé
  - Fichiers : `backend/app/schemas/scraping.py::ScrapingStartRequest`, `test_scraping_dates.py` (6 tests)
- [x] Validation frontend (avant envoi) — Implémenté
  - Fichiers : `frontend/app/admin/scraping/page.tsx::validatePeriod`, testé (`page.test.tsx`)
- [x] Mode "Aujourd'hui" force `start=end=today` côté backend — Implémenté
  - Fichiers : `backend/app/api/routers/admin_scraping.py::start_scraping`
- [~] Arrêt anticipé du crawl (`EARLY_STOP_TOLERANCE`) — Partiellement implémenté
  - Présent : le code existe (`runner.py`, lignes 144-152), logiquement cohérent.
  - Manquant : **aucun test ne le déclenche ni ne vérifie qu'il stoppe réellement la pagination**.
- [ ] **Filtrage réel des offres par date avant persistance — MANQUANT**
  - Ce qui existe : la date sert uniquement à décider d'arrêter la PAGINATION (pages suivantes non
    visitées). Chaque offre rencontrée sur une page déjà traitée est insérée/mise à jour **sans vérifier
    si sa `publication_date` tombe dans `[requested_start_date, requested_end_date]`**.
  - Conséquence concrète : un admin qui choisit "Aujourd'hui" et scrape une page listant un mélange
    d'offres récentes et anciennes (cas réaliste, confirmé empiriquement sur TuniJobs où une page contient
    des offres vieilles d'un jour à un an) importera **toutes** ces offres, pas seulement celles du jour.
  - Ceci contredit directement l'exigence originale : *"Le scraper ne récupère que les offres
    correspondant à la date actuelle"* et le propre texte du plan (§7 : *"filtre sur publication_date"*).
  - Fichiers concernés : `backend/app/services/scraping/runner.py` (`_execute`, `_process_offer`).

## Scraping Runs / Monitoring

- [x] Modèle `ScrapingRun` avec tous les champs listés dans la consigne — Implémenté
  - Fichiers : `backend/app/models_mongo/scraping_run.py` (id, source, status, started_at, finished_at,
    requested_start_date, requested_end_date, pages_processed, offers_found, offers_created,
    offers_updated, offers_unchanged, duplicates_found, offers_failed, error_count, last_error,
    errors_sample, created_by — **tous présents**, plus `offers_unchanged` et `errors_sample` en extra).
- [x] Cycle de statut running/success/partial_success/failed — Implémenté et testé
  - Fichiers : `test_scraping_run.py` (8 tests couvrant les 4 issues + verrou + reset)
- [x] Historique paginé consultable par l'admin — Implémenté
  - Fichiers : `repository.py::list_runs`, `admin_scraping.py::list_runs`, `page.tsx` (tableau + `Pagination`)
- [x] Verrou anti-concurrence (index partiel + contrôle applicatif) — Implémenté et testé
  - Fichiers : `mongo.py` (index), `repository.py::start_run`, `test_cannot_start_two_runs_for_same_source_concurrently`,
    `test_admin_cannot_start_two_runs_for_same_source` (backend + API, deux niveaux vérifiés)
- [x] Reprise après crash serveur (runs orphelins → `failed`) — Implémenté et testé
  - Fichiers : `main.py` (lifespan), `repository.py::reset_orphaned_running_runs`,
    `test_reset_orphaned_running_runs_unblocks_the_lock`

## Notifications admin

- [x] Création en base sur échec / succès partiel — Implémenté et testé
  - Fichiers : `notifications.py`, `runner.py`, `test_source_blocked_marks_run_failed_and_notifies_admin`,
    `test_partial_success_when_some_offers_fail`
- [x] API de consultation (liste + marquer lu) — Implémenté (non testé unitairement de façon dédiée, mais
  exercé indirectement)
  - Fichiers : `admin_scraping.py::list_scraping_notifications`, `mark_notification_read`
- [ ] **Interface admin affichant les notifications — MANQUANT**
  - Recherche exhaustive (`grep -i notification`) dans `app/admin/scraping/page.tsx` et
    `components/admin/AdminSidebar.tsx` : **aucune occurrence**.
  - Ce qui existe réellement côté UI : un **toast éphémère** (5 secondes, `ToastContext`) déclenché
    uniquement si l'admin est sur la page `/admin/scraping` au moment précis où le polling détecte la fin
    du run. Si l'admin n'est pas sur la page, ou revient plus tard, **la notification stockée en base
    n'est jamais visible nulle part dans l'interface**.
  - Le plan lui-même promettait (§10) *"Un badge de compteur non-lu est ajouté à AdminSidebar"* — vérifié
    absent par lecture complète de `AdminSidebar.tsx`.
  - C'est le même défaut que la consigne interdit explicitement : *"Une simple ligne de log ne compte pas
    comme notification admin"* — ici c'est un toast éphémère non garanti à la place du log, mais la
    persistance/consultabilité réelle promise par un "centre de notifications" n'existe pas.

## Sécurité

- [x] `POST /admin/scraping/start`, `GET .../runs`, `GET .../notifications` protégés ADMIN — Implémenté et testé
  - Fichiers : `admin_scraping.py` (6 routes, toutes `Depends(get_current_admin)`), `test_admin_scraping_api.py`
    (9 tests : 401 anonyme, 403 utilisateur standard, 202/409/422/404 admin)
- [!] `GET/PATCH/DELETE /admin/jobs[/:id]` protégés ADMIN — Implémenté mais non vérifié
  - Le code est correct : les 4 routes de `admin_jobs.py` déclarent bien `Depends(get_current_admin)`
    (vérifié ligne par ligne).
  - **Mais aucun test n'existe** pour ce router : ni 401/403, ni fonctionnel (list/get/update/delete).
    `grep -r "admin_jobs\|/admin/jobs" backend/tests/` ne retourne aucun fichier. Une régression future
    sur ce garde ne serait détectée par aucun test.
- [x] `GET /jobs`, `GET /jobs/:id`, `GET /job-categories` publics (pas de garde admin) — Implémenté et testé
  - Fichiers : `jobs.py` (aucune dépendance admin sur les 3 routes, vérifié), `test_jobs_public_api.py`
- [x] Entrées utilisateur validées (Pydantic sur tous les payloads) — Implémenté
- [!] Sanitization des données externes — Implémenté au niveau scraping, non vérifié au niveau édition admin
  - `sanitize_html()` est appelé dans `normalizer.normalize_offer` (chemin scraping, testé) ET dans
    `job_offer_service.update_offer` (chemin édition admin, **jamais testé** — aucun test ne soumet du
    HTML malveillant via `PATCH /admin/jobs/:id` pour vérifier qu'il ressort assaini).

## Gestion des offres (admin)

- [?] Lister / rechercher / filtrer (catégorie, source, statut, dates) — Impossible à confirmer par les tests
  - Code lu et jugé correct (`job_offer_service.list_offers_admin`, requêtes Mongo avec `count_documents`
    + `skip`/`limit`, recherche `re.escape()`ée) mais **zéro test** ne l'exerce.
- [?] Modifier une offre (édition + verrouillage des champs) — Impossible à confirmer par les tests
  - Code lu et jugé correct (`update_offer` ajoute les champs modifiés à `admin_locked_fields` via
    `$addToSet`) mais **zéro test**.
- [?] Activer/désactiver/supprimer — Impossible à confirmer par les tests
  - Code lu et jugé correct (routes + service) mais **zéro test**, y compris pour l'action destructive
    `DELETE`.
- [x] Pagination côté base — Implémenté (code identique au pattern `admin_service.list_users` déjà en
  production ailleurs dans le projet, donc convention éprouvée même si non re-testée ici spécifiquement).

## Côté candidat

- [x] `/jobs` — offres ACTIVE uniquement — Implémenté et testé
  - Preuve : `test_list_jobs_only_returns_active_offers` insère 3 offres de statuts différents, vérifie
    que seule l'ACTIVE est retournée par l'API réelle (pas un mock).
- [x] `/jobs/[id]` — détail, masque les offres non-ACTIVE (404) — Implémenté et testé
- [x] Recherche, filtres localisation/contrat — Implémenté et testé (regex Mongo réelle)
- [x] Catégories dynamiques (`distinct` Mongo, jamais codées en dur) — Implémenté et testé
  - Preuve : `test_job_categories_are_dynamic_not_hardcoded` insère des offres avec catégories variées et
    vérifie que la liste retournée correspond exactement aux valeurs en base.
- [x] Pagination — Implémenté et testé
- [!] Rendu HTML sécurisé côté candidat — Code correct, test associé faible
  - Le code (`dangerouslySetInnerHTML` uniquement sur `description_html`, déjà assaini à l'écriture) est
    correct par construction.
  - Le test `test_description_html_is_never_raw_dangerous_markup` insère directement du HTML **déjà
    propre** puis vérifie l'absence de `<script` — il ne prouve rien : il passerait même si la
    sanitization était totalement cassée, puisqu'aucun contenu dangereux n'est jamais inséré. La vraie
    garantie XSS repose entièrement sur `test_scraping_sanitize.py` (solide) et sur le fait que
    `update_offer`/`normalize_offer` appellent bien `sanitize_html()` (vérifié par lecture de code).

## Divers

- [ ] **`SCRAPING_ENABLED` — variable déclarée mais jamais lue nulle part — MANQUANT (fonctionnalité fictive)**
  - `grep -rn "SCRAPING_ENABLED" backend/` : 2 résultats seulement, tous deux des *déclarations*
    (`config.py`, `.env.example`). Aucune route, aucun service, aucun test ne lit
    `settings.SCRAPING_ENABLED`. Si un opérateur passe cette variable à `false` en pensant désactiver le
    scraping (coupe-circuit), **rien ne change** : le scraping continue de fonctionner normalement.
- [~] Logs structurés (`scraping.source=`, `scraping.run_id=`, etc.) — Partiellement implémenté
  - Présent : logger dédié `tunwork.scraping`, messages contextualisés (`logger.info("scraping.run.start
    run_id=%s source=%s", ...)`).
  - Différence avec le plan : le plan (§24) décrit des clés `scraping.offers_found=`,
    `scraping.offers_created=`, etc. par ligne de log distincte — le code réel loggue un résumé unique en
    fin de run (`scraping.run.finished ... created=%s updated=%s ...`) plutôt qu'une ligne par métrique.
    Fonctionnellement suffisant pour le débogage, mais ne correspond pas littéralement au format annoncé.
- [x] Pas de secrets/tokens loggés — Implémenté (vérifié par lecture : aucun log ne référence de credential)
```

---

## 4. Fonctionnalités complètement développées

- Architecture `ScrapingSource` multi-sources, extensible (contrat ABC + registre).
- `HttpFetcher` avec cadence, retry/backoff exponentiel, détection de challenge Cloudflare (code correct,
  voir réserve de test en section 8).
- Repli navigateur (`BrowserFetcher`/`FallbackFetcher`), désactivé par défaut, testé.
- Extraction JSON-LD `JobPosting`, source `TuniJobsSource` fonctionnelle sur fixtures fidèles au site réel.
- Normalisation (espaces, HTML, URLs, dates) et sanitization XSS (nh3), toutes deux bien testées.
- Déduplication par priorité de clés stables + fingerprint, contrainte unique en base, protection
  `admin_locked_fields`.
- `ScrapingRun` : modèle complet, cycle de statut, verrou anti-concurrence à deux niveaux, reprise après
  crash serveur.
- Sécurité des routes de scraping (`admin_scraping.py`) : testée à 401/403/202/409/422/404.
- API et pages candidat (`/jobs`, `/jobs/[id]`, `/job-categories`) : fonctionnelles, testées, données
  réellement issues de MongoDB (pas de mock), n'exposent que les offres `ACTIVE`.

## 5. Fonctionnalités partiellement développées

| Fonctionnalité | Ce qui existe | Ce qui manque | Fichiers |
|---|---|---|---|
| Filtrage par date | Validation de la requête, arrêt anticipé de pagination | Exclusion réelle des offres hors période avant persistance | `runner.py` |
| Arrêt anticipé (early-stop) | Logique codée et lisible | Aucun test ne le déclenche | `runner.py` (144-152), tests absents |
| Déduplication intra-run | Compteur `duplicates_found` codé | Jamais exercé par un test | `runner.py::_process_offer` |
| Normalisation sémantique | Trim + unescape HTML | Pas de normalisation de casse/accents pour entreprise/lieu | `normalizer.py` |
| `EmploiTunisieSource` | Détection de blocage, structure de code complète | Sélecteurs DOM non vérifiés (site inaccessible) | `sources/emploi_tunisie.py` |
| Logs structurés | Logger dédié, messages contextualisés | Format littéral différent de celui annoncé (résumé vs ligne par métrique) | `runner.py`, `http.py` |

## 6. Fonctionnalités manquantes

- **Filtrage effectif des offres par période** (voir section 3, item dédié) — actuellement seul un
  arrêt de pagination existe, pas une exclusion par offre.
- **Interface de consultation des notifications admin** — backend et API complets, aucune UI.
- **Badge de compteur non-lu** sur `AdminSidebar` (explicitement promis par le plan §10).
- **`SCRAPING_ENABLED`** comme coupe-circuit fonctionnel — actuellement une variable sans effet.
- **Tests de sécurité et fonctionnels pour `admin_jobs.py`** (absence totale, pas une fonctionnalité
  manquante au sens strict mais un vide de vérification sur une surface avec suppression destructive).

## 7. Problèmes techniques

| Priorité | Problème | Impact | Fichier(s) | Recommandation |
|----------|----------|--------|------------|----------------|
| **CRITICAL** | Le filtre de période ne filtre pas les offres individuelles, seulement la pagination | Un admin choisissant "Aujourd'hui" importe des offres d'il y a un an si elles partagent une page avec des offres du jour (cas réel confirmé sur TuniJobs) | `backend/app/services/scraping/runner.py` | Ajouter un filtre explicite dans `_process_offer` : si `requested_start_date`/`requested_end_date` définis et `normalized["publication_date"]` hors plage, classer l'offre comme ignorée (nouveau statut `skipped_out_of_range` ou simplement ne pas persister) plutôt que de l'importer |
| **HIGH** | Aucun test de sécurité ni fonctionnel pour `admin_jobs.py`, y compris `DELETE` | Une régression sur `get_current_admin` ou sur la logique de suppression ne serait jamais détectée en CI | `backend/app/api/routers/admin_jobs.py`, `backend/tests/` | Ajouter `test_admin_jobs_api.py` : 401/403 sur les 4 routes, test fonctionnel list/get/patch/delete avec assertions sur `admin_locked_fields` |
| **HIGH** | Notifications admin sans interface de consultation | L'admin ne peut pas réellement "consulter les résultats" ni être notifié de façon fiable en cas d'échec (contrairement à l'exigence explicite) — seul un toast éphémère existe | `frontend/app/admin/scraping/page.tsx`, `frontend/components/admin/AdminSidebar.tsx` | Ajouter une section "Notifications" (liste + bouton "marquer lu") sur `/admin/scraping`, utilisant `adminService.listNotifications`/`markNotificationRead` déjà écrits côté service mais jamais appelés côté UI ; ajouter un badge de compteur non-lu dans `AdminSidebar` |
| MEDIUM | `HttpFetcher` (retry/backoff/détection de challenge) n'a aucun test direct | Une régression dans la logique de retry ou de détection Cloudflare passerait inaperçue | `backend/app/services/scraping/http.py` | Ajouter `test_scraping_http.py` avec un `httpx.MockTransport` : vérifier le nombre de tentatives, le backoff, le respect de `Retry-After`, la détection `is_challenge_response` sur des réponses construites |
| MEDIUM | Sanitization non testée sur le chemin d'édition admin (`PATCH /admin/jobs/:id`) | Un admin pourrait injecter du HTML dangereux via `description_html` sans qu'aucun test ne garantisse qu'il est assaini | `backend/app/services/job_offer_service.py::update_offer` | Ajouter un test soumettant `<script>`/`onerror` via le payload d'édition et vérifiant le contenu stocké |
| MEDIUM | `SCRAPING_ENABLED` déclaré mais jamais lu | Configuration trompeuse : un opérateur peut croire avoir désactivé le scraping alors que rien ne change | `backend/app/core/config.py`, `backend/app/api/routers/admin_scraping.py` | Soit lire le flag dans `start_scraping` (retourner 403/503 si désactivé), soit retirer la variable si elle n'est plus jugée nécessaire |
| LOW | Déduplication intra-run (`duplicates_found`) jamais testée | Le compteur pourrait être faux sans qu'un test ne le révèle | `backend/tests/test_scraping_run.py` | Ajouter un scénario avec une fixture contenant une offre dupliquée dans la même page |
| LOW | Test `test_description_html_is_never_raw_dangerous_markup` tautologique | Faux sentiment de couverture : le test ne peut pas échouer même si la sanitization était cassée | `backend/tests/test_jobs_public_api.py` | Réécrire pour insérer du HTML non assaini directement en base et vérifier que l'API ne le "nettoie" pas après coup (documenter la garantie réelle : elle est à l'écriture, pas à la lecture) |
| LOW | Documentation (`plan_scraping.md`) désynchronisée du code sur plusieurs points (route `/admin/notifications` vs `/admin/scraping/notifications`, composants `DataTable`/`ScrapingRunBadge`/`JobFilters` jamais créés, noms de fichiers de tests différents de ceux annoncés) | Un futur lecteur du plan se fierait à des informations obsolètes | `plan_scraping.md` | Mettre à jour le plan pour refléter l'implémentation réelle (sans le réécrire entièrement, cf. contrainte de cet audit) |
| LOW | Normalisation "entreprise/lieu" limitée à trim + unescape | Des doublons de fingerprint pourraient apparaître si la casse ou les accents varient entre deux scrapings d'une même offre sans identifiant stable | `backend/app/services/scraping/normalizer.py` | Le fingerprint utilise déjà `strip_accents` + lowercase (voir `dedup.py`) donc le risque réel est faible ; à surveiller si une 3e source sans identifiant stable est ajoutée |

## 8. Tests manquants

- `admin_jobs.py` : sécurité (401/403 sur les 4 routes) + fonctionnel (list/filter/pagination, get,
  update avec `admin_locked_fields`, delete).
- `HttpFetcher` : retry/backoff, respect de `Retry-After`, `is_challenge_response` sur des réponses
  construites directement (pas seulement via `FakeFetcher`).
- Déduplication intra-run (`duplicates_found` > 0 dans un run réel).
- Arrêt anticipé de pagination par date (`EARLY_STOP_TOLERANCE` réellement déclenché).
- Filtrage par date au niveau offre (à écrire une fois la fonctionnalité elle-même implémentée, voir §7 CRITICAL).
- Sanitization sur le chemin d'édition admin (`update_offer`).
- Notifications : test de bout en bout `list_notifications`/`mark_read` (actuellement exercées seulement
  indirectement via les assertions de `test_scraping_run.py`).

## 9. Ordre recommandé pour terminer le plan

```
P0 — Bloquant
1. Implémenter le filtrage réel des offres par période dans runner.py (actuellement seule la
   pagination s'arrête ; les offres individuelles hors plage sont importées).
2. Ajouter les tests de sécurité pour admin_jobs.py (401/403 sur les 4 routes).
3. Ajouter l'interface de consultation des notifications admin (liste + badge non-lu).

P1 — Important
4. Ajouter les tests fonctionnels pour admin_jobs.py (list/get/update/delete).
5. Ajouter des tests directs pour HttpFetcher (retry/backoff/détection de challenge).
6. Tester la sanitization sur le chemin d'édition admin (update_offer).
7. Tester la déduplication intra-run et l'arrêt anticipé par date.
8. Décider du sort de SCRAPING_ENABLED (le lire réellement, ou le retirer).

P2 — Amélioration
9. Remplacer le test tautologique test_description_html_is_never_raw_dangerous_markup par un test
   qui prouve réellement la garantie XSS.
10. Enrichir la normalisation entreprise/lieu (casse, accents) si une source sans identifiant stable
    est ajoutée à l'avenir.
11. Mettre à jour plan_scraping.md pour refléter les choix réels (routes notifications, composants
    non créés, noms de fichiers de tests).
12. Aligner le format des logs sur celui décrit dans le plan si l'observabilité fine devient un besoin.
```

---

# Checklist finale

## Développé
- [x] Architecture multi-sources (`ScrapingSource`, registre, `RawOffer`)
- [x] `HttpFetcher` + `BrowserFetcher`/`FallbackFetcher` (repli navigateur désactivé par défaut)
- [x] Extraction JSON-LD + source `TuniJobsSource` fonctionnelle sur fixtures réalistes
- [x] Normalisation espaces/HTML/URLs/dates + sanitization XSS (nh3)
- [x] Déduplication par clé stable/fingerprint + contrainte unique base + `admin_locked_fields`
- [x] `ScrapingRun` complet (modèle, cycle de statut, verrou anti-concurrence, reprise après crash)
- [x] Sécurité des routes `admin_scraping.py` (testée 401/403/202/409/422/404)
- [x] Pages candidat `/jobs`, `/jobs/[id]`, `/job-categories` (ACTIVE uniquement, testées, données réelles)

## Partiellement développé
- [~] Filtrage par date (validation ✅, arrêt anticipé codé mais non testé, exclusion par offre absente)
- [~] Déduplication intra-run (`duplicates_found` codé, jamais testé)
- [~] `EmploiTunisieSource` (structure complète, sélecteurs DOM non vérifiables — site bloqué)
- [~] Logs structurés (logger dédié présent, format littéral différent du plan)
- [~] Normalisation sémantique entreprise/lieu (trim seulement, pas de casse/accents)

## Manquant
- [ ] Filtrage effectif des offres individuelles par période avant persistance
- [ ] Interface admin de consultation des notifications (liste + badge non-lu)
- [ ] `SCRAPING_ENABLED` comme coupe-circuit fonctionnel (actuellement sans effet)

## À corriger
- [!] `admin_jobs.py` : sécurité correcte dans le code mais totalement non testée (surface avec `DELETE`)
- [!] Sanitization non testée sur le chemin d'édition admin (`update_offer`)
- [!] Test `test_description_html_is_never_raw_dangerous_markup` tautologique (ne prouve rien)
- [!] `HttpFetcher` sans test direct (retry/backoff/détection de challenge non vérifiés par exécution)
