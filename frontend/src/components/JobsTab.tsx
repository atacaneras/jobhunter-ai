import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import {
  createSavedSearch,
  deleteSavedSearch,
  updateSavedSearch,
  generateCoverLetter,
  getApplications,
  getJobMatches,
  getJob,
  getSeenJobIds,
  markJobSeen,
  getJobs,
  getSavedSearches,
  getSimilarJobs,
  hideJob,
  reportJob,
  saveApplication,
} from "../api";
import type {
  Application,
  ApplicationStatus,
  Job,
  JobMatch,
  JobReportReason,
  JobSearchParams,
  SavedSearch,
} from "../api";
import "./JobsPerf.css";

const JOB_RENDER_BATCH = 20;

// Filtreler URL'de saklanir: sayfa yenilenince kaybolmaz, baglanti paylasilabilir.
interface UrlFilterState {
  view: "all" | "matches";
  search: string;
  location: string;
  workMode: string;
  employmentType: string;
  source: string;
  page: number;
  minScore: number;
  hideTracked: boolean;
}

function readUrlState(): UrlFilterState {
  const params = new URLSearchParams(window.location.search);
  return {
    view: params.get("view") === "all" ? "all" : "matches",
    search: params.get("q") ?? "",
    location: params.get("location") ?? "",
    workMode: params.get("work_mode") ?? "",
    employmentType: params.get("type") ?? "",
    source: params.get("source") ?? "",
    page: Math.max(1, Number(params.get("page")) || 1),
    minScore: Number(params.get("min")) || 0,
    hideTracked: params.get("hide") === "1",
  };
}

// Liste sonuna yaklasinca bir sonraki dilimi otomatik gosterir (sanallastirma).
function LoadMoreSentinel({
  shown,
  total,
  onLoad,
}: {
  shown: number;
  total: number;
  onLoad: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && shown < total) onLoad();
      },
      { rootMargin: "600px" },
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [shown, total, onLoad]);

  if (shown >= total) return null;
  return <div ref={ref} className="jobs-load-more-sentinel" aria-hidden="true" />;
}

const applicationStatusLabels: Record<ApplicationStatus, string> = {
  saved: "Kaydedildi",
  applied: "Başvuruldu",
  interview: "Mülakat",
  offer: "Teklif",
  rejected: "Reddedildi",
  withdrawn: "Vazgeçildi",
};

type DetailJob = Job | JobMatch;

function isMatch(job: DetailJob): job is JobMatch {
  return "match_score" in job;
}

export function stripHtml(value: string | null | undefined): string {
  if (!value) return "";
  const container = document.createElement("div");
  container.innerHTML = value;
  container.querySelectorAll("br").forEach((el) => el.replaceWith("\n"));
  container.querySelectorAll("li").forEach((el) => el.prepend("• "));
  container
    .querySelectorAll("p, li, h1, h2, h3, h4, div")
    .forEach((el) => el.append("\n"));
  return (container.textContent ?? "")
    .replace(/\u00a0/g, " ")
    .replace(/[ \t]+/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

const AVATAR_COLORS = [
  { bg: "#e8edf3", fg: "#33506e" },
  { bg: "#e6efe7", fg: "#3d6b4f" },
  { bg: "#f3ead9", fg: "#8a6d2f" },
  { bg: "#f0e6e0", fg: "#8a5540" },
  { bg: "#e9e7f0", fg: "#5a5480" },
  { bg: "#e4efee", fg: "#2f6b66" },
];

export function CompanyAvatar({ company, large = false }: { company: string; large?: boolean }) {
  const name = company.trim() || "?";
  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) >>> 0;
  const color = AVATAR_COLORS[hash % AVATAR_COLORS.length];
  return (
    <span
      className={`company-avatar${large ? " company-avatar-lg" : ""}`}
      style={{ background: color.bg, color: color.fg }}
      aria-hidden="true"
    >
      {name.charAt(0).toUpperCase()}
    </span>
  );
}

function MatchActionItems({ job }: { job: JobMatch }) {
  const whyLow = job.why_low ?? [];

  return (
    <>
      {job.missing_skills.length === 0 ? (
        <p className="match-positive">
          Eksik beceri görünmüyor; profilin bu ilanla uyumlu. Başvuruya hazırsın.
        </p>
      ) : (
        <div className="job-skills missing-skills">
          <strong>Eksik beceriler:</strong>
          {job.missing_skills.map((skill, index) => (
            <span key={`x-${index}`}>{skill}</span>
          ))}
        </div>
      )}
      {whyLow.length > 0 && (
        <ul className="match-suggestions why-low">
          {whyLow.map((item, index) => (
            <li key={`w-${index}`}>{item}</li>
          ))}
        </ul>
      )}
      {job.suggestions?.length > 0 && (
        <ul className="match-suggestions">
          {job.suggestions.map((suggestion, index) => (
            <li key={`s-${index}`}>{suggestion}</li>
          ))}
        </ul>
      )}
    </>
  );
}
function normDedupe(value: string | null | undefined): string {
  return (value || "").toLocaleLowerCase("tr-TR").replace(/[^a-z0-9ğüşöçı ]+/g, " ").replace(/\s+/g, " ").trim();
}

function mergeDuplicateJobs<T extends Job>(items: T[]): (T & { duplicate_count?: number; duplicate_sources?: string[] })[] {
  const out: (T & { duplicate_count?: number; duplicate_sources?: string[] })[] = [];
  const seen = new Map<string, number>();
  for (const item of items) {
    const company = normDedupe(item.company);
    const title = normDedupe(item.title);
    const mode = normDedupe(item.work_mode);
    const loc = normDedupe(item.location);
    const key = company + "|" + title + "|" + (mode === "remote" ? "remote" : loc);
    const idx = seen.get(key);
    if (idx === undefined) {
      seen.set(key, out.length);
      out.push({ ...item, duplicate_count: 1, duplicate_sources: [item.source] });
    } else {
      const prev = out[idx];
      const sources = Array.from(new Set([...(prev.duplicate_sources || []), item.source]));
      out[idx] = { ...prev, duplicate_count: (prev.duplicate_count || 1) + 1, duplicate_sources: sources };
    }
  }
  return out;
}

function isNewJob(job: DetailJob): boolean {
  const value = job.published_at || job.created_at;
  if (!value) return false;
  return Date.now() - new Date(value).getTime() < 3 * 24 * 3600 * 1000;
}

export function scoreTier(score: number): string {
  if (score >= 55) return "high";
  if (score >= 35) return "mid";
  return "low";
}

export function pageWindow(current: number, total: number): Array<number | "…"> {
  if (total <= 7) {
    return Array.from({ length: total }, (_, i) => i + 1);
  }
  const pages = [1, current - 1, current, current + 1, total]
    .filter((value, index, arr) => value >= 1 && value <= total && arr.indexOf(value) === index)
    .sort((a, b) => a - b);
  const out: Array<number | "…"> = [];
  pages.forEach((page, index) => {
    if (index > 0 && page - pages[index - 1] > 1) out.push("…");
    out.push(page);
  });
  return out;
}

function ScoreRing({ score }: { score: number }) {
  const size = 54;
  const radius = size / 2 - 4;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - Math.max(0, Math.min(100, score)) / 100);
  const color = score >= 55 ? "#178a50" : score >= 35 ? "#2f6fed" : "#94a3b8";
  return (
    <span className="score-ring" title={`Eşleşme: %${score}`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="#e6ebf2" strokeWidth={4} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth={4}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <span className="score-ring-text">%{score}</span>
    </span>
  );
}

function EmptyIcon({ children }: { children: ReactNode }) {
  return <span className="empty-icon">{children}</span>;
}

const briefcaseIcon = (
  <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="7" width="18" height="13" rx="2" />
    <path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    <path d="M3 13h18" />
  </svg>
);

const searchIcon = (
  <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" aria-hidden="true">
    <circle cx="11" cy="11" r="7" />
    <path d="M16.5 16.5 21 21" />
  </svg>
);

function SkeletonCards({ count = 3 }: { count?: number }) {
  return (
    <div className="jobs-list" aria-busy="true">
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="skeleton-card" />
      ))}
    </div>
  );
}

