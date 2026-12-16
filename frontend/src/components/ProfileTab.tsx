import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { getProfile, updateProfile } from "../api";
import type { UserProfile } from "../api";
import { emptyProfile, profileToForm } from "../types";
import type { ProfileForm } from "../types";
import TagField from "./TagField";
import ChoiceGroup from "./ChoiceGroup";
import ResumeManager from "./ResumeManager";
import CareerHistory from "./CareerHistory";
import {
  clearSession,
  getSecurityMe,
  logoutAll,
  resendVerification,
  verifyEmail,
} from "../securityApi";
import type { SecurityUser } from "../securityApi";
import "./Security.css";

const ONBOARDING_KEY = "jh_onboarding_done_v1";

export default function ProfileTab() {
  const [onboardingDismissed, setOnboardingDismissed] = useState(
    () => localStorage.getItem(ONBOARDING_KEY) === "1"
  );
  const [profileForm, setProfileForm] = useState<ProfileForm>(emptyProfile);
  const [profileLoading, setProfileLoading] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [careerRefreshKey, setCareerRefreshKey] = useState(0);

  async function loadProfile() {
    setProfileLoading(true);
    try {
      const profile = await getProfile();
      setProfileForm(profileToForm(profile));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Profil bilgileri yüklenemedi."
      );
    } finally {
      setProfileLoading(false);
    }
  }

  function updateField<K extends keyof ProfileForm>(
    field: K,
    value: ProfileForm[K]
  ) {
    setProfileForm((previous) => ({
      ...previous,
      [field]: value,
    }));
  }

  async function handleProfileSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");
    setSavingProfile(true);

    if (
      profileForm.salary_min !== null &&
      profileForm.salary_max !== null &&
      profileForm.salary_min > profileForm.salary_max
    ) {
      setError("Minimum maaş, maksimum maaştan büyük olamaz.");
      setSavingProfile(false);
      return;
    }

    try {
      const savedProfile = await updateProfile(profileForm);
      setProfileForm(profileToForm(savedProfile));
      setSuccess("Profil bilgilerin başarıyla kaydedildi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Profil kaydedilemedi.");
    } finally {
      setSavingProfile(false);
    }
  }

  useEffect(() => {
    void loadProfile();
  }, []);

  const completenessChecks = [
    { label: "ad soyad", done: (profileForm.full_name ?? "").trim().length > 0 },
    { label: "profesyonel başlık", done: (profileForm.headline ?? "").trim().length > 0 },
    { label: "hakkında yazısı (en az 30 karakter)", done: (profileForm.summary ?? "").trim().length >= 30 },
    { label: "deneyim seviyesi", done: profileForm.experience_level !== "" },
    { label: "en az 3 yetenek", done: profileForm.skills.length >= 3 },
    { label: "hedef pozisyon", done: profileForm.target_job_titles.length >= 1 },
    { label: "konum tercihi", done: profileForm.preferred_locations.length >= 1 },
    { label: "çalışma modeli", done: profileForm.work_modes.length >= 1 },
  ];
  const completedCount = completenessChecks.filter((check) => check.done).length;
  const completeness = Math.round((completedCount / completenessChecks.length) * 100);
  const missingLabels = completenessChecks
    .filter((check) => !check.done)
    .map((check) => check.label);

  return (
    <>
              <section className="dashboard-heading">
                <div>
                  <span className="welcome-tag">KİŞİSEL İŞ ASİSTANIN</span>
                  <h1>İş arama profilin</h1>
                  <p>
                    Hedeflerini ve tercihlerini belirle. Sana uygun fırsatları
                    bulmamıza yardımcı ol.
                  </p>
                </div>
                <div className="profile-status">
                  <span className="status-dot" />
                  Profil düzenleme
                </div>
              </section>

              {!profileLoading && !onboardingDismissed && completeness < 100 && (
                <section className="profile-section onboarding-card">
                  <div className="onboarding-head">
                    <div>
                      <span className="eyebrow">HIZLI BAŞLANGIÇ</span>
                      <h2>Profilini 3 adımda güçlendir</h2>
                      <p>Eşleşme kalitesi ve ön yazılar bu bilgilere göre kişiselleşir.</p>
                    </div>
                    <button
                      type="button"
                      className="admin-secondary-button"
                      onClick={() => {
                        localStorage.setItem(ONBOARDING_KEY, "1");
                        setOnboardingDismissed(true);
                      }}
                    >
                      Gizle
                    </button>
                  </div>
                  <ol className="onboarding-steps">
                    <li className={profileForm.skills.length >= 3 ? "done" : ""}>
                      <strong>1. CV yükle ve analiz et</strong>
                      <span>CV’ni yükle, “CV’yi analiz et” de; bulunanları seçip profile kaydet.</span>
                    </li>
                    <li className={(profileForm.target_job_titles.length >= 1 && profileForm.experience_level !== "") ? "done" : ""}>
                      <strong>2. Hedefini belirle</strong>
                      <span>Hedef pozisyon ve deneyim seviyeni ekle.</span>
                    </li>
                    <li className={(profileForm.preferred_locations.length >= 1 || profileForm.work_modes.length >= 1) ? "done" : ""}>
                      <strong>3. Tercihlerini ekle</strong>
                      <span>Konum/çalışma modeli tercihi, sana uyan ilanları öne çıkarır.</span>
                    </li>
                  </ol>
                </section>
              )}

              {!profileLoading && (
              <section className="profile-section completeness-card">
                <div className="completeness-head">
                  <h2>Profil tamamlama</h2>
                  <span>%{completeness}</span>
                </div>
                <div
                  className="completeness-bar"
                  role="progressbar"
                  aria-valuenow={completeness}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-label={`Profil tamamlama: %${completeness}`}
                >
                  <div style={{ width: `${completeness}%` }} />
                </div>
                                <p>
                  {completeness === 100
                    ? "Profilin tamam. Eşleşmelerin en iyi hâlinde."
                    : `Eksikler: ${missingLabels.join(", ")}.`}
                </p>
                {completeness < 100 && (
                  <p className="completeness-tip">
                    Eşleşme skorunu artırmak için önce becerileri, hedef pozisyonu ve deneyim seviyesini doldur.
                  </p>
                )}
              </section>
              )}

              {error && <div className="message error">{error}</div>}
              {success && <div className="message success">{success}</div>}

      <ResumeManager
        onProfileUpdated={(profile: UserProfile) =>
          setProfileForm(profileToForm(profile))
        }
        onCareerChanged={() => setCareerRefreshKey((key) => key + 1)}
      />

              {profileLoading ? (
                <div className="profile-loading">
                  <div className="spinner" />
                  <p>Profil bilgilerin yükleniyor...</p>
                </div>
              ) : (
                <form className="profile-form" onSubmit={handleProfileSave}>
                  <section className="profile-section">  <div className="section-heading">
                    <span className="section-number">01</span>
                    <div>
                      <h2>Kişisel bilgiler</h2>
                      <p>Kendini ve profesyonel geçmişini kısaca tanıt.</p>
                    </div>
                  </div>

                    <div className="profile-grid">
                      <div className="profile-field">
                        <label htmlFor="full_name">Ad soyad</label>
                        <input
                          id="full_name"
                          value={profileForm.full_name ?? ""}
                          onChange={(e) => updateField("full_name", e.target.value)}
                          placeholder="Adın ve soyadın"
                        />
                      </div>

                      <div className="profile-field">
                        <label htmlFor="headline">Profesyonel başlık</label>
                        <input
                          id="headline"
                          value={profileForm.headline ?? ""}
                          onChange={(e) => updateField("headline", e.target.value)}
                          placeholder="Örn. Product Manager, Accountant, Designer"
                        />
                      </div>

                      <div className="profile-field full-width">
                        <label htmlFor="summary">Hakkında</label>
                        <textarea
                          id="summary"
                          rows={4}
                          value={profileForm.summary ?? ""}
                          onChange={(e) => updateField("summary", e.target.value)}
                          placeholder="Deneyimini, uzmanlık alanlarını ve kariyer hedeflerini anlat..."
                        />
                      </div>

                      <div className="profile-field">
                        <label htmlFor="experience_level">Deneyim seviyesi</label>
                        <select
                          id="experience_level"
                          value={profileForm.experience_level ?? ""}
                          onChange={(e) => updateField("experience_level", e.target.value)}
                        >
                          <option value="">Seçiniz</option>
                          <option value="intern">Stajyer</option>
                          <option value="entry">Başlangıç (0-2 yıl)</option>
                          <option value="junior">Genç (1-3 yıl)</option>
                          <option value="mid">Orta seviye</option>
                          <option value="senior">Kıdemli</option>
                          <option value="lead">Ekip lideri</option>
                          <option value="executive">Üst düzey yönetici</option>
                        </select>
                      </div>
                    </div>
                  </section>

                  <section className="profile-section">
                    <div className="section-heading">
                      <span className="section-number">02</span>
                      <div>
                        <h2>Yetenekler ve hedefler</h2>
                        <p>İş eşleştirmesinde kullanacağımız bilgileri ekle.</p>
                      </div>
                    </div>

                    <div className="profile-stack">
                      <TagField
                        label="Beceriler"
                        placeholder="Örn. Project Management"
                        values={profileForm.skills}
                        onChange={(values) => updateField("skills", values)}
                      />
                      <TagField
                        label="Hedef pozisyonlar"
                        placeholder="Örn. Business Analyst"
                        values={profileForm.target_job_titles}
                        onChange={(values) => updateField("target_job_titles", values)}
                      />
                      <TagField
                        label="Tercih edilen lokasyonlar"
                        placeholder="Örn. İstanbul, Germany, Remote"
                        values={profileForm.preferred_locations}
                        onChange={(values) => updateField("preferred_locations", values)}
                      />
                      <TagField
                        label="Bildiğin diller"
                        placeholder="Örn. English - B2"
                        values={profileForm.languages}
                        onChange={(values) => updateField("languages", values)}
                      />
                    </div>
                  </section>

                  <section className="profile-section">
                    <div className="section-heading">
                      <span className="section-number">03</span>
                      <div>
                        <h2>Çalışma tercihleri</h2>
                        <p>Nasıl ve hangi koşullarda çalışmak istediğini belirt.</p>
                      </div>
                    </div>

                    <div className="profile-stack">
                      <ChoiceGroup
                        label="Çalışma modeli"
                        options={["remote", "hybrid", "office"]}
                        values={profileForm.work_modes}
                        onChange={(values) => updateField("work_modes", values)}
                      />
                      <ChoiceGroup
                        label="İstihdam türü"
                        options={["full-time", "part-time", "contract", "freelance", "internship"]}
                        values={profileForm.employment_types}
                        onChange={(values) => updateField("employment_types", values)}
                      />
                    </div>

                    <div className="profile-grid salary-grid">
                      <div className="profile-field">
                        <label htmlFor="salary_min">Minimum maaş</label>
                        <input
                          id="salary_min"
                          type="number"
                          min="0"
                          value={profileForm.salary_min ?? ""}
                          onChange={(e) =>
                            updateField(
                              "salary_min",
                              e.target.value === "" ? null : Number(e.target.value)
                            )
                          }
                          placeholder="Örn. 3000"
                        />
                      </div>

                      <div className="profile-field">
                        <label htmlFor="salary_max">Maksimum maaş</label>
                        <input
                          id="salary_max"
                          type="number"
                          min="0"
                          value={profileForm.salary_max ?? ""}
                          onChange={(e) =>
                            updateField(
                              "salary_max",
                              e.target.value === "" ? null : Number(e.target.value)
                            )
                          }
                          placeholder="Örn. 5000"
                        />
                      </div>

                      <div className="profile-field">
                        <label htmlFor="salary_currency">Para birimi</label>
                        <select
                          id="salary_currency"
                          value={profileForm.salary_currency}
                          onChange={(e) => updateField("salary_currency", e.target.value)}
                        >
                          <option value="USD">USD</option>
                          <option value="EUR">EUR</option>
                          <option value="TRY">TRY</option>
                          <option value="GBP">GBP</option>
                        </select>
                      </div>
                    </div>

                    <label className="relocation-option">
                      <input
                        type="checkbox"
                        checked={profileForm.open_to_relocation}
                        onChange={(e) => updateField("open_to_relocation", e.target.checked)}
                      />
                      <span>
                        <strong>Taşınmaya açığım</strong>
                        <small>Farklı bir şehir veya ülkeye taşınmayı değerlendirebilirim.</small>
                      </span>
                    </label>
                  </section>

      <CareerHistory refreshKey={careerRefreshKey} />

                  <div className="profile-save-bar">
                    <span>Değişikliklerini kaydetmeyi unutma.</span>
                    <button className="save-profile-button" type="submit" disabled={savingProfile}>
                      {savingProfile ? "Kaydediliyor..." : "Profili kaydet"}
                      {!savingProfile && <span>→</span>}
                    </button>
                  </div>
                </form>
              )}

      <SecurityCard />
    </>
  );
}

