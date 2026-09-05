# QuickHire TtjoB — Documentation Globale Backend

> Fichier de référence pour l'intégration, la configuration et les modifications backend.
> Dernière mise à jour : 2026-06-07

---

## 📁 Structure du Projet

```
d:\QuickHire\TtjoB\kjob\
│
├── app.py                        # Dashboard Gradio (port 7861)
├── data/
│   └── jobs.db                   # Base de données SQLite (355+ offres)
│
├── backend/                      # API FastAPI (port 8000)
│   ├── run.py                    # Point d'entrée Uvicorn
│   ├── requirements.txt          # Dépendances Python backend
│   ├── .env                      # Variables d'environnement (SMTP, DB)
│   └── app/
│       ├── main.py               # Application FastAPI + middlewares
│       ├── api/
│       │   ├── dependencies.py   # Injection de dépendances (get_db)
│       │   └── routes/
│       │       ├── jobs.py       # Routes offres d'emploi
│       │       ├── scraping.py   # Routes scraping
│       │       ├── exports.py    # Routes export (CSV/JSON/Excel)
│       │       ├── email.py      # Route envoi email
│       │       └── import_route.py # Route import CSV/JSON
│       ├── core/
│       │   ├── config.py         # Configuration via pydantic-settings
│       │   └── logging.py        # Logging centralisé
│       ├── database/
│       │   ├── connection.py     # Connexion SQLAlchemy → jobs.db
│       │   └── models.py         # Modèle ORM Job
│       ├── schemas/
│       │   ├── job.py            # Schémas Pydantic (JobResponse, etc.)
│       │   └── scraping.py       # Schémas scraping/email
│       ├── services/
│       │   ├── scraper_service.py  # Service singleton scraping (threading)
│       │   └── mailer_service.py   # Service envoi email
│       └── exceptions/
│           └── handlers.py       # Gestionnaires d'erreurs HTTP/500
│
├── frontend/                     # Interface React/Vite (port 3000)
│   ├── vite.config.js            # Config Vite + proxy → port 8000
│   ├── package.json
│   └── src/
│       ├── api/                  # Appels API axios
│       ├── pages/                # Pages React
│       ├── components/           # Composants réutilisables
│       └── hooks/                # Hooks custom (useJobs, useMetadata)
│
└── scraper/                      # Module scraping partagé
    ├── core.py                   # Scraper Keejob
    ├── tunisietravail_core.py    # Scraper TunisieTravail
    ├── database.py               # save_jobs(), load_all_jobs_dict()
    └── mailer.py                 # Envoi emails HTML
```

---

## ⚙️ Installation

### 1. Prérequis
- Python 3.10+ (vérifié avec 3.12)
- Node.js 18+ et npm
- SQLite (intégré dans Python)

### 2. Installation Backend

```powershell
# Depuis la racine du projet
cd d:\QuickHire\TtjoB\kjob\backend

# Installer les dépendances Python
pip install -r requirements.txt
```

**Dépendances Python (`requirements.txt`) :**

| Package | Version | Rôle |
|---------|---------|------|
| `fastapi` | ≥0.110.0 | Framework API REST |
| `uvicorn[standard]` | ≥0.28.0 | Serveur ASGI |
| `pydantic[email]` | ≥2.6.0 | Validation des données |
| `pydantic-settings` | ≥2.2.0 | Configuration via .env |
| `sqlalchemy` | ≥2.0.25 | ORM base de données |
| `pandas` | ≥2.1.0 | Manipulation de données/export |
| `openpyxl` | ≥3.1.0 | Export Excel |
| `requests` | ≥2.31.0 | Requêtes HTTP (scraping) |
| `beautifulsoup4` | ≥4.12.0 | Parsing HTML (scraping) |
| `lxml` | ≥4.9.0 | Parser XML/HTML |
| `python-multipart` | ≥0.0.9 | Upload de fichiers |

### 3. Configuration Backend (.env)

Créer/modifier `backend/.env` :

```env
DATABASE_URL=sqlite:///../data/jobs.db
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=votre@email.com
SMTP_PASSWORD=votre_mot_de_passe_app
RECIPIENTS=email1@gmail.com,email2@gmail.com
```

