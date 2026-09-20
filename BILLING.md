# Abonnements et paiements Flouci

## Architecture auditée et choix

Frontend Next.js 14 App Router, React 18, TypeScript, CSS Modules et composants UI existants. Les appels passent par `services/apiClient.ts` et le proxy `/api`. AuthContext utilise un JWT en cookie httpOnly ; les rôles sont USER et ADMIN. Les tableaux de bord disposaient déjà de sidebars et de routes protégées côté interface.

Backend FastAPI, Python 3.9 dans le venv local, Pydantic, PyMongo synchrone. MongoDB est standalone dans docker-compose ; aucune transaction multi-document n'est disponible. Les contrôles effectifs d'accès réutilisent `get_current_user` et `get_current_admin`. Les collections existantes (users, cvs, versions, usages IA, scraping…) et les modifications locales de l'éditeur CV ont été conservées.

Le tarif de la page d'accueil était une liste statique en euros, sans commande ni abonnement. Il est remplacé par le catalogue backend en TND. Aucun nouveau framework ou système de design.

Séparation : `FlouciPaymentProvider` implémente le protocole `PaymentProvider`, `payment_service` orchestre les paiements, `billing_catalog_service` calcule les prix et gère les packs/promotions, `subscription_service` expose les droits actifs. Un autre fournisseur peut implémenter le même protocole sans modifier les écrans ou les règles de prix.

## Modèle et atomicité

- `billing_plans` : UUID, slug unique, nom, description, prix entier en millimes TND, durée en jours, fonctionnalités, statut, ordre, badge, remise, dates. Suppression = archivage ; l'historique ne dépend pas des données actuelles du pack.
- `billing_promotions` : code unique normalisé, pourcentage ou montant fixe en millimes, dates UTC, restrictions de packs, limite facultative. Code et plafond immuables après création pour éviter une modification concurrente du sens des réservations. Les autres paramètres restent modifiables.
- `billing_payments` : UUID/référence interne, utilisateur, pack et conditions figées, montant initial/remise/final, code promo, identifiant Flouci unique, clé d'idempotence par utilisateur, dates, événements et abonnement embarqué. Aucun PAN, CVV, secret fournisseur ni réponse brute contenant des coordonnées du payeur.
- `billing_rate_limits` : compteurs atomiques partagés entre workers, supprimés par index TTL.
- `billing_audit` : changements administratifs de catalogue, acteur, date et valeurs.

L'abonnement est **embarqué dans la transaction**. Le passage à PAID et l'écriture de l'abonnement sont une seule mise à jour atomique conditionnée par `open=true`. Une répétition ne recrée ni ne prolonge les droits. Les index uniques interdisent deux paiements ouverts par utilisateur et deux rattachements du même identifiant Flouci.

États : CREATING, PENDING, REVIEW, PAID, FAILED, CANCELLED ; REFUNDED est réservé à une extension future. Les abonnements ont un statut active, expired ou cancelled. L'expiration est évaluée à chaque lecture ; aucune tâche cron n'est nécessaire pour retirer les droits expirés.

Un achat confirmé remplace le pack actuel pour une nouvelle durée fixe à partir de la confirmation ; aucun cumul des jours restants, prorata ou prélèvement automatique. Cette politique est indiquée avant paiement. La transaction précédente demeure dans l'historique ; son abonnement n'est plus celui retourné comme actuel.

Pour les promotions plafonnées, une réservation atomique vérifie la capacité avant l'appel au fournisseur. Les paiements inconnus/pending conservent leur place ; un refus ou une expiration confirmés la libèrent. Une tâche répare une libération interrompue. Le plafond est borné à 10 000 pour garder le document de réservation borné. Les codes sans plafond utilisent l'historique des transactions pour le décompte des achats confirmés.

## Parcours

