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

/** `accept` lists error statuses whose body is still a normal answer. */
export async function apiGet<T>(path: string, accept: number[] = []): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, { headers: { Accept: "application/json" } });
  } catch {
    throw new ApiError(0, "network", "The server cannot be reached.");
  }
  const body: unknown = await response.json().catch(() => null);
  if (body !== null && (response.ok || accept.includes(response.status))) return body as T;
  const error = (body as ErrorBody | null)?.error;
  throw new ApiError(
    response.status,
    error?.code ?? "unexpected",
    error?.message ?? "The server cannot be reached.",
  );
}