> ⚠️ **Important** : Utiliser un "App Password" Gmail (pas le mot de passe principal).
> Activer l'authentification à 2 facteurs puis générer un mot de passe d'application dans les paramètres Google.

### 4. Installation Frontend

```powershell
cd d:\QuickHire\TtjoB\kjob\frontend
npm install
```

---

## 🚀 Lancement

### Méthode recommandée — depuis la racine du projet

#### Backend (API FastAPI)
```powershell
cd d:\QuickHire\TtjoB\kjob
python -u -c "import sys; sys.path.insert(0,'backend'); import uvicorn; uvicorn.run('app.main:app', host='0.0.0.0', port=8000, reload=False)"
```

#### Frontend (React/Vite)
```powershell
cd d:\QuickHire\TtjoB\kjob
npm run dev --prefix frontend
```

#### Dashboard Gradio (optionnel)
```powershell
cd d:\QuickHire\TtjoB\kjob
python app.py
```

### URLs

| Service | URL |
|---------|-----|
| 🎨 Frontend | http://localhost:3000 |
| ⚙️ Backend API | http://localhost:8000 |
| 📚 API Docs (Swagger) | http://localhost:8000/docs |
| 📊 Dashboard Gradio | http://127.0.0.1:7861 |

> ⚠️ **Note Windows** : Si erreur `WinError 10013` (port déjà utilisé), trouver et tuer le processus :
> ```powershell
> netstat -ano | findstr ":8000"
> taskkill /PID <PID> /F
> ```

---

## 🔌 Architecture d'intégration Backend ↔ Frontend

```
Frontend (React :3000)
        │
        │  HTTP /api/*  (proxy Vite)
        ▼
Backend FastAPI (:8000)
        │
        ├── SQLAlchemy ORM
        │        │
        │        ▼
        │   SQLite jobs.db  (data/jobs.db)
        │
        ├── ScraperService (singleton threading)
        │        │
        │        ▼
        │   scraper/ module
        │   (KeejobScraper, TunisieTravailScraper)
        │
        └── MailerService
                 │
                 ▼
           SMTP Gmail (scraper/mailer.py)
```

**Proxy Vite** (`frontend/vite.config.js`) :
```js
proxy: {
  '/api': {
    target: 'http://localhost:8000',
    changeOrigin: true,
    secure: false,
  }
}
```

**CORS** autorisé dans `backend/app/main.py` pour :
- `http://localhost:5173`
- `http://127.0.0.1:5173`
- `http://localhost:3000`

---

## 📡 API Endpoints

### Jobs — `/api/jobs`

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `GET` | `/api/jobs` | Liste des offres (paginée, filtrable) |
| `GET` | `/api/jobs/{job_id}` | Détail d'une offre |
| `GET` | `/api/jobs/metadata` | Sources, types contrats, villes, secteurs |

**Paramètres de filtrage (`GET /api/jobs`) :**

| Paramètre | Type | Défaut | Description |
|-----------|------|--------|-------------|
| `search` | string | - | Recherche titre/entreprise/description |
| `source` | string | - | Filtre par source (Keejob, TunisieTravail) |
| `contract_type` | string | - | Type de contrat (CDI, CDD, STAGE...) |
| `location` | string | - | Ville/région |
| `industry` | string | - | Secteur d'activité |
| `page` | int | 1 | Page (≥1) |
| `per_page` | int | 50 | Résultats par page (1–5000) |

### Scraping — `/api/scraping`

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `POST` | `/api/scraping/start` | Lancer le scraping |
| `POST` | `/api/scraping/stop` | Arrêter le scraping |
| `GET` | `/api/scraping/status` | Statut + logs en temps réel |
| `GET` | `/api/scraping/logs` | Logs uniquement |

**Body `POST /api/scraping/start` :**
```json
{
  "source": "Les deux",
  "date_filter": "07/06/2026",
  "pages": 3,
  "mode": "Complet (Détails)",
  "delay": 0.5
}
```

### Export — `/api/exports`

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `GET` | `/api/exports/csv` | Télécharger CSV |
| `GET` | `/api/exports/json` | Télécharger JSON |
| `GET` | `/api/exports/excel` | Télécharger Excel (.xlsx) |