1. L'accueil charge les packs actifs depuis l'API.
2. Le lien d'achat mène à la révision du pack. Sans session, il passe par login avec `next` limité aux deux routes de paiement internes ; l'inscription conserve aussi ce paramètre.
3. L'acheteur peut saisir un code. Le serveur recharge le pack, valide le code et calcule remise puis total. La remise du code suit celle du pack, avec arrondi entier inférieur ; total strictement positif.
4. La validation crée une tentative durable avant l'appel Flouci. Le frontend ne transmet ni prix, ni remise, ni statut : seulement pack, code et clé d'idempotence.
5. Le serveur demande une page Flouci hébergée ; le navigateur suit l'URL HTTPS validée.
6. Retour navigateur et notification déclenchent la vérification serveur. Le paramètre de retour `result` ne constitue jamais une preuve.
7. Statut SUCCESS, montant et référence concordants activent atomiquement l'abonnement.
8. La sidebar affiche Free ou le nom du pack réellement actif. La page abonnement présente les paiements et permet de reprendre/vérifier une tentative.

Les prix sont figés lors du checkout, pas lors de la consultation initiale du tarif. Flouci affiche le montant définitif avant que l'utilisateur paie.

## Contrat Flouci vérifié le 12 septembre 2026

[Création officielle](https://docs.flouci.com/api-reference/generate-transaction) : API v2, montant en millimes, référence interne, liens de retour et URL webhook. La réponse de création contient le lien et l'identifiant du paiement. L'adaptateur valide cette enveloppe et la destination de redirection.

[Authentification officielle](https://docs.flouci.com/getting-started/requests) : clés publique et privée dans un en-tête Bearer, communications HTTPS.

[Vérification officielle](https://docs.flouci.com/api-reference/verify-transaction) : contrôle de l'indicateur success avant de lire SUCCESS/PENDING/EXPIRED/FAILURE. Le service contrôle aussi montant et developer_tracking_id. La vérification est limitée à une fois par transaction toutes les 30 secondes, avec verrou partagé en MongoDB.

[Environnement de test officiel](https://docs.flouci.com/essentials/testing) : utiliser les clés de TEST APP ; pas d'URL sandbox inventée. Les informations de vérification de test sont conservées 20 minutes. Les tests wallet ne sont pas proposés dans cet environnement ; suivre les cas carte du fournisseur.

Les pages consultées ne décrivent pas de signature de webhook utilisable. Aucune signature fictive n'a été ajoutée. L'URL de callback comporte un jeton opaque dont seul le hash est conservé ; ce jeton est une protection anti-spam, **pas une preuve de paiement**. Le handler accepte GET/POST et ignore le corps reçu ; l'API de vérification authentifiée fait autorité. Confirmer avec Flouci la livraison et la politique de retry de la notification pour le compte marchand. Le rapprochement planifié couvre les notifications manquées.

Les liens initiaux enterprise et conversation ChatGPT fournis étaient inaccessibles lors de la consultation. Aucun contrat technique n'en a été déduit.

## API ajoutée

Préfixe existant `/api` :

| Méthode | Route | Accès |
| --- | --- | --- |
| GET | /billing/plans | Public |
| GET | /billing/subscription | Utilisateur |
| POST | /billing/quote | Utilisateur + CSRF |
| POST | /billing/checkout | Utilisateur + CSRF |
| GET | /billing/transactions?page=1 | Historique propre, 20/page |
| GET | /billing/transactions/{uuid} | Propriétaire |
| POST | /billing/transactions/{uuid}/verify | Propriétaire + CSRF |
| GET/POST | /billing/callback/{uuid}/{token} | Notification non fiable, vérification serveur |
| GET/POST | /admin/billing/plans | ADMIN |
| PUT/DELETE | /admin/billing/plans/{uuid} | ADMIN ; DELETE archive |
| GET/POST | /admin/billing/promotions | ADMIN ; liste 50/page |
| PUT | /admin/billing/promotions/{uuid} | ADMIN |
| POST | /admin/billing/promotions/generate-code | ADMIN |
| GET | /admin/billing/transactions?page=1 | ADMIN, 20/page |
| POST | /admin/billing/transactions/{uuid}/recover | ADMIN ; rattachement vérifié |

Tous les writes administratifs exigent la protection CSRF. Aucun endpoint ne permet de choisir PAID ou de s'attribuer un abonnement.

## Installation et exploitation

Depuis `backend/`, avec le venv existant :

```powershell
.\venv\Scripts\python.exe -m scripts.migrate_billing
.\venv\Scripts\python.exe -m scripts.reconcile_payments
```

La migration est rejouable : index et insertion des seuls packs manquants. Free est actif ; Pro, Business et Business Plus sont des **brouillons inactifs**, au prix technique de 1 TND, à remplacer avant publication. Aucun tarif commercial ou prestation inexistante n'est publié automatiquement. Ne pas supprimer les collections ou index de paiements lors d'un rollback applicatif.

Planifier `scripts.reconcile_payments` chaque minute avec le planificateur de l'environnement, même répertoire de travail et mêmes variables que l'API. Le traitement est séquentiel, par lots de 50 ; les erreurs sont temporisées 10 minutes. Surveiller les paiements REVIEW et les retards de rapprochement. Dimensionner cadence/volume avec les limites accordées par Flouci.

Variables documentées dans `.env.example` et `backend/.env.example` :

| Variable | Valeur à fournir |
| --- | --- |
| FLOUCI_PUBLIC_KEY | Clé publique TEST APP ou production |
| FLOUCI_PRIVATE_KEY | Clé privée correspondante, backend uniquement |
| FLOUCI_ACCEPT_CARD | true/false selon activation du compte |
| BILLING_PUBLIC_URL | Origine publique de l'interface, sans chemin |
| BILLING_API_PUBLIC_URL | Origine publique qui expose /api/billing/callback/* |

En production : HTTPS pour les deux URL, `AUTH_COOKIE_SECURE=true`, JWT secret robuste et `CORS_ORIGINS` explicites. L'adaptateur refuse une configuration de paiement non sécurisée. Aucune variable de clé ne doit avoir un préfixe NEXT_PUBLIC_.

Le serveur ne doit pas journaliser les en-têtes Authorization. Le filtre applicatif masque automatiquement les jetons de callback dans les logs applicatifs et Uvicorn. Masquer aussi ce segment dans les access logs du reverse proxy ; ne pas envoyer les URL de callback vers des services d'analyse. Ajouter une limitation IP au reverse proxy : la limite publique applicative utilise l'adresse du pair observée, sans faire confiance à X-Forwarded-For fourni par un client, et peut donc agréger plusieurs utilisateurs derrière le proxy Next.js.

Les mutations du catalogue sont auditées dans une collection séparée : MongoDB standalone ne garantit pas l'atomicité entre ce journal et le catalogue. Les transitions critiques de paiement et d'abonnement, elles, sont atomiques dans le même document.

### Réponse de création perdue

Un timeout ne permet pas de savoir si Flouci a créé la page. La tentative passe en REVIEW et reste ouverte ; aucune nouvelle création automatique n'est tentée. Un processus arrêté en CREATING est détecté par le rapprochement après deux minutes.

Retrouver la référence dans le portail marchand ou auprès du support Flouci, puis saisir l'identifiant Flouci dans Administration → Transactions. Le serveur vérifie montant et référence avant rattachement et activation. Si aucun identifiant n'est récupérable, la tentative reste bloquée pour revue opérateur ; aucune annulation automatique fondée sur le seul temps écoulé. Ce choix évite un second débit lorsque le premier paiement reste possible.

## Sécurité et compatibilité

Entrées Pydantic avec champs supplémentaires interdits, montants entiers, UUID, limites de taille, dates avec fuseau et validation des promotions. Les requêtes Mongo sont construites côté serveur ; les objets de filtre ne proviennent pas du client. React échappe les libellés.

Les écritures utilisent un en-tête CSRF dédié, vérifient Origin et refusent Sec-Fetch-Site cross-site. Le cookie httpOnly existant et le RBAC sont réutilisés. Les callbacks sont exemptés de CSRF et ne peuvent activer sans vérification. Limites partagées par utilisateur pour checkout, quote et verify ; limite par transaction pour les appels fournisseur.

Les fonctionnalités de CV, d'emploi, d'export et les quotas IA existants sont conservés. Les fonctionnalités des packs sont des descriptions et un instantané dans l'abonnement : **aucune nouvelle règle de quota, place d'équipe ou fonctionnalité premium n'a été inventée**. Définir ces droits commerciaux et leur application dans les services concernés avant de vendre des avantages supplémentaires. Ne pas annoncer dans les packs des fonctions absentes de l'application.

Pas de renouvellement automatique, remboursement automatisé, prorata, ou gestion d'équipe dans ce périmètre. Le statut REFUNDED ne peut pas être fixé manuellement par l'API livrée.

## Fichiers

Nouveaux modules backend :
- app/schemas/billing.py et app/core/billing_logging.py
- app/services/{flouci_provider,payment_service,subscription_service,billing_catalog_service}.py
- app/api/billing_security.py et app/api/routers/{billing,admin_billing}.py
- app/database/billing_migration.py
- scripts/{migrate_billing,reconcile_payments}.py
- tests/{test_billing,test_flouci_provider}.py
- tests/{browser_billing_smoke,billing_mongo_smoke}.py (vérifications manuelles, services externes simulés)

Nouveaux modules frontend :
- types/billing.ts, services/billing.ts, utils/billing.ts et son test
- components/billing/ : composants d'achat, résultat, abonnement, administration, garde d'authentification, CSS et tests
- app/payment/{checkout,return}/page.tsx
- app/dashboard/(with-sidebar)/subscription/page.tsx
- app/admin/billing/page.tsx
- app/login/billing.test.tsx

Modifications : backend app/core/config.py, app/database/mongo.py, app/main.py ; frontend services/apiClient.ts, pages login/register, PricingSection, sidebars utilisateur/admin, leurs CSS et test sidebar ; Navbar et son CSS pour le libellé mobile ; deux .env.example et README.md. Les fichiers CV déjà modifiés avant intervention restent hors périmètre.

## Vérification

Les tests dédiés emploient un faux fournisseur ou httpx.MockTransport ; aucun paiement réel. Couverture : reprise après login, Free/Pro/Business, calcul/remises, erreurs promotionnelles, authentification/RBAC/CSRF/propriété, snapshots, migration, timeout, récupération, rapprochement, répétitions et concurrence. Les tests unitaires de concurrence utilisent mongomock. Un smoke test supplémentaire a réussi contre MongoDB local réel : 16 acheteurs concurrents pour 3 utilisations promotionnelles, confirmations répétées et 16 requêtes avec la même clé d'achat. Sa base temporaire dédiée a été supprimée après le test. La validation de charge du déploiement et du compte marchand reste à effectuer.

Résultats du 12 septembre 2026 :

- Paiements backend : 52 tests dédiés réussis (faux fournisseur / MockTransport).
- Frontend : suite complète de 188 tests réussie ; 24 tests concernés rejoués et réussis après les dernières corrections mobiles.
- Backend complet : 530 réussites, 5 tests ignorés, 1 échec dans un test existant d'import CV qui appelait un secours OpenRouter configuré dans l'environnement. Ce test passe isolément avec OPENROUTER_API_KEY vide, sans modification de la logique IA.
- Build Next.js de production réussi, avec validation TypeScript.
- Lint : commande exécutée, mais elle ouvre l'assistant d'installation car ESLint n'est pas configuré dans le dépôt.
- Navigateur Chromium : parcours accueil → login → checkout → retour, affichage abonnement et créations administratives validés avec API simulée. Captures desktop/mobile inspectées ; largeur mobile réelle de 390 px sans débordement.
- MongoDB réel : concurrence et idempotence validées dans une base locale temporaire.
- Migration appliquée sur la base locale configurée : Free actif et trois packs payants en brouillon ; aucune donnée existante supprimée.

Commandes complémentaires, depuis backend :

```powershell
.\venv\Scripts\python.exe -m tests.billing_mongo_smoke
.\venv\Scripts\python.exe -m tests.browser_billing_smoke http://localhost:3101
```

Le test navigateur suppose un frontend démarré sur cette URL et simule toutes les API. Les captures sont placées dans un dossier temporaire, pas dans le repository.
