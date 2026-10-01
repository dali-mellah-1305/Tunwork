# Connexion Google et GitHub — TunWork

## Architecture et comptes

Next.js 14 appelle FastAPI via son proxy `/api`. MongoDB/PyMongo conserve les
utilisateurs ; le cookie JWT HttpOnly existant reste l'unique session applicative.
Les secrets OAuth sont exclusivement dans l'environnement backend.

`users.profile_type` vaut `professional` ou `student`, indépendamment de `role`
(`USER`/`ADMIN`). Les comptes historiques sans ce champ restent professionnels.
Les inscriptions classiques permettent désormais de choisir le profil étudiant.
Ne pas convertir tous les comptes existants en étudiants : corriger seulement
les profils concernés en base après vérification métier.

`users.oauth_accounts[]` contient l'identité `provider:providerAccountId`, le
fournisseur, son identifiant, les dates, et pour GitHub le login et l'URL de profil.
L'index multikey unique `oauth_accounts.identity` interdit qu'une identité soit
rattachée à deux utilisateurs. Une création ou une liaison est une écriture
atomique sur `users`, sans transaction multi-collection ni replica set imposé.
L'index email unique existant reste actif. Les prénom, nom et avatar fournis sont
conservés pour les nouveaux utilisateurs. Aucun access/refresh token fournisseur
n'est enregistré. Un compte créé via OAuth n'a pas de mot de passe utilisable ;
il peut en définir un via la réinitialisation avec preuve email.

Un email identique ne provoque **jamais une fusion automatique**. Le candidat
confirme le rattachement avec le mot de passe TunWork ou une session du compte
existant. Le profil existant est conservé. GitHub refuse côté serveur les comptes
professionnels et administrateurs, même si le navigateur prétend être étudiant.
Pour une nouvelle inscription, le choix étudiant est une déclaration de profil,
enregistrée côté serveur au début du flux ; ce n'est pas une vérification de scolarité.

## Configuration locale

Depuis `backend`, installer `pip install -r requirements.txt`, puis renseigner
les variables dans l'environnement (ou votre `.env` local). Aucun vrai secret
n'a été ajouté par cette implémentation.

```dotenv
OAUTH_APP_URL=http://localhost:3000
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_CALLBACK_URL=http://localhost:3000/api/auth/oauth/google/callback
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=
GITHUB_CALLBACK_URL=http://localhost:3000/api/auth/oauth/github/callback
AUTH_COOKIE_SECURE=false
AUTH_COOKIE_SAMESITE=lax
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM=
SMTP_STARTTLS=true
```

Utiliser **localhost:3000** dans le navigateur, pas `127.0.0.1:3000` : l'origine,
les cookies et les callbacks doivent correspondre. Le backend peut rester sur
`127.0.0.1:8000` derrière `frontend/next.config.mjs` (`API_URL`). Ne pas enregistrer
un callback direct vers le port 8000 : les cookies doivent revenir sur le proxy.

### Google Cloud Console

1. Créer/sélectionner un projet puis configurer Google Auth Platform (branding,
   audience/écran de consentement, emails de support).
2. Créer un client OAuth de type **Application Web**.
3. URI de redirection autorisée exacte :
   `http://localhost:3000/api/auth/oauth/google/callback`.
4. Origine JavaScript autorisée si demandée : `http://localhost:3000`.
5. Ajouter les comptes de test si l'application est en mode test. Copier le
   client ID et le secret dans les variables backend. Les scopes utilisés sont
   `openid email profile`, sans accès Drive, Gmail ni autres données.

### GitHub Developer Settings

1. Settings → Developer settings → OAuth Apps → New OAuth App.
2. Homepage URL : `http://localhost:3000`.
3. Authorization callback URL exacte :
   `http://localhost:3000/api/auth/oauth/github/callback`.
4. Générer un client secret et renseigner les variables backend.
5. Scopes demandés : `read:user user:email`, sans accès aux dépôts.

Les boutons restent désactivés tant que leur configuration n'est pas disponible.
Redémarrer le backend après modification des variables.

## Production (domaine pas encore choisi)

Créer de préférence des clients OAuth distincts pour la production. Une fois
le domaine connu, définir `OAUTH_APP_URL=https://VOTRE_DOMAINE`, puis enregistrer
exactement les deux callbacks :

- `https://VOTRE_DOMAINE/api/auth/oauth/google/callback`
- `https://VOTRE_DOMAINE/api/auth/oauth/github/callback`

Ce sont des modèles d'adresses, pas un domaine déjà configuré. Utiliser HTTPS,
`ENVIRONMENT=production`, `AUTH_COOKIE_SECURE=true`, `AUTH_COOKIE_SAMESITE=lax`,
un `JWT_SECRET_KEY` aléatoire stable et SMTP avec STARTTLS. Garder le proxy `/api`
sur la même origine et masquer les paramètres `code`/`state` des callbacks dans
les journaux du reverse proxy. Ne pas exposer MongoDB ni les secrets au frontend.

