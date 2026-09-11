/**
 * Petites icones vectorielles pour l'en-tete (voir plan_modelcv.md,
 * demande explicite "reproduire le principe utilise dans Dali cv (1).pdf" :
 * icones discretes devant les coordonnees, jamais de gros logos).
 *
 * Toutes partagent les memes contraintes :
 * - `width`/`height: 1em`, `vertical-align: -0.125em` : la taille suit
 *   celle du texte porteur (--cv-base-font-size), reste alignee sur la
 *   ligne de base quel que soit le reglage de densite - jamais un logo fixe
 *   en px qui se desynchronise du texte.
 * - `stroke="currentColor"` (ou `fill` pour les logos pleins) : reprend la
 *   couleur du texte parent, pas une couleur imposee.
 * - `aria-hidden="true"` : purement decoratives, le texte adjacent porte
 *   deja l'information (voir §16, ATS - une icone ne remplace jamais un
 *   libelle).
 */
import type { SVGProps } from "react";

function Icon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="1em"
      height="1em"
      aria-hidden="true"
      focusable="false"
      style={{ verticalAlign: "-0.125em", flexShrink: 0 }}
      {...props}
    />
  );
}

export function MailIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <Icon fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" {...props}>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m4 7 8 6 8-6" />
    </Icon>
  );
}

export function PhoneIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <Icon fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d="M6.6 10.8a15.6 15.6 0 0 0 6.6 6.6l2.2-2.2a1.5 1.5 0 0 1 1.5-.4 9 9 0 0 0 3.1.5 1.5 1.5 0 0 1 1.5 1.5V20a1.5 1.5 0 0 1-1.5 1.5A16.5 16.5 0 0 1 3 5 1.5 1.5 0 0 1 4.5 3.5H7.3A1.5 1.5 0 0 1 8.8 5a9 9 0 0 0 .5 3.1 1.5 1.5 0 0 1-.4 1.5Z" />
    </Icon>
  );
}

export function PinIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <Icon fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d="M12 21s7-6.6 7-11.5A7 7 0 0 0 5 9.5C5 14.4 12 21 12 21Z" />
      <circle cx="12" cy="9.5" r="2.3" />
    </Icon>
  );
}

export function CalendarIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <Icon fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" {...props}>
      <rect x="3.5" y="5" width="17" height="16" rx="2" />
      <path d="M3.5 10h17M8 3v4M16 3v4" />
    </Icon>
  );
}

export function GlobeIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <Icon fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" {...props}>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M3.5 12h17M12 3.5c2.4 2.3 3.7 5.2 3.7 8.5s-1.3 6.2-3.7 8.5c-2.4-2.3-3.7-5.2-3.7-8.5S9.6 5.8 12 3.5Z" />
    </Icon>
  );
}

export function GithubIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <Icon fill="currentColor" stroke="none" {...props}>
      <path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.46-1.16-1.11-1.47-1.11-1.47-.9-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.9 1.52 2.35 1.08 2.92.83.09-.65.35-1.08.63-1.33-2.22-.25-4.56-1.11-4.56-4.94 0-1.09.39-1.99 1.03-2.68-.1-.26-.45-1.28.1-2.66 0 0 .84-.27 2.75 1.02a9.5 9.5 0 0 1 5 0c1.9-1.3 2.75-1.02 2.75-1.02.55 1.38.2 2.4.1 2.66.64.7 1.03 1.6 1.03 2.68 0 3.84-2.34 4.68-4.57 4.93.36.31.68.92.68 1.85v2.75c0 .27.18.58.69.48A10 10 0 0 0 12 2Z" />
    </Icon>
  );
}

export function LinkedinIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <Icon fill="currentColor" stroke="none" {...props}>
      <rect x="2.5" y="2.5" width="19" height="19" rx="3" />
      <g fill="#fff">
        <rect x="6.2" y="9.7" width="2.4" height="8.1" />
        <circle cx="7.4" cy="6.6" r="1.5" />
        <path d="M11.3 9.7h2.3v1.1c.4-.7 1.3-1.3 2.6-1.3 2 0 3 1.2 3 3.5v4.8h-2.4v-4.3c0-1.1-.4-1.8-1.4-1.8-.8 0-1.3.5-1.5 1-.1.2-.1.5-.1.8v4.3h-2.4V9.7Z" />
      </g>
    </Icon>
  );
}
