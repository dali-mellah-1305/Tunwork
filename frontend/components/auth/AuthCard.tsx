import type { ReactNode } from "react";
import { Logo } from "@/components/ui/Logo";
import styles from "./AuthCard.module.css";

interface AuthCardProps {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
}

export function AuthCard({ title, subtitle, children, footer }: AuthCardProps) {
  return (
    <div className={styles.card}>
      <div className={styles.header}>
        <div style={{ display: "flex", justifyContent: "center", marginBottom: 20 }}>
          <Logo />
        </div>
        <h1 className={styles.title}>{title}</h1>
        <p className={styles.subtitle}>{subtitle}</p>
      </div>
      <div className={styles.form}>{children}</div>
      {footer ? <div className={styles.footerText}>{footer}</div> : null}
    </div>
  );
}
