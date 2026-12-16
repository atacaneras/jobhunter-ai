import { lazy, Suspense, useEffect, useState } from "react";
import {
  getMe,
  getNotifications,
  getUnreadNotificationCount,
  logout,
  markAllNotificationsRead,
  markNotificationRead,
  deleteNotification,
} from "./api";
import type { JobNotification, User } from "./api";
import AuthScreen from "./components/AuthScreen";
import "./style.css";
import "./responsive.css";

const ProfileTab = lazy(() => import("./components/ProfileTab"));
const JobsTab = lazy(() => import("./components/JobsTab"));
const ApplicationsTab = lazy(() => import("./components/ApplicationsTab"));
const AdminPanel = lazy(() => import("./components/AdminPanel"));

type Tab = "profile" | "jobs" | "applications" | "admin";

function TabLoading() {
  return (
    <section className="jobs-section" aria-busy="true" aria-label="Yükleniyor">
      <div className="jobs-list">
        <div className="skeleton-card" />
        <div className="skeleton-card" />
      </div>
    </section>
  );
}

function NotificationsBell({ onNavigate }: { onNavigate: (tab: Tab) => void }) {
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<JobNotification[]>([]);

  useEffect(() => {
    let cancelled = false;
    async function loadCount() {
      try {
        const result = await getUnreadNotificationCount();
        if (!cancelled) setUnread(result.count);
      } catch {
        // Bildirim sayisi alinamazsa zil yine de gosterilir.
      }
    }
    void loadCount();
    const timer = window.setInterval(() => void loadCount(), 60_000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  async function togglePanel() {
    const nextOpen = !open;
    setOpen(nextOpen);
    if (nextOpen) {
      try {
        setItems(await getNotifications(false));
      } catch {
        setItems([]);
      }
    }
  }

  async function handleMarkAllRead() {
    try {
      await markAllNotificationsRead();
      setUnread(0);
      setItems((previous) => previous.map((item) => ({ ...item, is_read: true })));
    } catch {
      // Sessiz gec
    }
  }

  async function handleOpen(item: JobNotification) {
    try {
      if (!item.is_read) {
        await markNotificationRead(item.id);
        setItems((prev) => prev.map((n) => n.id === item.id ? { ...n, is_read: true } : n));
        setUnread((c) => Math.max(0, c - 1));
      }
    } catch {}
    const jobId = typeof item.payload?.job_id === "string" ? item.payload.job_id : null;
    if (jobId) {
      sessionStorage.setItem("jh_open_job", jobId);
      onNavigate("jobs");
      setOpen(false);
      return;
    }
    if (item.kind === "follow_up") {
      onNavigate("applications");
      setOpen(false);
    }
  }

  async function handleDelete(id: string) {
    try {
      await deleteNotification(id);
      setItems((prev) => {
        const target = prev.find((n) => n.id === id);
        if (target && !target.is_read) setUnread((c) => Math.max(0, c - 1));
        return prev.filter((n) => n.id !== id);
      });
    } catch {}
  }

  return (
    <div className="notifications-bell-wrap">
      <button
        type="button"
        className="notifications-bell"
        aria-label={unread > 0 ? `Bildirimler (${unread} okunmamış)` : "Bildirimler"}
        aria-expanded={open}
        onClick={() => void togglePanel()}
      >
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" /></svg>
        {unread > 0 && <span className="notifications-badge">{unread > 99 ? "99+" : unread}</span>}
      </button>
      {open && (
        <div className="notifications-panel">
          <div className="notifications-panel-head">
            <strong>Bildirimler</strong>
            {unread > 0 && (
              <button type="button" onClick={() => void handleMarkAllRead()}>
                Tümünü okundu işaretle
              </button>
            )}
          </div>
          {items.length === 0 ? (
            <p className="notifications-empty">Henüz bildirimin yok.</p>
          ) : (
            <ul className="notifications-list">
              {items.map((item) => (
                <li key={item.id} className={item.is_read ? "" : "unread"}>
                  <button type="button" className="notification-open" onClick={() => void handleOpen(item)}>
                    <strong>{item.title}</strong>
                    {item.body && <span>{item.body}</span>}
                    <small>{new Date(item.created_at).toLocaleString("tr-TR")}</small>
                  </button>
                  <button type="button" className="notification-delete" aria-label="Bildirimi sil" onClick={() => void handleDelete(item.id)}>×</button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [activeTab, setActiveTab] = useState<Tab>("profile");

  useEffect(() => {
    const token = sessionStorage.getItem("access_token");

    if (!token) {
      setCheckingSession(false);
      return;
    }

    async function restoreSession() {
      try {
        const currentUser = await getMe();
        setUser(currentUser);
      } catch {
        await logout();
        setUser(null);
      } finally {
        setCheckingSession(false);
      }
    }

    void restoreSession();
  }, []);

  useEffect(() => {
    function handleAuthExpired() {
      setUser(null);
      setActiveTab("profile");
    }

    window.addEventListener("auth:expired", handleAuthExpired);

    return () => {
      window.removeEventListener("auth:expired", handleAuthExpired);
    };
  }, []);

  async function handleLogout() {
    await logout();
    setUser(null);
    setActiveTab("profile");
  }

  if (checkingSession) {
    return (
      <main className="loading-screen">
        <div className="spinner" />
        <p>Oturum kontrol ediliyor...</p>
      </main>
    );
  }

  if (!user) {
    return <AuthScreen onAuthenticated={setUser} />;
  }

  return (
    <main className="dashboard">
      <header className="topbar">
        <a className="brand" href="/">
          <span className="brand-icon">J</span>
          <span className="brand-name">JobHunter AI</span>
        </a>

        <div className="topbar-actions">
          <NotificationsBell onNavigate={setActiveTab} />
          <span className="topbar-email">{user.email}</span>
          <button className="logout-button" onClick={handleLogout}>
            Çıkış yap
          </button>
        </div>
      </header>

      <div className="dashboard-container">
        <nav className="dashboard-nav">
          <button
            type="button"
            className={activeTab === "profile" ? "active" : ""}
            onClick={() => setActiveTab("profile")}
          >
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"><circle cx="12" cy="8" r="4" /><path d="M4 21c1.5-4 5-6 8-6s6.5 2 8 6" /></svg>
            Profil
          </button>

          <button
            type="button"
            className={activeTab === "jobs" ? "active" : ""}
            onClick={() => setActiveTab("jobs")}
          >
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect x="3" y="7" width="18" height="13" rx="2" /><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" /><path d="M3 13h18" /></svg>
            İş İlanları
          </button>

          <button
            type="button"
            className={activeTab === "applications" ? "active" : ""}
            onClick={() => setActiveTab("applications")}
          >
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 3h12v18l-6-4.5L6 21z" /></svg>
            Başvurular
          </button>

          {user.is_admin && (
            <button
              type="button"
              className={activeTab === "admin" ? "active" : ""}
              onClick={() => setActiveTab("admin")}
            >
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"><path d="M4 8h9M19 8h1M4 16h3M13 16h7" /><circle cx="16" cy="8" r="2.2" /><circle cx="10" cy="16" r="2.2" /></svg>
              Yönetim
            </button>
          )}
        </nav>

        <Suspense fallback={<TabLoading />}>
          {activeTab === "profile" && <ProfileTab />}
          {activeTab === "jobs" && <JobsTab />}
          {activeTab === "applications" && <ApplicationsTab />}
          {activeTab === "admin" && user.is_admin && <AdminPanel />}
        </Suspense>
      </div>
    </main>
  );
}

export default App;
