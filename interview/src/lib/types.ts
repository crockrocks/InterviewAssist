export type Role = 'recruiter' | 'candidate';
export type Stage = 'applied' | 'shortlisted' | 'interview' | 'offer' | 'hired' | 'rejected' | 'withdrawn';
export type JobStatus = 'draft' | 'open' | 'closed';

export interface User {
  id: string;
  name: string;
  email: string;
  role: Role;
  demo: boolean;
  company: string | null;
  hasProfile: boolean;
}

export interface Criterion {
  id: string;
  label: string;
  must: boolean;
  weight: number;
}

export interface JobFields {
  title: string;
  location: string;
  level: string;
  pay: string;
  summary: string;
  description: string;
  status: JobStatus;
  criteria: Criterion[];
}

export interface Job extends JobFields {
  id: string;
  company: string;
  createdAt: string;
  criteriaVersion: string;
}

export type JobRow = Omit<Job, 'description' | 'criteriaVersion'> & { counts: Partial<Record<Stage, number>> };

export interface RatedCriterion extends Criterion {
  rating: number;
  quote: string;
  gap: string;
}

export interface Screening {
  status: 'none' | 'queued' | 'running' | 'done' | 'failed';
  error?: string;
  score?: number;
  summary?: string;
  criteria?: RatedCriterion[];
  criteriaVersion?: string;
  suspicious?: boolean;
  finishedAt?: string;
  model?: string;
}

export interface Experience { company: string; title: string; duration: string; responsibilities: string[] }
export interface Project { name: string; details: string[] }
export interface Education { institution: string; degree: string; year: string }

export interface ProfileFields {
  name: string;
  phone: string;
  position: string;
  linkedin: string;
  github: string;
  skills: string[];
  experiences: Experience[];
  projects: Project[];
  educations: Education[];
  certifications: string[];
}

export interface ResumeFile { id: string; name: string; size: number }
export type Profile = ProfileFields & { email: string; resumeFile: ResumeFile };

export interface ApplicantCard {
  id: string;
  stage: Stage;
  appliedAt: string;
  movedAt: string;
  profile: Pick<Profile, 'name' | 'position' | 'skills'>;
  screening: Screening;
  noteCount: number;
}

export interface Note { id: string; author: string; text: string; at: string }
export interface HistoryEvent { id: string; type: string; actor: string; from?: Stage; to: Stage; at: string }

export interface Application {
  id: string;
  jobId: string;
  stage: Stage;
  appliedAt: string;
  note: string;
  profile: Profile;
  screening: Screening;
  notes: Note[];
  history: HistoryEvent[];
}

export type OpeningCard = Pick<Job, 'id' | 'title' | 'company' | 'location' | 'level' | 'pay' | 'summary' | 'createdAt' | 'status'>;
export type Opening = OpeningCard & { description: string; application: { id: string; stage: Stage } | null };

export interface MyApplication {
  id: string;
  stage: Stage;
  appliedAt: string;
  job: OpeningCard | null;
  history: { to: Stage; at: string }[];
}
