import { useEffect, useMemo, useState } from "react";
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

function isDue(value: string | null) {
  if (!value) return false;
  const today = new Date().toISOString().slice(0, 10);
  return value.slice(0, 10) <= today;
}

function isClosed(status: ApplicationStatus) {
  return status === "rejected" || status === "withdrawn";
}

export function applicationsToCsv(applications: Application[]): string {
  const headers = [
    "Başlık",
    "Şirket",
    "Durum",
    "Kaynak",
    "URL",
    "Kayıt Tarihi",
    "Başvuru Tarihi",
    "Takip Tarihi",
    "Notlar",
  ];
  const esc = (value: string) => `"${value.replace(/"/g, '""')}"`;
  const day = (value: string | null) => (value ? value.slice(0, 10) : "");
  const rows = applications.map((a) =>
    [
      a.job_title,
      a.company,
      statusLabels[a.status] ?? a.status,
      a.source,
      a.application_url,
      day(a.created_at),
      day(a.applied_at),
      day(a.follow_up_at),
      a.notes ?? "",
    ]
      .map(esc)
      .join(",")
  );
  return [headers.map(esc).join(","), ...rows].join("\n");
}

export default function ApplicationsTab() {
  const [applications, setApplications] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [savingId, setSavingId] = useState<string | null>(null);
  const [notesDrafts, setNotesDrafts] = useState<Record<string, string>>({});
  const [statusFilter, setStatusFilter] = useState<"all" | ApplicationStatus | "due">("all");
  const [search, setSearch] = useState("");
  const [viewMode, setViewMode] = useState<"list" | "kanban">("list");
  const [dragOverStatus, setDragOverStatus] = useState<ApplicationStatus | null>(null);

  async function loadApplications() {
    setLoading(true);
    setError("");
    try {
      const data = await getApplications();
      setApplications(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Başvurular yüklenemedi.");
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

  async function handleStatusChange(application: Application, status: ApplicationStatus) {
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
      setError(err instanceof Error ? err.message : "Takip tarihi güncellenemedi.");
    } finally {
      setSavingId(null);
    }
  }

  async function handleInterview(application: Application, value: string) {
    setSavingId(application.id);
    setError("");
    setSuccess("");
    try {
      const updated = await updateApplication(application.id, {
        interview_at: value ? `${value}T00:00:00Z` : null,
      });
      replaceApplication(updated);
      setSuccess("Görüşme tarihi güncellendi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Görüşme tarihi güncellenemedi.");
    } finally {
      setSavingId(null);
    }
  }

  async function handleDelete(application: Application) {
    if (!window.confirm("Bu başvuru kaydını silmek istediğine emin misin?")) return;
    setSavingId(application.id);
    setError("");
    setSuccess("");
    try {
      await deleteApplication(application.id);
      setApplications((previous) => previous.filter((item) => item.id !== application.id));
      setSuccess("Başvuru kaydı silindi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kayıt silinemedi.");
    } finally {
      setSavingId(null);
    }
  }

  function handleExportCsv() {
    const csv = applicationsToCsv(filtered);
    const blob = new Blob(["\ufeff" + csv], {
      type: "text/csv;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "basvurularim.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  const dueCount = useMemo(
    () => applications.filter((a) => isDue(a.follow_up_at) && !isClosed(a.status)).length,
    [applications]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return applications.filter((a) => {
      if (statusFilter === "due") {
        if (!(isDue(a.follow_up_at) && !isClosed(a.status))) return false;
      } else if (statusFilter !== "all" && a.status !== statusFilter) {
        return false;
      }
      if (q) {
        const hay = `${a.job_title} ${a.company}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [applications, search, statusFilter]);

  return (
    <section className="applications-section">
      <div className="dashboard-heading">
        <div>
          <span className="eyebrow">BAŞVURU TAKİBİ</span>
          <h1>Başvurularım</h1>
          <p>Kaydettiğin ve başvurduğun ilanları, durumlarını ve notlarını tek yerden takip et.</p>
        </div>
        <span>{applications.length} kayıt</span>
      </div>

      {error && <div className="message error">{error}</div>}
      {success && <div className="message success">{success}</div>}

      {!loading && applications.length > 0 && (
        <div className="applications-filters">
          <input
            type="text"
            placeholder="İlan veya şirket ara..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value as "all" | ApplicationStatus | "due")}>
            <option value="all">Tüm durumlar</option>
            <option value="due">Takibi gelen ({dueCount})</option>
            {statusOptions.map((status) => (
              <option key={status} value={status}>{statusLabels[status]}</option>
            ))}
          </select>
          {dueCount > 0 && <span className="due-badge">{dueCount} takip zamanı geldi</span>}
          <button
            type="button"
            className="csv-export-button"
            onClick={handleExportCsv}
          >
            CSV İndir
          </button>
          <span className="apps-view-switch" role="group" aria-label="Görünüm">
            <button
              type="button"
              className={viewMode === "list" ? "active" : ""}
              onClick={() => setViewMode("list")}
            >
              Liste
            </button>
            <button
              type="button"
              className={viewMode === "kanban" ? "active" : ""}
              onClick={() => setViewMode("kanban")}
            >
              Kanban
            </button>
          </span>
        </div>
      )}

      {loading ? (
        <div className="applications-list" aria-busy="true">
          <div className="skeleton-card skeleton-tall" />
          <div className="skeleton-card skeleton-tall" />
        </div>
      ) : applications.length === 0 ? (
        <div className="empty-state">
          <span className="empty-icon">
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M7 4a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1v17l-5-4-5-4z" />
            </svg>
          </span>
          <p>Henüz başvuru kaydın yok.</p><p className="empty-state-hint">İş İlanları sekmesinden bir ilanı <strong>Kaydet</strong> veya <strong>Başvurdum</strong> olarak işaretle; burada takip edebilirsin.</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="empty-state">
          <span className="empty-icon">
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" aria-hidden="true">
              <circle cx="11" cy="11" r="7" />
              <path d="M16.5 16.5 21 21" />
            </svg>
          </span>
          <p>Filtreye uyan başvuru bulunamadı.</p>
        </div>
      ) : viewMode === "kanban" ? (
        <div className="kanban-board">
          {statusOptions.map((status) => {
            const items = filtered.filter((application) => application.status === status);
            return (
              <section
                key={status}
                className={`kanban-column status-${status}${dragOverStatus === status ? " drag-over" : ""}`}
                aria-label={statusLabels[status]}
                onDragOver={(event) => {
                  event.preventDefault();
                  setDragOverStatus(status);
                }}
                onDragLeave={() => setDragOverStatus(null)}
                onDrop={(event) => {
                  event.preventDefault();
                  setDragOverStatus(null);
                  const draggedId = event.dataTransfer.getData("text/plain");
                  const application = applications.find((item) => item.id === draggedId);
                  if (application && application.status !== status) {
                    void handleStatusChange(application, status);
                  }
                }}
              >
                <header className="kanban-column-head">
                  <h2>{statusLabels[status]}</h2>
                  <span>{items.length}</span>
                </header>
                {items.length === 0 ? (
                  <p className="kanban-empty">Kart yok</p>
                ) : (
                  items.map((application) => {
                    const due =
                      isDue(application.follow_up_at) && !isClosed(application.status);
                    return (
                      <article
                        key={application.id}
                        className="kanban-card"
                        draggable
                        onDragStart={(event) => {
                          event.dataTransfer.setData("text/plain", application.id);
                          event.dataTransfer.effectAllowed = "move";
                        }}
                      >
                        <h3>{application.job_title}</h3>
                        <p className="kanban-company">{application.company}</p>
                        {due && <span className="due-badge">Takip zamanı geldi</span>}
                        {application.notes && (
                          <p className="kanban-note">{application.notes}</p>
                        )}
                        <small>
                          Kayıt: {formatDate(application.created_at)}
                          {application.follow_up_at && ` · Takip: ${formatDate(application.follow_up_at)}`}
                          {application.interview_at && ` · Görüşme: ${formatDate(application.interview_at)}`}
                        </small>
                      </article>
                    );
                  })
                )}
              </section>
            );
          })}
        </div>
      ) : (
        <div className="applications-list">
          {filtered.map((application) => {
            const due = isDue(application.follow_up_at) && !isClosed(application.status);
            return (
              <article className={`application-card ${due ? "due" : ""} status-${application.status}`} key={application.id}>
                <div className="application-card-header">
                  <div>
                    <h2>{application.job_title}</h2>
                    <p>{application.company}</p>
                  </div>
                  <select
                    className={`status-select status-${application.status}`}
                    value={application.status}
                    disabled={savingId === application.id}
                    onChange={(event) =>
                      void handleStatusChange(application, event.target.value as ApplicationStatus)
                    }
                  >
                    {statusOptions.map((status) => (
                      <option value={status} key={status}>{statusLabels[status]}</option>
                    ))}
                  </select>
                </div>

                <div className="application-meta">
                  <span>{application.source}</span>
                  <span>Kayıt: {formatDate(application.created_at)}</span>
                  {application.applied_at && <span>Başvuru: {formatDate(application.applied_at)}</span>}
                  {application.follow_up_at && (
                    <span className={due ? "follow-up-due" : ""}>
                      Takip: {formatDate(application.follow_up_at)}{due ? " (zamanı geldi)" : ""}
                    </span>
                  )}
                  {application.interview_at && <span>Görüşme: {formatDate(application.interview_at)}</span>}
                  <span>Son güncelleme: {formatDate(application.updated_at)}</span>
                  <a href={application.application_url} target="_blank" rel="noopener noreferrer">İlanı aç →</a>
                </div>

                <div className="application-fields">
                  <div className="profile-field">
                    <label>Notlar</label>
                    <textarea
                      rows={3}
                      value={notesDrafts[application.id] ?? application.notes ?? ""}
                      onChange={(event) =>
                        setNotesDrafts((previous) => ({ ...previous, [application.id]: event.target.value }))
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
                      value={application.follow_up_at ? application.follow_up_at.slice(0, 10) : ""}
                      onChange={(event) => void handleFollowUp(application, event.target.value)}
                    />
                    <label style={{ marginTop: 10 }}>Görüşme tarihi</label>
                    <input
                      type="date"
                      value={application.interview_at ? application.interview_at.slice(0, 10) : ""}
                      onChange={(event) => void handleInterview(application, event.target.value)}
                    />
                  </div>
                </div>

                {application.events.length > 0 && (
                  <div className="application-timeline">
                    <strong className="timeline-title">Durum geçmişi</strong>
                    {application.events.map((event) => (
                      <span key={event.id}>{statusLabels[event.status]} · {formatDate(event.created_at)}</span>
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
            );
          })}
        </div>
      )}
    </section>
  );
}
