"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { Container } from "@/components/layout/Container";
import { CoverLetterWizard } from "@/components/cover-letter/CoverLetterWizard";
import { readNewLetterParams } from "@/utils/coverLetter";
import styles from "../page.module.css";

function NewLetterContent() {
  const searchParams = useSearchParams();
  // La cle force un assistant neuf quand l'offre visee change (navigation depuis une autre offre).
  const params = readNewLetterParams(searchParams);
  const key = `${params.jobId ?? ""}|${params.jobUrl ?? ""}`;
  return <CoverLetterWizard key={key} params={params} />;
}

export default function NewCoverLetterPage() {
  return (
    <Container className={[styles.page, styles.narrow].join(" ")}>
      <div className={styles.header}>
        <div>
          <h1 className={styles.title}>
            Lettre de <span className="italic-serif">motivation</span>
          </h1>
          <p className={styles.subtitle}>
            Générez une lettre personnalisée à partir de votre CV et de l&rsquo;offre, retouchez-la, puis exportez-la.
          </p>
        </div>
      </div>
      <Suspense fallback={null}>
        <NewLetterContent />
      </Suspense>
    </Container>
  );
}
