"use client";

import { useEffect, useState } from "react";
import type { ReactElement } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Container } from "@/components/layout/Container";
import { Alert } from "@/components/ui/Alert";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/hooks/useAuth";
import { jobOffersService } from "@/services/jobOffers";
import { ApiError } from "@/types";
import type { JobOfferPublic } from "@/types/jobOffer";
import { letterLoginHref, newLetterHref } from "@/utils/coverLetter";
import { genericErrorMessage } from "@/utils/errorMessage";
import styles from "./page.module.css";

function formatDate(value: string | null): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "long" }).format(date);
}

// Icones : SVG inline 20x20, stroke 1.5 - meme convention que les autres
// ecrans (voir components/dashboard/DashboardSidebar.tsx). Le projet n'embarque
// aucune librairie d'icones.
const ICON_BACK = (
  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
    <path d="M12 4.5 6.5 10l5.5 5.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const ICON_LOCATION = (
  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
    <path
      d="M10 17c3.2-3.4 5-6 5-8.2A5 5 0 0 0 5 8.8C5 11 6.8 13.6 10 17Z"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinejoin="round"
    />
    <circle cx="10" cy="8.5" r="1.9" stroke="currentColor" strokeWidth="1.5" />
  </svg>
);

const ICON_CONTRACT = (
  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
    <rect x="3" y="6.5" width="14" height="9" rx="1.5" stroke="currentColor" strokeWidth="1.5" />
    <path d="M7 6.5V5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 13 5v1.5" stroke="currentColor" strokeWidth="1.5" />
    <path d="M3 10.5h14" stroke="currentColor" strokeWidth="1.5" />
  </svg>
);

const ICON_CALENDAR = (
  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
    <rect x="3.5" y="4.5" width="13" height="12" rx="1.5" stroke="currentColor" strokeWidth="1.5" />
    <path d="M3.5 8h13M7 3.5V6M13 3.5V6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
  </svg>
);

