import { useEffect, useState } from "react";
import { getMe, logout } from "./api";
import type { User } from "./api";
import AuthScreen from "./components/AuthScreen";
import ProfileTab from "./components/ProfileTab";
import JobsTab from "./components/JobsTab";
import ApplicationsTab from "./components/ApplicationsTab";
import AdminPanel from "./components/AdminPanel";
import "./style.css";

type Tab = "profile" | "jobs" | "applications" | "admin";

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
          JobHunter AI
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
            Profilim
          </button>

          <button
            type="button"
            className={activeTab === "jobs" ? "active" : ""}
            onClick={() => setActiveTab("jobs")}
          >
            İş İlanları
          </button>

          <button
            type="button"
            className={activeTab === "applications" ? "active" : ""}
            onClick={() => setActiveTab("applications")}
          >
            Başvurularım
          </button>

          {user.is_admin && (
            <button
              type="button"
              className={activeTab === "admin" ? "active" : ""}
              onClick={() => setActiveTab("admin")}
            >
              Admin
            </button>
          )}
        </nav>

        {activeTab === "profile" && <ProfileTab />}
        {activeTab === "jobs" && <JobsTab />}
        {activeTab === "applications" && <ApplicationsTab />}
        {activeTab === "admin" && user.is_admin && <AdminPanel />}
      </div>
    </main>
  );
}

export default App;
