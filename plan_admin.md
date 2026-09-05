# Plan — Rôle ADMIN et espace d'administration

Statut : **plan validé, implémentation à venir**
Date d'analyse : 2026-08-28

---

## 1. Architecture identifiée (existant)

| Élément | Réalité du projet |
|---|---|
| Backend | FastAPI, Python 3.9, routeurs dans `backend/app/api/routers/`, enregistrés dans `routers/__init__.py` puis `app/main.py` sous le préfixe `settings.API_PREFIX` (`/api`) |
| Base de données | **MongoDB via PyMongo synchrone** — pas d'ORM, pas d'Alembic (le dossier `migrations/` a été supprimé lors de la migration PostgreSQL → MongoDB) |
| Schéma / migrations | Schéma **implicite** (documents). Les seuls « DDL » sont les index créés par `_ensure_indexes()` dans `app/database/mongo.py` |
| Identifiants | Entiers auto-incrémentés via la collection `counters` (`app/models_mongo/counters.py::next_id`) — pas d'`ObjectId` pour `users`/`cvs` |
| Modèle User | `app/models_mongo/user.py` — Pydantic, champs `id, full_name, email, password_hash, is_active, created_at, updated_at`. Sérialisation manuelle `from_document()` / `to_document()` |
| Hachage | **bcrypt**, `app/core/security.py::hash_password` / `verify_password` |
| Authentification | JWT (PyJWT) signé `JWT_SECRET_KEY`, transporté dans un **cookie httpOnly** `tunwork_access_token`, replié sur l'en-tête `Authorization: Bearer` |
| Autorisation | **Aucun RBAC.** Une seule dépendance `get_current_user` (`app/api/deps.py`). Les contrôles sont des vérifications de **propriété** par route (`_get_owned_cv`) |
| Validation | Pydantic v2 dans `app/schemas/`. `UserRead` exclut délibérément `password_hash` |
| Erreurs | Handlers globaux dans `main.py` → format uniforme `{message, errors}` |
| Frontend | Next.js 14 App Router, TypeScript, **CSS Modules** (pas de Tailwind), primitives dans `components/ui/` |
| Garde frontend | `components/auth/ProtectedRoute.tsx` — **client uniquement**, aucun middleware serveur (choix documenté dans le composant) |
| Session frontend | `AuthContext` + `useAuth()`, client HTTP unique `services/apiClient.ts` (proxy `/api/*` same-origin) |
| Layout dashboard | `app/dashboard/(with-sidebar)/layout.tsx` + `components/dashboard/DashboardSidebar.tsx` |
| Tests backend | pytest + **mongomock** (base en mémoire), `tests/conftest.py` |
| Tests frontend | vitest + @testing-library |
| Vérifications | `npx tsc --noEmit`, `npm run lint` (next lint), `npm run test`, `npm run build`, `pytest` |

### Conséquences pour ce travail

1. **Il n'y a rien à étendre en matière de RBAC** — il faut l'introduire. On ajoute donc un champ `role` et **une seule** dépendance de garde, sans créer de système parallèle à `get_current_user`.
2. **Il n'y a pas de migration de schéma au sens SQL.** MongoDB étant sans schéma, ajouter `role` est rétrocompatible si et seulement si la lecture applique un défaut (`document.get("role", "USER")`). Aucun `ALTER TABLE`, aucune migration bloquante. Un backfill facultatif est fourni pour normaliser les documents existants.
3. La garde frontend restera **client-side** (cohérent avec `ProtectedRoute`), la sécurité réelle étant **backend** — conformément à l'exigence « pas uniquement une vérification côté frontend ».
4. `admin123` **satisfait** `validate_password_strength` (8 caractères, ≥1 lettre, ≥1 chiffre) : pas de conflit avec les règles existantes.

---

## 2. Modèle de rôles

Ajout d'un `RoleName` (`app/models_mongo/user.py`), volontairement minimal :

```python
USER_ROLE = "USER"
ADMIN_ROLE = "ADMIN"
```

- `User.role: str = USER_ROLE`
- `from_document()` : `role=document.get("role", USER_ROLE)` → **tout utilisateur existant est un `USER` sans écriture en base**
- `to_document()` : persiste `role`
- Propriété `User.is_admin` pour éviter la comparaison de chaînes dispersée dans le code

**Décision** : un champ scalaire plutôt qu'une collection `roles` dédiée. Le besoin exprimé est binaire (USER/ADMIN) ; une table de rôles + jointure serait de la sur-ingénierie dans une base document, et le champ reste extensible (ajout d'une valeur à l'énumération).

---

## 3. Fichiers à créer / modifier

### Backend — créer

