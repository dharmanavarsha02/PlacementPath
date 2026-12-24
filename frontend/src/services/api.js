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
// ==========================================
// JOB APPLICATIONS API
// ==========================================

// Retrieve all applications
export async function getApplications(token) {
  return apiRequest('/applications', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// Retrieve a single application
export async function getApplication(token, id) {
  return apiRequest(`/applications/${id}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// Create a new application
export async function createApplication(token, application) {
  return apiRequest('/applications', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(application),
  })
}


// Update an existing application
export async function updateApplication(token, id, application) {
  return apiRequest(`/applications/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(application),
  })
}


// Delete an application
export async function deleteApplication(token, id) {
  return apiRequest(`/applications/${id}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}

// ==========================================
// MOCK INTERVIEWS API
// ==========================================

export async function getInterviewProgress(token) {
  return apiRequest('/interviews/progress', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function completeInterviewQuestion(
  token,
  questionId
) {
  return apiRequest('/interviews/progress', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      question_id: String(questionId),
    }),
  })
}


export async function removeInterviewProgress(
  token,
  questionId
) {
  return apiRequest(
    `/interviews/progress/${encodeURIComponent(questionId)}`,
    {
      method: 'DELETE',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )
}

// ==========================================
// RESUME & PORTFOLIO APIs
// ==========================================

// Get complete portfolio

export async function getPortfolio(token) {
  return apiRequest('/portfolio', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// Update profile links

export async function updatePortfolio(token, data) {
  return apiRequest('/portfolio/profile', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
}


// ==========================================
// PROJECT APIs
// ==========================================

export async function getProjects(token) {
  return apiRequest('/portfolio/projects', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function createProject(token, data) {
  return apiRequest('/portfolio/projects', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
}


export async function updateProject(token, id, data) {
  return apiRequest(`/portfolio/projects/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
}


export async function deleteProject(token, id) {
  return apiRequest(`/portfolio/projects/${id}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// ==========================================
// CERTIFICATION APIs
// ==========================================

export async function getCertifications(token) {
  return apiRequest('/portfolio/certifications', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function createCertification(token, data) {
  return apiRequest('/portfolio/certifications', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
}


export async function updateCertification(token, id, data) {
  return apiRequest(`/portfolio/certifications/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
}


export async function deleteCertification(token, id) {
  return apiRequest(`/portfolio/certifications/${id}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// ==========================================
// RESUME APIs
// ==========================================

const PORTFOLIO_API_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  'http://localhost:8000'
).replace(/\/+$/, '')


export async function uploadResume(token, file) {
  const formData = new FormData()

  formData.append('file', file)

  const response = await fetch(
    `${PORTFOLIO_API_URL}/portfolio/resume`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    }
  )

  if (!response.ok) {
    const error = await response.json().catch(() => ({}))

    throw new Error(
      typeof error.detail === 'string'
        ? error.detail
        : 'Resume upload failed.'
    )
  }

  return response.json()
}


export async function downloadResume(token) {
  const response = await fetch(
    `${PORTFOLIO_API_URL}/portfolio/resume`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  if (!response.ok) {
    const error = await response.json().catch(() => ({}))

    throw new Error(
      typeof error.detail === 'string'
        ? error.detail
        : 'Resume download failed.'
    )
  }

  return response.blob()
}


export async function deleteResume(token) {
  return apiRequest('/portfolio/resume', {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}

// ==========================================
// SETTINGS & USER PROFILE API
// ==========================================

export async function getSettings(token) {
  return apiRequest('/settings', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function getProfile(token) {
  return apiRequest('/settings/profile', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function updateProfile(token, data) {
  return apiRequest('/settings/profile', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
}


export async function getPreferences(token) {
  return apiRequest('/settings/preferences', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function updatePreferences(token, data) {
  return apiRequest('/settings/preferences', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
}


export async function changePassword(token, data) {
  return apiRequest('/settings/password', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
}
// ==========================================
// DAILY TASKS API
// ==========================================


// GET ALL DAILY TASKS

export async function getDailyTasks(token, dueDate = null) {

  const endpoint = dueDate
    ? `/daily-tasks?due_date=${encodeURIComponent(dueDate)}`
    : '/daily-tasks'

  return apiRequest(endpoint, {

    method: 'GET',

    headers: {
      Authorization: `Bearer ${token}`,
    },

  })

}


// GET SINGLE DAILY TASK

export async function getDailyTask(token, taskId) {

  return apiRequest(`/daily-tasks/${taskId}`, {

    method: 'GET',

    headers: {
      Authorization: `Bearer ${token}`,
    },

  })

}


// CREATE DAILY TASK

export async function createDailyTask(token, data) {

  return apiRequest('/daily-tasks', {

    method: 'POST',

    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },

    body: JSON.stringify(data),

  })

}


// UPDATE DAILY TASK

export async function updateDailyTask(
  token,
  taskId,
  data
) {

  return apiRequest(`/daily-tasks/${taskId}`, {

    method: 'PUT',

    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },

    body: JSON.stringify(data),

  })

}


// UPDATE DAILY TASK COMPLETION STATUS

export async function updateDailyTaskStatus(
  token,
  taskId,
  completed
) {

  return apiRequest(
    `/daily-tasks/${taskId}/status`,
    {

      method: 'PATCH',

      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },

      body: JSON.stringify({
        completed: completed,
      }),

    }
  )

}


// DELETE DAILY TASK

export async function deleteDailyTask(token, taskId) {

  return apiRequest(`/daily-tasks/${taskId}`, {

    method: 'DELETE',

    headers: {
      Authorization: `Bearer ${token}`,
    },

  })

}
// ==========================================
// ACTIVITY HISTORY API
// ==========================================

// GET ALL ACTIVITIES

export async function getActivities(
  token,
  limit = 2000,
  offset = 0
) {
  return apiRequest(
    `/activities?limit=${limit}&offset=${offset}`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )
}


// GET SINGLE ACTIVITY

export async function getActivity(token, activityId) {
  return apiRequest(`/activities/${activityId}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// CREATE ACTIVITY

export async function createActivity(token, data) {
  return apiRequest('/activities', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
}
// ==========================================
// GOOGLE OAUTH API
// ==========================================

// Start Google authentication

export function loginWithGoogle() {

  window.location.assign(
    `${API_BASE_URL}/auth/google/login`
  )

}


// Exchange temporary OAuth code for JWT

export async function exchangeOAuthCode(code) {

  return apiRequest('/auth/oauth/exchange', {

    method: 'POST',

    credentials: 'include',

    headers: {
      'Content-Type': 'application/json',
    },

    body: JSON.stringify({
      code: code,
    }),

  })

}

