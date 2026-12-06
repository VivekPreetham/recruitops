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
};
