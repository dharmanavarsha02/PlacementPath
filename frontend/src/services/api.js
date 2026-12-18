const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '')

export async function apiRequest(path, options = {}) {
  const requestPath = path.startsWith('/') ? path : `/${path}`
  const headers = new Headers(options.headers)
  headers.set('Accept', 'application/json')

  const callerSignal = options.signal
  const controller = new AbortController()
  const abortFromCaller = () => controller.abort(callerSignal.reason)
  if (callerSignal?.aborted) {
    abortFromCaller()
  } else {
    callerSignal?.addEventListener('abort', abortFromCaller, { once: true })
  }
  const timeoutId = window.setTimeout(() => controller.abort(), 10000)
  let response
  let responseText
  try {
    response = await fetch(`${API_BASE_URL}${requestPath}`, {
      ...options,
      headers,
      signal: controller.signal,
    })
    responseText = await response.text()
  } catch (error) {
    const reason = error?.name === 'AbortError'
      ? 'The request timed out.'
      : error instanceof Error ? error.message : 'Network request failed'
    throw new Error(`Could not reach the PlacementPath API at ${API_BASE_URL}: ${reason}`, { cause: error })
  } finally {
    window.clearTimeout(timeoutId)
    callerSignal?.removeEventListener('abort', abortFromCaller)
  }

  let payload = responseText
  if (responseText) {
    try {
      payload = JSON.parse(responseText)
    } catch {
      payload = responseText
    }
  }

  if (!response.ok) {
    const detail = payload && typeof payload === 'object' ? payload.detail : null
    throw new Error(typeof detail === 'string' ? detail : `API request failed with status ${response.status}`)
  }

  return payload
}

export async function checkBackendHealth() {
  const health = await apiRequest('/health')
  if (health?.status !== 'ok') {
    throw new Error(health?.message || 'The health endpoint returned an unexpected response.')
  }
  return health
}
