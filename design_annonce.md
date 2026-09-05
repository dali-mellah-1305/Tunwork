# Refonte UI — Page « Détail d'une offre » (`/jobs/[id]`)

**Produit :** TunWork · **Date :** 3 septembre 2026 · **Portée :** visuelle et structurelle uniquement

> Aucune modification de la logique métier, des appels API, du routing, de l'authentification, des
> permissions administrateur ni des autres pages. Aucune dépendance ajoutée.

---

## 1. Audit de l'existant

### Design system en place (réutilisé, non modifié)

Tous les jetons proviennent de [`frontend/styles/globals.css`](frontend/styles/globals.css), extraits de
*TunWork - Design webapp.html*.

| Famille | Jetons |
|---|---|
| Surfaces | `--color-paper #f5f3ed` · `--color-surface #fff` · `--color-surface-alt #faf9f4` · `--color-surface-muted #f0ede3` |
| Encre | `--color-ink #1c1b17` · `--color-text-muted #57534a` · `--color-text-subtle #8a8578` |
| Bordures | `--color-border` · `--color-border-strong` · `--color-border-soft` |
| Accent (vert) | `--color-accent` · `-hover` · `-strong` · `-soft` · `-surface` · `-border` · `-glow` · `-on` |
| Danger | `--color-danger` · `--color-danger-surface` · `--color-danger-border` |
| Rayons | `--radius-sm 6` · `--radius-md 10` · `--radius-lg 16` · `--radius-pill` |
| Ombres | `--shadow-sm` · `--shadow-md` · `--shadow-lg` (très discrètes) |
| Structure | `--container-max 1240px` · `--header-height 64px` |
| Typographie | Manrope (`--font-sans`) · Newsreader italique (`--font-serif`, classe `.italic-serif`) |

**Patterns réutilisés :** badge pilule du Hero d'accueil · chips de `JobCard` · jetons de bouton de
`Button.module.css` · focus `outline 3px var(--color-accent-glow)` · icônes SVG inline `20×20`,
`stroke-width 1.5`, `aria-hidden` (convention `DashboardSidebar`). **Le projet n'embarque aucune
librairie d'icônes — aucune n'a été ajoutée.**

### Problèmes identifiés

