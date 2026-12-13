
import type { UserProfile } from "./api";

export type Mode = "login" | "register";
export type ProfileForm = Omit<UserProfile, "id" | "user_id">;

export const emptyProfile: ProfileForm = {
  full_name: "",
  headline: "",
  summary: "",
  experience_level: "",
  skills: [],
  target_job_titles: [],
  preferred_locations: [],
  work_modes: [],
  languages: [],
  employment_types: [],
  salary_min: null,
  salary_max: null,
  salary_currency: "USD",
  open_to_relocation: false,
};

export function profileToForm(profile: UserProfile): ProfileForm {
  return {
    full_name: profile.full_name ?? "",
    headline: profile.headline ?? "",
    summary: profile.summary ?? "",
    experience_level: profile.experience_level ?? "",
    skills: profile.skills ?? [],
    target_job_titles: profile.target_job_titles ?? [],
    preferred_locations: profile.preferred_locations ?? [],
    work_modes: profile.work_modes ?? [],
    languages: profile.languages ?? [],
    employment_types: profile.employment_types ?? [],
    salary_min: profile.salary_min,
    salary_max: profile.salary_max,
    salary_currency: profile.salary_currency || "USD",
    open_to_relocation: profile.open_to_relocation ?? false,
  };
}
