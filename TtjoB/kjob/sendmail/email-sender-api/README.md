# 📧 API Email Sender - FastAPI

API professionnelle pour envoyer des emails via Gmail SMTP, construite avec **FastAPI**.

## ✨ Fonctionnalités

- ✅ **Envoi d'emails simples** - Texte brut ou HTML
- ✅ **Envoi avec pièces jointes** - Joindre des fichiers aux emails  
- ✅ **Health check** - Vérifier l'état de l'API
- ✅ **Documentation auto** - Swagger UI et ReDoc inclus
- ✅ **Validation des données** - Pydantic pour la validation
- ✅ **Gestion d'erreurs** - Réponses d'erreur détaillées

## 🚀 Installation & Démarrage

### 1. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 2. Démarrer le serveur

```bash
python main.py
```

Le serveur démarre sur `http://localhost:8000`

### 3. Accéder à la documentation

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 📡 Endpoints API

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/` | Page d'accueil |
| GET | `/health` | Vérifier l'état de l'API |
| POST | `/send-email` | Envoyer un email simple (JSON) |
| POST | `/send-email-html` | Envoyer un email HTML (JSON) |
| POST | `/send-email-with-attachments` | Envoyer avec pièces jointes (multipart) |
| POST | `/send-to-yourself` | S'envoyer un email à soi-même |

## 📨 Exemples d'utilisation

### Envoyer un email simple (cURL)

```bash
curl -X POST "http://localhost:8000/send-email" \
  -H "Content-Type: application/json" \
  -d '{
    "to_email": "destinataire@example.com",
    "subject": "Mon sujet",
    "body": "Contenu de mon email",
    "is_html": false
  }'
```

### Envoyer un email HTML (cURL)

```bash
curl -X POST "http://localhost:8000/send-email-html" \
  -H "Content-Type: application/json" \
  -d '{
    "to_email": "destinataire@example.com",
    "subject": "Email stylisé",
    "body": "<h1>Bonjour!</h1><p>Ceci est un <b>email HTML</b>.</p>",
    "is_html": true
  }'
```

### Envoyer avec pièces jointes (cURL)

```bash
curl -X POST "http://localhost:8000/send-email-with-attachments" \
  -F "to_email=destinataire@example.com" \
  -F "subject=Email avec pièce jointe" \
  -F "body=Voici le fichier demandé" \
  -F "files=@/chemin/vers/fichier.pdf"
```

### S'envoyer un email à soi-même

```bash
curl -X POST "http://localhost:8000/send-to-yourself" \
  -F "subject=Test" \
  -F "body=Ceci est un test" \
  -F "is_html=false"
```

### Utiliser avec Python (requests)

```python
import requests

response = requests.post(
    "http://localhost:8000/send-email",
    json={
        "to_email": "destinataire@example.com",
        "subject": "Test API",
        "body": "Bonjour depuis Python!",
        "is_html": False
    }
)

print(response.json())
```

## 🧪 Tests

Un script de test est inclus pour vérifier le fonctionnement:

```bash
python test_api.py
```

## 📁 Structure du projet

```
email-sender-api/
├── main.py                 # Application FastAPI principale
├── config.py               # Configuration SMTP
├── schemas.py              # Schémas Pydantic
├── email_service.py        # Logique d'envoi d'emails
├── test_api.py             # Script de test
├── requirements.txt        # Dépendances Python
└── README.md               # Documentation
```

## ⚙️ Configuration

Les paramètres SMTP sont configurés dans `config.py`:

| Variable | Valeur | Description |
|----------|--------|-------------|
| SMTP_HOST | smtp.gmail.com | Serveur SMTP Gmail |
| SMTP_PORT | 587 | Port TLS |
| SMTP_USER | ayied.ayied2003@gmail.com | Votre email Gmail |
| SMTP_PASSWORD | ybetmtdpibxecpca | Mot de passe d'application |

## 🔒 Sécurité

- Utilisez toujours un **mot de passe d'application** Gmail (pas votre mot de passe principal)
- Activez l'authentification à 2 facteurs sur votre compte Gmail
- En production, stockez les credentials dans des variables d'environnement

## 📝 License

Projet libre d'utilisation.