| Fichier | Rôle |
|---|---|
| `app/services/admin_service.py` | `ensure_admin_user()` (seed idempotent) + `list_users()` (pagination et recherche **côté MongoDB**) |
| `app/schemas/admin.py` | `AdminUserListItem`, `PaginatedUsers`, `AdminProfileUpdate`, `ScrapingStatus` |
| `app/api/routers/admin.py` | Routeur `/api/admin/*` |
| `scripts/seed_admin.py` | Entrée CLI mince appelant `admin_service.ensure_admin_user()` |
| `tests/test_admin.py` | Couverture des 8 scénarios exigés |

### Backend — modifier

| Fichier | Modification |
|---|---|
| `app/models_mongo/user.py` | + `role`, constantes, `is_admin`, défaut à la lecture |
| `app/api/deps.py` | + `get_current_admin` (réutilise `get_current_user`, lève **403**) |
| `app/schemas/user.py` | + `role` dans `UserRead` (nécessaire à la garde frontend) |
| `app/api/routers/__init__.py` | + `admin_router` |
| `app/main.py` | + `include_router(admin_router, ...)` |
| `app/database/mongo.py` | + index `users.role` (la liste admin filtre/trie dessus) |
| `app/core/config.py` | + `ADMIN_EMAIL`, `ADMIN_PASSWORD` (surchargeables) |
| `.env.example`, `backend/.env.example` | + les deux variables, valeurs de développement demandées |

### Frontend — créer

| Fichier | Rôle |
|---|---|
| `components/auth/AdminRoute.tsx` | Garde client : session chargée + `role === "ADMIN"`, sinon redirection |
| `components/admin/AdminSidebar.tsx` (+ `.module.css`) | Navigation : Dashboard / Mon profil / Utilisateurs / Web Scraping |
| `app/admin/layout.tsx` | `AdminRoute` + shell latéral (calqué sur `dashboard/(with-sidebar)`) |
| `app/admin/layout.module.css` | Reprise de `dashboard/(with-sidebar)/layout.module.css` |
| `app/admin/page.tsx` | Dashboard admin |
| `app/admin/profile/page.tsx` | Consultation + modification du profil |
| `app/admin/users/page.tsx` | Liste paginée + recherche |
| `app/admin/scraping/page.tsx` | Monitoring (état « phase suivante ») |
| `services/admin.ts` | Appels `/admin/*` via `apiClient` |
| `types/admin.ts` | Types de la zone admin |

### Frontend — modifier

| Fichier | Modification |
|---|---|
| `types/index.ts` | + `role: UserRole` sur `User` |

---

## 4. Seed du premier administrateur

**Logique** (`admin_service.ensure_admin_user(db, email, password)`), idempotente par construction :

1. Recherche par email (normalisé minuscule, via `auth_service.get_user_by_email`).
2. **Absent** → création : `next_id(db, "users")`, `hash_password(password)`, `role="ADMIN"`, `is_active=True`.
3. **Présent, rôle ≠ ADMIN** → promotion `role="ADMIN"` + `updated_at`, **sans toucher au mot de passe existant**.
4. **Présent, déjà ADMIN** → aucune écriture.

Retourne `(user, created: bool)` pour que le script CLI affiche un message honnête et que les tests vérifient l'idempotence.

> **Point de sécurité** : le mot de passe n'est jamais réécrit sur un compte existant. Relancer le seed ne peut donc pas réinitialiser silencieusement le mot de passe d'un administrateur qui l'aurait changé.

**Configuration** (`config.py`, surchargeable par environnement) :

```
ADMIN_EMAIL=admin@gmail.com
ADMIN_PASSWORD=admin123
```

**Commande** :

```bash
cd backend
venv/Scripts/python.exe -m scripts.seed_admin
```

---

## 5. Sécurisation

`app/api/deps.py` :

```python
def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_admin:
        raise HTTPException(403, "Acces reserve aux administrateurs.")
    return current_user
```

- **401** si non authentifié (déjà produit par `get_current_user`)
- **403** si authentifié mais non-admin

Toutes les routes de `admin.py` déclarent `Depends(get_current_admin)`. Un utilisateur standard ne peut donc **jamais** atteindre le corps du handler.

---

## 6. Endpoints

| Méthode | Route | Description |
|---|---|---|
| `GET` | `/api/admin/users` | Liste paginée — `page`, `page_size` (max 100), `search` |
| `GET` | `/api/admin/profile` | Profil de l'admin connecté |
| `PATCH` | `/api/admin/profile` | Modification (`full_name`, `email`, changement de mot de passe optionnel) |
| `GET` | `/api/admin/scraping/status` | État du monitoring (phase suivante) |

**Pagination** — exécutée **par MongoDB**, jamais en mémoire :

```python
total = db.users.count_documents(query)
cursor = db.users.find(query).sort("created_at", -1).skip((page - 1) * page_size).limit(page_size)
```

**Recherche** : regex insensible à la casse sur `full_name` / `email`, avec `re.escape()` sur l'entrée pour qu'un utilisateur ne puisse pas injecter de motif coûteux.

