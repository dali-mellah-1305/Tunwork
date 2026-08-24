import type { ReactNode } from "react";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import styles from "./layout.module.css";

export default function DashboardWithSidebarLayout({ children }: { children: ReactNode }) {
  return (
    <div className={styles.shell}>
      <aside className={styles.sidebarWrap}>
        <DashboardSidebar />
      </aside>
      <div className={styles.content}>{children}</div>
    </div>
  );
}
