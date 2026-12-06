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
    const detail = (data as { detail?: string }).detail || res.statusText;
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
  me: () => api<User>("/auth/me"),
};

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
