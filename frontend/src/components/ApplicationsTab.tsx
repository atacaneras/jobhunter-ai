import { useEffect, useState } from "react";
import {
  deleteApplication,
  getApplications,
  updateApplication,
} from "../api";
import type { Application, ApplicationStatus } from "../api";

const statusLabels: Record<ApplicationStatus, string> = {
  saved: "Kaydedildi",
  applied: "Başvuruldu",
  interview: "Mülakat",
  offer: "Teklif",
  rejected: "Reddedildi",
  withdrawn: "Vazgeçildi",
};

const statusOptions = Object.keys(statusLabels) as ApplicationStatus[];

function formatDate(value: string | null) {
  if (!value) return "";
  return new Date(value).toLocaleDateString("tr-TR");
}

export default function ApplicationsTab() {
  const [applications, setApplications] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [savingId, setSavingId] = useState<string | null>(null);
  const [notesDrafts, setNotesDrafts] = useState<Record<string, string>>({});

  async function loadApplications() {
    setLoading(true);
    setError("");

    try {
      const data = await getApplications();
      setApplications(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Başvurular yüklenemedi."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadApplications();
  }, []);

  function replaceApplication(updated: Application) {
    setApplications((previous) =>
      previous.map((item) => (item.id === updated.id ? updated : item))
    );
  }

  async function handleStatusChange(
    application: Application,
    status: ApplicationStatus
  ) {
    setSavingId(application.id);
    setError("");
    setSuccess("");

    try {
      const updated = await updateApplication(application.id, { status });
      replaceApplication(updated);
      setSuccess("Başvuru durumu güncellendi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Durum güncellenemedi.");
    } finally {
      setSavingId(null);
    }
  }

  async function handleSaveNotes(application: Application) {
    const notes = notesDrafts[application.id] ?? application.notes ?? "";

    setSavingId(application.id);
    setError("");
    setSuccess("");

    try {
      const updated = await updateApplication(application.id, {
        notes: notes.trim() ? notes.trim() : null,
      });
      replaceApplication(updated);
      setSuccess("Not kaydedildi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Not kaydedilemedi.");
    } finally {
      setSavingId(null);
    }
  }

  async function handleFollowUp(application: Application, value: string) {
    setSavingId(application.id);
    setError("");
    setSuccess("");

    try {
      const updated = await updateApplication(application.id, {
        follow_up_at: value ? `${value}T00:00:00Z` : null,
      });
      replaceApplication(updated);
      setSuccess("Takip tarihi güncellendi.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Takip tarihi güncellenemedi."
      );
    } finally {
      setSavingId(null);
    }
  }

  async function handleDelete(application: Application) {
    if (!window.confirm("Bu başvuru kaydını silmek istediğine emin misin?")) {
      return;
    }

    setSavingId(application.id);
    setError("");
    setSuccess("");

    try {
      await deleteApplication(application.id);
      setApplications((previous) =>
        previous.filter((item) => item.id !== application.id)
      );
      setSuccess("Başvuru kaydı silindi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kayıt silinemedi.");
    } finally {
      setSavingId(null);
    }
  }

  return (
    <section className="applications-section">
      <div className="dashboard-heading">
        <div>
          <span className="eyebrow">BAŞVURU TAKİBİ</span>
          <h1>Başvurularım</h1>
          <p>
            Kaydettiğin ve başvurduğun ilanları, durumlarını ve notlarını tek
            yerden takip et.
          </p>
        </div>
        <span>{applications.length} kayıt</span>
      </div>

      {error && <div className="message error">{error}</div>}
      {success && <div className="message success">{success}</div>}

      {loading ? (
        <div className="profile-loading">
          <div className="spinner" />
          <p>Başvurular yükleniyor...</p>
        </div>
      ) : applications.length === 0 ? (
        <div className="empty-state">
          Henüz başvuru kaydın yok. İş İlanları sekmesinden bir ilanı
          kaydedebilir veya "Başvurdum" olarak işaretleyebilirsin.
        </div>
      ) : (
        <div className="applications-list">
          {applications.map((application) => (
            <article className="application-card" key={application.id}>
              <div className="application-card-header">
                <div>
                  <h3>{application.job_title}</h3>
                  <p>{application.company}</p>
                </div>

                <select
                  value={application.status}
                  disabled={savingId === application.id}
                  onChange={(event) =>
                    void handleStatusChange(
                      application,
                      event.target.value as ApplicationStatus
                    )
                  }
                >
                  {statusOptions.map((status) => (
                    <option value={status} key={status}>
                      {statusLabels[status]}
                    </option>
                  ))}
                </select>
              </div>

              <div className="application-meta">
                <span>{application.source}</span>
                <span>Kayıt: {formatDate(application.created_at)}</span>
                {application.applied_at && (
                  <span>Başvuru: {formatDate(application.applied_at)}</span>
                )}
                <a
                  href={application.application_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  İlanı aç →
                </a>
              </div>

              <div className="application-fields">
                <div className="profile-field">
                  <label>Notlar</label>
                  <textarea
                    rows={3}
                    value={
                      notesDrafts[application.id] ?? application.notes ?? ""
                    }
                    onChange={(event) =>
                      setNotesDrafts((previous) => ({
                        ...previous,
                        [application.id]: event.target.value,
                      }))
                    }
                    placeholder="Görüşme notları, iletişim bilgileri..."
                  />
                  <button
                    type="button"
                    className="application-save-button"
                    disabled={savingId === application.id}
                    onClick={() => void handleSaveNotes(application)}
                  >
                    Notu kaydet
                  </button>
                </div>

                <div className="profile-field">
                  <label>Takip tarihi</label>
                  <input
                    type="date"
                    value={
                      application.follow_up_at
                        ? application.follow_up_at.slice(0, 10)
                        : ""
                    }
                    onChange={(event) =>
                      void handleFollowUp(application, event.target.value)
                    }
                  />
                </div>
              </div>

              {application.events.length > 0 && (
                <div className="application-timeline">
                  {application.events.map((event) => (
                    <span key={event.id}>
                      {statusLabels[event.status]} ·{" "}
                      {formatDate(event.created_at)}
                    </span>
                  ))}
                </div>
              )}

              <button
                type="button"
                className="application-delete-button"
                disabled={savingId === application.id}
                onClick={() => void handleDelete(application)}
              >
                Kaydı sil
              </button>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
