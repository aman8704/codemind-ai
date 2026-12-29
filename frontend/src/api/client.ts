export interface Health {
  status: "ok" | "degraded";
  database: "ok" | "unavailable";
  version: string;
}
export interface Config {
  llm_base_url: string;
  llm_model: string;
  llm_api_key_configured: boolean;
  llm_configured: boolean;
  test_execution_enabled: boolean;
  github_token_configured: boolean;
  embedding_model: string;
}
export interface Repository {
  id: string;
  owner: string;
  name: string;
  url: string;
  description: string | null;
  default_branch: string | null;
  commit_sha: string | null;
  languages: Record<string, number>;
  file_count: number;
  skipped: Record<string, number>;
  status: "pending" | "ingesting" | "indexing" | "ready" | "failed";
  error_message: string | null;
}
export interface RepositoryStatus {
  status: Repository["status"];
  error_message: string | null;
  job: {
    total_files: number;
    processed_files: number;
    errors: { path: string; error: string }[];
  } | null;
}
export interface RepoFile {
  path: string;
  language: string | null;
  size_bytes: number;
}
export interface CodeSymbol {
  name: string;
  kind: string;
  start_line: number;
  end_line: number;
}
export interface Architecture {
  modules: { name: string; files: number }[];
  important_files: { path: string; imported_by: number }[];
  entry_points: string[];
  endpoints: { method: string; route: string; path: string; line: number }[];
  database_models: { name: string; path: string; line: number }[];
  symbol_count: number;
  diagram: string;
}
export interface Source {
  number: number;
  path: string;
  start_line: number;
  end_line: number;
  symbol: string | null;
  cited: boolean;
}
export interface Message {
  role: "user" | "assistant";
  content: string;
  sources: Source[];
  warnings?: string[];
}
export interface ChatSession {
  id: string;
  title: string;
}
export interface Finding {
  origin: "static" | "ai";
  tool: string;
  rule: string | null;
  category: string;
  severity: string;
  path: string;
  line: number;
  title: string;
  explanation: string;
  suggestion: string | null;
}
export interface Review {
  id: string;
  file_paths: string[];
  findings: Finding[];
  tools: Record<string, string>;
  created_at: string;
}
export interface Document {
  id: string;
  kind: string;
  title: string;
  content: string;
  ai_generated: boolean;
  created_at: string;
}
export interface GeneratedTest {
  id: string;
  file_path: string;
  symbol: string;
  code: string;
  code_sha256: string;
  run_status: string | null;
  run_output: string | null;
  notes: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
  ) {
    super(message);
  }
}

const TOKEN_KEY = "codemind.token";
export const getToken = () => sessionStorage.getItem(TOKEN_KEY) ?? "";
export const setToken = (token: string) => sessionStorage.setItem(TOKEN_KEY, token);

async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (getToken()) headers.Authorization = `Bearer ${getToken()}`;
  const response = await fetch(`/api${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const hint = response.status === 401 ? " Enter the access token in Settings." : "";
    throw new ApiError(
      (data?.error?.message ??
        ([502, 503, 504].includes(response.status)
          ? `Cannot reach the backend (${response.status}). Check that the API server is running.`
          : `Request failed (${response.status})`)) + hint,
      response.status,
      data?.error?.code ?? "unknown",
    );
  }
  return data as T;
}

const repo = (id: string) => `/repositories/${encodeURIComponent(id)}`;
const query = (path: string) => `?path=${encodeURIComponent(path)}`;

export const api = {
  health: () => request<Health>("/health"),
  config: () => request<Config>("/config"),
  analyze: (url: string) =>
    request<{ repository: Repository }>("/repositories/analyze", "POST", { url }),
  repositories: () => request<Repository[]>("/repositories"),
  repository: (id: string) => request<Repository>(repo(id)),
  remove: (id: string) => request<void>(repo(id), "DELETE"),
  status: (id: string) => request<RepositoryStatus>(`${repo(id)}/status`),
  files: (id: string) => request<RepoFile[]>(`${repo(id)}/files`),
  content: (id: string, path: string) =>
    request<RepoFile & { content: string }>(`${repo(id)}/files/content${query(path)}`),
  symbols: (id: string, path: string) =>
    request<CodeSymbol[]>(`${repo(id)}/symbols${query(path)}`),
  architecture: (id: string) => request<Architecture>(`${repo(id)}/architecture`),
  chat: (id: string, question: string, sessionId: string | null) =>
    request<{ session_id: string; answer: string; sources: Source[]; warnings: string[] }>(
      `${repo(id)}/chat`,
      "POST",
      { question, session_id: sessionId },
    ),
  sessions: (id: string) => request<ChatSession[]>(`${repo(id)}/chat/sessions`),
  messages: (id: string, sessionId: string) =>
    request<Message[]>(`${repo(id)}/chat/sessions/${sessionId}`),
  review: (id: string, paths: string[], includeAi: boolean) =>
    request<Review>(`${repo(id)}/review`, "POST", { paths, include_ai: includeAi }),
  reviews: (id: string) => request<Review[]>(`${repo(id)}/reviews`),
  document: (id: string, kind: string, path: string | null) =>
    request<Document>(`${repo(id)}/documentation`, "POST", { kind, path }),
  documents: (id: string) => request<Document[]>(`${repo(id)}/documentation`),
  generateTests: (id: string, path: string, symbol: string) =>
    request<GeneratedTest>(`${repo(id)}/tests`, "POST", { path, symbol }),
  runTests: (id: string, test: GeneratedTest) =>
    request<GeneratedTest>(`${repo(id)}/tests/${test.id}/run`, "POST", {
      approved: true,
      code_sha256: test.code_sha256,
    }),
};
