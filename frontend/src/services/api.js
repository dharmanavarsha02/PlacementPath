const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/+$/, '')

// General API request function
export async function apiRequest(path, options = {}) {
  const requestPath = path.startsWith('/') ? path : `/${path}`
  const headers = new Headers(options.headers)

  headers.set('Accept', 'application/json')

  const callerSignal = options.signal
  const controller = new AbortController()

  const abortFromCaller = () =>
    controller.abort(callerSignal.reason)

  if (callerSignal?.aborted) {
    abortFromCaller()
  } else {
    callerSignal?.addEventListener(
      'abort',
      abortFromCaller,
      { once: true }
    )
  }

  const timeoutId = window.setTimeout(
    () => controller.abort(),
    10000
  )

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
      : error instanceof Error
        ? error.message
        : 'Network request failed'

    throw new Error(
      `Could not reach the PlacementPath API at ${API_BASE_URL}: ${reason}`,
      { cause: error }
    )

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
    const detail =
      payload && typeof payload === 'object'
        ? payload.detail
        : null

    throw new Error(
      typeof detail === 'string'
        ? detail
        : `API request failed with status ${response.status}`
    )
  }

  return payload
}

// Backend health check
export async function checkBackendHealth() {
  const health = await apiRequest('/health')

  if (health?.status !== 'ok') {
    throw new Error(
      health?.message ||
      'The health endpoint returned an unexpected response.'
    )
  }

  return health
}

// User registration
export async function registerUser(userData) {
  return apiRequest('/auth/register', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(userData),
  })
}

// User login
export async function loginUser(credentials) {
  return apiRequest('/auth/login', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(credentials),
  })
}

// Get authenticated user profile
export async function getCurrentUser(token) {
  return apiRequest('/auth/me', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}
// Retrieve all DSA problems
export async function getDsaProblems(token) {
  return apiRequest('/dsa', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}

// Create a DSA problem
export async function createDsaProblem(token, problem) {
  return apiRequest('/dsa', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(problem),
  })
}

// Update a DSA problem
export async function updateDsaProblem(token, id, problem) {
  return apiRequest(`/dsa/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(problem),
  })
}

// Delete a DSA problem
export async function deleteDsaProblem(token, id) {
  return apiRequest(`/dsa/${id}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}// ==========================================
// SKILLS TRACKER API
// ==========================================

// Retrieve all skills
export async function getSkills(token) {
  return apiRequest('/skills', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// Create a new skill
export async function createSkill(token, skill) {
  return apiRequest('/skills', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(skill),
  })
}


// Update an existing skill
export async function updateSkill(token, id, skill) {
  return apiRequest(`/skills/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(skill),
  })
}


// Delete a skill
export async function deleteSkill(token, id) {
  return apiRequest(`/skills/${id}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}// ==========================================
// LEARNING ROADMAP API
// ==========================================

// Get all roadmap tasks
export function getRoadmapTasks(token) {
  return apiRequest("/roadmap", {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });
}


// Create a roadmap task
export function createRoadmapTask(token, task) {
  return apiRequest("/roadmap", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(task),
  });
}


// Update a roadmap task
export function updateRoadmapTask(token, id, task) {
  return apiRequest(`/roadmap/${id}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(task),
  });
}


// Delete a roadmap task
export function deleteRoadmapTask(token, id) {
  return apiRequest(`/roadmap/${id}`, {
    method: "DELETE",
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });
}