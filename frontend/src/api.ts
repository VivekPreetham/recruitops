const API = "/api/v1";

export type User = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  organization_id: string;
};

export type Job = {
  id: string;
  title: string;
  description: string;
  status: string;
  created_at: string;
};

export type RankingRow = {
  application_id: string;
  candidate_id: string;
  candidate_name: string;
  status: string;
  pending_action: string | null;
  evaluation_id: string;
  final_score: number;
  outcome: string;
  recommendation: string;
  evaluated_at: string;
};

export type Application = {
  id: string;
  job_id: string;
  candidate_id: string;
  status: string;
  current_stage: string;
  pending_action: string | null;
};

export type Evaluation = {
  id: string;
  application_id: string;
  final_score: number;
  recommendation: string;
  outcome: string;
  model: string | null;
  score_breakdown: { dimensions?: Record<string, number>; version?: string };
  evidence: { dimension: string; claim: string; evidence_text: string }[];
  llm_output: { evaluation?: { strengths?: string[]; risks?: string[] } };
};

export type DecisionOut = {
  application_id: string;
  action: string;
  final_status: string;
  pending_action: string | null;
  status: string;
};

export type SseEvent = { event: string; data: Record<string, unknown> };

export type CompareOut = {
  job_id: string;
  candidates: (RankingRow & {
    score_breakdown: Record<string, unknown>;
    dimensions: Record<string, number>;
  })[];
  deltas: { dimension: string; scores: Record<string, number>; spread: number }[];
  explanation: { summary: string; notes: string[] };
  source: string;
};

function token(): string | null {
  return localStorage.getItem("access_token");
}

export function setToken(value: string | null) {
  if (value) localStorage.setItem("access_token", value);
  else localStorage.removeItem("access_token");
}

export function isLoggedIn() {
  return Boolean(token());
}

