# Plan — Suivi des tokens IA dans le Dashboard Admin

Statut : **plan validé, implémentation à venir**
Date d'analyse : 2026-09-09

> Même convention que `plan_admin.md` (espace admin) et `plan_scraping.md` (moteur de scraping) :
> l'architecture réelle est constatée dans le dépôt avant toute décision, et chaque arbitrage est
> justifié. Ce document ne contient **aucune modification de code** — il est la spécification à
> exécuter.
>
> Objectif unique : permettre à l'administrateur de voir la consommation de tokens IA
> **par candidat**, **au total** et **par modèle**, pour **aujourd'hui** et **le mois en cours**.
> Ce n'est pas une refonte du dashboard, du système IA ni de l'architecture.

---

## 1. Périmètre identifié

### Fichiers / composants concernés

**Backend — à créer**

| Fichier | Rôle |
|---|---|
| `backend/app/models_mongo/ai_usage.py` | Modèle du document `ai_usage` (`from_document` / `to_document`, comme les autres modèles) |
| `backend/app/services/ai/usage_context.py` | Contexte d'attribution (contextvar) + écriture d'un enregistrement |
| `backend/app/services/ai_usage_service.py` | Les 3 agrégations MongoDB (total, par candidat, par modèle) |
| `backend/app/schemas/admin_ai_usage.py` | Schémas Pydantic de réponse |
| `backend/app/api/routers/admin_ai_usage.py` | Les 3 routes admin |

**Backend — à modifier (strict minimum)**

| Fichier | Modification |
|---|---|
| `backend/app/services/ai/service.py` | **~8 lignes** dans `_complete_with_model` : l'unique point d'instrumentation |
| `backend/app/api/routers/ai.py` | Poser le contexte d'attribution autour des 4 appels IA |
| `backend/app/api/routers/cv_improve.py` | Idem pour `improve/content` et `improve/form` |
| `backend/app/api/routers/cv_import.py` | Idem pour le parsing IA + ajout de `db: Database = Depends(get_db)` (la route n'a pas de dépendance base aujourd'hui) |
| `backend/app/database/mongo.py` | 1 index dans `_ensure_indexes()` |
| `backend/app/api/routers/__init__.py` + `backend/app/main.py` | Monter le nouveau routeur |

**Frontend — à créer** : `frontend/app/admin/ai-usage/page.tsx` + `page.module.css`.

**Frontend — à modifier** : `frontend/components/admin/AdminSidebar.tsx` (1 entrée `NAV_ITEMS`),
`frontend/services/admin.ts` (3 méthodes), `frontend/types/admin.ts` (types de réponse).

**Tests — à créer** : `backend/tests/test_ai_usage_tracking.py`, `backend/tests/test_admin_ai_usage.py`.

### Flux actuel

```
candidat (User, id entier)
  └─> route FastAPI (ai.py / cv_improve.py / cv_import.py)
        - current_user = Depends(get_current_user)   <- identité disponible ICI
        └─> app/services/ai/service.py  (generate_summary, improve, parse_cv_text, ...)
              └─> _complete_with_model()             <- POINT DE PASSAGE UNIQUE
                    └─> chaîne de paliers _build_attempt_chain()
                          baseten → nvidia → gemini → openrouter
                          └─> client.chat.completions.create(...)
                                └─> réponse + objet `usage`  <- SOURCE DE VÉRITÉ
                                      └─> _usage_values() → logger.info(...) → JETÉ
        └─> réponse HTTP = suggestions
              └─> le candidat accepte → écriture du CV (cvs / cv_versions)
```

### Points d'instrumentation proposés

1. **Écriture (1 seul)** — `service.py::_complete_with_model`, juste après `_read_response()` et le
   calcul de `latency_ms` (≈ ligne 293), **avant** les branches `finish_reason`.
