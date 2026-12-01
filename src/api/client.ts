/** Cliente HTTP del backend. El navegador solo habla con su propio dominio: /api se reenvía al backend. */

const BASE = '/api/v1'

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly field: string | null = null,
  ) {
    super(message)
  }
}

const SIN_CONEXION = 'No pudimos conectar con Atlas. Revisa tu conexión e intenta de nuevo.'

export async function api<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, {
      method: init.method ?? 'GET',
      credentials: 'same-origin',
      headers: init.body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
    })
  } catch {
    throw new ApiError(0, 'network_error', SIN_CONEXION)
  }
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    throw new ApiError(res.status, data?.code ?? 'error', data?.message ?? SIN_CONEXION, data?.field ?? null)
  }
  return data as T
}
