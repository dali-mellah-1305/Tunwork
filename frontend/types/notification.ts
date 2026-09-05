export type NotificationLevel = "error" | "warning" | "info";

export interface AdminNotification {
  id: number;
  level: NotificationLevel;
  title: string;
  message: string;
  context: Record<string, unknown>;
  is_read: boolean;
  created_at: string;
}

export interface PaginatedAdminNotifications {
  items: AdminNotification[];
  total: number;
  page: number;
  page_size: number;
  unread_count: number;
}
