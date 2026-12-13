import { useCallback, useEffect, useState } from "react";
import {
  getAdminSources,
  getCollectionTaskStatus,
  getSourceEvents,
  triggerJobCollection,
  triggerSourceSync,
} from "../api";
import type { SourceStatus, SourceSyncEvent } from "../api";

function formatDate(value: string | null) {
  if (!value) return "—";
  return new Date(value).toLocaleString("tr-TR");
}

function formatDuration(ms: number | null) {
  if (ms === null || ms === undefined) return "—";
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(1)} sn`;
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

  const loadSources = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const data = await getAdminSources();
      setSources(data.items);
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
                <tr key={source.source} className="admin-source-row">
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
                  <td>{formatDate(source.last_successful_full_sync_at)}</td>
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
              ))}

              {expanded && (
                <tr className="admin-history-row">
                  <td colSpan={8}>
                    {historyLoading === expanded ? (
                      <p>Hata geçmişi yükleniyor...</p>
                    ) : (
                      <div className="admin-history">
                        <h2>{expanded} · son tarama geçmişi</h2>

                        {(history[expanded] ??
                          sources.find((item) => item.source === expanded)
                            ?.events ??
                          []
                        ).length === 0 ? (
                          <p>Henüz tarama kaydı yok.</p>
                        ) : (
                          <ul>
                            {(history[expanded] ??
                              sources.find((item) => item.source === expanded)
                                ?.events ??
                              []
                            ).map((event) => (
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
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
