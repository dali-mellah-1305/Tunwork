import type { ReactNode } from "react";
import { AdminRoute } from "@/components/auth/AdminRoute";
import { AdminSidebar } from "@/components/admin/AdminSidebar";
import styles from "./layout.module.css";

export default function AdminLayout({ children }: { children: ReactNode }) {
  return (
    <AdminRoute>
      <div className={styles.shell}>
        <aside className={styles.sidebarWrap}>
          <AdminSidebar />
        </aside>
        <div className={styles.content}>{children}</div>
      </div>
    </AdminRoute>
  );
}
