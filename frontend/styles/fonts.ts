/**
 * Polices auto-hebergees via `next/font/google`, chargees au build (aucun
 * appel reseau externe au runtime - ni pour un visiteur, ni pour le
 * navigateur Playwright qui capture les exports PDF/PNG/JPEG).
 *
 * Remplace l'`@import` de globals.css, place APRES le bloc `:root` et donc
 * invalide au sens CSS (un `@import` doit precede toute regle) : le
 * navigateur le rejetait silencieusement, si bien que Manrope/Newsreader ne
 * chargeaient jamais et que les neuf presets de `cv_style_catalog.py`
 * (Inter, Source Sans 3, Lato, Roboto, IBM Plex Sans, Merriweather, Playfair
 * Display, EB Garamond) n'etaient meme pas demandes - consequence directe :
 * tous les modeles de CV rendaient avec la meme police systeme de repli,
 * quel que soit le preset choisi (cf. plan_modelcv.md, cause racine §1).
 *
 * Deux groupes distincts :
 * - polices de L'APPLICATION (Manrope/Newsreader) : utilisees partout,
 *   prechargees comme avant.
 * - polices des PRESETS DE CV : seulement necessaires sous `CvDocument`,
 *   `preload: false` pour ne pas les injecter sur des pages qui ne rendent
 *   jamais de CV (dashboard, connexion...).
 *
 * Arial et Georgia (cles `arial`/`georgia` de FONT_PAIRS) restent des
 * polices SYSTEME assumees (registre "Securite maximale"/"Classique" - voir
 * cv_style_catalog.py) : elles ne sont pas sur Google Fonts et ne doivent
 * pas l'etre, c'est precisement leur ubiquite qui sert les presets ATS.
 */
import {
  Outfit,
  Poppins,
  Manrope,
  Newsreader,
  Inter,
  Source_Sans_3,
  Lato,
  Roboto,
  IBM_Plex_Sans,
  Merriweather,
  Playfair_Display,
  EB_Garamond,
} from "next/font/google";

export const manrope = Manrope({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-app-sans",
  display: "swap",
});

export const newsreader = Newsreader({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "500"],
  style: ["italic"],
  variable: "--font-app-serif",
  display: "swap",
});

// Polices variables (un seul fichier, tous les graisses) : pas de `weight`
// a fournir, next/font sert l'axe variable.
const inter = Inter({
  subsets: ["latin", "latin-ext"],
  variable: "--font-preset-inter",
  display: "swap",
  preload: false,
});
const sourceSans3 = Source_Sans_3({
  subsets: ["latin", "latin-ext"],
  variable: "--font-preset-source-sans-3",
  display: "swap",
  preload: false,
});
const playfairDisplay = Playfair_Display({
  subsets: ["latin", "latin-ext"],
  variable: "--font-preset-playfair-display",
  display: "swap",
  preload: false,
});
const ebGaramond = EB_Garamond({
  subsets: ["latin", "latin-ext"],
  variable: "--font-preset-eb-garamond",
  display: "swap",
  preload: false,
});

// Polices a graisses statiques : sous-ensemble couvrant les `font-weight`
// reellement utilises par le rendu du CV (400 corps, 500-800 titres/labels -
// voir sections/PreviewHeader.module.css et sections/PreviewShared.module.css).
// Un poids absent dans une famille (ex. 800 chez Merriweather, qui plafonne a
// 700) degrade sur le poids disponible le plus proche - net progres face a
// l'absence totale de chargement actuelle.
const lato = Lato({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "700"],
  variable: "--font-preset-lato",
  display: "swap",
  preload: false,
});
const roboto = Roboto({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "500", "700"],
  variable: "--font-preset-roboto",
  display: "swap",
  preload: false,
});
const ibmPlexSans = IBM_Plex_Sans({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-preset-ibm-plex-sans",
  display: "swap",
  preload: false,
});
const merriweather = Merriweather({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "700"],
  variable: "--font-preset-merriweather",
  display: "swap",
  preload: false,
});

/** A appliquer sur `<body>` (app/layout.tsx) : definit les variables CSS des
 * polices d'application ET des presets de CV sur tout l'arbre, y compris
 * `/cv/[id]/print` (meme layout racine, voir app/cv/layout.tsx) et les
 * modales d'apercu. */
const outfit = Outfit({ subsets: ["latin"], variable: "--font-preset-outfit", display: "swap", preload: false });
const poppins = Poppins({ subsets: ["latin"], weight: ["400", "500", "600", "700"], variable: "--font-preset-poppins", display: "swap", preload: false });

export const FONT_VARIABLES_CLASSNAME = [
  outfit.variable,
  poppins.variable,
  manrope.variable,
  newsreader.variable,
  inter.variable,
  sourceSans3.variable,
  playfairDisplay.variable,
  ebGaramond.variable,
  lato.variable,
  roboto.variable,
  ibmPlexSans.variable,
  merriweather.variable,
].join(" ");

/**
 * Nom de famille brut (tel que stocke dans `design_settings.font` /
 * `.heading_font`, cf. FONT_PAIRS de cv_style_catalog.py) -> reference CSS
 * vers la police auto-hebergee correspondante.
 *
 * Toute famille absente de cette table (Arial, Georgia, ou un nom futur non
 * encore cable) n'est pas une erreur : `CvDocument` retombe alors sur
 * l'interpolation brute du nom, qui reste correcte pour une police systeme.
 */
export const PRESET_FONT_FAMILY_VAR: Record<string, string> = {
  Outfit: "var(--font-preset-outfit)",
  Poppins: "var(--font-preset-poppins)",
  Inter: "var(--font-preset-inter)",
  "Source Sans 3": "var(--font-preset-source-sans-3)",
  Lato: "var(--font-preset-lato)",
  Roboto: "var(--font-preset-roboto)",
  "IBM Plex Sans": "var(--font-preset-ibm-plex-sans)",
  Merriweather: "var(--font-preset-merriweather)",
  "Playfair Display": "var(--font-preset-playfair-display)",
  "EB Garamond": "var(--font-preset-eb-garamond)",
};
