const BASE = import.meta.env.BASE_URL.replace(/\/$/, '');

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly field?: string) {
    super(message);
  }
}

export async function api<T>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  const { body } = options;
  const form = body instanceof FormData;
  let response: Response;
  try {
    response = await fetch(`${BASE}/api${path}`, {
      method: options.method ?? (body === undefined ? 'GET' : 'POST'),
      headers: body === undefined || form ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : form ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Can't reach the server. Check your connection and try again.", 0);
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const message = typeof data?.detail === 'string' ? data.detail : 'Something went wrong. Try again in a moment.';
    throw new ApiError(message, response.status, data?.field);
  }
  return data as T;
}

export const fileUrl = (id: string) => `${BASE}/api/files/${id}`;
export const messageOf = (error: unknown) => (error instanceof Error ? error.message : 'Something went wrong.');
