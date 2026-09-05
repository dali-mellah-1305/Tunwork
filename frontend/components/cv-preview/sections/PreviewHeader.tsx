import { memo } from "react";
import type { Cv } from "@/types/cv";
import { formatCvDate } from "./formatDateRange";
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

function stripProtocol(url: string): string {
  return url.replace(/^https?:\/\//i, "").replace(/\/$/, "");
}

export const PreviewHeader = memo(function PreviewHeader({ data }: { data: PreviewHeaderData }) {
  const fullName = [data.first_name, data.last_name].filter(Boolean).join(" ");
  const location = [data.address, data.postal_code, data.city, data.region, data.country].filter(Boolean).join(", ");

  const contactItems = [
    data.email,
    data.phone,
    location,
    data.website_url ? stripProtocol(data.website_url) : null,
    data.portfolio_url ? stripProtocol(data.portfolio_url) : null,
    data.linkedin_url ? stripProtocol(data.linkedin_url) : null,
    data.github_url ? stripProtocol(data.github_url) : null,
    ...data.other_links.map((link) => `${link.label} : ${stripProtocol(link.url)}`),
  ].filter(Boolean) as string[];

  const optionalItems = [
    data.visible_optional_fields.includes("birth_date") && data.birth_date
      ? `Né(e) le ${formatCvDate(data.birth_date, "day")}`
      : null,
    data.visible_optional_fields.includes("age") && data.age != null ? `${data.age} ans` : null,
    data.visible_optional_fields.includes("nationality") && data.nationality
      ? `Nationalité : ${data.nationality}`
      : null,
    data.visible_optional_fields.includes("driving_license") && data.driving_license
      ? `Permis : ${data.driving_license}`
      : null,
  ].filter(Boolean) as string[];

  return (
    <header className={styles.header}>
      {data.photo_url ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={data.photo_url} alt="" className={styles.photo} />
      ) : null}
      <div className={styles.identity}>
        <h1 className={styles.name}>{fullName || "Votre nom"}</h1>
        {data.headline ? <p className={styles.headline}>{data.headline}</p> : null}
        {data.target_job_title && data.target_job_title !== data.headline ? (
          <p className={styles.target}>Objectif : {data.target_job_title}</p>
        ) : null}
        {contactItems.length > 0 ? (
          <p className={styles.contactLine}>{contactItems.join("  ·  ")}</p>
        ) : null}
        {optionalItems.length > 0 ? <p className={styles.optionalLine}>{optionalItems.join("  ·  ")}</p> : null}
      </div>
    </header>
  );
});