### Import — `/api/import`

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `POST` | `/api/import/upload` | Importer CSV ou JSON |

### Email — `/api/email`

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `POST` | `/api/email/send-it-jobs` | Envoyer alerte email offres IT |

---

## 🗄️ Base de Données

**Chemin** : `d:\QuickHire\TtjoB\kjob\data\jobs.db`
**Type** : SQLite
**Table principale** : `job`

**Schéma de la table `job` :**

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | TEXT (PK) | Identifiant unique |
| `title` | TEXT | Titre du poste |
| `company` | TEXT | Nom de l'entreprise |
| `location` | TEXT | Ville/région |
| `date` | TEXT | Date de publication |
| `contract_type` | TEXT | CDI, CDD, STAGE, SIVP... |
| `salary` | TEXT | Salaire (si précisé) |
| `industry` | TEXT | Secteur d'activité |
| `experience` | TEXT | Années d'expérience requises |
| `education_level` | TEXT | Niveau d'études requis |
| `reference` | TEXT | Référence de l'offre |
| `availability` | TEXT | Disponibilité requise |
| `description_full` | TEXT | Description complète |
| `url` | TEXT | Lien vers l'offre |
| `source` | TEXT | Keejob ou TunisieTravail |
| `scraped_at` | TEXT | Date/heure de scraping |

---

## 🔧 Modifications Apportées (Bug Fixes)

### ✅ Fix 1 — Limite `per_page` trop restrictive (Erreur 500/422)

**Fichier modifié** : `backend/app/api/routes/jobs.py` — ligne 20

**Problème** : La page `AnalyticsPage` du frontend demandait `per_page=5000`
pour charger toutes les offres pour les statistiques, mais l'API refusait
toute valeur > 100 avec une erreur **422 Unprocessable Entity**,
qui s'affichait comme "Erreur serveur (500)" dans le frontend.

**Avant** :
```python
per_page: int = Query(default=50, ge=1, le=100),
```

**Après** :
```python
per_page: int = Query(default=50, ge=1, le=5000),
```

**Impact** : La page Analytiques charge maintenant correctement toutes les
offres pour les graphiques (sources, contrats, villes, secteurs).

---

## 🔒 Sécurité et Bonnes Pratiques

- **Ne jamais committer `.env`** dans Git — contient les credentials SMTP
- La connexion SQLite utilise `check_same_thread=False` pour compatibilité FastAPI/threading
- Le `ScraperService` est un **singleton thread-safe** avec verrous (`threading.Lock`)
- Les erreurs non gérées sont capturées par `general_exception_handler` → retourne 500 JSON propre
- CORS configuré explicitement pour les domaines frontend autorisés

---

## 🐛 Dépannage

### Erreur `WinError 10013` — Port déjà utilisé
```powershell
# Trouver le PID
netstat -ano | findstr ":8000"
# Tuer le processus
taskkill /PID <PID> /F
```

### Erreur `ModuleNotFoundError: No module named 'app'`
→ Lancer le backend **depuis la racine du projet**, pas depuis le dossier `backend/` :
```powershell
cd d:\QuickHire\TtjoB\kjob
python -u -c "import sys; sys.path.insert(0,'backend'); import uvicorn; uvicorn.run('app.main:app', host='0.0.0.0', port=8000, reload=False)"
```

### Erreur 500 sur la page Analytiques
→ Vérifier que le fix `per_page le=5000` est bien appliqué dans `jobs.py`

### La base de données est vide
→ Lancer un scraping depuis le frontend : onglet **Scraping** → choisir source → Démarrer

---

## 📋 Checklist d'intégration

- [x] Backend FastAPI démarré sur port 8000
- [x] Frontend React démarré sur port 3000
- [x] Proxy Vite configuré `/api` → `http://localhost:8000`
- [x] CORS autorisé pour `http://localhost:3000`
- [x] Base de données `data/jobs.db` présente et accessible
- [x] Variables SMTP configurées dans `backend/.env`
- [x] Fix `per_page` appliqué (limite 5000 au lieu de 100)
- [x] Module `scraper/` accessible depuis `backend/` via `sys.path`
