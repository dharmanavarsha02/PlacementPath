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

  const timeoutMs = options.timeoutMs ?? 10000

  const timeoutId = window.setTimeout(
    () => controller.abort(),
    timeoutMs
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

    let message = `API request failed with status ${response.status}`
    if (typeof detail === 'string') {
      message = detail
    } else if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0]
      if (first && typeof first === 'object' && typeof first.msg === 'string') {
        message = first.msg.replace(/^Value error,\s*/i, '')
      }
    }

    throw new Error(message)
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


// ==========================================
// CONNECTED CODING PROFILES API
// ==========================================

export async function getCodingProfiles(token) {
  return apiRequest('/coding-profiles/', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function getCodingProfilesSummary(token) {
  return apiRequest('/coding-profiles/summary', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function connectCodingProfile(token, payload) {
  return apiRequest('/coding-profiles/connect', {
    method: 'POST',
    timeoutMs: 20000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function syncCodingProfile(token, profileId) {
  return apiRequest(`/coding-profiles/${profileId}/sync`, {
    method: 'POST',
    timeoutMs: 20000,
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function updateCodingProfile(token, profileId, payload) {
  return apiRequest(`/coding-profiles/${profileId}`, {
    method: 'PATCH',
    timeoutMs: 20000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function disconnectCodingProfile(token, profileId) {
  return apiRequest(`/coding-profiles/${profileId}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// ==========================================
// INTELLIGENT DSA ANALYTICS API
// ==========================================

export async function getDsaAnalyticsOverview(token) {
  return apiRequest('/dsa/analytics/overview', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function getDsaTargets(token) {
  return apiRequest('/dsa/analytics/targets', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function updateDsaTargets(token, payload) {
  return apiRequest('/dsa/analytics/targets', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function logDsaRevision(token, problemId, payload) {
  return apiRequest(`/dsa/analytics/revisions/${problemId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


// ==========================================
// AI PLACEMENT PREPARATION ASSISTANT API
// ==========================================

export async function getAssistantOverview(token) {
  return apiRequest('/assistant/overview', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function generateDailyStudyPlan(token, payload) {
  return apiRequest('/assistant/daily-plan', {
    method: 'POST',
    timeoutMs: 20000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function applyDailyStudyPlan(token, tasks) {
  return apiRequest('/assistant/daily-plan/apply', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ tasks }),
  })
}


export async function getSkillGapAnalysis(token, role = null) {
  const query = role ? `?role=${encodeURIComponent(role)}` : ''
  return apiRequest(`/assistant/skill-gaps${query}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function generateDynamicRoadmap(token, payload) {
  return apiRequest('/assistant/roadmap/generate', {
    method: 'POST',
    timeoutMs: 20000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function applyDynamicRoadmap(token, milestones) {
  return apiRequest('/assistant/roadmap/apply', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ milestones }),
  })
}


export async function getIntelligentDsaRecommendations(token) {
  return apiRequest('/assistant/dsa-recommendations', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function getChatSessions(token) {
  return apiRequest('/assistant/chat/sessions', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function getChatSessionDetail(token, sessionId) {
  return apiRequest(`/assistant/chat/sessions/${sessionId}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function sendAssistantChat(token, payload) {
  return apiRequest('/assistant/chat', {
    method: 'POST',
    timeoutMs: 25000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function deleteChatSession(token, sessionId) {
  return apiRequest(`/assistant/chat/sessions/${sessionId}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// ==========================================
// SMART RESUME ANALYZER API
// ==========================================

export async function getResumeAnalyzerStatus(token) {
  return apiRequest('/resume-analyzer/status', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function analyzeResume(token, payload) {
  return apiRequest('/resume-analyzer/analyze', {
    method: 'POST',
    timeoutMs: 25000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function getResumeAnalysisDetail(token, analysisId) {
  return apiRequest(`/resume-analyzer/${analysisId}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function compareResumeVersions(token, baseId, targetId) {
  return apiRequest(
    `/resume-analyzer/compare?base_id=${encodeURIComponent(baseId)}&target_id=${encodeURIComponent(targetId)}`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )
}


export async function deleteResumeAnalysis(token, analysisId) {
  return apiRequest(`/resume-analyzer/${analysisId}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function applyResumeMissingSkill(token, skillName) {
  return apiRequest('/resume-analyzer/apply-skill', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ skill_name: skillName }),
  })
}


export async function applyResumeLearningTask(token, payload) {
  return apiRequest('/resume-analyzer/apply-roadmap-task', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


// ==========================================
// AI INTERVIEW PREPARATION API (PHASE 5)
// ==========================================

export async function getInterviewAnalytics(token) {
  return apiRequest('/interviews/ai/analytics', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function getInterviewCatalog(token, category = null) {
  const query = category ? `?category=${encodeURIComponent(category)}` : ''
  return apiRequest(`/interviews/ai/catalog${query}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function createMockInterviewSession(token, payload) {
  return apiRequest('/interviews/ai/sessions', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function getMockInterviewSession(token, sessionId) {
  return apiRequest(`/interviews/ai/sessions/${sessionId}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function submitMockInterviewAnswer(token, sessionId, answerId, userAnswer) {
  return apiRequest(`/interviews/ai/sessions/${sessionId}/answers/${answerId}`, {
    method: 'POST',
    timeoutMs: 25000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ user_answer: userAnswer }),
  })
}


export async function completeMockInterviewSession(token, sessionId) {
  return apiRequest(`/interviews/ai/sessions/${sessionId}/complete`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function deleteMockInterviewSession(token, sessionId) {
  return apiRequest(`/interviews/ai/sessions/${sessionId}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// ==========================================
// JOB & INTERNSHIP DISCOVERY API (PHASE 6)
// ==========================================

export async function discoverJobs(token, filters = {}) {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '' || value === false || value === 'All') {
      return
    }
    params.set(key, String(value))
  })
  const query = params.toString() ? `?${params.toString()}` : ''
  return apiRequest(`/jobs/discover${query}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function syncPublicJobFeeds(token) {
  return apiRequest('/jobs/sync', {
    method: 'POST',
    timeoutMs: 30000,
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function importJobOpportunity(token, payload) {
  return apiRequest('/jobs/import', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function deleteManualJobOpportunity(token, opportunityId) {
  return apiRequest(`/jobs/${opportunityId}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function saveJobOpportunity(token, opportunityId) {
  return apiRequest(`/jobs/${opportunityId}/save`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function unsaveJobOpportunity(token, opportunityId) {
  return apiRequest(`/jobs/${opportunityId}/save`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function trackJobInApplications(token, opportunityId) {
  return apiRequest(`/jobs/${opportunityId}/track-application`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function applyJobMissingSkill(token, skillName) {
  return apiRequest('/jobs/apply-skill', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ skill_name: skillName }),
  })
}


export async function applyJobLearningTask(token, payload) {
  return apiRequest('/jobs/apply-roadmap-task', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


// ==========================================
// PLACEMENT READINESS DASHBOARD API (PHASE 7)
// ==========================================

export async function getPlacementReadiness(token, role = null) {
  const query = role ? `?role=${encodeURIComponent(role)}` : ''
  return apiRequest(`/readiness/overview${query}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function recordReadinessSnapshot(token) {
  return apiRequest('/readiness/snapshot', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// ==========================================
// SYSTEM READINESS DIAGNOSTICS (SETTINGS)
// ==========================================

export async function checkBackendReadiness() {
  return apiRequest('/health/ready', {
    method: 'GET',
    timeoutMs: 8000,
  })
}


// ==========================================
// STUDENT ONBOARDING & ACTIONABLE DASHBOARD (2.0 PHASE 3)
// ==========================================

export async function getOnboardingProfile(token) {
  return apiRequest('/onboarding/profile', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function saveOnboardingProfile(token, payload) {
  return apiRequest('/onboarding/profile', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function completeOnboarding(token, payload = null) {
  return apiRequest('/onboarding/complete', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: payload ? JSON.stringify(payload) : undefined,
  })
}


export async function getDashboardToday(token) {
  return apiRequest('/dashboard/today', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function regenerateDashboardToday(token) {
  return apiRequest('/dashboard/today/generate', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function customizeDashboardPlan(token, payload) {
  return apiRequest('/dashboard/today/customize', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function createCustomDailyTask(token, payload) {
  return apiRequest('/dashboard/tasks', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function performDailyTaskAction(token, taskId, action, rescheduleDate = null) {
  const body = { action }
  if (rescheduleDate) {
    body.reschedule_date = rescheduleDate
  }
  return apiRequest(`/dashboard/tasks/${taskId}/action`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(body),
  })
}


// ==========================================
// UNIFIED PREPARATION & PROGRESS API (2.0 PHASE 4)
// ==========================================

export async function getPreparationOverview(token) {
  return apiRequest('/preparation/overview', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function updateEnabledTracks(token, enabledTracks) {
  return apiRequest('/preparation/tracks/preferences', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ enabled_tracks: enabledTracks }),
  })
}


export async function getPreparationTrackDetail(token, trackSlug) {
  return apiRequest(`/preparation/tracks/${encodeURIComponent(trackSlug)}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function updateTrackFocus(token, trackSlug, payload) {
  return apiRequest(`/preparation/tracks/${encodeURIComponent(trackSlug)}/focus`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function toggleTopicResource(token, payload) {
  return apiRequest('/preparation/resources/toggle', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function recordCodingAttempt(token, payload) {
  return apiRequest('/preparation/attempts', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function getProblemAttempts(token, problemKey) {
  return apiRequest(`/preparation/attempts/${encodeURIComponent(problemKey)}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function createDevelopmentMilestone(token, payload) {
  return apiRequest('/preparation/development/milestones', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function updateDevelopmentMilestone(token, milestoneId, payload) {
  return apiRequest(`/preparation/development/milestones/${milestoneId}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function deleteDevelopmentMilestone(token, milestoneId) {
  return apiRequest(`/preparation/development/milestones/${milestoneId}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function createCommunicationSession(token, payload) {
  return apiRequest('/preparation/communication/sessions', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function getUnifiedProgress(token) {
  return apiRequest('/progress/unified', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function getMentorPreparationContext(token) {
  return apiRequest('/preparation/mentor-context', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// ==========================================
// AI MENTOR & CENTRAL INTELLIGENCE (2.0 PHASE 5)
// ==========================================

export async function getMentorIntelligence(token) {
  return apiRequest('/mentor/intelligence', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function updateMentorPreferences(token, payload) {
  return apiRequest('/mentor/preferences', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function generateMentorDailyPlan(token, payload) {
  return apiRequest('/mentor/daily-plan', {
    method: 'POST',
    timeoutMs: 20000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function getMentorChatSessions(token) {
  return apiRequest('/mentor/chat/sessions', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function getMentorChatSession(token, sessionId) {
  return apiRequest(`/mentor/chat/sessions/${sessionId}`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function sendMentorChat(token, payload) {
  return apiRequest('/mentor/chat', {
    method: 'POST',
    timeoutMs: 25000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function deleteMentorChatSession(token, sessionId) {
  return apiRequest(`/mentor/chat/sessions/${sessionId}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function getMentorDsaProblems(token) {
  return apiRequest('/mentor/dsa-problems', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


export async function requestMentorDsaGuidance(token, payload) {
  return apiRequest('/mentor/dsa-guidance', {
    method: 'POST',
    timeoutMs: 25000,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}


export async function getMentorWeeklyReview(token) {
  return apiRequest('/mentor/weekly-review', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })
}


// ==========================================
// PHASE 6: UNIFIED CAREER CONSOLIDATION API
// ==========================================

export async function getCareerOverview(token) {
  return apiRequest('/career/overview', {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export async function updateCareerProfile(token, payload) {
  return apiRequest('/career/profile', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}

export async function getResumeVersions(token) {
  return apiRequest('/career/resumes', {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export async function createResumeVersion(token, payload) {
  return apiRequest('/career/resumes', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}

export async function updateResumeVersion(token, versionId, payload) {
  return apiRequest(`/career/resumes/${versionId}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}

export async function deleteResumeVersion(token, versionId) {
  return apiRequest(`/career/resumes/${versionId}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export async function exportResumePdf(token, versionId) {
  const response = await fetch(`${API_BASE_URL}/career/resumes/${versionId}/export-pdf`, {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  })
  if (!response.ok) {
    let msg = 'Unable to export resume PDF.'
    try {
      const err = await response.json()
      if (err?.detail) msg = err.detail
    } catch {
      // ignore non-json
    }
    throw new Error(msg)
  }
  return response.blob()
}

export async function generateResumeSuggestions(token, versionId) {
  return apiRequest(`/career/resumes/${versionId}/suggestions`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export async function decideResumeSuggestion(token, versionId, suggestionId, payload) {
  return apiRequest(`/career/resumes/${versionId}/suggestions/${suggestionId}/decision`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}

export async function matchResumeWithJd(token, payload) {
  return apiRequest('/career/jd-match', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}

export async function getProjectWorkspace(token) {
  return apiRequest('/career/projects/workspace', {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export async function importMilestoneToProject(token, milestoneId) {
  return apiRequest(`/career/projects/import-milestone/${milestoneId}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export async function addProjectToResume(token, projectId, payload) {
  return apiRequest(`/career/projects/${projectId}/add-to-resume`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}

export async function getInterviewStudio(token, category = null) {
  const qs = category && category !== 'All' ? `?category=${encodeURIComponent(category)}` : ''
  return apiRequest(`/career/interview-studio${qs}`, {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export async function submitInterviewPracticeAttempt(token, payload) {
  return apiRequest('/career/interview-studio/attempt', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}

export async function getCompanyPrepPlans(token) {
  return apiRequest('/career/company-prep', {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export async function createCompanyPrepPlan(token, payload) {
  return apiRequest('/career/company-prep', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  })
}

export async function deleteCompanyPrepPlan(token, planId) {
  return apiRequest(`/career/company-prep/${planId}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${token}` },
  })
}