function SecurityCard() {
  const [securityUser, setSecurityUser] = useState<SecurityUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [devToken, setDevToken] = useState("");
  const [verifyToken, setVerifyToken] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadSecurityUser() {
      try {
        const currentUser = await getSecurityMe();
        if (!cancelled) setSecurityUser(currentUser);
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Güvenlik bilgileri yüklenemedi."
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void loadSecurityUser();

    return () => {
      cancelled = true;
    };
  }, []);

  async function handleResend() {
    setError("");
    setMessage("");
    setDevToken("");
    setSending(true);

    try {
      const response = await resendVerification();
      setMessage(response.message);

      if (response.dev_token) {
        setDevToken(response.dev_token);
        setVerifyToken(response.dev_token);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Doğrulama gönderilemedi."
      );
    } finally {
      setSending(false);
    }
  }

  async function handleVerify() {
    if (!verifyToken.trim()) {
      setError("Doğrulama kodunu gir.");
      return;
    }

    setError("");
    setMessage("");
    setVerifying(true);

    try {
      const response = await verifyEmail(verifyToken.trim());
      setMessage(response.message);
      setDevToken("");
      setVerifyToken("");
      setSecurityUser((previous) =>
        previous ? { ...previous, email_verified: true } : previous
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "E-posta doğrulanamadı."
      );
    } finally {
      setVerifying(false);
    }
  }

  async function handleLogoutAll() {
    if (
      !window.confirm(
        "Tüm cihazlardaki oturumlar kapatılacak. Devam etmek istiyor musun?"
      )
    ) {
      return;
    }

    setError("");
    setMessage("");
    setSigningOut(true);

    try {
      await logoutAll();
      clearSession();
      window.location.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Çıkış yapılamadı.");
      setSigningOut(false);
    }
  }

  const verified = securityUser?.email_verified === true;

  return (
    <section className="security-card">
      <div className="security-card-head">
        <div>
          <span className="security-eyebrow">HESAP GÜVENLİĞİ</span>
          <h2>Güvenlik</h2>
          <p>E-posta doğrulamasını yönet ve tüm oturumları kapat.</p>
        </div>
        {securityUser && (
          <span
            className={
              verified
                ? "security-badge verified"
                : "security-badge pending"
            }
          >
            {verified ? "Doğrulanmış" : "Doğrulanmadı"}
          </span>
        )}
      </div>

      {loading && <p className="security-muted">Yükleniyor...</p>}

      {!loading && securityUser && (
        <div className="security-row">
          <div className="security-identity">
            <span className="security-label">E-posta adresi</span>
            <strong>{securityUser.email}</strong>
          </div>

          {!verified && (
            <div className="security-actions">
              <button
                className="security-button"
                type="button"
                onClick={handleResend}
                disabled={sending}
              >
                {sending ? "Gönderiliyor..." : "Doğrulama gönder"}
              </button>
            </div>
          )}
        </div>
      )}

      {!verified && !loading && (
        <div className="security-verify">
          <label htmlFor="verify-token">Doğrulama kodu</label>
          <div className="security-token-row">
            <input
              id="verify-token"
              value={verifyToken}
              onChange={(e) => setVerifyToken(e.target.value)}
              placeholder="E-postandaki kodu yapıştır"
              autoComplete="one-time-code"
            />
            <button
              className="security-button"
              type="button"
              onClick={handleVerify}
              disabled={verifying}
            >
              {verifying ? "Doğrulanıyor..." : "Doğrula"}
            </button>
          </div>
          {devToken && (
            <p className="security-muted">
              Geliştirme modu: doğrulama kodu otomatik dolduruldu.
            </p>
          )}
        </div>
      )}

      {message && <div className="message success">{message}</div>}
      {error && <div className="message error">{error}</div>}

      <div className="security-danger">
        <div>
          <strong>Tüm cihazlardan çıkış yap</strong>
          <p>
            Aktif tüm oturumlar kapatılır ve yeniden giriş yapman gerekir.
          </p>
        </div>
        <button
          className="security-button danger"
          type="button"
          onClick={handleLogoutAll}
          disabled={signingOut}
        >
          {signingOut ? "Çıkış yapılıyor..." : "Tüm cihazlardan çıkış yap"}
        </button>
      </div>
    </section>
  );
}
