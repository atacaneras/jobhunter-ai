import { useEffect, useState } from "react";
import {
  getApplications,
  getJobMatches,
  getJobs,
  saveApplication,
} from "../api";
import type {
  Application,
  ApplicationStatus,
  Job,
  JobMatch,
  JobSearchParams,
} from "../api";

const applicationStatusLabels: Record<ApplicationStatus, string> = {
  saved: "Kaydedildi",
  applied: "Başvuruldu",
  interview: "Mülakat",
  offer: "Teklif",
  rejected: "Reddedildi",
  withdrawn: "Vazgeçildi",
};

export default function JobsTab() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [jobsLoading, setJobsLoading] = useState(false);
  const [jobsError, setJobsError] = useState("");
  const [jobsTotal, setJobsTotal] = useState(0);
  const [jobsPage, setJobsPage] = useState(1);
  const [jobsTotalPages, setJobsTotalPages] = useState(1);

  const [jobsView, setJobsView] = useState<"all" | "matches">("matches");

  const [matchedJobs, setMatchedJobs] = useState<JobMatch[]>([]);
  const [matchesLoading, setMatchesLoading] = useState(false);
  const [matchesError, setMatchesError] = useState("");
  const [matchesTotal, setMatchesTotal] = useState(0);
  const [matchesPage, setMatchesPage] = useState(1);
  const [matchesTotalPages, setMatchesTotalPages] = useState(1);

  const [applications, setApplications] = useState<
    Record<string, Application>
  >({});
  const [savingApplicationJobId, setSavingApplicationJobId] = useState<
    string | null
  >(null);
  const [applicationMessage, setApplicationMessage] = useState("");

  async function loadApplications() {
    try {
      const data = await getApplications();
      const byJobId: Record<string, Application> = {};

      data.forEach((application) => {
        if (application.job_id) {
          byJobId[application.job_id] = application;
        }
      });

      setApplications(byJobId);
    } catch {
      // Başvuru durumları yüklenemezse ilanlar yine gösterilir.
    }
  }

  async function handleTrackJob(
    job: Job,
    status: "saved" | "applied"
  ) {
    setSavingApplicationJobId(job.id);
    setApplicationMessage("");

    try {
      const application = await saveApplication(job.id, status);
      setApplications((previous) => ({
        ...previous,
        [job.id]: application,
      }));
      setApplicationMessage(
        status === "applied"
          ? "Başvuru kaydedildi. Başvurularım sekmesinden takip edebilirsin."
          : "İlan kaydedildi. Başvurularım sekmesinden takip edebilirsin."
      );
    } catch (err) {
      setApplicationMessage(
        err instanceof Error ? err.message : "Kayıt oluşturulamadı."
      );
    } finally {
      setSavingApplicationJobId(null);
    }
  }

  function renderApplicationActions(job: Job) {
    const application = applications[job.id];

    if (application) {
      return (
        <span className={`app-status ${application.status}`}>
          {applicationStatusLabels[application.status]}
        </span>
      );
    }

    return (
      <div className="job-actions">
        <button
          type="button"
          className="job-save-button"
          disabled={savingApplicationJobId === job.id}
          onClick={() => void handleTrackJob(job, "saved")}
        >
          Kaydet
        </button>
        <button
          type="button"
          className="job-applied-button"
          disabled={savingApplicationJobId === job.id}
          onClick={() => void handleTrackJob(job, "applied")}
        >
          {savingApplicationJobId === job.id ? "Kaydediliyor..." : "Başvurdum"}
        </button>
      </div>
    );
  }

  const [jobFilters, setJobFilters] = useState<JobSearchParams>({
    search: "",
    location: "",
    work_mode: "",
    employment_type: "",
    page: 1,
    page_size: 10,
  });

  async function loadJobs(page = 1) {
    setJobsLoading(true);
    setJobsError("");

    try {
      const result = await getJobs({
        ...jobFilters,
        page,
        page_size: 10,
      });

      setJobs(result.items);
      setJobsTotal(result.total);
      setJobsPage(result.page);
      setJobsTotalPages(result.total_pages);
    } catch (err) {
      setJobsError(
        err instanceof Error ? err.message : "İlanlar yüklenemedi."
      );
    } finally {
      setJobsLoading(false);
    }
  }

  async function loadJobMatches(page = 1) {
    setMatchesLoading(true);
    setMatchesError("");

    try {
      const result = await getJobMatches(page, 10);

      setMatchedJobs(result.items);
      setMatchesTotal(result.total);
      setMatchesPage(result.page);
      setMatchesTotalPages(result.total_pages);
    } catch (err) {
      setMatchesError(
        err instanceof Error
          ? err.message
          : "Eşleşen ilanlar yüklenemedi."
      );
    } finally {
      setMatchesLoading(false);
    }
  }

  useEffect(() => {
    void loadJobMatches(1);
    void loadApplications();
  }, []);

  return (
            <section className="jobs-section">
              <div className="dashboard-heading">
                <div>
                  <span className="eyebrow">CAREER OPPORTUNITIES</span>
                  <h1>İş İlanları</h1>
                  <p>Profiline uygun fırsatları keşfet.</p>
                </div>
                <span>{jobsTotal} ilan bulundu</span>
              </div>

              <div className="jobs-view-switch">
                <button
                  type="button"
                  className={jobsView === "matches" ? "active" : ""}
                  onClick={() => {
                    setJobsView("matches");
                    void loadJobMatches(1);
                  }}
                >
                  Sana Uygun İlanlar
                </button>

                <button
                  type="button"
                  className={jobsView === "all" ? "active" : ""}
                  onClick={() => {
                    setJobsView("all");
                    void loadJobs(1);
                  }}
                >
                  Tüm İlanlar
                </button>
              </div>

              {applicationMessage && (
                <div className="message success">{applicationMessage}</div>
              )}

              {jobsView === "matches" && (
                <div className="matches-section">
                  <div className="dashboard-heading">
                    <div>
                      <h2>Sana Uygun İlanlar</h2>
                      <p>Profilin ve yetkinliklerinle eşleşen fırsatlar.</p>
                    </div>
                    <span>{matchesTotal} eşleşen ilan</span>
                  </div>

                  {matchesError && (
                    <div className="error-message">{matchesError}</div>
                  )}

                  {matchesLoading ? (
                    <div className="profile-loading">
                      Sana uygun ilanlar hesaplanıyor...
                    </div>
                  ) : matchedJobs.length === 0 ? (
                    <div className="empty-state">
                      Henüz eşleşen ilan bulunamadı. Profilindeki pozisyon,
                      yetkinlik ve konum tercihlerini kontrol edebilirsin.
                    </div>
                  ) : (
                    <div className="jobs-list">
                      {matchedJobs.map((job) => (
                        <article className="job-card match-job-card" key={job.id}>
                          <div className="job-card-header">
                            <div>
                              <h3>{job.title}</h3>
                              <p>{job.company}</p>
                            </div>
                            <span className="match-score">
                              %{job.match_score} eşleşme
                            </span>
                          </div>

                          <div className="job-meta">
                            {job.location && <span>{job.location}</span>}
                            {job.work_mode && <span>{job.work_mode}</span>}
                            {job.employment_type && (
                              <span>{job.employment_type}</span>
                            )}
                          </div>

                          {job.match_reasons.length > 0 && (
                            <div className="match-reasons">
                              {job.match_reasons.map((reason, index) => (
                                <span key={`${job.id}-reason-${index}`}>
                                  {reason}
                                </span>
                              ))}
                            </div>
                          )}

                          {job.matched_skills.length > 0 && (
                            <div className="job-skills">
                              <strong>Eşleşen yetkinlikler:</strong>
                              {job.matched_skills.map((skill, index) => (
                                <span key={`${job.id}-matched-${index}`}>
                                  {skill}
                                </span>
                              ))}
                            </div>
                          )}

                          {job.missing_skills.length > 0 && (
                            <div className="job-skills missing-skills">
                              <strong>Eksik yetkinlikler:</strong>
                              {job.missing_skills.map((skill, index) => (
                                <span key={`${job.id}-missing-${index}`}>
                                  {skill}
                                </span>
                              ))}
                            </div>
                          )}

                          {job.description && (
                            <p className="job-description">
                              {job.description.slice(0, 350)}
                              {job.description.length > 350 ? "..." : ""}
                            </p>
                          )}

                          <a
                            href={job.application_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="job-apply-link"
                          >
                            İlanı görüntüle →
                          </a>

                          <div className="job-actions-row">
                            {renderApplicationActions(job)}
                          </div>
                        </article>
                      ))}
                    </div>
                  )}

                  {!matchesLoading && matchesTotalPages > 1 && (
                    <div className="jobs-pagination">
                      <button
                        type="button"
                        disabled={matchesPage <= 1}
                        onClick={() => void loadJobMatches(matchesPage - 1)}
                      >
                        Önceki
                      </button>

                      <span>
                        Sayfa {matchesPage} / {matchesTotalPages}
                      </span>

                      <button
                        type="button"
                        disabled={matchesPage >= matchesTotalPages}
                        onClick={() => void loadJobMatches(matchesPage + 1)}
                      >
                        Sonraki
                      </button>
                    </div>
                  )}
                </div>
              )}

              {jobsView === "all" && (
                <>

                  <div className="jobs-filters">
                    <input
                      type="text"
                      placeholder="Pozisyon, şirket veya anahtar kelime..."
                      value={jobFilters.search || ""}
                      onChange={(e) =>
                        setJobFilters((prev) => ({
                          ...prev,
                          search: e.target.value,
                        }))
                      }
                    />

                    <input
                      type="text"
                      placeholder="Şehir veya ülke"
                      value={jobFilters.location || ""}
                      onChange={(e) =>
                        setJobFilters((prev) => ({
                          ...prev,
                          location: e.target.value,
                        }))
                      }
                    />

                    <select
                      value={jobFilters.work_mode || ""}
                      onChange={(e) =>
                        setJobFilters((prev) => ({
                          ...prev,
                          work_mode: e.target.value,
                        }))
                      }
                    >
                      <option value="">Tüm çalışma modelleri</option>
                      <option value="remote">Uzaktan</option>
                      <option value="hybrid">Hibrit</option>
                      <option value="onsite">Ofisten</option>
                    </select>

                    <select
                      value={jobFilters.employment_type || ""}
                      onChange={(e) =>
                        setJobFilters((prev) => ({
                          ...prev,
                          employment_type: e.target.value,
                        }))
                      }
                    >
                      <option value="">Tüm çalışma türleri</option>
                      <option value="full-time">Tam zamanlı</option>
                      <option value="part-time">Yarı zamanlı</option>
                      <option value="contract">Sözleşmeli</option>
                      <option value="internship">Staj</option>
                    </select>

                    <button
                      type="button"
                      onClick={() => void loadJobs(1)}
                      disabled={jobsLoading}
                    >
                      {jobsLoading ? "Yükleniyor..." : "İlanları ara"}
                    </button>
                  </div>

                  {jobsError && (
                    <div className="error-message">{jobsError}</div>
                  )}

                  {jobsLoading ? (
                    <div className="profile-loading">İlanlar yükleniyor...</div>
                  ) : jobs.length === 0 ? (
                    <div className="empty-state">
                      Henüz gösterilecek ilan bulunamadı.
                    </div>
                  ) : (
                    <div className="jobs-list">
                      {jobs.map((job) => (
                        <article className="job-card" key={job.id}>
                          <div className="job-card-header">
                            <div>
                              <h3>{job.title}</h3>
                              <p>{job.company}</p>
                            </div>
                            <span className="job-source">{job.source}</span>
                          </div>

                          <div className="job-meta">
                            {job.location && <span>{job.location}</span>}
                            {job.work_mode && <span>{job.work_mode}</span>}
                            {job.employment_type && (
                              <span>{job.employment_type}</span>
                            )}
                          </div>

                          {job.description && (
                            <p className="job-description">
                              {job.description.slice(0, 350)}
                              {job.description.length > 350 ? "..." : ""}
                            </p>
                          )}

                          {job.skills?.length > 0 && (
                            <div className="job-skills">
                              {job.skills.slice(0, 8).map((skill, index) => (
                                <span key={`${job.id}-skill-${index}`}>
                                  {skill}
                                </span>
                              ))}
                            </div>
                          )}

                          <a
                            href={job.application_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="job-apply-link"
                          >
                            İlanı görüntüle →
                          </a>

                          <div className="job-actions-row">
                            {renderApplicationActions(job)}
                          </div>
                        </article>
                      ))}
                    </div>
                  )}

                  {!jobsLoading && jobsTotalPages > 1 && (
                    <div className="jobs-pagination">
                      <button
                        type="button"
                        disabled={jobsPage <= 1}
                        onClick={() => void loadJobs(jobsPage - 1)}
                      >
                        Önceki
                      </button>

                      <span>
                        Sayfa {jobsPage} / {jobsTotalPages}
                      </span>

                      <button
                        type="button"
                        disabled={jobsPage >= jobsTotalPages}
                        onClick={() => void loadJobs(jobsPage + 1)}
                      >
                        Sonraki
                      </button>
                    </div>
                  )}
                </>
              )}
            </section>
  );
}
