/** Single entry point for calls to the backend. */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface ErrorBody {
  error?: { code?: string; message?: string };
}

interface Options {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  /** Error statuses whose body is still a normal answer. */
  accept?: number[];
}

// Kept in memory only: a script injected in the page finds no stored token.
let accessToken: string | null = null;
let renewAccess: (() => Promise<boolean>) | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function getAccessToken() {
  return accessToken;
}

/** Called once when a request is refused because the access token has expired. */
export function onAccessExpired(renew: (() => Promise<boolean>) | null) {
  renewAccess = renew;
}

/** Sends the request, and once more if the access token had expired. */
async function request(path: string, options: Options): Promise<Response> {
  const response = await send(path, options);
  const canRenew = accessToken !== null && !path.startsWith("/auth/refresh");
  if (response.status === 401 && canRenew && renewAccess && (await renewAccess())) return send(path, options);
  return response;
}

function failure(status: number, body: unknown): ApiError {
  const error = (body as ErrorBody | null | undefined)?.error;
  return new ApiError(status, error?.code ?? "unexpected", error?.message ?? "The server cannot be reached.");
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const response = await request(path, options);
  if (response.status === 204) return undefined as T;
  const body: unknown = await response.json().catch(() => undefined);
  // "null" is a normal answer. Undefined means that the answer is not JSON.
  if (body !== undefined && (response.ok || options.accept?.includes(response.status))) return body as T;
  throw failure(response.status, body);
}

/** For an answer written little by little. `onText` receives the whole text so far. */
export async function apiStream(path: string, body: unknown, onText: (text: string) => void): Promise<string> {
  const response = await request(path, { method: "POST", body });
  if (!response.ok || !response.body) throw failure(response.status, await response.json().catch(() => undefined));
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let text = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return text;
      text += decoder.decode(value, { stream: true });
      onText(text);
    }
  } catch {
    throw new ApiError(0, "network", "The answer was interrupted. Ask again.");
  }
}

async function send(path: string, { method = "GET", body }: Options): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  try {
    return await fetch(`/api/v1${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network", "The server cannot be reached.");
  }
}