| # | Problème | Origine |
|---|---|---|
| **A** | Footer sombre qui remonte au milieu de l'écran sur une page courte | `<main>` sans `flex:1` dans `app/layout.tsx` |
| **B** | Vide latéral massif : colonne de 820 px centrée dans un conteneur de 1240 px, tout empilé | `.page { max-width: 820px }` |
| **C** | `.container` et `.page` déclaraient tous deux `padding` **et** `max-width` sur le même élément — le gagnant dépendait de l'ordre du bundle CSS | conflit de cascade |
| **D** | Hiérarchie plate : titre 30 px fixe vs entreprise 17 px (≈ 1,7×), aucun repère visuel | `.title` / `.company` |
| **E** | Métadonnées en `<div><span>label</span><span>valeur</span></div>` : non sémantiques, et à la copie → « LocalisationTunis », « Publiée le1 septembre 2026 » | `.metaGrid` |
| **F** | Chips de compétences orphelines, sans titre de section | — |
| **G** | Description HTML tierce : seul `p` était stylé ; `h2/h3/ul/li/strong/a` sortaient bruts, un `<table>` ou une URL longue débordait horizontalement | `.description p` |
| **H** | CTA « Voir l'offre originale » relégué en bas de page, sans annonce « nouvel onglet » | — |
| **I** | Rythme vertical uniforme (`gap: 24px` pour tout) | `.page` |
| **J** | `:focus-visible` absent sur le lien retour, le CTA et les liens de la description | — |
| **K** | `job.source` et `job.status` chargés mais jamais rendus (offre expirée non signalée) | — |
| **L** | L'état d'erreur n'offrait aucun lien retour : cul-de-sac | — |
| **M** | Skeleton non représentatif de la mise en page finale | — |
| **N** | `--color-text-subtle` (#8a8578) sur blanc = **3,64:1** → échec WCAG AA sur les libellés 11 px | `.metaLabel` |
| **O** | Les états 404 / erreur ne contenaient **aucun `h1`** (détecté à la mesure en navigateur) | — |

---

## 2. Plan appliqué

### P0 — bloquants

| Réf | Solution | Structurel |
|---|---|---|
| A | `body { display:flex; flex-direction:column; min-height:100dvh }` + `body > main { flex:1 0 auto }` | non |
| B | Grille `minmax(0,1fr) 320px` ≥ 1024 px ; repli en 1 colonne si l'offre n'a pas de description | oui |
| C | `<div .page>` (padding vertical) → `<Container>` (largeur + gouttières) → `<article>` : plus aucune propriété en collision | oui |
| D | Hero carte : badge → `h1 clamp(28px, 3.4vw, 40px)` → entreprise + monogramme → facts à icônes → CTA. Ratio ≈ 2,6× | oui |
| E | `<dl>/<dt>/<dd>` + icônes `aria-hidden` | oui |
| N | Libellés basculés sur `--color-text-muted` (**7,66:1**) ; `--color-text-subtle` réservé aux icônes décoratives | non |

### P1 — importants

| Réf | Solution |
|---|---|
| G | Feuille longue-forme scopée `.description` (titres, listes, `strong`, liens, citations, `hr`, images, `pre`) + `overflow-wrap:anywhere` + `table { display:block; overflow-x:auto }` |
| F | Section `<h2>Compétences recherchées</h2>` + `<ul>` de chips |
| H | CTA promu dans le hero, calé sur les jetons de `Button` (h 48, `--radius-pill`, 15/700) + `<span class="srOnly">(ouvre un nouvel onglet)</span>` |
| K | « Source : tunijobs » sous le CTA ; badge `Offre expirée` ; date d'expiration passée teintée en danger |
| L, O | Cartes d'état 404 / erreur avec `h1` explicite et lien retour |
| — | Repli sans description : encart pointillé + CTA secondaire « Lire l'annonce complète » |

### P2 — finitions

Rythme vertical en `clamp()` · `:focus-visible` sur tous les éléments interactifs · skeleton aux
proportions réelles · micro-interactions sobres (flèche `translateX(-2px)`, `--shadow-sm` au survol,
aside `sticky`) neutralisées sous `prefers-reduced-motion` · cible tactile 45 px sur le lien retour.

---

## 3. Direction artistique

**Une seule carte forte**, deux cartes secondaires en retrait. Pas de multiplication de cards.

| Élément | Traitement |
|---|---|
| Hero | `--color-surface` · `1px solid --color-border` · `--radius-lg` · `--shadow-sm` |
| Badge catégorie | `--color-accent-surface` + `1px solid --color-accent-border` + `--color-accent-strong`, pilule 13/700 — pattern identique au Hero d'accueil |
| Badge « Offre expirée » | `--color-danger-surface` + `--color-danger-border`, texte `--danger-strong` |
| Monogramme entreprise | 36 px, `--radius-md`, `--color-surface-muted`, initiale 800 — comble le vide sans logo externe, `aria-hidden` |
| Fact row | icônes 18 px `stroke 1.5` en `--color-text-subtle` + texte 14 px `--color-text-muted` |
| Cartes de l'aside | `--color-surface-alt` · `1px solid --color-border-soft` · **sans ombre** (restent en retrait du hero) |
| Titres de carte | 12 px / 700 / uppercase / `letter-spacing .06em` / `--color-text-muted` |
| Puces de la description | `li::marker { color: var(--color-accent) }` |
| Touche éditoriale | `.italic-serif` (Newsreader) sur « **Description** *du poste* » — **une seule fois** dans la page |

**Écarté :** gradients décoratifs, grosses ombres, animations d'entrée, couleurs hors charte, empilement de cards.

### Une seule valeur CSS introduite

```css
/* page.module.css — portée locale, aucune variable globale ajoutée */
--danger-strong: oklch(0.44 0.16 25);
```

La palette danger n'a pas de palier « strong » (contrairement à l'accent, qui a
`--color-accent-strong`). `--color-danger` (L 0.55) sur `--color-danger-surface` plafonne à ≈ 4,46:1,
juste sous le seuil AA. Même teinte (25), lightness abaissée → **7,1:1**. Défini sur `.page`, donc
sans effet sur le reste du site.

