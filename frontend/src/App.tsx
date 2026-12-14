import { lazy, Suspense, useEffect, useState } from "react";
import { getMe, logout } from "./api";
import type { User } from "./api";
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
