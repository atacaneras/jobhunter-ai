import { useState } from "react";
import type { FormEvent } from "react";
import { getMe, login, register } from "../api";
import type { User } from "../api";

type Mode = "login" | "register";

type AuthScreenProps = {
  onAuthenticated: (user: User) => void;
};

export default function AuthScreen({ onAuthenticated }: AuthScreenProps) {
  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");
    setLoading(true);

    try {
      if (mode === "register") {
        await register(email, password);
        await login(email, password);
        setSuccess("Hesabın başarıyla oluşturuldu.");
      } else {
        await login(email, password);
      }

      const currentUser = await getMe();
      setPassword("");
      onAuthenticated(currentUser);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Bir hata oluştu.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-layout">
      <section className="brand-panel">
        <div className="brand-panel-content">
          <a className="brand brand-light" href="/">
            <span className="brand-icon">J</span>
            JobHunter AI
          </a>

          <div className="hero-copy">
            <span className="eyebrow">YOUR NEXT OPPORTUNITY</span>
            <h1>
              Doğru işi bulmak,
              <br />
              artık daha <span>akıllı.</span>
            </h1>
            <p>
              Kariyer hedeflerini belirle. Sana uygun fırsatları keşfet.
              İş arama sürecini yapay zekâ ile yönet.
            </p>
          </div>

          <div className="feature-list">
            <div><span>✦</span> Sana özel iş eşleştirme</div>
            <div><span>✦</span> Akıllı CV analizi</div>
            <div><span>✦</span> Tek merkezden başvuru takibi</div>
          </div>
        </div>
        <div className="panel-decoration decoration-one" />
        <div className="panel-decoration decoration-two" />
      </section>

      <section className="form-panel">
        <div className="auth-box">
          <div className="mobile-brand">
            <span className="brand-icon">J</span>
            JobHunter AI
          </div>

          <div className="form-heading">
            <span className="eyebrow">JOBHUNTER AI'YA KATIL</span>
            <h2>{mode === "login" ? "Tekrar hoş geldin" : "Hesabını oluştur"}</h2>
            <p>
              {mode === "login"
                ? "Devam etmek için hesabına giriş yap."
                : "Yeni kariyer yolculuğun için ilk adımı at."}
            </p>
          </div>

          <div className="mode-switch">
            <button
              className={mode === "login" ? "active" : ""}
              onClick={() => {
                setMode("login");
                setError("");
                setSuccess("");
              }}
              type="button"
            >
              Giriş yap
            </button>
            <button
              className={mode === "register" ? "active" : ""}
              onClick={() => {
                setMode("register");
                setError("");
                setSuccess("");
              }}
              type="button"
            >
              Kayıt ol
            </button>
          </div>

          <form onSubmit={handleSubmit}>
            <label htmlFor="email">E-posta adresi</label>
            <input
              id="email"
              type="email"
              placeholder="ornek@email.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              required
            />

            <label htmlFor="password">Şifre</label>
            <input
              id="password"
              type="password"
              placeholder="En az 8 karakter"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              minLength={8}
              required
            />

            {error && <div className="message error">{error}</div>}
            {success && <div className="message success">{success}</div>}

            <button className="submit-button" type="submit" disabled={loading}>
              {loading
                ? "Lütfen bekle..."
                : mode === "login"
                  ? "Giriş yap"
                  : "Hesabımı oluştur"}
              {!loading && <span>→</span>}
            </button>
          </form>

          <p className="form-footer">
            Devam ederek JobHunter AI kullanım koşullarını kabul etmiş olursun.
          </p>
        </div>
      </section>
    </main>
  );
}
