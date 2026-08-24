import { newClientId } from "@/utils/cvClientId";
import type {
  CvCertification,
  CvCustomSection,
  CvCustomSectionEntry,
  CvEducation,
  CvExperience,
  CvLanguage,
  CvProject,
  CvSkill,
  CustomSectionKind,
} from "@/types/cv";

export function createEmptyExperience(): CvExperience {
  return {
    client_id: newClientId(),
    job_title: "",
    company: "",
    city: null,
    country: null,
    contract_type: null,
    start_date: null,
    start_date_precision: null,
    end_date: null,
    end_date_precision: null,
    is_current: false,
    description: null,
    missions: [],
    achievements: [],
    technologies: [],
  };
}

export function createEmptyEducation(): CvEducation {
  return {
    client_id: newClientId(),
    degree: "",
    institution: "",
    field_of_study: null,
    city: null,
    country: null,
    start_date: null,
    start_date_precision: null,
    end_date: null,
    end_date_precision: null,
    is_current: false,
    description: null,
    honors: null,
    projects: [],
  };
}

export function createEmptySkill(): CvSkill {
  return {
    client_id: newClientId(),
    name: "",
    category: "technique",
    level: null,
    years_experience: null,
  };
}

export function createEmptyLanguage(): CvLanguage {
  return {
    client_id: newClientId(),
    name: "",
    level_scale: "descriptive",
    level: null,
  };
}

export function createEmptyCertification(): CvCertification {
  return {
    client_id: newClientId(),
    name: "",
    issuer: null,
    issue_date: null,
    issue_date_precision: null,
    expiry_date: null,
    expiry_date_precision: null,
    credential_id: null,
    url: null,
  };
}

export function createEmptyProject(): CvProject {
  return {
    client_id: newClientId(),
    name: "",
    role: null,
    description: null,
    technologies: [],
    url: null,
    repository_url: null,
    start_date: null,
    start_date_precision: null,
    end_date: null,
    end_date_precision: null,
    achievements: [],
  };
}

export function createEmptyCustomSectionEntry(): CvCustomSectionEntry {
  return {
    client_id: newClientId(),
    title: null,
    subtitle: null,
    organization: null,
    location: null,
    start_date: null,
    end_date: null,
    description: null,
    url: null,
    extra: null,
  };
}

export function createEmptyCustomSection(kind: CustomSectionKind, title: string): CvCustomSection {
  return {
    client_id: newClientId(),
    kind,
    title,
    is_visible: true,
    entries: [],
  };
}

export function duplicateWithNewId<T extends { client_id: string }>(item: T): T {
  return { ...item, client_id: newClientId() };
}