2. **Attribution (7 sites d'appel)** — un `with ai_usage.track(...)` dans le corps de chaque route
   qui déclenche un appel IA, pour porter `user_id` / `cv_id` / `feature`.

### Modifications minimales prévues

- Une collection neuve `ai_usage` — **rien n'est étendu** car rien d'équivalent n'existe (§2).
- Un index unique `ai_usage.created_at`.
- Aucune signature publique du service IA n'est modifiée, aucun comportement métier n'est touché,
  aucun test existant n'est impacté.

---

## 2. Architecture constatée (existant)

| Élément | Réalité du projet |
|---|---|
| Backend | FastAPI, routeurs dans `backend/app/api/routers/`, exportés par `routers/__init__.py`, montés dans `main.py` sous `settings.API_PREFIX` (`/api`) |
| Base de données | **MongoDB via PyMongo synchrone** — pas d'ORM, pas de migrations. Le seul « DDL » est `_ensure_indexes()` dans `app/database/mongo.py:66-101` |
| Identifiants | Entiers auto-incrémentés (`app/models_mongo/counters.py::next_id`). Exception : `cv_versions` utilise un `ObjectId` |
| **Entité candidat** | **`User` (`app/models_mongo/user.py`, collection `users`, `id: int`). Il n'existe pas d'entité « candidat » distincte** — les CV sont dans `cvs`, clés par `user_id` |
| Autorisation admin | `get_current_admin` (`app/api/deps.py:60-72`) → 403 si `role != "ADMIN"`, 401 en amont si non authentifié. Utilisée par **toutes** les routes admin existantes |
| Fournisseurs IA | 4 paliers OpenAI-compatibles via le SDK `openai` (`app/services/ai/client.py`) : **baseten** (GLM-5.3-Flash, en streaming), **nvidia**, **gemini**, **openrouter** |
| Sélection du modèle | Chaîne de repli **statique et ordonnée** (`service.py:65-90`), pas de round-robin, pas de modèle par requête. `AI_FALLBACK_MODEL` / `AI_FALLBACK_MODEL_2` de `config.py` ne sont **jamais lus** |
| Dates | `datetime.now(timezone.utc)` **partout** — `datetime.utcnow()` n'apparaît nulle part dans le dépôt |
| Frontend | Next.js 14 App Router, **CSS Modules** (pas de Tailwind), primitives dans `components/ui/`, client HTTP unique `services/apiClient.ts`, proxy same-origin `/api/*` |
| i18n | **Aucun système de traduction** — toutes les chaînes sont en français, en dur, dans le TSX |
| Agrégations existantes | **Zéro pipeline `aggregate()`** dans tout `backend/app` |
| Tests | pytest + **mongomock 4.3.0** en mémoire (`tests/conftest.py`), vitest côté frontend |

### Constats décisifs pour ce chantier

1. **Il n'existe aucun journal d'usage IA à étendre.** Les collections écrites sont `users`, `cvs`,
   `cv_versions`, `counters`, `job_offers`, `scraping_runs`, `admin_notifications`. `cv_version_service`
   historise le *contenu* des CV (`snapshot`, `content_hash`, `source`) — jamais un provider, un
   modèle ni des tokens. Une collection neuve est donc justifiée : ce n'est pas une duplication.

2. **L'usage est déjà extrait, puis jeté.** `service.py:156-165` :

   ```python
   def _usage_values(usage: Any) -> Tuple[Optional[int], Optional[int], Optional[int]]:
       if usage is None:
           return None, None, None
       if isinstance(usage, dict):
           return usage.get("prompt_tokens"), usage.get("completion_tokens"), usage.get("total_tokens")
       return (getattr(usage, "prompt_tokens", None),
               getattr(usage, "completion_tokens", None),
               getattr(usage, "total_tokens", None))
   ```

   Son résultat n'alimente que le log `llm request_succeeded` (`service.py:330-340`), et
   `_complete_with_model` retourne `Tuple[str, str]` (contenu, modèle) : l'objet `usage` meurt là.
   **Le travail consiste à persister une donnée déjà disponible, pas à en produire une nouvelle.**

3. **Le streaming ne pose pas de problème.** Le palier baseten demande explicitement
   `stream_options={"include_usage": True, "continuous_usage_stats": True}` (`service.py:249-258`) et
   `_consume_stream` conserve le **dernier** chunk porteur de `usage` (`service.py:168-193`). Les
   trois autres paliers sont en `stream=False` et exposent `response.usage`. Les 4 paliers rendent
   donc un `usage` exploitable.

---

## 3. Source de vérité et normalisation

Le suivi repose **exclusivement** sur les métadonnées d'usage renvoyées par le fournisseur. Aucune
estimation à partir de caractères, de mots, du prompt ou du frontend.

Les 4 paliers sont OpenAI-compatibles : les champs sont `prompt_tokens`, `completion_tokens`,
`total_tokens`. Une couche de normalisation minimale, bâtie sur `_usage_values` déjà présent :

```python
def normalize_usage(usage) -> Optional[NormalizedUsage]:
    """Retourne None si le fournisseur n'a rien renvoyé d'exploitable."""
    prompt, completion, total = _usage_values(usage)
    if prompt is None and completion is None and total is None:
        return None
    input_tokens = int(prompt or 0)
    output_tokens = int(completion or 0)
    # `total_tokens` fait autorite quand il est fourni ; sinon seulement, on le
    # reconstitue. Les deux ne sont JAMAIS additionnes.
    total_tokens = int(total) if total is not None else input_tokens + output_tokens
    return NormalizedUsage(input_tokens, output_tokens, total_tokens)
```

### Règle anti-double-comptage à l'intérieur d'un même `usage`

Certains fournisseurs exposent des sous-catégories :

| Champ | Sémantique réelle | Traitement |
|---|---|---|
| `prompt_tokens_details.cached_tokens` | **Sous-ensemble** de `prompt_tokens` (partie servie par le cache) | **Jamais ajouté** au total |
| `completion_tokens_details.reasoning_tokens` | **Sous-ensemble** de `completion_tokens` (tokens de raisonnement) | **Jamais ajouté** au total |

Ces détails ne sont donc pas recalculés, mais ils ne sont pas perdus pour autant : l'objet brut est
conservé tel quel dans un champ `raw_usage` (sérialisation best-effort, cf. §9). C'est le seul
mécanisme de préservation prévu — pas de modélisation supplémentaire de ces catégories, qui ne sert
aucun des trois besoins exprimés.

---

## 4. Point d'instrumentation et absence de double comptage

### Un seul endroit

`_complete_with_model` (`service.py:205-345`) est le **seul** endroit du dépôt qui émette un appel
fournisseur. Toutes les fonctions publiques y passent : `generate_summary`, `rewrite_text`,
`improve_experience`, `parse_cv_text`, `generate_suggestions`, `improve`. Instrumenter ailleurs
serait à la fois incomplet et redondant.

L'enregistrement se place **juste après `_read_response()`**, au calcul de `latency_ms` (≈ ligne 293),
**avant** les branches `finish_reason` :

```python
latency_ms = round((time.monotonic() - started_at) * 1000)
# Un appel fournisseur reellement execute et porteur d'un usage = un
# enregistrement, quel que soit le sort reserve ensuite a sa reponse : les
# tokens sont factures des maintenant. Voir tokens.md §4.
usage_context.record(
    provider=tier.provider,
    model=tier.model,
    usage=usage,
    outcome=_usage_outcome(finish_reason, content),
    latency_ms=latency_ms,
)
if finish_reason == "length":
    ...
```

Principe respecté à la lettre :

```
1 appel fournisseur réellement exécuté + 1 usage réellement retourné = 1 enregistrement
```

### Tableau des cas

| Situation | Tokens réellement consommés ? | Enregistré ? | `outcome` |
|---|---|---|---|
| Réponse exploitable | oui | **1 enregistrement** | `success` |
| Palier abandonné sur `finish_reason == "length"` (`service.py:294-306`) | **oui** — la génération a bien eu lieu avant d'être jetée | **1 enregistrement** | `truncated` |
| Palier abandonné sur réponse vide (`service.py:316-327`) | **oui** | **1 enregistrement** | `empty` |
| Exception réseau / timeout / HTTP (`service.py:261-291`) | pas d'`usage` retourné | **aucun** — rien n'est fabriqué | — |
| Repli de palier après échec | chaque palier ayant répondu compte pour lui-même | 1 par palier ayant retourné un `usage` | selon le cas |
| `/ai/generate` (jusqu'à 4 appels logiques : résumé + `MAX_EXPERIENCES_PER_GENERATE = 3`) | oui, 4 fois | 4 enregistrements | `success` |
| Retry interne du SDK baseten (`BASETEN_MAX_RETRIES = 1`) | possiblement 2 appels facturés | **1 seul** — le SDK n'expose qu'un `usage` (limite assumée, §11) | `success` |
| Retry HTTP du frontend / rechargement de page | oui, nouvel appel fournisseur réel | 1 par appel réel | — |
| Timeout du proxy Next.js (30 s) : le client abandonne, le backend termine | oui | 1 — les tokens ont bien été consommés | `success` |
| Relecture d'une réponse déjà obtenue, re-rendu React | non | **aucun** | — |

Aucun middleware n'est ajouté (donc aucun risque de double exécution de middleware), et il n'existe
aucune file de tâches ni `BackgroundTasks` dans le projet : le seul chemin vers un appel fournisseur
est synchrone, dans la requête.

### Attribution du candidat : contextvar posée par la route

`_complete_with_model` n'a accès ni au `Request` ni à la base. Deux options ont été pesées :

| Option | Verdict |
|---|---|
| Ajouter `user_id` en paramètre aux 6 fonctions publiques du service IA | **Écartée** — 6 signatures modifiées sur un composant partagé, tous les appelants et les tests `test_ai*.py` impactés, pour une donnée qui n'a aucun rôle métier dans la génération |
| **`contextvars` posée dans le corps de la route** | **Retenue** — le service IA garde son API intacte ; le diff se réduit à un `with` par site d'appel |

```python
# app/services/ai/usage_context.py
_context: ContextVar[Optional[_Attribution]] = ContextVar("ai_usage_context", default=None)

@contextmanager
def track(db, user_id: int, feature: str, cv_id: Optional[int] = None):
    token = _context.set(_Attribution(db, user_id, feature, cv_id))
    try:
        yield
    finally:
        _context.reset(token)
```

Site d'appel type (`ai.py::generate_summary`) :

```python
with ai_usage.track(db, user_id=current_user.id, feature="summary", cv_id=payload.cv_id):
    suggestion = ai_service.generate_summary(profile_text, payload.style)
```

**Piège à respecter impérativement.** Le contexte doit être posé **dans le corps de la route**, pas
dans une dépendance FastAPI. Les dépendances synchrones (`get_current_user`, `get_db`) sont exécutées
chacune dans son propre worker de threadpool, avec une **copie** du contexte : une contextvar posée
là ne remonterait jamais jusqu'au corps de la route.

Cas `cv_import` : la route est `async` et délègue via `run_in_threadpool` (`cv_import.py:124-126`).
anyio copie le contexte courant au moment de l'appel — un `with` posé dans la route `async` avant le
`run_in_threadpool` se propage donc correctement jusqu'à `cv_import_service.build_draft` →
`parse_cv_text`. Cette route devra recevoir `db: Database = Depends(get_db)`, qu'elle n'a pas
aujourd'hui.

Si aucun contexte n'est actif (appel interne, test, script), `record()` ne fait **rien** et ne lève
pas : c'est le comportement voulu, jamais d'enregistrement orphelin.

### Sites d'appel et valeurs de `feature`

| Route | `feature` | `cv_id` |
|---|---|---|
| `POST /api/ai/summary` | `summary` | `payload.cv_id` |
| `POST /api/ai/rewrite` | `rewrite` | *(absent du contrat de la route)* |
| `POST /api/ai/experience/improve` | `experience_improve` | *(absent du contrat de la route)* |
| `POST /api/ai/generate` | `generate` | `payload.cv_id` |
| `POST /api/cv/{cv_id}/improve/content` | `improve_content` | `cv_id` |
| `POST /api/cv/{cv_id}/improve/form` | `improve_form` | `cv_id` |
| `POST /api/cv/import` | `import_parse` | `null` (aucun CV n'existe encore, l'import ne produit qu'un brouillon) |

`user_id` est disponible sur **les 7** : toutes ces routes dépendent déjà de `get_current_user`.
`cv_id` est facultatif et purement informatif — l'agrégation ne s'appuie que sur `user_id`.

---

## 5. Modèle de données

### Collection `ai_usage`

```
{
  _id:           ObjectId,        # genere par Mongo
  user_id:       int,             # -> users._id  (le candidat)
  cv_id:         int | null,      # -> cvs._id, informatif
  feature:       str,             # summary | rewrite | experience_improve | generate
                                  # | improve_content | improve_form | import_parse
  provider:      str,             # baseten | nvidia | gemini | openrouter
  model:         str,             # modele REELLEMENT appele (tier.model)
  input_tokens:  int,
  output_tokens: int,
  total_tokens:  int,
  outcome:       str,             # success | truncated | empty
  latency_ms:    int,
  raw_usage:     dict | null,     # objet usage brut du fournisseur (best-effort)
  created_at:    datetime         # datetime.now(timezone.utc)
}
```

**`_id` en `ObjectId`, pas via `counters.next_id`** — précédent existant (`cv_versions`). Aucune
route ne référence un enregistrement par son id, et cela évite un `find_one_and_update` supplémentaire
sur le chemin chaud d'une génération.

### Modèle réellement utilisé

`provider` et `model` proviennent de **`tier.provider` / `tier.model` de l'itération en cours** de la
boucle de repli — jamais de `settings.AI_MODEL`, qui ne décrit correctement l'appel que si c'est le
palier NVIDIA qui a répondu. Le provider est **toujours** stocké : les 4 paliers sont des
fournisseurs distincts et l'ambiguïté de nom de modèle est un risque réel, l'agrégation par modèle
groupe donc sur le couple `(provider, model)`.

### Index

Une seule ligne à ajouter dans `_ensure_indexes()` (`app/database/mongo.py`) :

```python
# Consommation de tokens IA : les trois agregations admin commencent par un
# $match sur une plage [debut de periode, maintenant] (voir tokens.md §6).
db.ai_usage.create_index([("created_at", -1)])
```

**Justification et limite volontaire** : les trois agrégations filtrent d'abord sur une plage
`created_at`, puis groupent sur `user_id` ou `(provider, model)` **sans jamais filtrer sur ces
champs**. Un index composé n'apporterait donc rien à ces requêtes-là. Aucun autre index n'est ajouté,
et aucun index existant n'est touché.

---

## 6. Agrégations

Elles sont exécutées **par MongoDB** (`$match` + `$group` + `$sum`), jamais par une boucle Python ou
JavaScript sur des enregistrements bruts.

### Levée de la contrainte mongomock

`admin_service.py:118-127` documente pourquoi le projet évite les pipelines : `$group`/`$dateToString`
sont mal supportés par mongomock. **Cette réserve a été re-testée en exécutant mongomock 4.3.0 depuis
`backend/venv`** :

| Opérateur | mongomock 4.3.0 |
|---|---|
| `$match` sur plage de `datetime` | ✅ fonctionne |
| `$group` avec `$sum: "$champ"` et `$sum: 1` | ✅ fonctionne |
| `_id` composé (`{provider, model}`) | ✅ fonctionne |
| `$sort` / `$skip` / `$limit` | ✅ fonctionne |
| `$dateToString` / `$dateTrunc` | ❌ non supporté |

Seules les expressions de date manquent — or **aucune** de ces agrégations n'en a besoin : la période
est un `$match` de plage, pas un groupement par expression de date. Le pipeline est donc utilisable
ici sans écart de comportement entre les tests et la production. La réserve de `admin_service` reste
valable pour la courbe des inscriptions (qui, elle, groupe par jour).

### Définition de « aujourd'hui » et « ce mois »

```python
now = datetime.now(timezone.utc)
start_of_day   = now.replace(hour=0, minute=0, second=0, microsecond=0)
start_of_month = start_of_day.replace(day=1)
```

- **Aujourd'hui** : `start_of_day` → maintenant.
- **Ce mois** : `start_of_month` → maintenant.
- **Fuseau : UTC**, en cohérence avec l'écriture (`datetime.now(timezone.utc)`, convention exclusive
  du dépôt) et avec la courbe des inscriptions existante. Aucun mélange UTC / heure locale.

**Vérifié sur mongomock** : il retire le `tzinfo` à l'insertion, exactement comme PyMongo réel, et une
borne *aware* dans un `$match` fonctionne dans les deux cas. Le helper `admin_service._to_naive_utc`
n'est donc pas nécessaire ici, et n'est pas réutilisé.

Le frontend n'affiche que des nombres : aucune conversion de fuseau côté client, donc aucun risque de
décalage entre backend et frontend.

### 6.1 Consommation totale

```python
def _totals(db, since):
    pipeline = [
        {"$match": {"created_at": {"$gte": since}}},
        {"$group": {
            "_id": None,
            "input_tokens":  {"$sum": "$input_tokens"},
            "output_tokens": {"$sum": "$output_tokens"},
            "total_tokens":  {"$sum": "$total_tokens"},
            "calls":         {"$sum": 1},
        }},
    ]
    rows = list(db.ai_usage.aggregate(pipeline))
    return rows[0] if rows else {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "calls": 0}
```

Appelé deux fois (`start_of_day`, `start_of_month`).

### 6.2 Par candidat

```python
pipeline = [
    {"$match": {"created_at": {"$gte": start_of_month}}},
    {"$group": {"_id": "$user_id", "total_tokens": {"$sum": "$total_tokens"}}},
    {"$sort": {"total_tokens": -1}},
    {"$skip": (page - 1) * page_size},
    {"$limit": page_size},
]
```

Puis, pour la **page seulement** :
- les totaux du jour, via le même pipeline avec `{"created_at": {"$gte": start_of_day},
  "user_id": {"$in": page_user_ids}}` ;
- les identités, via `db.users.find({"_id": {"$in": page_user_ids}}, {"full_name": 1, "email": 1})`.

Le total de pages vient d'un `$group` + `$count` sur la même plage mensuelle.

**Limite assumée** : le classement se fait sur le mois en cours, donc un candidat sans aucune
consommation ce mois-ci n'apparaît pas dans la liste. C'est cohérent (« aujourd'hui » est inclus dans
« ce mois » : un candidat actif aujourd'hui est nécessairement présent) et évite de paginer toute la
table `users` pour afficher des zéros.

### 6.3 Par modèle

```python
pipeline = [
    {"$match": {"created_at": {"$gte": since}}},
    {"$group": {
        "_id": {"provider": "$provider", "model": "$model"},
        "total_tokens": {"$sum": "$total_tokens"},
    }},
]
```

Exécuté pour le jour et pour le mois, puis fusionné sur la clé `(provider, model)` — le nombre de
couples distincts est borné par le nombre de paliers configurés (4).

### 6.4 Cohérence mathématique

Sur une même période et un même `$match` (aucun filtre supplémentaire n'est appliqué à l'un et pas à
l'autre), les trois agrégations partagent le même périmètre :

```
Σ total_tokens par candidat  =  total_tokens global
Σ total_tokens par modèle    =  total_tokens global
```

Ces deux égalités sont **testées** (§10, scénarios B et C). La seule raison légitime pour laquelle
elles pourraient différer à l'écran est la pagination de la vue par candidat (une page ne montre
qu'un sous-ensemble) — les tests portent donc sur les agrégations complètes, pas sur une page.

---

## 7. API admin

Nouveau routeur `app/api/routers/admin_ai_usage.py`, préfixe `/admin/ai-usage`, tag
`admin-ai-usage`, exporté par `routers/__init__.py` et monté dans `main.py` avec
`prefix=settings.API_PREFIX` — exactement comme `admin_router`, `admin_scraping_router` et
`admin_jobs_router`. Constantes `PAGE_SIZE_DEFAULT = 20` / `PAGE_SIZE_MAX = 100`, comme les trois
routeurs admin existants.

| Méthode | Chemin | Réponse |
|---|---|---|
| GET | `/api/admin/ai-usage/summary` | `AiUsageSummary` |
| GET | `/api/admin/ai-usage/by-candidate?page&page_size` | `PaginatedAiUsageByCandidate` |
| GET | `/api/admin/ai-usage/by-model` | `AiUsageByModelSeries` |

Schémas (`app/schemas/admin_ai_usage.py`) :

```python
class AiUsagePeriodTotals(BaseModel):
    input_tokens: int
    output_tokens: int
    total_tokens: int
    calls: int

class AiUsageSummary(BaseModel):
    today: AiUsagePeriodTotals
    month: AiUsagePeriodTotals

class AiUsageCandidateRow(BaseModel):
    user_id: int
    full_name: str
    email: str
    today_tokens: int
    month_tokens: int

class PaginatedAiUsageByCandidate(BaseModel):
    items: List[AiUsageCandidateRow]
    total: int
    page: int
    page_size: int          # meme forme que PaginatedUsers

class AiUsageModelRow(BaseModel):
    provider: str
    model: str
    today_tokens: int
    month_tokens: int

class AiUsageByModelSeries(BaseModel):
    items: List[AiUsageModelRow]
```

### Sécurité

Chaque route porte `_admin: User = Depends(get_current_admin)` — **la même** dépendance que toutes
les autres données sensibles de l'administration. Aucun contrôle parallèle n'est créé. Conséquence
directe : non authentifié → **401**, authentifié non-admin → **403**, y compris en appelant
l'endpoint directement (la garde est backend, pas frontend).

Les 3 chemins ne sont **pas** ajoutés à `ADMIN_ONLY_ENDPOINTS` de `tests/test_admin.py` (aucun test
existant n'est modifié) : ils sont couverts par une liste équivalente dans le nouveau
`tests/test_admin_ai_usage.py`, calquée sur `test_admin.py:85-115`.

---

## 8. Interface admin

Nouvelle page **`/admin/ai-usage`** (« Consommation IA ») + une entrée dans `NAV_ITEMS`
(`AdminSidebar.tsx:16-71`), placée après « Utilisateurs ». La page `/admin` existante n'est **pas**
modifiée.

```
Sidebar                    /admin/ai-usage
  Dashboard                ┌──────────────────┐ ┌──────────────────┐
  Mon profil               │ Tokens aujourd'hui│ │ Tokens ce mois   │
  Utilisateurs             │ 154 280           │ │ 3 845 720        │
> Consommation IA          └──────────────────┘ └──────────────────┘
  Web Scraping
  Offres d'emploi          Consommation par candidat
                           Candidat        | Email | Aujourd'hui | Ce mois
                           Candidat A      | ...   |      12 450 | 184 320
                           Candidat B      | ...   |       8 210 |  95 600
                                                       [ Pagination ]

                           Consommation par modèle
                           Fournisseur | Modèle | Aujourd'hui | Ce mois
                           baseten     | ...    |      82 400 | 1 950 000
                           gemini      | ...    |      71 880 | 1 895 720
```

### Réutilisation stricte de l'existant

| Besoin | Réutilisé de |
|---|---|
| Cartes de statistiques | classes `.card` / `.cardLabel` / `.cardValue` de `app/admin/page.module.css:25-46` |
| Tableaux | patron `.tableWrap` + `.table` de `app/admin/users/page.module.css:28-84` |
| Pagination | `components/ui/Pagination.tsx` (déjà utilisé par les pages jobs et scraping) |
| Chargement / erreur | `components/ui/Skeleton`, `components/ui/Alert` |
| Mise en page | `components/layout/Container` |
| Appels API | `adminService` + `apiClient`, avec le patron `useEffect` + `let cancelled = false` |
| Formatage des nombres | `toLocaleString("fr-FR")`, comme le reste des pages admin |

**Aucune librairie de graphique ou d'UI n'est ajoutée** (les 3 vues sont des cartes et des tableaux —
la seule courbe du projet, `RegistrationsChart`, est déjà du SVG écrit à la main). **Aucun redesign**,
aucun token de style modifié, aucune couleur ni typographie nouvelle. Pas de système de traduction à
brancher : le projet n'en a pas, les libellés sont en français en dur comme partout ailleurs.

Ajouts dans `services/admin.ts` (mêmes conventions que les méthodes existantes) :

```ts
getAiUsageSummary: () => apiClient.get<AiUsageSummary>("/admin/ai-usage/summary"),
getAiUsageByCandidate: (page: number, pageSize: number) =>
  apiClient.get<PaginatedAiUsageByCandidate>(
    `/admin/ai-usage/by-candidate?page=${page}&page_size=${pageSize}`
  ),
getAiUsageByModel: () => apiClient.get<AiUsageByModelSeries>("/admin/ai-usage/by-model"),
```

---

## 9. Gestion des erreurs

**Le monitoring ne doit jamais casser la génération de CV.** L'écriture est donc entièrement
défensive :

```python
def record(provider, model, usage, outcome, latency_ms) -> None:
    context = _context.get()
    if context is None:
        return                      # hors requete instrumentee : rien a rattacher
    normalized = normalize_usage(usage)
    if normalized is None:
        return                      # le fournisseur n'a rien renvoye : on n'invente rien
    try:
        context.db.ai_usage.insert_one({...})
    except Exception:
        # Une panne d'ecriture du monitoring ne doit jamais faire echouer une
        # generation de CV : on perd une mesure, pas une fonctionnalite.
        logger.warning("ai_usage record_failed provider=%s model=%s", provider, model)
```

Sérialisation de `raw_usage` : `usage.model_dump()` si disponible, sinon `dict(usage)`, le tout dans
un `try/except` renvoyant `None` — un objet SDK inattendu ne doit pas faire échouer l'insertion.

La gestion d'erreurs **existante** du service IA est conservée à l'identique : `AIServiceUnavailableError`,
`AIResponseTruncatedError`, la classification `_fallback_reason`, le repli silencieux de
`improve_form` quand des propositions déterministes existent (`cv_improve.py:332-335`). Aucune de ces
logiques n'est modifiée pour servir les statistiques.

---

## 10. Tests

Deux fichiers neufs, aucun test existant modifié.

### `backend/tests/test_ai_usage_tracking.py` — l'instrumentation

Un faux client OpenAI est injecté (le patron existe : `conftest.py:43-54` neutralise déjà
`get_baseten_client` / `get_gemini_client`), renvoyant un `usage` contrôlé.

| Scénario mission | Test |
|---|---|
| **A** — une génération d'un candidat | Un appel à `/api/ai/summary` écrit **1** document `ai_usage` avec le bon `user_id`, le `provider`/`model` du palier réellement appelé, et `input`/`output`/`total` égaux à l'`usage` du faux client |
| **G** — génération échouée | Le faux client lève : **0** document écrit, et la route répond 503 comme aujourd'hui |
| **H** — pas de double comptage | Deux appels HTTP → exactement 2 documents ; un appel avec repli de palier → 1 document par palier ayant retourné un `usage`, jamais deux pour le même |
| Normalisation | `total_tokens` absent de l'`usage` → reconstitué en `input + output` ; présent → repris tel quel, non recalculé |
| `cached_tokens` / `reasoning_tokens` présents | Ils n'augmentent pas `total_tokens`, et sont retrouvés dans `raw_usage` |
| Robustesse | Une écriture Mongo en échec ne fait pas échouer la route (la suggestion est bien retournée) |
| Modèle réel | Quand le premier palier échoue et que le second répond, le `model` enregistré est celui du **second** |

### `backend/tests/test_admin_ai_usage.py` — les agrégations et la sécurité

Documents `ai_usage` insérés directement, avec des `created_at` maîtrisés.

| Scénario mission | Test |
|---|---|
| **B** — plusieurs candidats | Les totaux restent séparés par candidat et **Σ par candidat = total global** |
| **C** — plusieurs modèles | A→modèle X, B→modèle Y, C→modèle X : le regroupement par `(provider, model)` est correct et **Σ par modèle = total global** |
| **D** — changement de jour | Une consommation d'hier est **exclue** d'« aujourd'hui » mais **incluse** dans « ce mois » (même mois) |
| **E** — changement de mois | Une consommation du mois précédent n'apparaît **ni** dans « aujourd'hui » **ni** dans « ce mois » |
| **F** — accès non-admin | Les 3 endpoints appelés directement : **401** sans session, **403** en utilisateur standard, **200** en admin — sur le modèle de `test_admin.py:85-115` |
| Cohérence §17 | Assertions explicites d'égalité des trois agrégations sur la même période |
| Base vide | Les 3 endpoints renvoient des zéros et des listes vides, pas une erreur |
| Pagination | `by-candidate` respecte `page` / `page_size` et le tri décroissant sur le mois |

### Vérifications à exécuter

```
# Backend
cd backend && venv/Scripts/python.exe -m pytest

# Frontend
cd frontend && npx tsc --noEmit && npm run lint && npm run test && npm run build
```

---

## 11. Historique

**Aucune donnée historique d'usage n'existe dans le projet.** Il n'y a jamais eu de collection
`ai_usage`, et les seules traces des appels passés sont des lignes de log stdout (`llm
request_succeeded …`), non persistées, non rattachées à un candidat et non requêtables.

En conséquence :

- **Le suivi démarre au déploiement de cette fonctionnalité.** Les générations antérieures
  n'apparaîtront jamais dans les statistiques.
- **Aucune consommation n'est reconstruite, estimée ou rétro-calculée.** Aucune migration de données
  n'est prévue.
- Les premiers jours, le dashboard affichera des chiffres partiels — c'est le comportement correct,
  pas un défaut.

Limite technique connue, à assumer explicitement : le retry interne du SDK baseten
(`BASETEN_MAX_RETRIES = 1`) peut faire facturer deux appels alors qu'un seul `usage` est exposé au
code. Le total enregistré peut donc, dans ce cas rare, être **inférieur** à la facture réelle. C'est
préférable à une estimation inventée, et cela ne peut jamais produire de sur-comptage.

---

## 12. Hors périmètre

### Volontairement non implémenté

Le suivi porte sur les **tokens**, pas sur la facturation. Ne sont donc **pas** ajoutés : prix par
million de tokens, coût en euros/dollars, budgets, alertes financières, quotas, blocage d'utilisateur,
facturation. Ces pistes sont listées ci-dessous comme suggestions séparées, non réalisées :

- conversion en coût à partir d'une grille de tarifs par `(provider, model)` — la donnée stockée
  (`provider`, `model`, `input_tokens`, `output_tokens`) suffirait à la calculer plus tard sans
  nouvelle instrumentation ;
- courbe d'évolution sur 7 / 30 / 90 jours, réutilisant le composant `RegistrationsChart` ;
- ventilation par `feature` (le champ est déjà stocké, aucune écriture supplémentaire ne serait
  nécessaire) ;
- export CSV de la consommation.

### Problèmes observés pendant l'analyse et délibérément **non corrigés**

Signalés ici sans intervention, car étrangers à cette demande :

1. `AI_FALLBACK_MODEL` et `AI_FALLBACK_MODEL_2` (`app/core/config.py:80-81`) ne sont lus nulle part —
   la chaîne de repli n'utilise que `AI_MODEL`. Réglages morts, potentiellement trompeurs.
2. `frontend/app/admin/users/page.tsx:130-142` réimplémente une pagination à la main alors que
   `components/ui/Pagination.tsx` existe et est utilisé par les pages jobs et scraping.
3. `users.created_at` n'a pas d'index alors que `admin_service.list_users` trie dessus et que
   `registrations_by_day` le parcourt.
4. `admin.py`, `admin_jobs.py` et `admin_scraping.py` dupliquent chacun `PAGE_SIZE_DEFAULT` /
   `PAGE_SIZE_MAX` (le nouveau routeur suit cette convention plutôt que d'introduire une quatrième
   manière de faire).

---

## 13. Ordre d'implémentation

1. `models_mongo/ai_usage.py` + index dans `database/mongo.py`.
2. `services/ai/usage_context.py` (contexte, normalisation, écriture défensive).
3. Instrumentation de `services/ai/service.py::_complete_with_model` (~8 lignes).
4. Pose du contexte sur les 7 sites d'appel (`ai.py`, `cv_improve.py`, `cv_import.py`).
5. `tests/test_ai_usage_tracking.py` → scénarios A, G, H.
6. `services/ai_usage_service.py` (les 3 agrégations).
7. `schemas/admin_ai_usage.py` + `api/routers/admin_ai_usage.py` + montage.
8. `tests/test_admin_ai_usage.py` → scénarios B, C, D, E, F + cohérence §17.
9. Frontend : types → `services/admin.ts` → page → entrée de sidebar.
10. Vérifications complètes (§10) et relecture du diff (chaque bloc doit répondre à « pourquoi ce
    fichier devait-il être modifié pour suivre les tokens ? »).

---

## 14. Manifeste des fichiers

| Fichier | Action | Pourquoi ce fichier |
|---|---|---|
| `backend/app/models_mongo/ai_usage.py` | créer | modèle du document enregistré |
| `backend/app/services/ai/usage_context.py` | créer | contexte d'attribution + normalisation + écriture |
| `backend/app/services/ai_usage_service.py` | créer | les 3 agrégations MongoDB |
| `backend/app/schemas/admin_ai_usage.py` | créer | contrats de réponse des 3 endpoints |
| `backend/app/api/routers/admin_ai_usage.py` | créer | les 3 routes protégées par `get_current_admin` |
| `backend/app/services/ai/service.py` | modifier | **unique** point où un appel fournisseur et son `usage` sont observables (~8 lignes) |
| `backend/app/api/routers/ai.py` | modifier | poser le contexte autour des 4 appels IA (`with`) |
| `backend/app/api/routers/cv_improve.py` | modifier | idem pour `improve/content` et `improve/form` |
| `backend/app/api/routers/cv_import.py` | modifier | idem pour le parsing IA + ajout de `Depends(get_db)`, absent de cette route |
| `backend/app/database/mongo.py` | modifier | 1 index `ai_usage.created_at` dans `_ensure_indexes()` |
| `backend/app/api/routers/__init__.py` | modifier | exporter le nouveau routeur |
| `backend/app/main.py` | modifier | monter le nouveau routeur |
| `frontend/app/admin/ai-usage/page.tsx` + `page.module.css` | créer | la page « Consommation IA » |
| `frontend/components/admin/AdminSidebar.tsx` | modifier | 1 entrée de navigation |
| `frontend/services/admin.ts` | modifier | 3 méthodes d'appel |
| `frontend/types/admin.ts` | modifier | types des 3 réponses |
| `backend/tests/test_ai_usage_tracking.py` | créer | scénarios A, G, H |
| `backend/tests/test_admin_ai_usage.py` | créer | scénarios B, C, D, E, F + cohérence |

Aucun autre fichier n'est touché. En particulier : `app/admin/page.tsx` (le dashboard actuel),
`services/ai/client.py`, `services/ai/prompts.py`, `cv_service.py`, `cv_version_service.py` et
`admin_service.py` restent **inchangés**.

---

## 15. Critères d'acceptation

- [ ] Chaque appel IA de génération de CV enregistre son usage réel (point unique `_complete_with_model`)
- [ ] La consommation est rattachée au bon candidat (`user_id` du `User` authentifié)
- [ ] La consommation est rattachée au modèle réellement utilisé (`tier.model` + `tier.provider`)
- [ ] Input / output / total ne sont jamais double-comptés (§3, §4)
- [ ] Le dashboard affiche le total d'aujourd'hui et du mois en cours
- [ ] Le dashboard affiche les tokens par candidat, aujourd'hui et ce mois
- [ ] Le dashboard affiche les tokens par modèle, aujourd'hui et ce mois
- [ ] Les agrégations sont calculées par MongoDB (`$match` + `$group` + `$sum`)
- [ ] Les 3 endpoints sont protégés par `get_current_admin` (401 / 403 vérifiés par test)
- [ ] Le fuseau est cohérent (UTC de bout en bout)
- [ ] Une erreur de monitoring ne produit ni faux usage ni échec de génération
- [ ] Aucun historique n'est inventé
- [ ] Le design existant du dashboard est préservé (composants et classes réutilisés)
- [ ] Le flux de génération des CV fonctionne à l'identique
- [ ] Aucune fonctionnalité non demandée n'est ajoutée (ni coûts, ni quotas, ni alertes)
