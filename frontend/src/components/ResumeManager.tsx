import { useEffect, useState } from "react";
import type { ChangeEvent } from "react";
import {
  analyzeResume,
  createCertification,
  createEducation,
  createWorkExperience,
  deleteResume,
  getCertifications,
  getEducation,
  getResumes,
  getWorkExperiences,
  updateProfile,
  uploadResume,
} from "../api";
import type {
  Certification,
  CertificationCreate,
  CVAnalysis,
  Education,
  EducationCreate,
  ProfileUpdate,
  Resume,
  UserProfile,
  WorkExperience,
  WorkExperienceCreate,
} from "../api";

type ResumeManagerProps = {
  onProfileUpdated: (profile: UserProfile) => void;
  onCareerChanged?: () => void;
};

export default function ResumeManager({
  onProfileUpdated,
  onCareerChanged,
}: ResumeManagerProps) {
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [resumeLoading, setResumeLoading] = useState(false);
  const [uploadingResume, setUploadingResume] = useState(false);
  const [analyzingResumeId, setAnalyzingResumeId] = useState<string | null>(null);
  const [deletingResumeId, setDeletingResumeId] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<CVAnalysis | null>(null);
  const [applyingAnalysis, setApplyingAnalysis] = useState(false);
  const [resumeError, setResumeError] = useState("");

  const [selectedAnalysisFields, setSelectedAnalysisFields] = useState({
    full_name: true,
    headline: true,
    summary: true,
    experience_level: true,
    skills: true,
    target_job_titles: true,
    languages: true,
  });

  const [selectedWorkExperiences, setSelectedWorkExperiences] = useState<boolean[]>([]);
  const [selectedEducations, setSelectedEducations] = useState<boolean[]>([]);
  const [selectedCertifications, setSelectedCertifications] = useState<boolean[]>([]);
  const [savingCareerHistory, setSavingCareerHistory] = useState(false);

  const [workExperiences, setWorkExperiences] = useState<WorkExperience[]>([]);
  const [educations, setEducations] = useState<Education[]>([]);
  const [certifications, setCertifications] = useState<Certification[]>([]);

  const [success, setSuccess] = useState("");

  async function loadResumes() {
    setResumeLoading(true);
    setResumeError("");

    try {
      const data = await getResumes();
      setResumes(data);
    } catch (err) {
      setResumeError(
        err instanceof Error ? err.message : "CV listesi yüklenemedi."
      );
    } finally {
      setResumeLoading(false);
    }
  }

  async function handleDeleteResume(resume: { id: string; original_filename: string }) {
    if (
      !window.confirm(
        `"${resume.original_filename}" CV'si kalıcı olarak silinecek. Emin misin?`
      )
    ) {
      return;
    }

    setDeletingResumeId(resume.id);
    setResumeError("");
    setSuccess("");

    try {
      await deleteResume(resume.id);
      setResumes((previous) => previous.filter((item) => item.id !== resume.id));
      setSuccess("CV silindi.");
    } catch (err) {
      setResumeError(err instanceof Error ? err.message : "CV silinemedi.");
    } finally {
      setDeletingResumeId(null);
    }
  }

  async function handleResumeUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;

    setResumeError("");
    setAnalysis(null);
    setUploadingResume(true);

    try {
      await uploadResume(file);
      await loadResumes();
      setSuccess("CV başarıyla yüklendi.");
    } catch (err) {
      setResumeError(
        err instanceof Error ? err.message : "CV yüklenemedi."
      );
    } finally {
      setUploadingResume(false);
      event.target.value = "";
    }
  }

  async function handleAnalyzeResume(resumeId: string) {
    setResumeError("");
    setAnalysis(null);
    setAnalyzingResumeId(resumeId);

    try {
      const result = await analyzeResume(resumeId);
      setAnalysis(result);

      setSelectedAnalysisFields({
        full_name: true,
        headline: true,
        summary: true,
        experience_level: true,
        skills: true,
        target_job_titles: true,
        languages: true,
      });
      setSelectedWorkExperiences(result.work_experience.map(() => true));
      setSelectedEducations(result.education.map(() => true));
      setSelectedCertifications(result.certifications.map(() => true));
    } catch (err) {
      setResumeError(
        err instanceof Error ? err.message : "CV analiz edilemedi."
      );
    } finally {
      setAnalyzingResumeId(null);
    }
  }

  async function handleApplyAnalysis(): Promise<boolean> {
    if (!analysis) return false;

    const data: ProfileUpdate = {};

    if (selectedAnalysisFields.full_name && analysis.full_name) {
      data.full_name = analysis.full_name;
    }

    if (selectedAnalysisFields.headline && analysis.headline) {
      data.headline = analysis.headline;
    }

    if (selectedAnalysisFields.summary && analysis.professional_summary) {
      data.summary = analysis.professional_summary;
    }

    if (selectedAnalysisFields.experience_level && analysis.experience_level) {
      data.experience_level = analysis.experience_level;
    }

    if (selectedAnalysisFields.skills) {
      data.skills = analysis.skills;
    }

    if (selectedAnalysisFields.target_job_titles) {
      data.target_job_titles = analysis.suggested_job_titles;
    }

    if (selectedAnalysisFields.languages) {
      data.languages = analysis.languages.map((item) =>
        item.proficiency
          ? `${item.language} - ${item.proficiency}`
          : item.language
      );
    }

    if (Object.keys(data).length === 0) {
      setResumeError("Profile aktarımı için en az bir alan seçmelisin.");
      return false;
    }

    setApplyingAnalysis(true);
    setResumeError("");
    setSuccess("");

    try {
      const savedProfile = await updateProfile(data);
      onProfileUpdated(savedProfile);
      setSuccess("Seçtiğin CV bilgileri profiline aktarıldı.");
      return true;
    } catch (err) {
      setResumeError(
        err instanceof Error ? err.message : "Profil güncellenemedi."
      );
      return false;
    } finally {
      setApplyingAnalysis(false);
    }
  }

  async function handleSaveCareerHistory(): Promise<boolean> {
    if (!analysis) return false;

    setSavingCareerHistory(true);
    setResumeError("");
    setSuccess("");

    let added = 0;
    let skipped = 0;

    try {
      const [
        existingExperiences,
        existingEducations,
        existingCertifications,
      ] = await Promise.all([
        getWorkExperiences(),
        getEducation(),
        getCertifications(),
      ]);

      // Bulanık eşleştirme: biçim farkları (tarih biçimi, "Acme Inc." vs
      // "Acme", büyük/küçük harf) aynı kaydı iki kez yazmayı engeller.
      const normText = (value: string | null | undefined) =>
        (value ?? "")
          .trim()
          .toLocaleLowerCase("tr-TR")
          .replace(/[.,&/()\-—]/g, " ")
          .replace(/\s+/g, " ")
          .trim();

      const dateKey = (value: string | null | undefined) => {
        const text = value ?? "";
        const yearMonth = text.match(/(\d{4})[-/](\d{2})/);
        if (yearMonth) return `${yearMonth[1]}-${yearMonth[2]}`;
        const year = text.match(/(\d{4})/);
        return year ? year[1] : "";
      };

      const samePeriod = (a: string | null | undefined, b: string | null | undefined) => {
        const da = dateKey(a);
        const db = dateKey(b);
        if (!da || !db) return true;
        return da === db || da.slice(0, 4) === db.slice(0, 4);
      };

      const experiences: Array<Partial<WorkExperience>> = [...existingExperiences];
      const educations: Array<Partial<Education>> = [...existingEducations];
      const certifications: Array<Partial<Certification>> = [...existingCertifications];

      for (let index = 0; index < analysis.work_experience.length; index++) {
        const item = analysis.work_experience[index];

        if (!selectedWorkExperiences[index]) continue;

        if (!item.job_title?.trim() || !item.company?.trim()) {
          skipped++;
          continue;
        }

        const isDuplicate = experiences.some(
          (existing) =>
            normText(existing.job_title) === normText(item.job_title) &&
            normText(existing.company) === normText(item.company) &&
            samePeriod(existing.start_date, item.start_date)
        );

        if (isDuplicate) {
          skipped++;
          continue;
        }

        const data: WorkExperienceCreate = {
          job_title: item.job_title,
          company: item.company,
          location: item.location,
          start_date: item.start_date,
          end_date: item.end_date,
          description: item.description ?? [],
          sort_order: index,
        };

        await createWorkExperience(data);
        experiences.push(data);
        added++;
      }

      for (let index = 0; index < analysis.education.length; index++) {
        const item = analysis.education[index];

        if (!selectedEducations[index]) continue;

        if (!item.institution?.trim()) {
          skipped++;
          continue;
        }

        const isDuplicate = educations.some(
          (existing) =>
            normText(existing.institution) === normText(item.institution) &&
            (!normText(existing.degree) ||
              !normText(item.degree) ||
              normText(existing.degree) === normText(item.degree)) &&
            samePeriod(existing.start_date, item.start_date)
        );

        if (isDuplicate) {
          skipped++;
          continue;
        }

        const data: EducationCreate = {
          institution: item.institution,
          degree: item.degree,
          field_of_study: item.field_of_study,
          start_date: item.start_date,
          end_date: item.end_date,
          sort_order: index,
        };

        await createEducation(data);
        educations.push(data);
        added++;
      }

      for (let index = 0; index < analysis.certifications.length; index++) {
        const name = analysis.certifications[index].trim();

        if (!selectedCertifications[index]) continue;

        if (!name) {
          skipped++;
          continue;
        }

        const isDuplicate = certifications.some(
          (existing) => normText(existing.name) === normText(name)
        );

        if (isDuplicate) {
          skipped++;
          continue;
        }

        const data: CertificationCreate = {
          name,
          issuer: null,
          issue_date: null,
          expiry_date: null,
          credential_id: null,
          credential_url: null,
          sort_order: index,
        };

        await createCertification(data);
        certifications.push(data);
        added++;
      }

      onCareerChanged?.();

      setSuccess(
        `Kariyer geçmişine ${added} kayıt eklendi. ${skipped} kayıt atlandı (mükerrer veya eksik bilgi).`
      );
      return true;
    } catch (err) {
      setResumeError(
        err instanceof Error
          ? `Kariyer geçmişi kaydedilirken hata oluştu: ${err.message} Eklenen kayıt sayısı: ${added}.`
          : `Kariyer geçmişi kaydedilemedi. Eklenen kayıt sayısı: ${added}.`
      );
      return false;
    } finally {
      setSavingCareerHistory(false);
    }
  }

  async function handleSaveAll() {
    const profileOk = await handleApplyAnalysis();
    const careerOk = await handleSaveCareerHistory();
    if (profileOk && careerOk) {
      setSuccess("Seçilen bilgiler profiline ve kariyer geçmişine kaydedildi.");
    }
  }

  useEffect(() => {
    void loadResumes();
  }, []);

  return (
              <section className="profile-section resume-section">
                <div className="section-heading">
                  <span className="section-number">CV</span>
                  <div>
                    <h2>CV yönetimi</h2>
                    <p>
                      CV'ni yükle. Yapay zekâ bilgilerini analiz etsin, sen onayladıktan
                      sonra profilini güncelleyelim.
                    </p>
                  </div>
                </div>

                <div className="resume-upload-area">
                  <div>
                    <strong>CV dosyanı yükle</strong>
                    <p>PDF veya DOCX · Maksimum 10 MB</p>
                  </div>

                  <label className="resume-upload-button">
                    {uploadingResume ? "Yükleniyor..." : "Dosya seç"}
                    <input
                      type="file"
                      accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                      onChange={handleResumeUpload}
                      disabled={uploadingResume}
                    />
                  </label>
                </div>

                {resumeError && <div className="message error resume-message">{resumeError}</div>}
                {success && <div className="message success resume-message">{success}</div>}

                <div className="resume-list">
                  <h3>Yüklenen CV'ler</h3>

                  {resumeLoading ? (
                    <p className="resume-empty">CV listesi yükleniyor...</p>
                  ) : resumes.length === 0 ? (
                    <p className="resume-empty">Henüz CV yüklemedin.</p>
                  ) : (
                    resumes.map((resume) => (
                      <div className="resume-item" key={resume.id}>
                        <div className="resume-file-icon">PDF</div>

                        <div className="resume-file-info">
                          <strong>{resume.original_filename}</strong>
                          <span>
                            {(resume.file_size / 1024).toFixed(1)} KB ·{" "}
                            {new Date(resume.created_at).toLocaleDateString("tr-TR")}
                          </span>
                        </div>

                        <button
                          type="button"
                          className="analyze-button"
                          onClick={() => handleAnalyzeResume(resume.id)}
                          disabled={analyzingResumeId !== null || uploadingResume}
                        >
                          {analyzingResumeId === resume.id
                            ? "Analiz ediliyor..."
                            : "CV'yi analiz et"}
                        </button>
                        <button
                          type="button"
                          className="resume-delete-button"
                          aria-label={`${resume.original_filename} CV'sini sil`}
                          onClick={() => void handleDeleteResume(resume)}
                          disabled={
                            deletingResumeId === resume.id ||
                            analyzingResumeId !== null ||
                            uploadingResume
                          }
                        >
                          {deletingResumeId === resume.id ? "Siliniyor..." : "Sil"}
                        </button>
                      </div>
                    ))
                  )}
                </div>

                {analysis && (
                  <div className="analysis-result">
                    <div className="analysis-heading">
                      <div>
                        <span className="welcome-tag">GEMINI CV ANALİZİ</span>
                        <h3>Analiz sonucu</h3>
                      </div>
                      <span className="analysis-badge">Tamamlandı</span>
                    </div>

                    <p className="analysis-description">
                      Yapay zekânın çıkardığı bilgileri kontrol et. Profile aktarmak
                      istemediğin alanların seçimini kaldırabilirsin.
                    </p>

                    <div className="analysis-select-list">
                      {(
                        [
                          ["full_name", "Ad soyad", analysis.full_name],
                          ["headline", "Profesyonel başlık", analysis.headline],
                          ["summary", "Profesyonel özet", analysis.professional_summary],
                          ["experience_level", "Deneyim seviyesi", analysis.experience_level],
                        ] as const
                      ).map(([key, label, value]) => (
                        <label className="analysis-select-item" key={key}>
                          <input
                            type="checkbox"
                            checked={selectedAnalysisFields[key]}
                            disabled={!value}
                            onChange={(event) =>
                              setSelectedAnalysisFields((previous) => ({
                                ...previous,
                                [key]: event.target.checked,
                              }))
                            }
                          />
                          <span>
                            <strong>{label}</strong>
                            <small>{value || "CV'de bulunamadı"}</small>
                          </span>
                        </label>
                      ))}

                      <label className="analysis-select-item">
                        <input
                          type="checkbox"
                          checked={selectedAnalysisFields.skills}
                          onChange={(event) =>
                            setSelectedAnalysisFields((previous) => ({
                              ...previous,
                              skills: event.target.checked,
                            }))
                          }
                        />
                        <span>
                          <strong>Beceriler ({analysis.skills.length})</strong>
                          <small>{analysis.skills.join(", ") || "Bulunamadı"}</small>
                        </span>
                      </label>

                      <label className="analysis-select-item">
                        <input
                          type="checkbox"
                          checked={selectedAnalysisFields.target_job_titles}
                          onChange={(event) =>
                            setSelectedAnalysisFields((previous) => ({
                              ...previous,
                              target_job_titles: event.target.checked,
                            }))
                          }
                        />
                        <span>
                          <strong>Önerilen pozisyonlar ({analysis.suggested_job_titles.length})</strong>
                          <small>{analysis.suggested_job_titles.join(", ") || "Bulunamadı"}</small>
                        </span>
                      </label>

                      <label className="analysis-select-item">
                        <input
                          type="checkbox"
                          checked={selectedAnalysisFields.languages}
                          onChange={(event) =>
                            setSelectedAnalysisFields((previous) => ({
                              ...previous,
                              languages: event.target.checked,
                            }))
                          }
                        />
                        <span>
                          <strong>Diller ({analysis.languages.length})</strong>
                          <small>
                            {analysis.languages
                              .map((item) =>
                                item.proficiency
                                  ? `${item.language} - ${item.proficiency}`
                                  : item.language
                              )
                              .join(", ") || "Bulunamadı"}
                          </small>
                        </span>
                      </label>
                    </div>

                    <div className="analysis-extra">
                      <h4>İş deneyimi</h4>

                      {analysis.work_experience.length === 0 ? (
                        <p>İş deneyimi bilgisi bulunamadı.</p>
                      ) : (
                        analysis.work_experience.map((item, index) => (
                          <div className="analysis-detail" key={index}>
                            <label className="analysis-select-item">
                              <input
                                type="checkbox"
                                checked={selectedWorkExperiences[index] ?? false}
                                onChange={(event) =>
                                  setSelectedWorkExperiences((previous) =>
                                    previous.map((value, i) =>
                                      i === index ? event.target.checked : value
                                    )
                                  )
                                }
                              />
                              <span>
                                <strong>
                                  {item.job_title || "Pozisyon belirtilmemiş"}
                                </strong>
                                <small>
                                  {[item.company, item.location].filter(Boolean).join(" · ")}
                                </small>
                              </span>
                            </label>

                            <small>
                              {[item.start_date, item.end_date].filter(Boolean).join(" - ")}
                            </small>

                            {item.description.map((description, descriptionIndex) => (
                              <p key={descriptionIndex}>{description}</p>
                            ))}
                          </div>
                        ))
                      )}

                      <h4>Eğitim</h4>

                      {analysis.education.length === 0 ? (
                        <p>Eğitim bilgisi bulunamadı.</p>
                      ) : (
                        analysis.education.map((item, index) => (
                          <div className="analysis-detail" key={index}>
                            <label className="analysis-select-item">
                              <input
                                type="checkbox"
                                checked={selectedEducations[index] ?? false}
                                onChange={(event) =>
                                  setSelectedEducations((previous) =>
                                    previous.map((value, i) =>
                                      i === index ? event.target.checked : value
                                    )
                                  )
                                }
                              />
                              <span>
                                <strong>{item.institution || "Kurum belirtilmemiş"}</strong>
                                <small>
                                  {[item.degree, item.field_of_study]
                                    .filter(Boolean)
                                    .join(" · ")}
                                </small>
                              </span>
                            </label>

                            <small>
                              {[item.start_date, item.end_date].filter(Boolean).join(" - ")}
                            </small>
                          </div>
                        ))
                      )}

                      <h4>Sertifikalar</h4>

                      {analysis.certifications.length === 0 ? (
                        <p>Sertifika bilgisi bulunamadı.</p>
                      ) : (
                        analysis.certifications.map((item, index) => (
                          <label className="analysis-select-item" key={index}>
                            <input
                              type="checkbox"
                              checked={selectedCertifications[index] ?? false}
                              onChange={(event) =>
                                setSelectedCertifications((previous) =>
                                  previous.map((value, i) =>
                                    i === index ? event.target.checked : value
                                  )
                                )
                              }
                            />
                            <span>
                              <strong>{item}</strong>
                            </span>
                          </label>
                        ))
                      )}

                      {analysis.missing_or_unclear_information.length > 0 && (
                        <>
                          <h4>Eksik veya belirsiz bilgiler</h4>
                          <ul>
                            {analysis.missing_or_unclear_information.map((item, index) => (
                              <li key={index}>{item}</li>
                            ))}
                          </ul>
                        </>
                      )}
                    </div>

                    <div className="analysis-footer">
                      <span>
                        {analysis.total_experience_years !== null
                          ? `Toplam deneyim: ${analysis.total_experience_years} yıl`
                          : "Toplam deneyim süresi belirlenemedi."}
                      </span>

                      <button
                        type="button"
                        className="save-profile-button"
                        onClick={() => void handleSaveAll()}
                        disabled={applyingAnalysis || savingCareerHistory}
                      >
                        {applyingAnalysis || savingCareerHistory
                          ? "Bilgiler kaydediliyor..."
                          : "Seçilen bilgileri kaydet"}
                      </button>
                    </div>
                  </div>
                )}
              </section>
  );
}