## Vérification email et réinitialisation

L'adresse GitHub privée est recherchée dans `/user/emails` ; seules les adresses
vérifiées sont acceptées. Si aucune n'est disponible, `/oauth/complete` demande
une adresse et un code envoyé par SMTP. Aucun faux email ou compte incomplet
n'est créé. Même traitement pour un email Google absent/non vérifié.

L'ancienne réinitialisation par simple connaissance de l'email a été fermée :
elle aurait permis de prendre le contrôle des comptes OAuth. Elle exige maintenant
un code email. Sans SMTP, ces opérations affichent une erreur de configuration,
sans contourner la preuve d'identité. Codes expirant après 10 minutes, à usage
unique, avec 5 essais maximum et un envoi/minute/adresse/navigateur. Seuls les
HMAC des codes sont stockés ; aucun code n'est renvoyé par l'API ou journalisé.

## Routes

| Méthode | Route | Fonction |
|---|---|---|
| GET | `/api/auth/oauth/providers` | Fournisseurs configurés (aucun secret) |
| POST | `/api/auth/oauth/{google\|github}/start` | Choix de profil, state serveur, PKCE S256 |
| GET | `/api/auth/oauth/{google\|github}/callback` | State navigateur à usage unique, échange du code |
| GET | `/api/auth/oauth/pending` | Profil à compléter/rattachement à confirmer |
| POST | `/api/auth/oauth/email/request` | Envoi du code de vérification |
| POST | `/api/auth/oauth/email/confirm` | Validation de l'adresse |
| POST | `/api/auth/oauth/complete` | Création/liaison explicite et session JWT |
| POST | `/api/auth/forgot-password/request` | Demande de code de réinitialisation |
| POST | `/api/auth/forgot-password` | Nouveau mot de passe avec `verification_code` |

Les mutations OAuth/email exigent l'en-tête `Origin` correspondant à
`OAUTH_APP_URL`. Le navigateur le fournit automatiquement. Les retours ne peuvent
viser que le dashboard/admin ou les parcours de paiement explicitement autorisés.

## Migration et validation

Migration additive exécutée automatiquement au démarrage : index unique sparse
sur les identités embarquées, collections temporaires `oauth_flows` et
`email_challenges` avec index TTL. Aucun backfill destructeur. Pour l'exécuter
explicitement depuis `backend` : `python scripts/migrate_oauth.py`.

Tests : `python -m pytest tests/test_oauth.py tests/test_oauth_providers.py tests/test_email_verification.py tests/test_auth.py tests/test_signup_guard.py -q`.
Frontend : `npx vitest run components/auth/OAuthButtons.test.tsx app/oauth/complete/page.test.tsx app/login/billing.test.tsx`,
`npx tsc --noEmit`, `npm run build`.
Les tests simulent les fournisseurs et SMTP, vérifient de vraies signatures RSA
Google, et n'effectuent aucune connexion à un compte réel. Après configuration,
faire un test réel Google et GitHub avec un compte de test de chaque fournisseur.

Validation effectuée : 72 tests backend et 7 tests frontend réussis ; typecheck
TypeScript et build de production réussis. Build isolé via
`NEXT_DIST_DIR=.next-oauth-check` pour conserver le cache du serveur de développement.
Le build signale un avertissement préexistant sur les métriques de la police Newsreader.
`npm run lint` a été tenté : le dépôt n'a pas de configuration ESLint et Next.js
propose son assistant de configuration ; le lint n'est donc pas validé.

## Fichiers de cette fonctionnalité

Créés :

- `backend/app/api/routers/oauth.py` : routes et cookies temporaires.
- `backend/app/services/oauth_service.py` : fournisseurs, PKCE, validation et comptes.
- `backend/app/services/email_verification.py` : codes SMTP à usage unique.
- `backend/app/database/oauth_migration.py`, `backend/scripts/migrate_oauth.py` : index.
- `backend/tests/test_oauth.py`, `test_oauth_providers.py`, `test_email_verification.py`.
- `frontend/components/auth/OAuthButtons.tsx`, `.module.css`, `.test.tsx`.
- `frontend/app/oauth/complete/page.tsx`, `page.test.tsx`.
- Ce guide `OAUTH_SETUP.md`.

Modifiés :

- Backend : `.env.example`, `requirements.txt`, `app/core/config.py`,
  `app/models_mongo/user.py`, `app/schemas/user.py`, `app/schemas/auth.py`,
  `app/services/auth_service.py`, `app/api/routers/auth.py`,
  `app/api/routers/__init__.py`, `app/main.py`, `app/database/mongo.py`, `tests/test_auth.py`.
- Frontend : pages `login`, `register`, `forgot-password`, `services/auth.ts`,
  `types/index.ts`, `app/login/billing.test.tsx`, `next.config.mjs`.
- `.gitignore` : cache de build de vérification ignoré.

Références officielles : [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect),
[GitHub OAuth Apps et PKCE](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps).