export async function api<T>(
  path: string,
  opts: RequestInit & { json?: unknown } = {},
): Promise<T> {
  const headers = new Headers(opts.headers);
  headers.set("Accept", "application/json");
  if (opts.json !== undefined) headers.set("Content-Type", "application/json");
  const t = token();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  const res = await fetch(`${API}${path}`, {
    ...opts,
    headers,
    credentials: "include",
    body: opts.json !== undefined ? JSON.stringify(opts.json) : opts.body,
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const raw = (data as { detail?: unknown }).detail;
    const detail = typeof raw === "string" ? raw : res.statusText;
    throw new Error(detail);
  }
  return data as T;
}

export const auth = {
  login: (email: string, password: string) =>
    api<{ access_token: string }>("/auth/login", { method: "POST", json: { email, password } }),
  registerRecruiter: (body: {
    email: string;
    password: string;
    full_name: string;
    organization_name: string;
  }) => api<User>("/auth/register/recruiter", { method: "POST", json: body }),
  registerCandidate: (body: {
    email: string;
    password: string;
    full_name: string;
    org_slug: string;
  }) => api<User>("/auth/register/candidate", { method: "POST", json: body }),
  me: () => api<User>("/auth/me"),
};

export function homePath(role?: string) {
  return role === "candidate" ? "/portal" : "/jobs";
}

export const jobs = {
  list: () => api<{ items: Job[]; total: number }>("/jobs"),
  get: (id: string) => api<Job>(`/jobs/${id}`),
  create: (title: string, description: string) =>
    api<Job>("/jobs", { method: "POST", json: { title, description } }),
  update: (id: string, body: Partial<Pick<Job, "title" | "description" | "status">>) =>
    api<Job>(`/jobs/${id}`, { method: "PATCH", json: body }),
  rankings: (
    id: string,
    params: { min_score?: string; skill?: string; sort?: string } = {},
  ) => {
    const q = new URLSearchParams();
    if (params.sort) q.set("sort", params.sort);
    if (params.min_score) q.set("min_score", params.min_score);
    if (params.skill) q.set("skill", params.skill);
    const qs = q.toString();
    return api<{ items: RankingRow[]; total: number }>(
      `/jobs/${id}/rankings${qs ? `?${qs}` : ""}`,
    );
  },
  compare: (id: string, application_ids: string[]) =>
    api<CompareOut>(`/jobs/${id}/compare`, { method: "POST", json: { application_ids } }),
};

export const applications = {
  list: (jobId: string) =>
    api<{ items: Application[]; total: number }>(`/applications?job_id=${jobId}`),
  get: (id: string) => api<Application>(`/applications/${id}`),
  evaluate: (id: string) =>
    api<Evaluation>(`/applications/${id}/evaluate`, {
      method: "POST",
      headers: { "Idempotency-Key": crypto.randomUUID() },
    }),
  evaluation: (id: string) => api<Evaluation>(`/applications/${id}/evaluation`),
  decide: (id: string, body: { action: string; notes?: string; override_reason?: string }) =>
    api<DecisionOut>(`/applications/${id}/decision`, {
      method: "POST",
      json: body,
      headers: { "Idempotency-Key": crypto.randomUUID() },
    }),
  mine: () => api<{ items: Application[]; total: number }>("/me/applications"),
  apply: (jobId: string) =>
    api<Application>(`/jobs/${jobId}/apply`, { method: "POST" }),
};

export type InterviewQuestion = {
  id: string;
  round_no: number;
  text: string;
  rationale: string | null;
  answer_text: string | null;
};

export type InterviewOut = {
  id: string;
  application_id: string;
  status: string;
  plan: { summary?: string; rounds?: { round_no: number; focus: string }[] };
  questions: InterviewQuestion[];
  ai_evaluation: Record<string, unknown> | null;
  final_score: number | null;
  interviewer_override: Record<string, unknown> | null;
  pending_action: string | null;
};

export const interviews = {
  get: (applicationId: string) => api<InterviewOut>(`/applications/${applicationId}/interview`),
  approvePlan: (applicationId: string) =>
    api<InterviewOut>(`/applications/${applicationId}/interview/plan/approve`, {
      method: "POST",
      json: {},
    }),
  submitAnswers: (applicationId: string, answers: { question_id: string; answer_text: string }[]) =>
    api<InterviewOut>(`/applications/${applicationId}/interview/answers`, {
      method: "POST",
      json: { answers },
    }),
  reviewerDecision: (applicationId: string, body: { action: string; notes?: string; override_reason?: string }) =>
    api<InterviewOut>(`/applications/${applicationId}/interview/feedback/decision`, {
      method: "POST",
      json: body,
    }),
};

export type ResumeOut = {
  id: string;
  status: string;
  error: string | null;
  profile: { skills: string[]; parsed: Record<string, unknown> } | null;
};

export async function uploadResume(file: File): Promise<ResumeOut> {
  const t = token();
  const body = new FormData();
  body.append("file", file);
  const res = await fetch(`${API}/resumes`, {
    method: "POST",
    headers: t ? { Authorization: `Bearer ${t}` } : {},
    credentials: "include",
    body,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const raw = (data as { detail?: unknown }).detail;
    throw new Error(typeof raw === "string" ? raw : res.statusText);
  }
  return data as ResumeOut;
}

export const resumes = {
  me: () => api<ResumeOut>("/resumes/me"),
  upload: uploadResume,
};

export async function readWorkflowStream(applicationId: string): Promise<SseEvent[]> {
  const t = token();
  const res = await fetch(`${API}/workflows/${applicationId}/stream`, {
    headers: t ? { Authorization: `Bearer ${t}` } : {},
    credentials: "include",
  });
  if (!res.ok) throw new Error("Could not load progress");
  const text = await res.text();
  const out: SseEvent[] = [];
  let event = "message";
  let buf = "";
  for (const line of text.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) buf = line.slice(5).trim();
    else if (line.trim() === "" && buf) {
      try {
        out.push({ event, data: JSON.parse(buf) as Record<string, unknown> });
      } catch {
        out.push({ event, data: { raw: buf } });
      }
      event = "message";
      buf = "";
    }
  }
  return out;
}
