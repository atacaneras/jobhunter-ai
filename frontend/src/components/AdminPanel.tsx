import { Fragment, useCallback, useEffect, useState } from "react";
import {
  getAdminDailyJobs,
  getAdminReports,
  getAdminSources,
  getCollectionTaskStatus,
  getSourceEvents,
  purgePassiveJobs,
  runBrokenLinkCheck,
  resolveReport,
  triggerJobCollection,
  triggerSourceSync,
} from "../api";
import type { AdminJobReport, DailyJobCount, SourceStatus, SourceSyncEvent } from "../api";

function formatDate(value: string | null) {
  if (!value) return "—";
  return new Date(value).toLocaleString("tr-TR");
}

function formatDuration(ms: number | null) {
  if (ms === null || ms === undefined) return "—";
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(1)} sn`;
}

function reportReasonLabel(reason: string) {
  switch (reason) {
    case "broken_link":
      return "Bağlantı çalışmıyor";
    case "duplicate":
      return "Mükerrer ilan";
    case "irrelevant":
      return "Alakasız ilan";
    case "spam":
      return "Spam / dolandırıcılık";
    default:
      return "Diğer";
  }
}

function statusLabel(status: string | null) {
  switch (status) {
    case "success":
      return "Başarılı";
    case "failed":
      return "Başarısız";
    case "running":
      return "Çalışıyor";
    default:
      return "Bilinmiyor";
  }
}

function statusClass(status: string | null) {
  switch (status) {
    case "success":
      return "status-badge success";
    case "failed":
      return "status-badge failed";
    case "running":
      return "status-badge running";
    default:
      return "status-badge unknown";
  }
}

export default function AdminPanel() {
  const [sources, setSources] = useState<SourceStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [expanded, setExpanded] = useState<string | null>(null);
  const [history, setHistory] = useState<Record<string, SourceSyncEvent[]>>({});
  const [historyLoading, setHistoryLoading] = useState<string | null>(null);

  const [taskId, setTaskId] = useState("");
  const [taskStatus, setTaskStatus] = useState("");
  const [startingSync, setStartingSync] = useState<"normal" | "full" | null>(null);
  const [syncingSource, setSyncingSource] = useState<string | null>(null);
  const [dailyCounts, setDailyCounts] = useState<DailyJobCount[]>([]);
  const [purging, setPurging] = useState(false);
  const [checkingLinks, setCheckingLinks] = useState(false);
  const [reports, setReports] = useState<AdminJobReport[]>([]);
  const [resolvingId, setResolvingId] = useState<string | null>(null);

  const loadDailyJobs = useCallback(async () => {
    try {
      setDailyCounts(await getAdminDailyJobs(7));
    } catch {
      // Grafik yüklenemezse panelin kalanı gösterilir.
    }
  }, []);

  const loadSources = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const data = await getAdminSources();
      setSources(data.items);
      void loadDailyJobs();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Kaynak durumları yüklenemedi."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSources();
  }, [loadSources]);

  const loadReports = useCallback(async () => {
    try {
      setReports(await getAdminReports("open"));
    } catch {
      // Bildirimler yuklenemezse panelin kalani gosterilir.
    }
  }, []);

  useEffect(() => {
    void loadReports();
  }, [loadReports]);

  async function handleResolve(report: AdminJobReport, action: "dismiss" | "deactivate") {
    setResolvingId(report.id);
    setError("");
    try {
      await resolveReport(report.id, action);
      await loadReports();
      if (action === "deactivate") {
        await loadSources();
        setSuccess("İlan pasife alındı.");
      } else {
        setSuccess("Bildirim kapatıldı.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Bildirim işlenemedi.");
    } finally {
      setResolvingId(null);
    }
  }

  useEffect(() => {
    if (!taskId) return;

    let cancelled = false;

    const timer = window.setInterval(async () => {
      try {
        const task = await getCollectionTaskStatus(taskId);

        if (cancelled) return;

        setTaskStatus(task.status);

        if (task.status === "SUCCESS" || task.status === "FAILURE") {
          window.clearInterval(timer);

          if (task.status === "SUCCESS") {
            setSuccess("Tarama tamamlandı. Kaynak durumları güncellendi.");
          } else {
            setError(task.error || "Tarama başarısız oldu.");
          }

          setTaskId("");
          await loadSources();
        }
      } catch (err) {
        if (cancelled) return;
        window.clearInterval(timer);
        setTaskId("");
        setError(err instanceof Error ? err.message : "Görev durumu alınamadı.");
      }
    }, 4000);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [taskId, loadSources]);

  async function startCollection(fullSync: boolean) {
    setStartingSync(fullSync ? "full" : "normal");
    setError("");
    setSuccess("");
    setTaskStatus("");

    try {
      const task = await triggerJobCollection(fullSync);
      setTaskId(task.task_id);
      setTaskStatus(task.status.toUpperCase());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tarama başlatılamadı.");
    } finally {
      setStartingSync(null);
    }
  }

  async function startSourceSync(source: string) {
    setSyncingSource(source);
    setError("");
    setSuccess("");
    setTaskStatus("");
    try {
      const task = await triggerSourceSync(source, false);
      setTaskId(task.task_id);
      setTaskStatus(task.status.toUpperCase());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kaynak taraması başlatılamadı.");
    } finally {
      setSyncingSource(null);
    }
  }

  async function handleBrokenLinkCheck() {
    setCheckingLinks(true);
    setError("");
    setSuccess("");
    try {
      const result = await runBrokenLinkCheck();
      setSuccess(`Bozuk link taraması kuyruğa alındı. Görev: ${result.task_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Bozuk link taraması başlatılamadı.");
    } finally {
      setCheckingLinks(false);
    }
  }

  async function handlePurgePassive() {
    if (!window.confirm("30 günden eski pasif ilanlar silinecek. Emin misin?")) {
      return;
    }
    setPurging(true);
    setError("");
    setSuccess("");
    try {
      const result = await purgePassiveJobs(30);
      setSuccess(`Temizlik tamamlandı: ${result.deleted} pasif ilan silindi.`);
      await loadSources();
      await loadDailyJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Temizlik yapılamadı.");
    } finally {
      setPurging(false);
    }
  }

  async function toggleHistory(source: string) {
    if (expanded === source) {
      setExpanded(null);
      return;
    }

    setExpanded(source);

    if (history[source]) return;

    setHistoryLoading(source);

    try {
      const events = await getSourceEvents(source);
      setHistory((previous) => ({ ...previous, [source]: events }));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Hata geçmişi yüklenemedi."
      );
    } finally {
      setHistoryLoading(null);
    }
  }

  const dailyMax = Math.max(...dailyCounts.map((d) => d.count), 1);

  return (
    <section className="admin-section">
      <div className="dashboard-heading">
        <div>
          <span className="eyebrow">KAYNAK YÖNETİMİ</span>
          <h1>Yönetim paneli</h1>
          <p>
            Kaynakların son tarama durumunu, ilan sayılarını ve hata geçmişini
            tek ekrandan takip et.
          </p>
        </div>

        <div className="admin-actions">
          <button
            type="button"
            className="admin-primary-button"
            onClick={() => void startCollection(false)}
            disabled={startingSync !== null || taskId !== ""}
          >
            {startingSync === "normal" ? "Başlatılıyor..." : "Şimdi tara"}
          </button>
          <button
            type="button"
            className="admin-secondary-button"
            onClick={() => void startCollection(true)}
            disabled={startingSync !== null || taskId !== ""}
          >
            {startingSync === "full" ? "Başlatılıyor..." : "Tam tarama"}
          </button>
          <button
            type="button"
            className="admin-secondary-button"
            onClick={() => void loadSources()}
            disabled={loading}
          >
            {loading ? "Yükleniyor..." : "Yenile"}
          </button>
        </div>
      </div>

      {error && <div className="message error">{error}</div>}
      {success && <div className="message success">{success}</div>}

      {taskId && (
        <div className="message info">
          Tarama görevi çalışıyor · Durum: {taskStatus || "QUEUED"} · Görev
          kimliği: {taskId}
        </div>
      )}

      {dailyCounts.length > 0 && (
        <section className="admin-chart-card">
          <div className="admin-chart-head">
            <h2>Son 7 gün — yeni ilanlar</h2>
            <button
              type="button"
              className="admin-secondary-button"
              disabled={purging}
              onClick={() => void handlePurgePassive()}
            >
              {purging ? "Temizleniyor..." : "Eski pasifleri temizle"}
            </button>
            <button
              type="button"
              className="admin-secondary-button"
              disabled={checkingLinks}
              onClick={() => void handleBrokenLinkCheck()}
            >
              {checkingLinks ? "Başlatılıyor..." : "Bozuk linkleri tara"}
            </button>
          </div>
          <div className="admin-chart">
            {dailyCounts.map((day) => (
              <div
                className="chart-col"
                key={day.date}
                title={`${day.date}: ${day.count} ilan`}
              >
                <span className="chart-value">{day.count}</span>
                <div className="chart-bar-wrap">
                  <div
                    className="chart-bar"
                    style={{
                      height: `${Math.max(4, Math.round((day.count / dailyMax) * 100))}%`,
                    }}
                  />
                </div>
                <span className="chart-label">
                  {new Date(`${day.date}T00:00:00`).toLocaleDateString("tr-TR", {
                    day: "numeric",
                    month: "short",
                  })}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="admin-chart-card admin-reports-card">
        <div className="admin-chart-head">
          <h2>İlan bildirimleri</h2>
        </div>
        {reports.length === 0 ? (
          <p className="admin-reports-empty">Bekleyen bildirim yok.</p>
        ) : (
          <ul className="admin-reports-list">
            {reports.map((report) => (
              <li key={report.id} className="admin-report-row">
                <div className="admin-report-main">
                  <strong>{report.job_title}</strong>
                  <span>
                    {report.company} · {reportReasonLabel(report.reason)} ·{" "}
                    {report.reporter_email} · {formatDate(report.created_at)}
                  </span>
                  {report.detail && <p>{report.detail}</p>}
                </div>
                <div className="admin-report-actions">
                  <button
                    type="button"
                    className="admin-secondary-button danger"
                    disabled={resolvingId === report.id}
                    onClick={() => void handleResolve(report, "deactivate")}
                  >
                    İşi pasife al
                  </button>
                  <button
                    type="button"
                    className="admin-secondary-button"
                    disabled={resolvingId === report.id}
                    onClick={() => void handleResolve(report, "dismiss")}
                  >
                    Kapat
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {loading && sources.length === 0 ? (
        <div className="profile-loading">
          <div className="spinner" />
          <p>Kaynak durumları yükleniyor...</p>
        </div>
      ) : sources.length === 0 ? (
        <div className="empty-state">Henüz kaynak kaydı bulunmuyor.</div>
      ) : (
        <div className="admin-table-wrapper">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Kaynak</th>
                <th>Son tarama</th>
                <th>Durum</th>
                <th>24s başarı</th>
                <th>Son tur ilan</th>
                <th>Aktif / Toplam</th>
                <th>Son tam tarama</th>
                <th>İşlem</th>
              </tr>
            </thead>
            <tbody>
              {sources.map((source) => (
                <Fragment key={source.source}>
                <tr className="admin-source-row">
                  <td>
                    <strong>{source.source}</strong>
                    {source.consecutive_failures > 0 && (
                      <small className="admin-failure-note">
                        Üst üste {source.consecutive_failures} hata
                      </small>
                    )}
                  </td>
                                    <td>{formatDate(source.last_attempt_at)}</td>
                  <td>
                    <span className={statusClass(source.last_status)}>
                      {statusLabel(source.last_status)}
                    </span>
                    {source.last_error && (
                      <small className="admin-error-preview">
                        {source.last_error}
                      </small>
                    )}
                  </td>
                  <td>
                    {source.success_rate_24h === null
                      ? "—"
                      : `%${source.success_rate_24h} (${source.runs_24h})`}
                  </td>
                  <td>{source.last_jobs_count}</td>
                  <td>
                    {source.active_jobs} / {source.total_jobs}
                  </td>
                  <td>
                    {source.supports_full_sync
                      ? formatDate(source.last_successful_full_sync_at)
                      : <span className="admin-muted">Artımlı senkron</span>}
                  </td>
                  <td>
                    <div className="admin-row-actions">
                      <button
                        type="button"
                        className="admin-history-button"
                        disabled={syncingSource === source.source || taskId !== ""}
                        onClick={() => void startSourceSync(source.source)}
                      >
                        {syncingSource === source.source ? "..." : "Tara"}
                      </button>
                      <button
                        type="button"
                        className="admin-history-button"
                        onClick={() => void toggleHistory(source.source)}
                      >
                        {expanded === source.source ? "Kapat" : "Geçmiş"}
                      </button>
                    </div>
                  </td>
                </tr>

                {expanded === source.source && (
                <tr className="admin-history-row">
                  <td colSpan={8}>
                    {historyLoading === source.source ? (
                      <p>Hata geçmişi yükleniyor...</p>
                    ) : (
                      <div className="admin-history">
                        <h2>{source.source} · son tarama geçmişi</h2>

                        {(history[source.source] ?? source.events ?? []).length === 0 ? (
                          <p>Henüz tarama kaydı yok.</p>
                        ) : (
                          <ul className="admin-history-list">
                            {(history[source.source] ?? source.events ?? []).map((event) => (
                              <li key={event.id}>
                                <span className={statusClass(event.status)}>
                                  {statusLabel(event.status)}
                                </span>
                                <span>{formatDate(event.started_at)}</span>
                                <span>{event.jobs_count} ilan</span>
                                <span>{formatDuration(event.duration_ms)}</span>
                                {event.error && (
                                  <span className="admin-history-error">
                                    {event.error}
                                  </span>
                                )}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    )}
                  </td>
                </tr>
                )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
