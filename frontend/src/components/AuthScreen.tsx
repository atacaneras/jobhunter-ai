import { useState } from "react";
import type { FormEvent } from "react";
import { getMe, login, register } from "../api";
import type { User } from "../api";
import { forgotPassword, resetPassword } from "../securityApi";
import "./Security.css";

type Mode = "login" | "register";
type ForgotStep = "request" | "reset" | "done";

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

  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotStep, setForgotStep] = useState<ForgotStep>("request");
  const [forgotLoading, setForgotLoading] = useState(false);
  const [forgotError, setForgotError] = useState("");
  const [forgotMessage, setForgotMessage] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [devToken, setDevToken] = useState("");

  function openForgot() {
    setForgotOpen(true);
    setForgotStep("request");
    setForgotError("");
    setForgotMessage("");
    setResetToken("");
    setNewPassword("");
    setDevToken("");
    setError("");
    setSuccess("");
  }

  function closeForgot() {
    setForgotOpen(false);
    setForgotStep("request");
    setForgotError("");
    setForgotMessage("");
    setResetToken("");
    setNewPassword("");
    setDevToken("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");
    setLoading(true);

    try {
      if (mode === "register") {
        await register(email, password);
        await login(email, password);
        setSuccess(
          "Hesabın başarıyla oluşturuldu. E-posta doğrulamasını profilindeki Güvenlik kartından yapabilirsin."
        );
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

  async function handleForgotRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setForgotError("");
    setForgotMessage("");
    setForgotLoading(true);

    try {
      const response = await forgotPassword(email);

      setForgotMessage(response.message);

      if (response.dev_token) {
        setDevToken(response.dev_token);
        setResetToken(response.dev_token);
      }

      setForgotStep("reset");
    } catch (err) {
      setForgotError(
        err instanceof Error ? err.message : "Talep gönderilemedi."
      );
    } finally {
      setForgotLoading(false);
    }
  }

  async function handleResetSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setForgotError("");
    setForgotLoading(true);

    try {
      const response = await resetPassword(resetToken, newPassword);

      setForgotMessage(response.message);
      setForgotStep("done");
      setResetToken("");
      setNewPassword("");
      setDevToken("");
      setPassword("");
    } catch (err) {
      setForgotError(
        err instanceof Error ? err.message : "Şifre güncellenemedi."
      );
    } finally {
      setForgotLoading(false);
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
            <span className="eyebrow">SONRAKİ FIRSATIN</span>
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

          {forgotOpen ? (
            <>
              <div className="form-heading">
                <span className="eyebrow">HESAP GÜVENLİĞİ</span>
                <h2>
                  {forgotStep === "done"
                    ? "Şifren güncellendi"
                    : "Şifreni sıfırla"}
                </h2>
                <p>
                  {forgotStep === "request"
                    ? "E-posta adresini gir, sana bir sıfırlama kodu gönderelim."
                    : forgotStep === "reset"
                      ? "E-postandaki kodu ve yeni şifreni gir."
                      : "Yeni şifrenle giriş yapabilirsin."}
                </p>
              </div>

              {forgotStep === "request" && (
                <form onSubmit={handleForgotRequest}>
                  <label htmlFor="forgot-email">E-posta adresi</label>
                  <input
                    id="forgot-email"
                    type="email"
                    placeholder="ornek@email.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    autoComplete="email"
                    required
                  />

                  {forgotError && (
                    <div className="message error">{forgotError}</div>
                  )}

                  <button
                    className="submit-button"
                    type="submit"
                    disabled={forgotLoading}
                  >
                    {forgotLoading
                      ? "Lütfen bekle..."
                      : "Sıfırlama kodu gönder"}
                    {!forgotLoading && <span>→</span>}
                  </button>
                </form>
              )}

              {forgotStep === "reset" && (
                <form onSubmit={handleResetSubmit}>
                  {forgotMessage && (
                    <div className="message info">{forgotMessage}</div>
                  )}

                  <label htmlFor="reset-token">Sıfırlama kodu</label>
                  <input
                    id="reset-token"
                    type="text"
                    placeholder="E-postandaki kodu yapıştır"
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    autoComplete="one-time-code"
                    required
                  />

                  {devToken && (
                    <p className="dev-token-hint">
                      Geliştirme modu: kod otomatik dolduruldu.
                    </p>
                  )}

                  <label htmlFor="new-password">Yeni şifre</label>
                  <input
                    id="new-password"
                    type="password"
                    placeholder="En az 8 karakter"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    autoComplete="new-password"
                    minLength={8}
                    required
                  />

                  {forgotError && (
                    <div className="message error">{forgotError}</div>
                  )}

                  <button
                    className="submit-button"
                    type="submit"
                    disabled={forgotLoading}
                  >
                    {forgotLoading ? "Lütfen bekle..." : "Şifremi güncelle"}
                    {!forgotLoading && <span>→</span>}
                  </button>
                </form>
              )}

              {forgotStep === "done" && (
                <div className="forgot-panel">
                  {forgotMessage && (
                    <div className="message success">{forgotMessage}</div>
                  )}

                  <button
                    className="submit-button"
                    type="button"
                    onClick={closeForgot}
                  >
                    Girişe dön<span>→</span>
                  </button>
                </div>
              )}

              {forgotStep !== "done" && (
                <button
                  className="forgot-link back-link"
                  type="button"
                  onClick={closeForgot}
                >
                  ← Girişe dön
                </button>
              )}
            </>
          ) : (
            <>
              <div className="form-heading">
                <span className="eyebrow">JOBHUNTER AI'YA KATIL</span>
                <h2>
                  {mode === "login" ? "Tekrar hoş geldin" : "Hesabını oluştur"}
                </h2>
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
                  autoComplete={
                    mode === "login" ? "current-password" : "new-password"
                  }
                  minLength={8}
                  required
                />

                {mode === "login" && (
                  <button
                    className="forgot-link"
                    type="button"
                    onClick={openForgot}
                  >
                    Şifremi unuttum
                  </button>
                )}

                {error && <div className="message error">{error}</div>}
                {success && <div className="message success">{success}</div>}

                <button
                  className="submit-button"
                  type="submit"
                  disabled={loading}
                >
                  {loading
                    ? "Lütfen bekle..."
                    : mode === "login"
                      ? "Giriş yap"
                      : "Hesabımı oluştur"}
                  {!loading && <span>→</span>}
                </button>
              </form>

              <p className="auth-note">
                <strong>E-postanı doğrula:</strong> Kayıt sonrası e-posta
                doğrulaması yapabilirsin. Giriş için doğrulama zorunlu
                değildir.
              </p>
            </>
          )}

          <p className="form-footer">
            Devam ederek JobHunter AI kullanım koşullarını kabul etmiş olursun.
          </p>
        </div>
      </section>
    </main>
  );
}
