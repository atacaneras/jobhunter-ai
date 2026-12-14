import { useEffect, useState } from "react";
import {
  importProfileFromResume,
  listResumes,
  type ProfileImportResult,
  type ResumeListItem,
} from "../cvApi";
import "./CvImport.css";

const FIELD_LABELS: Record<string, string> = {
  full_name: "Ad soyad",
  experience_level: "Deneyim seviyesi",
  skills: "Beceriler",
  target_job_titles: "Hedef pozisyonlar",
  preferred_locations: "Tercih edilen konumlar",
};

interface Props {
  onImported?: () => void | Promise<void>;
}

export default function CvImport({ onImported }: Props) {
  const [resumes, setResumes] = useState<ResumeListItem[]>([]);
  const [resumeId, setResumeId] = useState("");
  const [text, setText] = useState("");
  const [overwrite, setOverwrite] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ProfileImportResult | null>(null);

  useEffect(() => {
    let cancelled = false;
    listResumes()
      .then((items) => {
        if (cancelled) return;
        setResumes(items);
        if (items.length > 0) setResumeId(items[0].id);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleImport() {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const trimmed = text.trim();
      const outcome = await importProfileFromResume({
        resume_id: trimmed ? undefined : resumeId || undefined,
        text: trimmed || undefined,
        overwrite,
      });
      setResult(outcome);
      await onImported?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Profil doldurulamadı.");
    } finally {
      setBusy(false);
    }
  }

  const appliedEntries = result ? Object.entries(result.applied) : [];

  return (
    <section className="profile-section cv-import">
      <div className="section-heading">
        <span className="section-number">CV</span>
        <div>
          <h2>CV'den profil doldurma</h2>
          <p>Yüklediğin CV'den beceri ve pozisyon bilgilerini profiline aktar.</p>
        </div>
      </div>

      <div className="cv-import-row">
        <label htmlFor="cv-import-resume">Kaynak CV</label>
        <select
          id="cv-import-resume"
          value={resumeId}
          onChange={(e) => setResumeId(e.target.value)}
          disabled={resumes.length === 0 || busy}
        >
          {resumes.length === 0 ? (
            <option value="">Henüz CV yok — metni aşağıya yapıştır</option>
          ) : (
            resumes.map((resume) => (
              <option key={resume.id} value={resume.id}>
                {resume.original_filename ?? resume.file_name ?? "CV"}
              </option>
            ))
          )}
        </select>
      </div>

      <div className="cv-import-row">
        <label htmlFor="cv-import-text">veya CV metnini yapıştır</label>
        <textarea
          id="cv-import-text"
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="CV metnin buraya yapıştırılırsa kaynak CV yerine bu metin kullanılır."
          disabled={busy}
        />
      </div>

      <label className="cv-import-check">
        <input
          type="checkbox"
          checked={overwrite}
          onChange={(e) => setOverwrite(e.target.checked)}
          disabled={busy}
        />
        Mevcut bilgilerin üzerine yaz
      </label>

      <button
        type="button"
        className="cv-import-button"
        onClick={() => void handleImport()}
        disabled={busy}
      >
        {busy ? "Profil dolduruluyor..." : "CV'den profilimi doldur"}
      </button>

      {error && <div className="message error">{error}</div>}

      {result && (
        <div className="cv-import-result" role="status">
          {appliedEntries.length === 0 ? (
            <p>Aktarılacak yeni bilgi bulunamadı; profilin zaten güncel.</p>
          ) : (
            <>
              <p>Profil güncellendi (tamamlanma % {result.profile_completeness}):</p>
              <ul>
                {appliedEntries.map(([field, values]) => (
                  <li key={field}>
                    <strong>{FIELD_LABELS[field] ?? field}:</strong>{" "}
                    {values.join(", ")}
                  </li>
                ))}
              </ul>
            </>
          )}
          {result.skipped_fields.length > 0 && (
            <p className="cv-import-skipped">
              Atlanan alanlar:{" "}
              {result.skipped_fields
                .map((field) => FIELD_LABELS[field] ?? field)
                .join(", ")}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