export default function JobsTab() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [jobsLoading, setJobsLoading] = useState(false);
  const [jobsError, setJobsError] = useState("");
  const [jobsTotal, setJobsTotal] = useState(0);
  const [jobsPage, setJobsPage] = useState(1);
  const [jobsTotalPages, setJobsTotalPages] = useState(1);

  const [urlState] = useState<UrlFilterState>(readUrlState);
  const [jobsView, setJobsView] = useState<"all" | "matches">(urlState.view);

  const [matchedJobs, setMatchedJobs] = useState<JobMatch[]>([]);
  const [matchesLoading, setMatchesLoading] = useState(false);
  const [matchesError, setMatchesError] = useState("");
  const [matchesTotal, setMatchesTotal] = useState(0);
  const [matchesPage, setMatchesPage] = useState(1);
  const [matchesTotalPages, setMatchesTotalPages] = useState(1);

  const [applications, setApplications] = useState<Record<string, Application>>({});
  const [savingApplicationJobId, setSavingApplicationJobId] = useState<string | null>(null);
  const [applicationMessage, setApplicationMessage] = useState("");
  const [selectedJob, setSelectedJob] = useState<DetailJob | null>(null);
  const [similarJobs, setSimilarJobs] = useState<Job[]>([]);
  const [similarLoading, setSimilarLoading] = useState(false);
  const [copiedJobId, setCopiedJobId] = useState<string | null>(null);
  const [seenJobs, setSeenJobs] = useState<Record<string, true>>(() => {
    try { return JSON.parse(localStorage.getItem("jh_seen_jobs") || "{}"); } catch { return {}; }
  });
  function markSeen(id: string) {
    setSeenJobs((prev) => {
      if (prev[id]) return prev;
      const next = { ...prev, [id]: true as const };
      localStorage.setItem("jh_seen_jobs", JSON.stringify(Object.fromEntries(Object.keys(next).slice(-500).map(k => [k, true]))));
      return next;
    });
    void markJobSeen(id).catch(() => undefined);
  }

  useEffect(() => {
    void (async () => {
      try {
        const res = await getSeenJobIds();
        setSeenJobs((prev) => {
          const next = { ...prev };
          for (const id of res.ids || []) next[id] = true;
          return next;
        });
      } catch {}
    })();
  }, []);
  const [reportOpen, setReportOpen] = useState(false);
  const [reportReason, setReportReason] = useState<JobReportReason>("broken_link");
  const [reportDetail, setReportDetail] = useState("");
  const [reportBusy, setReportBusy] = useState(false);
  const [reportError, setReportError] = useState("");
  const [minScore, setMinScore] = useState(urlState.minScore);
  const [sortBy, setSortBy] = useState<"score" | "newest">("score");
  const [onlyNew, setOnlyNew] = useState(false);
  const [hideTracked, setHideTracked] = useState(urlState.hideTracked);
  const [visibleMatches, setVisibleMatches] = useState(JOB_RENDER_BATCH);
  const [visibleJobs, setVisibleJobs] = useState(JOB_RENDER_BATCH);

  const [jobFilters, setJobFilters] = useState<JobSearchParams>({
    search: urlState.search,
    location: urlState.location,
    work_mode: urlState.workMode,
    employment_type: urlState.employmentType,
    source: urlState.source,
    page: urlState.page,
    page_size: 10,
  });
  const [searchCopied, setSearchCopied] = useState(false);
  const [savedSearches, setSavedSearches] = useState<SavedSearch[]>([]);
  const [savingSearchOpen, setSavingSearchOpen] = useState(false);
  const [newSearchName, setNewSearchName] = useState("");
  const [editingSearchId, setEditingSearchId] = useState<string | null>(null);
  const [coverLetter, setCoverLetter] = useState<string | null>(null);
  const [coverBusy, setCoverBusy] = useState(false);
  const [coverError, setCoverError] = useState("");
  const [coverCopied, setCoverCopied] = useState(false);
  const [coverLanguage, setCoverLanguage] = useState<"en" | "tr">("en");

  async function loadApplications() {
    try {
      const data = await getApplications();
      const byJobId: Record<string, Application> = {};
      data.forEach((application) => {
        if (application.job_id) byJobId[application.job_id] = application;
      });
      setApplications(byJobId);
    } catch {
      // Başvuru durumları yüklenemezse ilanlar yine gösterilir.
    }
  }

  async function handleTrackJob(job: Job, status: "saved" | "applied") {
    setSavingApplicationJobId(job.id);
    setApplicationMessage("");
    try {
      const application = await saveApplication(job.id, status);
      setApplications((previous) => ({ ...previous, [job.id]: application }));
      setApplicationMessage(
        status === "applied"
          ? "Başvuru kaydedildi. Başvurularım sekmesinden takip edebilirsin."
          : "İlan kaydedildi. Başvurularım sekmesinden takip edebilirsin."
      );
    } catch (err) {
      setApplicationMessage(err instanceof Error ? err.message : "Kayıt oluşturulamadı.");
    } finally {
      setSavingApplicationJobId(null);
    }
  }

  async function handleCopyLink(job: Job) {
    try {
      await navigator.clipboard.writeText(job.application_url);
      setCopiedJobId(job.id);
      window.setTimeout(() => {
        setCopiedJobId((current) => (current === job.id ? null : current));
      }, 2000);
    } catch {
      setApplicationMessage("Link kopyalanamadı.");
    }
  }

  function renderApplicationActions(job: Job) {
    const application = applications[job.id];
    if (application) {
      return <span className={`app-status ${application.status}`}>{applicationStatusLabels[application.status]}</span>;
    }
    return (
      <span className="job-actions">
        <button type="button" className="job-save-button" disabled={savingApplicationJobId === job.id} onClick={() => void handleTrackJob(job, "saved")}>
          Kaydet
        </button>
        <button type="button" className="job-applied-button" disabled={savingApplicationJobId === job.id} onClick={() => void handleTrackJob(job, "applied")}>
          {savingApplicationJobId === job.id ? "Kaydediliyor..." : "Başvurdum"}
        </button>
      </span>
    );
  }

  async function loadJobs(page = 1, filtersOverride?: JobSearchParams) {
    const filters = filtersOverride ?? jobFilters;
    setJobsLoading(true);
    setJobsError("");
    try {
      const result = await getJobs({ ...filters, page, page_size: 10 });
      setJobs(result.items);
      setJobsTotal(result.total);
      setJobsPage(result.page);
      setJobsTotalPages(result.total_pages);
      setVisibleJobs(JOB_RENDER_BATCH);
    } catch (err) {
      setJobsError(err instanceof Error ? err.message : "İlanlar yüklenemedi.");
    } finally {
      setJobsLoading(false);
    }
  }

  async function loadJobMatches(page = 1, overrides?: { minScore?: number; hideTracked?: boolean; sort?: "score" | "newest" }) {
    const nextMin = overrides?.minScore ?? minScore;
    const nextHide = overrides?.hideTracked ?? hideTracked;
    const nextSort = overrides?.sort ?? sortBy;
    setMatchesLoading(true);
    setMatchesError("");
    try {
      const result = await getJobMatches(page, 10, { minScore: nextMin, hideTracked: nextHide, sort: nextSort });
      setMatchedJobs(result.items);
      setMatchesTotal(result.total);
      setMatchesPage(result.page);
      setMatchesTotalPages(result.total_pages);
      setVisibleMatches(JOB_RENDER_BATCH);
    } catch (err) {
      setMatchesError(err instanceof Error ? err.message : "Eşleşen ilanlar yüklenemedi.");
    } finally {
      setMatchesLoading(false);
    }
  }

  useEffect(() => {
    if (urlState.view === "all") {
      void loadJobs(urlState.page);
    } else {
      void loadJobMatches(urlState.page);
    }
    void loadApplications();
    void loadSavedSearches();
    // Yalnizca ilk yuklemede URL'deki durum uygulanir.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Filtre/gorunum/sayfa degisikliklerini URL'e yazar (yenileme & paylasim).
  useEffect(() => {
    const params = new URLSearchParams();
    if (jobsView === "all") params.set("view", "all");
    if (jobFilters.search) params.set("q", jobFilters.search);
    if (jobFilters.location) params.set("location", jobFilters.location);
    if (jobFilters.work_mode) params.set("work_mode", jobFilters.work_mode);
    if (jobFilters.employment_type) params.set("type", jobFilters.employment_type);
    if (jobFilters.source) params.set("source", jobFilters.source);
    if (minScore > 0) params.set("min", String(minScore));
    if (hideTracked) params.set("hide", "1");
    const page = jobsView === "all" ? jobsPage : matchesPage;
    if (page > 1) params.set("page", String(page));
    const query = params.toString();
    window.history.replaceState(
      null,
      "",
      query ? `${window.location.pathname}?${query}` : window.location.pathname,
    );
  }, [jobsView, jobFilters, minScore, hideTracked, jobsPage, matchesPage]);

  async function handleCopySearchLink() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setSearchCopied(true);
      window.setTimeout(() => setSearchCopied(false), 2000);
    } catch {
      setSearchCopied(false);
    }
  }

  async function loadSavedSearches() {
    try {
      setSavedSearches(await getSavedSearches());
    } catch {
      // Kayitli aramalar yuklenemezse ilanlar yine gosterilir.
    }
  }

  function currentCriteria(): Record<string, unknown> {
    return {
      view: jobsView,
      q: jobFilters.search || "",
      location: jobFilters.location || "",
      work_mode: jobFilters.work_mode || "",
      type: jobFilters.employment_type || "",
      source: jobFilters.source || "",
      min_score: minScore,
      hide_tracked: hideTracked,
    };
  }

  async function handleSaveSearch() {
    const name = newSearchName.trim();
    if (!name) return;
    try {
      const created = await createSavedSearch(name, currentCriteria());
      setSavedSearches((previous) => [created, ...previous]);
      setNewSearchName("");
      setSavingSearchOpen(false);
      setApplicationMessage("Arama kaydedildi.");
    } catch {
      setApplicationMessage("Arama kaydedilemedi.");
    }
  }

  async function handleUpdateSearch(id: string, data: { notify_in_app?: boolean; notify_email?: boolean; frequency?: "instant" | "daily" }) {
    try {
      const updated = await updateSavedSearch(id, data);
      setSavedSearches((previous) => previous.map((item) => (item.id === id ? updated : item)));
    } catch {
      setApplicationMessage("Arama ayarı güncellenemedi.");
    }
  }

  async function handleDeleteSearch(id: string) {
    try {
      await deleteSavedSearch(id);
      setSavedSearches((previous) => previous.filter((item) => item.id !== id));
    } catch {
      setApplicationMessage("Arama silinemedi.");
    }
  }

  function applySavedSearch(search: SavedSearch) {
    const criteria = search.criteria || {};
    const view = criteria.view === "all" ? "all" : "matches";
    const filters: JobSearchParams = {
      search: String(criteria.q || ""),
      location: String(criteria.location || ""),
      work_mode: String(criteria.work_mode || ""),
      employment_type: String(criteria.type || ""),
      source: String(criteria.source || ""),
      page: 1,
      page_size: 10,
    };
    const nextMin = Number(criteria.min_score) || 0;
    const nextHide = criteria.hide_tracked === true;

    setJobsView(view);
    setJobFilters(filters);
    setMinScore(nextMin);
    setHideTracked(nextHide);
    setVisibleJobs(JOB_RENDER_BATCH);
    setVisibleMatches(JOB_RENDER_BATCH);

    if (view === "all") {
      void loadJobs(1, filters);
    } else {
      void loadJobMatches(1, { minScore: nextMin, hideTracked: nextHide });
    }
  }

  async function handleGenerateCoverLetter(job: Job, language: "en" | "tr" = coverLanguage) {
    setCoverBusy(true);
    setCoverError("");
    setCoverCopied(false);
    try {
      const result = await generateCoverLetter(job.id, language);
      setCoverLetter(result.cover_letter);
      setCoverLanguage(language);
    } catch (err) {
      setCoverError(err instanceof Error ? err.message : "Ön yazı hazırlanamadı.");
    } finally {
      setCoverBusy(false);
    }
  }

  async function handleHideJob(job: Job) {
    try {
      await hideJob(job.id);
      setJobs((previous) => previous.filter((item) => item.id !== job.id));
      setMatchedJobs((previous) => previous.filter((item) => item.id !== job.id));
      setSelectedJob(null);
      setApplicationMessage("İlan gizlendi. Bir daha listede görünmeyecek.");
    } catch {
      setApplicationMessage("İlan gizlenemedi.");
    }
  }

  async function handleReportSubmit(event: FormEvent, job: Job) {
    event.preventDefault();
    setReportBusy(true);
    setReportError("");
    try {
      await reportJob(job.id, reportReason, reportDetail.trim() || undefined);
      setReportOpen(false);
      setReportDetail("");
      setApplicationMessage("Bildirimin alındı. Teşekkürler.");
    } catch (err) {
      setReportError(err instanceof Error ? err.message : "Bildirim gönderilemedi.");
    } finally {
      setReportBusy(false);
    }
  }

  useEffect(() => {
    setReportOpen(false);
    setReportDetail("");
    setReportError("");
    setCoverLetter(null);
    setCoverError("");
    setCoverCopied(false);
  }, [selectedJob]);

  useEffect(() => {
    if (selectedJob) markSeen(selectedJob.id);
  }, [selectedJob?.id]);

  useEffect(() => {
    const jobId = sessionStorage.getItem("jh_open_job");
    if (!jobId) return;
    sessionStorage.removeItem("jh_open_job");
    void (async () => {
      try {
        const job = await getJob(jobId);
        setSelectedJob(job);
      } catch {
        // ilan bulunamazsa sessiz gec
      }
    })();
  }, []);

  useEffect(() => {
    if (!selectedJob) {
      setSimilarJobs([]);
      return;
    }
    let cancelled = false;
    setSimilarLoading(true);
    getSimilarJobs(selectedJob.id)
      .then((jobs) => {
        if (!cancelled) {
          setSimilarJobs(jobs);
          setSimilarLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setSimilarJobs([]);
          setSimilarLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedJob]);

  function renderDetailModal() {
    if (!selectedJob) return null;
    const job = selectedJob;
    return (
      <div className="job-modal-overlay" onClick={() => setSelectedJob(null)}>
        <div className="job-modal" onClick={(e) => e.stopPropagation()}>
          <div className="job-modal-header">
            <div className="job-title-block">
              <CompanyAvatar company={job.company} large />
              <div>
                <span className="eyebrow">{job.source}{(job as any).duplicate_count > 1 ? ` +${(job as any).duplicate_count - 1} kaynak` : ""}{!seenJobs[job.id] ? <span className="job-new-badge">Yeni</span> : null}</span>
                <h2>{job.title}</h2>
                <p>{job.company}</p>
              </div>
            </div>
            <button type="button" className="job-modal-close" onClick={() => setSelectedJob(null)}>Kapat</button>
          </div>

          <div className="job-meta">
            {job.location && <span>{job.location}</span>}
            {job.work_mode && <span>{job.work_mode}</span>}
            {job.employment_type && <span>{job.employment_type}</span>}
            {job.experience_level && <span>{job.experience_level}</span>}
            {job.salary_min != null && (
              <span>
                {job.salary_min}{job.salary_max != null ? ` - ${job.salary_max}` : ""} {job.salary_currency || ""}
              </span>
            )}
          </div>

          {isMatch(job) && (
            <>
              <div className="modal-score">
                <ScoreRing score={job.match_score} />
                <div>
                  <strong>%{job.match_score} eşleşme</strong>
                  <small>Profiline göre hesaplanır</small>
                </div>
              </div>
              {job.match_reasons.length > 0 && (
                <div className="match-reasons">
                  {job.match_reasons.map((reason, index) => <span key={index}>{reason}</span>)}
                </div>
              )}
              {job.matched_skills.length > 0 && (
                <div className="job-skills">
                  <strong>Eşleşen yetkinlikler:</strong>
                  {job.matched_skills.map((skill, index) => <span key={`m-${index}`}>{skill}</span>)}
                </div>
              )}
              <div className="match-action-items">
                <MatchActionItems job={job} />
              </div>
            </>
          )}

          {stripHtml(job.description).split("\n").filter((line) => line.trim()).length > 0 && (
            <div>
              {stripHtml(job.description)
                .split("\n")
                .filter((line) => line.trim())
                .map((line, index) => (
                  <p key={index} className="job-description-full">{line}</p>
                ))}
            </div>
          )}

          {job.skills?.length > 0 && (
            <div className="job-skills">
              <strong>İlanda geçen yetkinlikler:</strong>
              {job.skills.map((skill, index) => <span key={`s-${index}`}>{skill}</span>)}
            </div>
          )}

          <div className="similar-jobs">
            <h3>Benzer İlanlar</h3>
            {similarLoading ? (
              <p className="similar-loading">Yükleniyor...</p>
            ) : similarJobs.length > 0 ? (
              <ul>
                {similarJobs.map((similar) => (
                  <li key={similar.id}>
                    <button
                      type="button"
                      className="similar-item"
                      onClick={() => setSelectedJob(similar)}
                    >
                      <span className="similar-title">{similar.title}</span>
                      <span className="similar-meta">
                        {similar.company} · {similar.source}
                        {similar.location ? ` · ${similar.location}` : ""}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="similar-empty">Benzer ilan bulunamadı.</p>
            )}
          </div>

                    {(coverBusy || coverLetter !== null || coverError !== "") && (
            <div className="cover-letter-panel">
              <div className="cover-letter-head">
                <span className="cover-letter-label">Ön yazı dili</span>
                <div className="cover-letter-lang" role="group" aria-label="Dil">
                  <button
                    type="button"
                    className={coverLanguage === "en" ? "active" : ""}
                    onClick={() => void handleGenerateCoverLetter(job, "en")}
                    disabled={coverBusy}
                  >
                    English
                  </button>
                  <button
                    type="button"
                    className={coverLanguage === "tr" ? "active" : ""}
                    onClick={() => void handleGenerateCoverLetter(job, "tr")}
                    disabled={coverBusy}
                  >
                    Türkçe
                  </button>
                </div>
              </div>
              {coverBusy ? (
                <p>Ön yazı hazırlanıyor...</p>
              ) : coverError ? (
                <div className="message error">{coverError}</div>
              ) : (
                <>
                  <textarea value={coverLetter ?? ""} readOnly rows={12} aria-label="Ön yazı taslağı" />
                  <div className="cover-letter-actions">
                    <button
                      type="button"
                      className="job-report-submit"
                      onClick={() => {
                        if (!coverLetter) return;
                        void navigator.clipboard
                          .writeText(coverLetter)
                          .then(() => {
                            setCoverCopied(true);
                            window.setTimeout(() => setCoverCopied(false), 2000);
                          })
                          .catch(() => undefined);
                      }}
                    >
                      {coverCopied ? "Kopyalandı ✓" : "Ön yazıyı kopyala"}
                    </button>
                    <button type="button" className="job-report-cancel" onClick={() => setCoverLetter(null)}>
                      Kapat
                    </button>
                  </div>
                </>
              )}
            </div>
          )}
{reportOpen && (
            <form className="job-report-form" onSubmit={(event) => void handleReportSubmit(event, job)}>
              <label htmlFor="job-report-reason">Bildirim nedeni</label>
              <select
                id="job-report-reason"
                value={reportReason}
                onChange={(event) => setReportReason(event.target.value as JobReportReason)}
                disabled={reportBusy}
              >
                <option value="broken_link">Bağlantı çalışmıyor</option>
                <option value="duplicate">Mükerrer ilan</option>
                <option value="irrelevant">Alakasız ilan</option>
                <option value="spam">Spam / dolandırıcılık</option>
                <option value="other">Diğer</option>
              </select>
              <textarea
                value={reportDetail}
                onChange={(event) => setReportDetail(event.target.value)}
                maxLength={1000}
                rows={3}
                placeholder="İstersen kısaca açıkla (isteğe bağlı)"
                disabled={reportBusy}
              />
              {reportError && <div className="message error">{reportError}</div>}
              <div className="job-report-actions">
                <button type="submit" className="job-report-submit" disabled={reportBusy}>
                  {reportBusy ? "Gönderiliyor..." : "Bildirimi gönder"}
                </button>
                <button type="button" className="job-report-cancel" onClick={() => setReportOpen(false)} disabled={reportBusy}>
                  Vazgeç
                </button>
              </div>
            </form>
          )}

          <div className="job-modal-footer">
            <button type="button" className="job-detail-button job-copy-button" onClick={() => void handleHideJob(job)}>Gizle</button>
            <button type="button" className="job-detail-button job-copy-button" onClick={() => setReportOpen((open) => !open)}>Bildir</button>
            <button type="button" className="job-detail-button job-copy-button" onClick={() => void handleCopyLink(job)}>{copiedJobId === job.id ? "Kopyalandı ✓" : "Linki kopyala"}</button>
            <button type="button" className="job-detail-button job-copy-button" onClick={() => void handleGenerateCoverLetter(job)} disabled={coverBusy}>Ön yazı hazırla</button>
            <span className="job-actions-inline">{renderApplicationActions(job)}</span>
            <a href={job.application_url} target="_blank" rel="noopener noreferrer" className="job-apply-link">İlana git →</a>
          </div>
        </div>
      </div>
    );
  }

  return (
    <section className="jobs-section">
      <div className="dashboard-heading">
        <div>
          <span className="eyebrow">KARİYER FIRSATLARI</span>
          <h1>İş İlanları</h1>
          <p>Profiline uygun fırsatları keşfet.</p>
        </div>
        <span>{jobsView === "matches" ? `${matchesTotal} eşleşme` : `${jobsTotal} ilan`}</span>
      </div>

      <div className="jobs-toolbar">
        <div className="jobs-toolbar-left">
          <div className="jobs-view-switch">
        <button type="button" className={jobsView === "matches" ? "active" : ""} onClick={() => { setJobsView("matches"); void loadJobMatches(1); }}>
          Sana Uygun İlanlar
        </button>
        <button type="button" className={jobsView === "all" ? "active" : ""} onClick={() => { setJobsView("all"); void loadJobs(1); }}>
          Tüm İlanlar
        </button>
      </div>
          <div className="jobs-sort-bar">
            {jobsView === "matches" && (
              <>
                <span>Sırala:</span>
                <button type="button" className={sortBy === "score" ? "active" : ""} onClick={() => { setSortBy("score"); void loadJobMatches(1, { sort: "score" }); }}>En yüksek eşleşme</button>
                <button type="button" className={sortBy === "newest" ? "active" : ""} onClick={() => { setSortBy("newest"); void loadJobMatches(1, { sort: "newest" }); }}>En yeni</button>
              </>
            )}
            <button type="button" className={onlyNew ? "active" : ""} onClick={() => setOnlyNew((v) => !v)}>Sadece yeni</button>
          </div>
        </div>
        <div className="jobs-toolbar-right">
          <button type="button" className="saved-search-toggle" onClick={() => setSavingSearchOpen((open) => !open)}>Aramayı kaydet</button>
        </div>
      </div>

      {(savingSearchOpen || savedSearches.length > 0) && (
      <div className="saved-searches-bar">
        <button
          type="button"
          className="saved-search-toggle"
          onClick={() => setSavingSearchOpen((open) => !open)}
        >
          Aramayı kaydet
        </button>
        {savingSearchOpen && (
          <span className="saved-search-form">
            <input
              type="text"
              value={newSearchName}
              maxLength={120}
              placeholder="Arama adı (ör. Remote Python)"
              onChange={(event) => setNewSearchName(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") void handleSaveSearch();
              }}
            />
            <button type="button" onClick={() => void handleSaveSearch()} disabled={!newSearchName.trim()}>
              Kaydet
            </button>
            <button type="button" onClick={() => setSavingSearchOpen(false)}>
              Vazgeç
            </button>
          </span>
        )}
        {savedSearches.map((search) => (
          <span key={search.id} className="saved-search-chip">
            <button type="button" onClick={() => applySavedSearch(search)}>
              {search.name}
            </button>
            <button
              type="button"
              aria-label={`${search.name} bildirim ayarları`}
              onClick={() => setEditingSearchId((v) => v === search.id ? null : search.id)}
            >
              ⚙
            </button>
            <button
              type="button"
              aria-label={`${search.name} aramasını sil`}
              onClick={() => void handleDeleteSearch(search.id)}
            >
              ×
            </button>
          </span>
        ))}
      </div>

      )}
      {editingSearchId && (() => {
        const s = savedSearches.find((x) => x.id === editingSearchId);
        if (!s) return null;
        return (
          <div className="saved-search-prefs-panel">
            <strong>{s.name} bildirim ayarları{s.new_count > 0 ? ` (${s.new_count} yeni)` : ""}</strong>
            <label><input type="checkbox" checked={s.notify_in_app} onChange={(e) => void handleUpdateSearch(s.id, { notify_in_app: e.target.checked })} /> Uygulama içi bildirim</label>
            <label><input type="checkbox" checked={s.notify_email} onChange={(e) => void handleUpdateSearch(s.id, { notify_email: e.target.checked })} /> E-posta bildirimi</label>
            <label>
              Sıklık
              <select value={s.frequency} onChange={(e) => void handleUpdateSearch(s.id, { frequency: e.target.value as "instant" | "daily" })}>
                <option value="instant">Anlık</option>
                <option value="daily">Günlük özet</option>
              </select>
            </label>
          </div>
        );
      })()}


      {applicationMessage && <div className="message success">{applicationMessage}</div>}

      {jobsView === "matches" && (
        <div className="matches-section">
          <div className="matches-filters">
            <label>
              Min. eşleşme: %{minScore}
              <input type="range" min={0} max={90} step={5} value={minScore}
                onChange={(e) => { const v = Number(e.target.value); setMinScore(v); void loadJobMatches(1, { minScore: v }); }} />
            </label>
            <label className="checkbox-label">
              <input type="checkbox" checked={hideTracked}
                onChange={(e) => { const v = e.target.checked; setHideTracked(v); void loadJobMatches(1, { hideTracked: v }); }} />
              Kaydedilen/başvurulanları gizle
            </label>
          </div>
          {matchesError && <div className="error-message">{matchesError}</div>}
          {matchesLoading ? (
            <SkeletonCards count={3} />
          ) : matchedJobs.length === 0 ? (
            <div className="empty-state">
              <EmptyIcon>{briefcaseIcon}</EmptyIcon>
              <p>Henüz eşleşen ilan bulunamadı. Profilindeki pozisyon, yetkinlik ve konum tercihlerini kontrol edebilirsin.</p>
            </div>
          ) : (
            <div className="jobs-list">
              {mergeDuplicateJobs(matchedJobs).filter((j) => !onlyNew || !seenJobs[j.id]).slice(0, visibleMatches).map((job) => (
                <article className="job-card match-job-card" key={job.id}>
                  <div className="job-card-header">
                    <div className="job-title-block">
                      <CompanyAvatar company={job.company} />
                      <div>
                        <h2 className="job-title-link" onClick={() => setSelectedJob(job)}>{job.title}</h2>
                        <p>{job.company}</p>
                      </div>
                    </div>
                    <ScoreRing score={job.match_score} />
                  </div>
                  <div className="job-meta">
                    {isNewJob(job) && <span className="new-badge">Yeni</span>}
                    {job.location && <span>{job.location}</span>}
                    {job.work_mode && <span>{job.work_mode}</span>}
                    {job.employment_type && <span>{job.employment_type}</span>}
                    {job.salary_min != null && (
                      <span className="salary-chip">
                        {job.salary_min}{job.salary_max != null ? ` - ${job.salary_max}` : ""} {job.salary_currency || ""}
                      </span>
                    )}
                  </div>
                  {job.match_reasons.length > 0 && (
                    <div className="match-reasons">
                      {job.match_reasons.map((reason, index) => <span key={`${job.id}-reason-${index}`}>{reason}</span>)}
                    </div>
                  )}
                  {job.matched_skills.length > 0 && (
                    <div className="job-skills">
                      <strong>Eşleşen yetkinlikler:</strong>
                      {job.matched_skills.map((skill, index) => <span key={`${job.id}-matched-${index}`}>{skill}</span>)}
                    </div>
                  )}
                  <div className="match-action-items">
                    <MatchActionItems job={job} />
                  </div>
                  {stripHtml(job.description) && <p className="job-description">{stripHtml(job.description).slice(0, 650)}{stripHtml(job.description).length > 650 ? "..." : ""}</p>}
                  <div className="job-card-footer">
                    <button type="button" className="job-detail-button" onClick={() => setSelectedJob(job)}>Detay</button>
                    <button type="button" className="job-detail-button job-copy-button" onClick={() => void handleCopyLink(job)}>{copiedJobId === job.id ? "Kopyalandı ✓" : "Kopyala"}</button>
                    <span className="job-actions-inline">{renderApplicationActions(job)}</span>
                    <a href={job.application_url} target="_blank" rel="noopener noreferrer" className="job-apply-link">İlanı görüntüle →</a>
                  </div>
                </article>
              ))}
            </div>
          )}
          {!matchesLoading && matchedJobs.length > visibleMatches && (
            <>
              <LoadMoreSentinel shown={visibleMatches} total={matchedJobs.length} onLoad={() => setVisibleMatches((count) => count + JOB_RENDER_BATCH)} />
              <div className="jobs-load-more">
                <button type="button" onClick={() => setVisibleMatches((count) => count + JOB_RENDER_BATCH)}>
                  Daha fazla göster
                </button>
              </div>
            </>
          )}
          {!matchesLoading && matchesTotalPages > 1 && (
            <div className="jobs-pagination">
              <button type="button" disabled={matchesPage <= 1} onClick={() => void loadJobMatches(matchesPage - 1)}>Önceki</button>
              <span className="page-numbers" aria-label={`Sayfa ${matchesPage} / ${matchesTotalPages}`}>
                {pageWindow(matchesPage, matchesTotalPages).map((page, index) =>
                  page === "…" ? (
                    <span key={`gap-${index}`} className="page-ellipsis" aria-hidden="true">…</span>
                  ) : (
                    <button
                      key={page}
                      type="button"
                      className={page === matchesPage ? "page-number active" : "page-number"}
                      aria-current={page === matchesPage ? "page" : undefined}
                      onClick={() => void loadJobMatches(page)}
                    >
                      {page}
                    </button>
                  )
                )}
              </span>
              <button type="button" disabled={matchesPage >= matchesTotalPages} onClick={() => void loadJobMatches(matchesPage + 1)}>Sonraki</button>
            </div>
          )}
        </div>
      )}

      {jobsView === "all" && (
        <>
          <div className="jobs-filters">
            <input type="text" placeholder="Pozisyon, şirket veya anahtar kelime..." value={jobFilters.search || ""} onChange={(e) => setJobFilters((prev) => ({ ...prev, search: e.target.value }))} />
            <input type="text" placeholder="Şehir veya ülke" value={jobFilters.location || ""} onChange={(e) => setJobFilters((prev) => ({ ...prev, location: e.target.value }))} />
            <select value={jobFilters.work_mode || ""} onChange={(e) => setJobFilters((prev) => ({ ...prev, work_mode: e.target.value }))}>
              <option value="">Tüm çalışma modelleri</option>
              <option value="remote">Uzaktan</option>
              <option value="hybrid">Hibrit</option>
              <option value="onsite">Ofisten</option>
            </select>
            <select value={jobFilters.employment_type || ""} onChange={(e) => setJobFilters((prev) => ({ ...prev, employment_type: e.target.value }))}>
              <option value="">Tüm çalışma türleri</option>
              <option value="full-time">Tam zamanlı</option>
              <option value="part-time">Yarı zamanlı</option>
              <option value="contract">Sözleşmeli</option>
              <option value="internship">Staj</option>
            </select>

            <select
              value={jobFilters.source || ""}
              onChange={(e) =>
                setJobFilters((prev) => ({ ...prev, source: e.target.value }))
              }
            >
              <option value="">Tüm kaynaklar</option>
              <option value="arbeitnow">Arbeitnow</option>
              <option value="remoteok">RemoteOK</option>
              <option value="himalayas">Himalayas</option>
              <option value="jobicy">Jobicy</option>
              <option value="weworkremotely">We Work Remotely</option>
              <option value="remotive">Remotive</option>
              <option value="workingnomads">Working Nomads</option>
              <option value="ashby">Ashby</option>
            </select>
            <button type="button" onClick={() => void loadJobs(1)} disabled={jobsLoading}>{jobsLoading ? "Yükleniyor..." : "İlanları ara"}</button>
            <button type="button" className="jobs-share-button" onClick={() => void handleCopySearchLink()}>{searchCopied ? "Bağlantı kopyalandı ✓" : "Bağlantıyı kopyala"}</button>
          </div>

          {jobsError && <div className="error-message">{jobsError}</div>}
          {jobsLoading ? (
            <SkeletonCards count={3} />
          ) : jobs.length === 0 ? (
            <div className="empty-state">
              <EmptyIcon>{searchIcon}</EmptyIcon>
              <p>Henüz gösterilecek ilan bulunamadı.</p>
            </div>
          ) : (
            <div className="jobs-list">
              {mergeDuplicateJobs(jobs).filter((j) => !onlyNew || !seenJobs[j.id]).slice(0, visibleJobs).map((job) => (
                <article className="job-card" key={job.id}>
                  <div className="job-card-header">
                    <div className="job-title-block">
                      <CompanyAvatar company={job.company} />
                      <div>
                        <h2 className="job-title-link" onClick={() => setSelectedJob(job)}>{job.title}</h2>
                        <p>{job.company}</p>
                      </div>
                    </div>
                    <span className="job-source">{job.source}{(job as any).duplicate_count > 1 ? ` +${(job as any).duplicate_count - 1} kaynak` : ""}{!seenJobs[job.id] ? <span className="job-new-badge">Yeni</span> : null}</span>
                  </div>
                  <div className="job-meta">
                    {isNewJob(job) && <span className="new-badge">Yeni</span>}
                    {job.location && <span>{job.location}</span>}
                    {job.work_mode && <span>{job.work_mode}</span>}
                    {job.employment_type && <span>{job.employment_type}</span>}
                    {job.salary_min != null && (
                      <span className="salary-chip">
                        {job.salary_min}{job.salary_max != null ? ` - ${job.salary_max}` : ""} {job.salary_currency || ""}
                      </span>
                    )}
                  </div>
                  {stripHtml(job.description) && <p className="job-description">{stripHtml(job.description).slice(0, 650)}{stripHtml(job.description).length > 650 ? "..." : ""}</p>}
                  {job.skills?.length > 0 && (
                    <div className="job-skills">
                      {job.skills.slice(0, 8).map((skill, index) => <span key={`${job.id}-skill-${index}`}>{skill}</span>)}
                    </div>
                  )}
                  <div className="job-card-footer">
                    <button type="button" className="job-detail-button" onClick={() => setSelectedJob(job)}>Detay</button>
                    <button type="button" className="job-detail-button job-copy-button" onClick={() => void handleCopyLink(job)}>{copiedJobId === job.id ? "Kopyalandı ✓" : "Kopyala"}</button>
                    <span className="job-actions-inline">{renderApplicationActions(job)}</span>
                    <a href={job.application_url} target="_blank" rel="noopener noreferrer" className="job-apply-link">İlanı görüntüle →</a>
                  </div>
                </article>
              ))}
            </div>
          )}
          {!jobsLoading && jobs.length > visibleJobs && (
            <>
              <LoadMoreSentinel shown={visibleJobs} total={jobs.length} onLoad={() => setVisibleJobs((count) => count + JOB_RENDER_BATCH)} />
              <div className="jobs-load-more">
                <button type="button" onClick={() => setVisibleJobs((count) => count + JOB_RENDER_BATCH)}>
                  Daha fazla göster
                </button>
              </div>
            </>
          )}
          {!jobsLoading && jobsTotalPages > 1 && (
            <div className="jobs-pagination">
              <button type="button" disabled={jobsPage <= 1} onClick={() => void loadJobs(jobsPage - 1)}>Önceki</button>
              <span className="page-numbers" aria-label={`Sayfa ${jobsPage} / ${jobsTotalPages}`}>
                {pageWindow(jobsPage, jobsTotalPages).map((page, index) =>
                  page === "…" ? (
                    <span key={`gap-${index}`} className="page-ellipsis" aria-hidden="true">…</span>
                  ) : (
                    <button
                      key={page}
                      type="button"
                      className={page === jobsPage ? "page-number active" : "page-number"}
                      aria-current={page === jobsPage ? "page" : undefined}
                      onClick={() => void loadJobs(page)}
                    >
                      {page}
                    </button>
                  )
                )}
              </span>
              <button type="button" disabled={jobsPage >= jobsTotalPages} onClick={() => void loadJobs(jobsPage + 1)}>Sonraki</button>
            </div>
          )}
        </>
      )}

      {renderDetailModal()}
    </section>
  );
}