const ICON_EXTERNAL = (
  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
    <path d="M8 4.5H5.5A1.5 1.5 0 0 0 4 6v8.5A1.5 1.5 0 0 0 5.5 16H14a1.5 1.5 0 0 0 1.5-1.5V12" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    <path d="M11.5 4h4.5v4.5M15.5 4.5 9 11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

interface HeroFact {
  key: string;
  icon: ReactElement;
  text: string;
}

interface AsideFact {
  key: string;
  label: string;
  value: string;
  danger?: boolean;
}

function BackLink() {
  return (
    <Link href="/jobs" className={styles.backLink}>
      <span className={styles.backIcon}>{ICON_BACK}</span>
      Retour aux offres
    </Link>
  );
}

function JobDetailSkeleton() {
  return (
    <div className={styles.page}>
      <Container>
        <div className={styles.shell}>
          <div className={styles.backPlaceholder} />
          <div className={styles.article}>
            <div className={styles.hero}>
              <Skeleton height={26} width={120} radius="pill" />
              <Skeleton height={38} width="72%" />
              <Skeleton height={18} width="34%" />
              <Skeleton height={16} width="56%" />
              <Skeleton height={48} width={230} radius="pill" />
            </div>
            <div className={styles.layout}>
              <div className={styles.mainColumn}>
                <Skeleton height={22} width="40%" />
                <Skeleton height={220} radius="md" />
              </div>
              <div className={styles.aside}>
                <Skeleton height={150} radius="lg" />
                <Skeleton height={110} radius="lg" />
              </div>
            </div>
          </div>
        </div>
      </Container>
    </div>
  );
}

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const offerId = Number(params.id);
  const { isAuthenticated } = useAuth();

  const [job, setJob] = useState<JobOfferPublic | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    if (!Number.isFinite(offerId)) {
      setNotFound(true);
      return;
    }
    let cancelled = false;
    jobOffersService
      .get(offerId)
      .then((result) => {
        if (!cancelled) setJob(result);
      })
      .catch((error) => {
        if (cancelled) return;
        if (error instanceof ApiError && error.status === 404) {
          setNotFound(true);
        } else {
          setLoadError(genericErrorMessage(error));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [offerId]);

  if (notFound) {
    return (
      <div className={styles.page}>
        <Container>
          <div className={styles.stateBlock}>
            <h1 className={styles.stateTitle}>Offre introuvable</h1>
            <Alert variant="error">Cette offre n&rsquo;existe pas ou n&rsquo;est plus disponible.</Alert>
            <BackLink />
          </div>
        </Container>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className={styles.page}>
        <Container>
          <div className={styles.stateBlock}>
            <h1 className={styles.stateTitle}>Offre indisponible</h1>
            <Alert variant="error">{loadError}</Alert>
            <BackLink />
          </div>
        </Container>
      </div>
    );
  }

  if (!job) {
    return <JobDetailSkeleton />;
  }

  const publishedAt = formatDate(job.publication_date);
  const expiresAt = formatDate(job.expiration_date);
  const companyName = job.company_name?.trim() || null;
  const monogram = companyName ? companyName.charAt(0).toUpperCase() : null;

  // Purement presentationnel : sert a teinter le badge et la date d'expiration.
  // Aucune regle metier n'est derivee ici, le statut vient du backend.
  const expirationTime = job.expiration_date ? new Date(job.expiration_date).getTime() : NaN;
  const expirationPassed = !Number.isNaN(expirationTime) && expirationTime < Date.now();
  const isExpired = job.status !== "ACTIVE" || expirationPassed;

  const heroFacts: HeroFact[] = [
    job.location ? { key: "location", icon: ICON_LOCATION, text: job.location } : null,
    job.contract_type ? { key: "contract", icon: ICON_CONTRACT, text: job.contract_type } : null,
    publishedAt ? { key: "published", icon: ICON_CALENDAR, text: `Publiée le ${publishedAt}` } : null,
  ].filter((fact): fact is HeroFact => fact !== null);

  const asideFacts: AsideFact[] = [
    job.experience_level ? { key: "experience", label: "Expérience", value: job.experience_level } : null,
    job.education_level ? { key: "education", label: "Formation", value: job.education_level } : null,
    expiresAt ? { key: "expires", label: "Expire le", value: expiresAt, danger: expirationPassed } : null,
  ].filter((fact): fact is AsideFact => fact !== null);

  const hasDescription = Boolean(job.description_html);
  const hasSkills = job.skills.length > 0;
  const hasAside = asideFacts.length > 0 || hasSkills;
  const isTwoColumns = hasDescription && hasAside;

  const cta = (
    <a href={job.source_url} target="_blank" rel="noopener noreferrer" className={styles.cta}>
      Voir l&rsquo;offre originale
      <span className={styles.ctaIcon}>{ICON_EXTERNAL}</span>
      <span className={styles.srOnly}>(ouvre un nouvel onglet)</span>
    </a>
  );

  // Visiteur non connecte : connexion d'abord, puis retour au generateur (voir `letterReturn`, page de connexion).
  const letterCta = (
    <Link
      href={letterLoginHref(newLetterHref({ jobId: job.id }), isAuthenticated)}
      className={[styles.cta, styles.ctaSecondary].join(" ")}
    >
      Générer une lettre de motivation avec l&rsquo;IA
    </Link>
  );

  return (
    <div className={styles.page}>
      <Container>
        <div className={styles.shell}>
          <BackLink />

          <article className={styles.article}>
            <header className={styles.hero}>
              {job.category || isExpired ? (
                <div className={styles.badges}>
                  {job.category ? <span className={styles.badge}>{job.category}</span> : null}
                  {isExpired ? <span className={styles.badgeExpired}>Offre expirée</span> : null}
                </div>
              ) : null}

              <h1 className={styles.title}>{job.title}</h1>

              {companyName ? (
                <p className={styles.company}>
                  <span className={styles.monogram} aria-hidden="true">
                    {monogram}
                  </span>
                  {companyName}
                </p>
              ) : null}

              {heroFacts.length > 0 ? (
                <ul className={styles.heroFacts}>
                  {heroFacts.map((fact) => (
                    <li key={fact.key} className={styles.heroFact}>
                      <span className={styles.heroFactIcon}>{fact.icon}</span>
                      <span>{fact.text}</span>
                    </li>
                  ))}
                </ul>
              ) : null}

              <div className={styles.heroActions}>
                {cta}
                {letterCta}
                <p className={styles.source}>
                  Source&nbsp;: <span className={styles.sourceName}>{job.source}</span>
                </p>
              </div>
            </header>

            <div className={isTwoColumns ? styles.layout : styles.layoutStack}>
              <div className={styles.mainColumn}>
                <section aria-labelledby="job-description-title">
                  <h2 id="job-description-title" className={styles.sectionTitle}>
                    Description <span className="italic-serif">du poste</span>
                  </h2>
                  {job.description_html ? (
                    // La description vient d'un site tiers : elle est assainie cote
                    // backend avant stockage (allow-list stricte de balises, voir
                    // app/services/scraping/sanitize.py) - c'est la seule raison pour
                    // laquelle il est sûr de la rendre ici.
                    <div className={styles.description} dangerouslySetInnerHTML={{ __html: job.description_html }} />
                  ) : (
                    <div className={styles.noDescription}>
                      <p className={styles.noDescriptionText}>
                        Le détail complet de cette offre n&rsquo;a pas été repris ici. Consultez l&rsquo;annonce
                        d&rsquo;origine pour la description du poste et les modalités de candidature.
                      </p>
                      <a
                        href={job.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className={[styles.cta, styles.ctaSecondary].join(" ")}
                      >
                        Lire l&rsquo;annonce complète
                        <span className={styles.ctaIcon}>{ICON_EXTERNAL}</span>
                        <span className={styles.srOnly}>(ouvre un nouvel onglet)</span>
                      </a>
                    </div>
                  )}
                </section>
              </div>

              {hasAside ? (
                <aside className={styles.aside}>
                  {asideFacts.length > 0 ? (
                    <section className={styles.card} aria-labelledby="job-facts-title">
                      <h2 id="job-facts-title" className={styles.cardTitle}>
                        En bref
                      </h2>
                      <dl className={styles.facts}>
                        {asideFacts.map((fact) => (
                          <div key={fact.key} className={styles.fact}>
                            <dt className={styles.factLabel}>{fact.label}</dt>
                            <dd
                              className={[styles.factValue, fact.danger ? styles.factValueDanger : ""]
                                .filter(Boolean)
                                .join(" ")}
                            >
                              {fact.value}
                            </dd>
                          </div>
                        ))}
                      </dl>
                    </section>
                  ) : null}

                  {hasSkills ? (
                    <section className={styles.card} aria-labelledby="job-skills-title">
                      <h2 id="job-skills-title" className={styles.cardTitle}>
                        Compétences recherchées
                      </h2>
                      <ul className={styles.skills}>
                        {job.skills.map((skill) => (
                          <li key={skill} className={styles.skillChip}>
                            {skill}
                          </li>
                        ))}
                      </ul>
                    </section>
                  ) : null}
                </aside>
              ) : null}
            </div>
          </article>
        </div>
      </Container>
    </div>
  );
}