---

## 4. Structure livrée

```
NAVBAR (existante, sticky)

  ← Retour aux offres

  ┌─ HERO (surface · border · radius-lg · shadow-sm) ──────────┐
  │ [Catégorie]                            [Offre expirée]     │
  │ Creatrice de contenu                          ← h1 40px    │
  │ ▣ STE FORUM TEXTILE                                        │
  │ ⌖ Hammam sousse · ▤ CIVP · ▦ Publiée le 1 septembre 2026   │
  │ ────────────────────────────────────────────────────────── │
  │ [ Voir l'offre originale ↗ ]      Source : tunijobs        │
  └────────────────────────────────────────────────────────────┘

  Description du poste          ┌─ aside 320px, sticky ────┐
  (typographie longue-forme)    │ EN BREF                  │
                                │ Expérience     1-2 ans   │
                                │ Formation      Bac       │
                                │ Expire le      1 oct.    │
                                ├──────────────────────────┤
                                │ COMPÉTENCES RECHERCHÉES  │
                                │ (chips)                  │
                                └──────────────────────────┘

FOOTER (existant, désormais toujours en bas)
```

**Répartition de l'information — chaque bloc a un rôle distinct, zéro doublon :**

- **Hero** = identité + les 3 faits qu'on scanne (lieu, contrat, date de publication)
- **En bref** = critères qualifiants (expérience, formation, expiration)
- **Compétences** = les chips, enfin titrées

**Sans `description_html`** (offres 71 et 102 en base) : la grille passe en 1 colonne, l'encart
pointillé explique la situation et propose un CTA secondaire, et les cartes de l'aside s'étalent en
`repeat(auto-fit, minmax(240px,1fr))` — le vide devient une intention, pas un bug.

---

## 5. Responsive — mesuré en navigateur

Vérifié avec Chromium sur les trois cas réels (avec description, sans description, 404) :

| Largeur | `scrollWidth` vs `clientWidth` | `h1` | Comportement |
|---|---|---|---|
| 1440 | 1440 = 1440 ✓ | 40 px | 2 colonnes, aside sticky |
| 1024 | 1024 = 1024 ✓ | 34,8 px | 2 colonnes, aside 300 px |
| 768 | 768 = 768 ✓ | 28 px | 1 colonne, aside en grille auto-fit |
| 390 | 390 = 390 ✓ | 28 px | 1 colonne, CTA pleine largeur |
| 320 | 320 = 320 ✓ | 28 px | 1 colonne, aucun débordement |

**Zéro scroll horizontal sur les 15 combinaisons.** Outils employés : `clamp()` (titre, paddings,
gaps), `grid` + `minmax(0, 1fr)` (composition), `flex-wrap` (pilules et chips), `min-width: 0` sur
tous les enfants de grille.

**Footer** — `footerBottom` égale exactement `scrollHeight` dans tous les cas. Sur la page la plus
courte (404 à 1024×800) : `docH = 800 = vh`, footer collé au bas de la fenêtre. Problème A résolu.

---

## 6. Accessibilité

