import { memo, type ReactNode } from "react";
import type { Cv } from "@/types/cv";
import { CalendarIcon, GithubIcon, GlobeIcon, LinkedinIcon, MailIcon, PhoneIcon, PinIcon } from "./ContactIcons";
import { formatCvDate } from "./formatDateRange";
import { toHref } from "./previewLinks";
import styles from "./PreviewHeader.module.css";

/**
 * Construit les donnees d'en-tete a partir du CV. Fonction pure (pas de
 * `useMemo` ici : elle est appelee depuis chaque layout, qui gere lui-meme la
 * memoisation si besoin) - `includePhoto: false` permet au rendu ATS
 * d'ignorer `photo_url` sans jamais y toucher en base (voir plan4.md §7.1).
 */
export function buildPreviewHeaderData(cv: Cv, options?: { includePhoto?: boolean }): PreviewHeaderData {
  const includePhoto = options?.includePhoto ?? true;
  return {
    first_name: cv.first_name,
    last_name: cv.last_name,
    headline: cv.headline,
    photo_url: includePhoto ? cv.photo_url : null,
    email: cv.email,
    phone: cv.phone,
    address: cv.address,
    city: cv.city,
    postal_code: cv.postal_code,
    region: cv.region,
    country: cv.country,
    birth_date: cv.birth_date,
    age: cv.age,
    driving_license: cv.driving_license,
    nationality: cv.nationality,
    visible_optional_fields: cv.visible_optional_fields,
    target_job_title: cv.target_job_title,
    website_url: cv.website_url,
    portfolio_url: cv.portfolio_url,
    linkedin_url: cv.linkedin_url,
    github_url: cv.github_url,
    other_links: cv.other_links,
  };
}

export interface PreviewHeaderData {
  first_name: Cv["first_name"];
  last_name: Cv["last_name"];
  headline: Cv["headline"];
  photo_url: Cv["photo_url"];
  email: Cv["email"];
  phone: Cv["phone"];
  address: Cv["address"];
  city: Cv["city"];
  postal_code: Cv["postal_code"];
  region: Cv["region"];
  country: Cv["country"];
  birth_date: Cv["birth_date"];
  age: Cv["age"];
  driving_license: Cv["driving_license"];
  nationality: Cv["nationality"];
  visible_optional_fields: Cv["visible_optional_fields"];
  target_job_title: Cv["target_job_title"];
  website_url: Cv["website_url"];
  portfolio_url: Cv["portfolio_url"];
  linkedin_url: Cv["linkedin_url"];
  github_url: Cv["github_url"];
  other_links: Cv["other_links"];
}

interface ContactItem {
  key: string;
  icon: ReactNode;
  content: ReactNode;
}

