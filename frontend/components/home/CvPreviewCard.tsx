import styles from "./CvPreviewCard.module.css";

export function CvPreviewCard() {
  return (
    <div className={styles.wrapper}>
      <div className={styles.card} aria-hidden="true">
        <div className={styles.avatarRow}>
          <div className={styles.avatar} />
          <div style={{ flex: 1 }}>
            <div className={styles.nameLine} />
            <div className={styles.roleLine} />
          </div>
        </div>
        <div className={styles.block} style={{ width: "100%" }} />
        <div className={styles.block} style={{ width: "92%" }} />
        <div className={styles.block} style={{ width: "78%" }} />
        <div className={styles.block} style={{ width: "85%", marginTop: 14 }} />
        <div className={styles.block} style={{ width: "60%" }} />
      </div>

      <span className={[styles.badge, styles.badgeScore].join(" ")}>
        <span className={styles.dot} />
        Score ATS : 92/100
      </span>
      <span className={[styles.badge, styles.badgeMatch].join(" ")}>
        ✓ Adapté à l&apos;offre « Product Manager »
      </span>
    </div>
  );
}