**Modification du profil** :
- unicité de l'email revérifiée côté serveur (l'index unique reste le garde-fou)
- changement de mot de passe : exige le mot de passe actuel, valide le nouveau via `validate_password_strength` (réutilisation, pas de duplication), hache avec `hash_password`
- **la réponse est un `UserRead`** → `password_hash` structurellement absent

---

## 7. Monitoring du Web Scraping (préparation seulement)

**Aucun moteur de scraping n'est développé.** Seule l'architecture d'accueil est posée.

`GET /api/admin/scraping/status` renvoie un état explicitement non-configuré :

```json
{
  "configured": false,
  "status": "idle",
  "last_run_at": null,
  "next_run_at": null,
  "last_duration_seconds": null,
  "jobs_fetched": null,
  "new_jobs": null,
  "error_count": null,
  "sources": [],
  "recent_logs": []
}
```

Le schéma porte **tous** les champs demandés (statut, dates, durée, compteurs, sources, logs), à `null`/vide tant qu'aucune exécution réelle n'existe. L'interface affiche alors :

> « Le module de web scraping sera disponible dans une prochaine phase. »

**Aucune donnée fictive** n'est générée : `configured: false` est le drapeau qui distingue « pas encore branché » de « zéro offre récupérée », deux situations qu'un tableau de bord ne doit jamais confondre. Quand le moteur arrivera, il remplira ces champs sans changer le contrat d'API ni l'interface.

---

## 8. Interface

Réutilisation stricte de l'existant : `Button`, `Input`, `Select`, `FormField`, `Alert`, `Modal`, `Skeleton`, `Spinner`, `Tabs`, `Container`, `useToast`, `ApiError`.

- **Layout** : `AdminRoute` + barre latérale, calqué sur `dashboard/(with-sidebar)` (même CSS de shell, responsive < 900px → navigation empilée).
- **Dashboard** (`/admin`) : cartes de synthèse (nombre d'utilisateurs, nombre d'admins) + raccourcis. Uniquement des chiffres réellement calculés.
- **Utilisateurs** (`/admin/users`) : tableau (ID, nom, email, rôle, date de création, statut), pagination, recherche **debounced**, états `Skeleton` / vide / erreur.
- **Profil** (`/admin/profile`) : formulaire pré-rempli, validation client (miroir du backend, jamais la seule barrière), toasts succès/erreur, section changement de mot de passe séparée.
- **Scraping** (`/admin/scraping`) : grille des indicateurs en état « — », bandeau `Alert` annonçant la phase suivante.

Le tableau des utilisateurs sera encapsulé dans un conteneur `overflow-x: auto` pour rester lisible sur mobile.

---

## 9. Tests

`backend/tests/test_admin.py` (pytest + mongomock, fixtures existantes) :

| # | Scénario | Attendu |
|---|---|---|
| 1 | Seed crée le premier admin | utilisateur créé, `role=ADMIN`, `password_hash` bcrypt ≠ clair |
| 2 | Seed relancé | aucun doublon, `created=False`, même `id` |
| 2b | Seed sur compte existant non-admin | promotion en ADMIN, **mot de passe inchangé** |
| 3 | Authentification de l'admin | 200 + cookie de session |
| 4 | Utilisateur standard → routes admin | **403** sur `/admin/users`, `/admin/profile`, `/admin/scraping/status` |
| 4b | Anonyme → routes admin | **401** |
| 5 | Admin → `/admin` | 200 |
| 6 | Liste des utilisateurs | pagination correcte (`total`, `page`), recherche filtrante |
| 7 | Modification du profil admin | `full_name`/`email` mis à jour ; mot de passe changé → l'ancien ne fonctionne plus, le nouveau oui |
| 8 | Aucune donnée sensible | `password_hash` absent de **toutes** les réponses admin |

Frontend : `AdminRoute` (redirection d'un non-admin) si le coût reste proportionné, sinon couverture backend uniquement — les tests existants portent surtout sur l'éditeur de CV.

**Vérifications à exécuter** : `pytest`, `npx tsc --noEmit`, `npm run lint`, `npm run test`, `npm run build`.

---

## 10. Ordre d'implémentation

1. `role` sur le modèle + `UserRead` + index
2. `get_current_admin`
3. `admin_service` (seed + listing) et schémas
4. Routeur admin + enregistrement
5. Script de seed + variables d'environnement + documentation
6. Types et service frontend
7. `AdminRoute` + layout + sidebar
8. Pages : dashboard → profil → utilisateurs → scraping
9. Tests backend
10. Lint / typecheck / tests / build

---

## 11. Hors périmètre (assumé)

- **Aucun moteur de scraping** — uniquement la coque de monitoring (§7).
- **Aucune action destructive** sur les utilisateurs (ni suppression, ni désactivation, ni changement de rôle depuis l'interface) : la phase demandée est la **consultation**.
- **Pas de middleware Next.js** : la protection reste backend + garde client, conformément au choix d'architecture déjà documenté dans `ProtectedRoute`.
- Pas de refonte du système d'authentification existant.
