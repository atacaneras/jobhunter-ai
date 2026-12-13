import { useEffect, useState } from "react";
import {
  deleteCertification,
  deleteEducation,
  deleteWorkExperience,
  getCertifications,
  getEducation,
  getWorkExperiences,
  updateCertification,
  updateEducation,
  updateWorkExperience,
} from "../api";
import type { Certification, Education, WorkExperience } from "../api";

type CareerHistoryProps = {
  refreshKey: number;
};

export default function CareerHistory({ refreshKey }: CareerHistoryProps) {
  const [workExperiences, setWorkExperiences] = useState<WorkExperience[]>([]);
  const [educations, setEducations] = useState<Education[]>([]);
  const [certifications, setCertifications] = useState<Certification[]>([]);

  const [editingWorkExperience, setEditingWorkExperience] =
    useState<WorkExperience | null>(null);
  const [editingEducation, setEditingEducation] =
    useState<Education | null>(null);
  const [editingCertification, setEditingCertification] =
    useState<Certification | null>(null);

  const [careerLoading, setCareerLoading] = useState(false);
  const [savingCareerEdit, setSavingCareerEdit] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function loadCareerHistory() {
    setCareerLoading(true);

    try {
      const [experiences, educationItems, certificationItems] =
        await Promise.all([
          getWorkExperiences(),
          getEducation(),
          getCertifications(),
        ]);

      setWorkExperiences(experiences);
      setEducations(educationItems);
      setCertifications(certificationItems);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Kariyer geçmişi yüklenemedi."
      );
    } finally {
      setCareerLoading(false);
    }
  }

  async function handleUpdateWorkExperience() {
    if (!editingWorkExperience) return;

    setSavingCareerEdit(true);

    try {
      await updateWorkExperience(editingWorkExperience.id, {
        job_title: editingWorkExperience.job_title,
        company: editingWorkExperience.company,
        location: editingWorkExperience.location,
        start_date: editingWorkExperience.start_date,
        end_date: editingWorkExperience.end_date,
        description: editingWorkExperience.description,
        sort_order: editingWorkExperience.sort_order,
      });

      setEditingWorkExperience(null);
      await loadCareerHistory();
      setSuccess("İş deneyimi güncellendi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Güncelleme başarısız.");
    } finally {
      setSavingCareerEdit(false);
    }
  }

  async function handleUpdateEducation() {
    if (!editingEducation) return;

    setSavingCareerEdit(true);

    try {
      await updateEducation(editingEducation.id, {
        institution: editingEducation.institution,
        degree: editingEducation.degree,
        field_of_study: editingEducation.field_of_study,
        start_date: editingEducation.start_date,
        end_date: editingEducation.end_date,
        sort_order: editingEducation.sort_order,
      });

      setEditingEducation(null);
      await loadCareerHistory();
      setSuccess("Eğitim bilgisi güncellendi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Güncelleme başarısız.");
    } finally {
      setSavingCareerEdit(false);
    }
  }

  async function handleUpdateCertification() {
    if (!editingCertification) return;

    setSavingCareerEdit(true);

    try {
      await updateCertification(editingCertification.id, {
        name: editingCertification.name,
        issuer: editingCertification.issuer,
        issue_date: editingCertification.issue_date,
        expiry_date: editingCertification.expiry_date,
        credential_id: editingCertification.credential_id,
        credential_url: editingCertification.credential_url,
        sort_order: editingCertification.sort_order,
      });

      setEditingCertification(null);
      await loadCareerHistory();
      setSuccess("Sertifika güncellendi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Güncelleme başarısız.");
    } finally {
      setSavingCareerEdit(false);
    }
  }

  async function handleDeleteCareerItem(
    type: "experience" | "education" | "certification",
    id: string
  ) {
    if (!window.confirm("Bu kariyer kaydını silmek istediğine emin misin?")) {
      return;
    }

    try {
      if (type === "experience") {
        await deleteWorkExperience(id);
      } else if (type === "education") {
        await deleteEducation(id);
      } else {
        await deleteCertification(id);
      }

      await loadCareerHistory();
      setSuccess("Kariyer kaydı silindi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kayıt silinemedi.");
    }
  }

  useEffect(() => {
    void loadCareerHistory();
  }, [refreshKey]);

  return (
    <>
                  <section className="profile-section career-history-section">  <div className="section-heading">
                    <span className="section-number">04</span>
                    <div>
                      <h2>Kariyer geçmişi</h2>
                      <p>İş deneyimlerini, eğitimlerini ve sertifikalarını yönet.</p>
                    </div>
                  </div>

                    {error && <div className="message error">{error}</div>}
                    {success && <div className="message success">{success}</div>}

                    {careerLoading ? (
                      <p>Kariyer geçmişi yükleniyor...</p>
                    ) : (
                      <div className="profile-stack">
                        <h3>İş deneyimleri</h3>

                        {workExperiences.length === 0 && <p>Henüz iş deneyimi eklenmemiş.</p>}

                        {workExperiences.map((item) => (
                          <div className="analysis-detail" key={item.id}>
                            {editingWorkExperience?.id === item.id ? (
                              <>
                                <div className="profile-field">
                                  <label>Pozisyon</label>
                                  <input
                                    value={editingWorkExperience.job_title}
                                    onChange={(e) =>
                                      setEditingWorkExperience({
                                        ...editingWorkExperience,
                                        job_title: e.target.value,
                                      })
                                    }
                                  />
                                </div>
                                <div className="profile-field">
                                  <label>Şirket</label>
                                  <input
                                    value={editingWorkExperience.company}
                                    onChange={(e) =>
                                      setEditingWorkExperience({
                                        ...editingWorkExperience,
                                        company: e.target.value,
                                      })
                                    }
                                  />
                                </div>
                                <div className="profile-field">
                                  <label>Konum</label>
                                  <input
                                    value={editingWorkExperience.location ?? ""}
                                    onChange={(e) =>
                                      setEditingWorkExperience({
                                        ...editingWorkExperience,
                                        location: e.target.value || null,
                                      })
                                    }
                                  />
                                </div>
                                <div className="profile-grid">
                                  <div className="profile-field">
                                    <label>Başlangıç</label>
                                    <input
                                      value={editingWorkExperience.start_date ?? ""}
                                      onChange={(e) =>
                                        setEditingWorkExperience({
                                          ...editingWorkExperience,
                                          start_date: e.target.value || null,
                                        })
                                      }
                                    />
                                  </div>
                                  <div className="profile-field">
                                    <label>Bitiş</label>
                                    <input
                                      value={editingWorkExperience.end_date ?? ""}
                                      onChange={(e) =>
                                        setEditingWorkExperience({
                                          ...editingWorkExperience,
                                          end_date: e.target.value || null,
                                        })
                                      }
                                    />
                                  </div>
                                </div>
                                <div className="profile-field">
                                  <label>Açıklamalar (her satıra bir madde)</label>
                                  <textarea
                                    value={editingWorkExperience.description.join("\n")}
                                    onChange={(e) =>
                                      setEditingWorkExperience({
                                        ...editingWorkExperience,
                                        description: e.target.value.split("\n"),
                                      })
                                    }
                                  />
                                </div>
                                <button type="button" onClick={handleUpdateWorkExperience} disabled={savingCareerEdit}>
                                  {savingCareerEdit ? "Kaydediliyor..." : "Değişiklikleri kaydet"}
                                </button>
                                <button type="button" onClick={() => setEditingWorkExperience(null)}>
                                  Vazgeç
                                </button>
                              </>
                            ) : (
                              <>
                                <strong>{item.job_title}</strong>
                                <span>{item.company}{item.location ? ` · ${item.location}` : ""}</span>
                                <small>{[item.start_date, item.end_date].filter(Boolean).join(" - ")}</small>
                                {item.description.map((line, index) => <p key={index}>{line}</p>)}
                                <button type="button" onClick={() => setEditingWorkExperience(item)}>Düzenle</button>
                                <button type="button" onClick={() => handleDeleteCareerItem("experience", item.id)}>Sil</button>
                              </>
                            )}
                          </div>
                        ))}

                        <h3>Eğitim</h3>

                        {educations.length === 0 && <p>Henüz eğitim bilgisi eklenmemiş.</p>}

                        {educations.map((item) => (
                          <div className="analysis-detail" key={item.id}>
                            {editingEducation?.id === item.id ? (
                              <>
                                <div className="profile-field">
                                  <label>Kurum</label>
                                  <input
                                    value={editingEducation.institution}
                                    onChange={(e) => setEditingEducation({ ...editingEducation, institution: e.target.value })}
                                  />
                                </div>
                                <div className="profile-field">
                                  <label>Derece</label>
                                  <input
                                    value={editingEducation.degree ?? ""}
                                    onChange={(e) => setEditingEducation({ ...editingEducation, degree: e.target.value || null })}
                                  />
                                </div>
                                <div className="profile-field">
                                  <label>Alan</label>
                                  <input
                                    value={editingEducation.field_of_study ?? ""}
                                    onChange={(e) => setEditingEducation({ ...editingEducation, field_of_study: e.target.value || null })}
                                  />
                                </div>
                                <div className="profile-grid">
                                  <div className="profile-field">
                                    <label>Başlangıç</label>
                                    <input
                                      value={editingEducation.start_date ?? ""}
                                      onChange={(e) => setEditingEducation({ ...editingEducation, start_date: e.target.value || null })}
                                    />
                                  </div>
                                  <div className="profile-field">
                                    <label>Bitiş</label>
                                    <input
                                      value={editingEducation.end_date ?? ""}
                                      onChange={(e) => setEditingEducation({ ...editingEducation, end_date: e.target.value || null })}
                                    />
                                  </div>
                                </div>
                                <button type="button" onClick={handleUpdateEducation} disabled={savingCareerEdit}>
                                  {savingCareerEdit ? "Kaydediliyor..." : "Değişiklikleri kaydet"}
                                </button>
                                <button type="button" onClick={() => setEditingEducation(null)}>Vazgeç</button>
                              </>
                            ) : (
                              <>
                                <strong>{item.institution}</strong>
                                <span>{[item.degree, item.field_of_study].filter(Boolean).join(" · ")}</span>
                                <small>{[item.start_date, item.end_date].filter(Boolean).join(" - ")}</small>
                                <button type="button" onClick={() => setEditingEducation(item)}>Düzenle</button>
                                <button type="button" onClick={() => handleDeleteCareerItem("education", item.id)}>Sil</button>
                              </>
                            )}
                          </div>
                        ))}

                        <h3>Sertifikalar</h3>

                        {certifications.length === 0 && <p>Henüz sertifika eklenmemiş.</p>}

                        {certifications.map((item) => (
                          <div className="analysis-detail" key={item.id}>
                            {editingCertification?.id === item.id ? (
                              <>
                                <div className="profile-field">
                                  <label>Sertifika adı</label>
                                  <input
                                    value={editingCertification.name}
                                    onChange={(e) => setEditingCertification({ ...editingCertification, name: e.target.value })}
                                  />
                                </div>
                                <div className="profile-field">
                                  <label>Veren kurum</label>
                                  <input
                                    value={editingCertification.issuer ?? ""}
                                    onChange={(e) => setEditingCertification({ ...editingCertification, issuer: e.target.value || null })}
                                  />
                                </div>
                                <div className="profile-grid">
                                  <div className="profile-field">
                                    <label>Veriliş tarihi</label>
                                    <input
                                      value={editingCertification.issue_date ?? ""}
                                      onChange={(e) => setEditingCertification({ ...editingCertification, issue_date: e.target.value || null })}
                                    />
                                  </div>
                                  <div className="profile-field">
                                    <label>Son kullanma tarihi</label>
                                    <input
                                      value={editingCertification.expiry_date ?? ""}
                                      onChange={(e) => setEditingCertification({ ...editingCertification, expiry_date: e.target.value || null })}
                                    />
                                  </div>
                                </div>
                                <div className="profile-field">
                                  <label>Kimlik numarası</label>
                                  <input
                                    value={editingCertification.credential_id ?? ""}
                                    onChange={(e) => setEditingCertification({ ...editingCertification, credential_id: e.target.value || null })}
                                  />
                                </div>
                                <div className="profile-field">
                                  <label>Belge bağlantısı</label>
                                  <input
                                    value={editingCertification.credential_url ?? ""}
                                    onChange={(e) => setEditingCertification({ ...editingCertification, credential_url: e.target.value || null })}
                                  />
                                </div>
                                <button type="button" onClick={handleUpdateCertification} disabled={savingCareerEdit}>
                                  {savingCareerEdit ? "Kaydediliyor..." : "Değişiklikleri kaydet"}
                                </button>
                                <button type="button" onClick={() => setEditingCertification(null)}>Vazgeç</button>
                              </>
                            ) : (
                              <>
                                <strong>{item.name}</strong>
                                {item.issuer && <span>{item.issuer}</span>}
                                <small>{item.issue_date ?? ""}</small>
                                <button type="button" onClick={() => setEditingCertification(item)}>Düzenle</button>
                                <button type="button" onClick={() => handleDeleteCareerItem("certification", item.id)}>Sil</button>
                              </>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </section>
    </>
  );
}