export const PreviewHeader = memo(function PreviewHeader({ data }: { data: PreviewHeaderData }) {
  const fullName = [data.first_name, data.last_name].filter(Boolean).join(" ");
  const location = [data.city, data.region, data.country].filter(Boolean).join(", ");

  // Coordonnees "essentielles" (icone + texte, jamais des liens) sur une
  // ligne, separees des liens externes sur une autre : le CV de reference
  // joignait email + telephone + adresse + site + portfolio + LinkedIn +
  // GitHub en une seule ligne illisible (plan_modelcv.md §5). L'adresse
  // complete (numero de rue) reste dans les donnees mais ne s'affiche pas
  // ici : la ville/region/pays suffit a situer le candidat sans allonger
  // cette ligne. Icones tres discretes devant chaque item, meme principe que
  // "Dali cv (1).pdf" (voir ContactIcons.tsx) - jamais de gros logo.
  const essentials: ContactItem[] = [
    data.email ? { key: "email", icon: <MailIcon />, content: data.email } : null,
    data.phone ? { key: "phone", icon: <PhoneIcon />, content: data.phone } : null,
    location ? { key: "location", icon: <PinIcon />, content: location } : null,
  ].filter(Boolean) as ContactItem[];

  // Liens externes + date de naissance sur une meme ligne (icone calendrier) :
  // regroupe ce qui, dans le CV de reference, occupait deux lignes distinctes
  // (liens, puis "Né(e) le...") sans toucher aux marges/espacements du
  // document - un gain de hauteur par REORGANISATION, pas par compression.
  const birthDateLabel =
    data.visible_optional_fields.includes("birth_date") && data.birth_date
      ? formatCvDate(data.birth_date, "day")
      : null;

  const links: ContactItem[] = [
    data.linkedin_url
      ? { key: "linkedin", icon: <LinkedinIcon />, content: <a href={toHref(data.linkedin_url)} target="_blank" rel="noreferrer noopener">LinkedIn</a> }
      : null,
    data.github_url
      ? { key: "github", icon: <GithubIcon />, content: <a href={toHref(data.github_url)} target="_blank" rel="noreferrer noopener">GitHub</a> }
      : null,
    data.portfolio_url
      ? { key: "portfolio", icon: <GlobeIcon />, content: <a href={toHref(data.portfolio_url)} target="_blank" rel="noreferrer noopener">Portfolio</a> }
      : null,
    data.website_url
      ? { key: "website", icon: <GlobeIcon />, content: <a href={toHref(data.website_url)} target="_blank" rel="noreferrer noopener">Site web</a> }
      : null,
    ...data.other_links.map((link, index) => ({
      key: `other-${index}`,
      icon: <GlobeIcon />,
      content: (
        <a href={toHref(link.url)} target="_blank" rel="noreferrer noopener">
          {link.label}
        </a>
      ),
    })),
    birthDateLabel ? { key: "birth_date", icon: <CalendarIcon />, content: birthDateLabel } : null,
    // Regroupes dans la MEME rangee que les liens (flex-wrap se charge de
    // les enchainer sur la largeur disponible avant de passer a la ligne) :
    // age/nationalite/permis avaient chacun leur propre <p> - donc leur
    // propre marge verticale - pour trois bouts de texte courts qui tiennent
    // largement a cote des liens (plan_modelcv.md, "mieux exploiter
    // horizontalement la page" plutot que reduire les marges).
    data.visible_optional_fields.includes("age") && data.age != null
      ? { key: "age", icon: null, content: `${data.age} ans` }
      : null,
    data.visible_optional_fields.includes("nationality") && data.nationality
      ? { key: "nationality", icon: null, content: `Nationalité : ${data.nationality}` }
      : null,
    data.visible_optional_fields.includes("driving_license") && data.driving_license
      ? { key: "license", icon: null, content: `Permis : ${data.driving_license}` }
      : null,
  ].filter(Boolean) as ContactItem[];

  return (
    <header className={styles.header}>
      {data.photo_url ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={data.photo_url} alt="" className={styles.photo} />
      ) : null}
      <div className={styles.identity}>
        <h1 className={styles.name}>{fullName || "Votre nom"}</h1>
        {data.headline ? <p className={styles.headline}>{data.headline}</p> : null}
        {/* "Poste recherche" (target_job_title) - meme libelle que le
            formulaire (SummarySection.tsx) : le CV de reference reutilisait
            "Objectif" pour ce champ ET pour `professional_objective` dans
            PreviewSummary, deux informations differentes sous un seul mot
            (plan_modelcv.md §6). */}
        {data.target_job_title && data.target_job_title !== data.headline ? (
          <p className={styles.target}>Poste recherché : {data.target_job_title}</p>
        ) : null}
        {essentials.length > 0 ? (
          <p className={styles.contactLine}>
            {essentials.map((item) => (
              <span key={item.key} className={styles.contactItem}>
                {item.icon}
                {item.content}
              </span>
            ))}
          </p>
        ) : null}
        {links.length > 0 ? (
          <p className={styles.linksLine}>
            {links.map((item) => (
              <span key={item.key} className={styles.contactItem}>
                {item.icon}
                {item.content}
              </span>
            ))}
          </p>
        ) : null}
      </div>
    </header>
  );
});
