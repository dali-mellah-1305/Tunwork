/**
 * Utilitaire partage pour les liens externes affiches dans le CV (en-tete,
 * projets, certifications...) : jamais l'URL brute (voir plan_modelcv.md
 * §11 - "Bon : GitHub ↗", pas l'URL complete), toujours un vrai `<a href>`
 * pour rester cliquable a l'export PDF (Chromium preserve les liens HTML).
 */

// Une URL saisie/importee sans schema (voir le "scheme-less URL gotcha" de
// l'import CV) resoudrait comme un lien RELATIF a la page courante si on
// l'utilisait telle quelle en `href`. Le formulaire impose http(s):// a la
// saisie (voir validate_optional_url cote backend), ce garde-fou ne sert
// donc qu'aux donnees plus anciennes/importees.
export function toHref(url: string): string {
  return /^https?:\/\//i.test(url) ? url : `https://${url}`;
}