| Critère | Mise en œuvre | Vérifié |
|---|---|---|
| Hiérarchie | `h1` unique → `h2` (Description / En bref / Compétences), aucun saut | mesuré : `['H1:Creatrice de contenu','H2:Description du poste','H2:En bref','H2:Compétences recherchées']` |
| États d'erreur | `h1` « Offre introuvable » / « Offre indisponible » + lien retour | mesuré |
| Sémantique | `<dl>/<dt>/<dd>` pour les faits, `<ul>/<li>` pour les compétences et les pilules | — |
| Copie du texte | corrigée : `dt`/`dd` sont des blocs, plus de « LocalisationTunis » | — |
| Icônes | toutes en `aria-hidden="true"`, monogramme inclus (le nom de l'entreprise reste en texte) | — |
| Lien externe | nom accessible = « Voir l'offre originale (ouvre un nouvel onglet) » | mesuré |
| Focus | `outline: 3px solid var(--color-accent-glow); outline-offset: 2px` sur lien retour, CTA, liens de la description | — |
| Cibles tactiles | CTA 48 px, lien retour 45 px (padding + marge négative pour ne pas décaler la maquette) | mesuré |
| Contrastes | `--color-text` 15,9:1 · `--color-text-muted` **7,66:1** · `--color-accent-strong` sur `--color-accent-soft` 6,2:1 · blanc sur `--color-accent` 4,9:1 · `--danger-strong` 7,1:1 | calculés |
| Mouvement | `@media (prefers-reduced-motion: reduce)` neutralise transitions et transforms | — |

### Limite connue (hors périmètre)

Le composant `Alert` variante `error` utilise `--color-danger` (L 0.55) sur `--color-danger-surface`,
soit **≈ 4,46:1** — marginalement sous AA. Il est utilisé sur toute l'application : le corriger relève
d'un ajustement de jeton global (ajouter `--color-danger-strong` à `globals.css`), pas de cette page.
Le badge « Offre expirée » et la date d'expiration de cette page passent déjà par `--danger-strong`.

---

## 7. Fichiers modifiés

| Fichier | Modification |
|---|---|
| [`frontend/styles/globals.css`](frontend/styles/globals.css) | **+11 lignes** (dont 2 de commentaire) : `body` en colonne flex + `body > main { flex:1 0 auto }`. Rien d'autre. |
| [`frontend/app/jobs/[id]/page.tsx`](frontend/app/jobs/[id]/page.tsx) | Restructuration JSX + 5 icônes SVG inline. `useEffect`, `jobOffersService.get`, `useParams`, `formatDate`, la gestion 404/erreur/chargement : **inchangés**. Le commentaire justifiant `dangerouslySetInnerHTML` (assainissement backend) est conservé mot pour mot. |
| [`frontend/app/jobs/[id]/page.module.css`](frontend/app/jobs/[id]/page.module.css) | Réécriture complète, scopée à cette page. Zéro classe morte. |
| `design_annonce.md` | Ce document. |

**Intacts :** `Container`, `Button`, `Alert`, `Skeleton`, `JobCard`, `Navbar`, `Footer`, `layout.tsx`,
`services/jobOffers.ts`, `types/jobOffer.ts`, le backend, toutes les autres pages.

### Dérivations ajoutées — présentation uniquement

```ts
const hasDescription  = Boolean(job.description_html);
const expirationPassed = expirationTime < Date.now();      // teinte la date
const isExpired        = job.status !== "ACTIVE" || expirationPassed;  // affiche le badge
const monogram         = companyName.charAt(0).toUpperCase();
```

Aucune règle métier nouvelle : le statut fait toujours autorité côté backend, ces valeurs ne pilotent
que du style.

---

## 8. Vérifications exécutées

| Contrôle | Résultat |
|---|---|
| `npx tsc --noEmit` | ✅ aucune erreur |
| `npm test` | ✅ **17 fichiers, 98 tests** — aucune régression |
| Serveur de dev réellement à jour | ✅ HTML servi contenant `page_shell__`, `page_backPlaceholder__` ; `layout.css` servi contenant `body > main { flex: 1 0 auto }` |
| Rendu sur données réelles | ✅ offre 129 (avec description, 12 compétences), offre 71 (sans description), `/jobs/999999` (404) |
| Débordement horizontal | ✅ `scrollWidth === clientWidth` sur 15 combinaisons cas × largeur |
| Position du footer | ✅ `footerBottom === scrollHeight` dans tous les cas, y compris pages courtes |
| Structure des titres | ✅ H1 → H2, sans saut, y compris sur les états d'erreur |
| Classes CSS mortes | ✅ aucune |

### Reproduire les mesures

```bash
cd frontend && npx tsc --noEmit && npm test
# puis, serveur de dev + backend démarrés :
#   /jobs/129      → 2 colonnes, aside sticky
#   /jobs/71       → 1 colonne, encart de repli
#   /jobs/999999   → carte 404 avec h1 et lien retour
# DevTools : 1440 / 1024 / 768 / 390 / 320 px
#   document.documentElement.scrollWidth === document.documentElement.clientWidth
```
