import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { Sparkles } from 'lucide-react'

import {
  Sidebar,
  ToastMessage,
  Topbar,
} from './components.jsx'

import {
  initialData,
  normalizeData,
  getDateKey,
} from './data.js'

import DashboardPage from './DashboardPage.jsx'
import OnboardingWizard from './OnboardingWizard.jsx'

const PreparationHubPage = lazy(() => import('./PreparationHubPage.jsx'))
const ProgressHubPage = lazy(() => import('./ProgressHubPage.jsx'))
const InterviewsPage = lazy(() => import('./InterviewsPage.jsx'))
const OpportunitiesHubPage = lazy(() => import('./OpportunitiesHubPage.jsx'))
const ProfileHubPage = lazy(() => import('./ProfileHubPage.jsx'))
const AiAssistantPage = lazy(() => import('./AiAssistantPage.jsx'))
const SettingsPage = lazy(() => import('./SettingsPage.jsx'))

const LEGACY_ROUTE_MAP = {
  'Placement Readiness': { page: 'My Progress', tab: 'readiness' },
  'DSA Analytics': { page: 'My Progress', tab: 'dsa-analytics' },
  'DSA Tracker': { page: 'My Preparation', tab: 'dsa' },
  'Learning Roadmap': { page: 'My Preparation', tab: 'roadmap' },
  Skills: { page: 'My Preparation', tab: 'skills' },
  'Mock Interviews': { page: 'Interview Preparation', tab: null },
  'Job Discovery': { page: 'Opportunities', tab: 'discover' },
  Applications: { page: 'Opportunities', tab: 'applications' },
  'Resume & Portfolio': { page: 'My Profile', tab: 'portfolio' },
  'Resume Analyzer': { page: 'My Profile', tab: 'analyzer' },
  'Coding Profiles': { page: 'My Profile', tab: 'coding-profiles' },
  'AI Assistant': { page: 'AI Mentor', tab: null },
}

import {
  getCurrentUser,
  getDsaProblems,
  getSkills,
  getApplications,
  getSettings,
  getActivities,
  createActivity,
  getOnboardingProfile,
} from './services/api.js'

import Auth from './Auth.jsx'
import './App.css'

const STORAGE_KEY = 'placementpath-data-v1'


// ==========================================
// LOAD EXISTING STUDENT DATA
// ==========================================

function loadData(userId) {
  try {
    const saved = window.localStorage.getItem(
      `${STORAGE_KEY}-${userId}`
    )

    if (!saved) {
      return normalizeData(initialData, initialData)
    }

    return normalizeData(
      JSON.parse(saved),
      initialData
    )
  } catch (error) {
    console.error(
      'Unable to load saved data:',
      error
    )

    return normalizeData(initialData, initialData)
  }
}


// ==========================================
// FORMAT DATABASE RECORDS
// ==========================================

function formatDsaProblem(problem) {
  return {
    ...problem,
    link: problem.problem_link || '',
    notes: problem.notes || '',
    createdAt: problem.created_at,
  }
}


function formatSkill(skill) {
  return {
    id: skill.id,
    name: skill.skill_name,
    level: skill.proficiency,
    status: skill.status,
  }
}


function formatActivity(activity) {
  const timestamp = new Date(activity.created_at)

  return {
    id: String(activity.id),
    type: activity.activity_type,
    label: activity.label,
    date: getDateKey(timestamp),
    timestamp: timestamp.toISOString(),
  }
}


// ==========================================
// AUTHENTICATION MANAGEMENT
// ==========================================

function App() {

  const [user, setUser] = useState(null)

  const [token, setToken] = useState(null)

  const [accountSettings, setAccountSettings] =
    useState(null)

  const [settingsLoadError, setSettingsLoadError] =
    useState('')


  async function handleLogin(accessToken) {

    if (!accessToken) {
      throw new Error('No access token received.')
    }

    const currentUser = await getCurrentUser(
      accessToken
    )

    let settings = null

    let loadError = ''

    try {
      settings = await getSettings(accessToken)

    } catch (error) {

      console.error(
        'Unable to load account settings:',
        error
      )

      loadError =
        error.message ||
        'Unable to load saved settings.'
    }

    setAccountSettings(settings)
    setSettingsLoadError(loadError)
    setToken(accessToken)
    setUser(currentUser)
  }


  function handleLogout() {

    setToken(null)
    setUser(null)
    setAccountSettings(null)
    setSettingsLoadError('')
  }


  if (!user || !token) {

    return <Auth onLogin={handleLogin} />
  }


  return (

    <Workspace
      key={user.id ?? user.email}
      user={user}
      token={token}
      accountSettings={accountSettings}
      settingsLoadError={settingsLoadError}
      onLogout={handleLogout}
    />

  )
}


// ==========================================
// MAIN STUDENT WORKSPACE
// ==========================================

function Workspace({
  user,
  token,
  accountSettings,
  settingsLoadError,
  onLogout,
}) {

  const userId = user.id ?? user.email

  const storageKey = `${STORAGE_KEY}-${userId}`


  // ==========================================
  // INITIALIZE STUDENT PROFILE AND SETTINGS
  // ==========================================

  const [data, setData] = useState(() => {

    const savedData = loadData(userId)

    const databaseProfile =
      accountSettings?.profile ?? user

    const databasePreferences =
      accountSettings?.preferences

    return {

      ...savedData,

      profile: {

        ...savedData.profile,

        name:
          databaseProfile.name ?? '',

        email:
          databaseProfile.email ?? '',

        college:
          databaseProfile.college ?? '',

        graduationYear:
          databaseProfile.graduation_year ?? '',

        targetRole:
          databaseProfile.target_role ?? '',

        theme:
          databasePreferences?.theme ??
          savedData.profile.theme ??
          'Light',
      },

      preferences: {

        ...savedData.preferences,

        ...(databasePreferences || {}),

        dailyDsaGoal:
          databasePreferences?.daily_dsa_goal ??
          savedData.preferences?.dailyDsaGoal ??
          2,

        weeklyReminders:
          databasePreferences?.weekly_summary ??
          savedData.preferences?.weeklyReminders ??
          false,
      },
    }
  })


  // ==========================================
  // DATABASE DSA STATE
  // ==========================================

  const [databaseProblems, setDatabaseProblems] =
    useState([])

  const [dsaLoading, setDsaLoading] =
    useState(true)

  const [dsaError, setDsaError] =
    useState('')

  const [dsaRefresh, setDsaRefresh] =
    useState(0)


  // ==========================================
  // DATABASE SKILLS STATE
  // ==========================================

  const [databaseSkills, setDatabaseSkills] =
    useState([])

  const [skillsLoading, setSkillsLoading] =
    useState(true)

  const [skillsError, setSkillsError] =
    useState('')

  const [skillsRefresh, setSkillsRefresh] =
    useState(0)


  // ==========================================
  // DATABASE APPLICATIONS STATE
  // ==========================================

  const [
    databaseApplications,
    setDatabaseApplications,
  ] = useState([])

  const [
    applicationsLoading,
    setApplicationsLoading,
  ] = useState(true)

  const [
    applicationsError,
    setApplicationsError,
  ] = useState('')

  const [
    applicationsRefresh,
    setApplicationsRefresh,
  ] = useState(0)


  // ==========================================
  // DATABASE ACTIVITY HISTORY STATE
  // ==========================================

  const [
    databaseActivities,
    setDatabaseActivities,
  ] = useState([])

  const [
    activitiesLoading,
    setActivitiesLoading,
  ] = useState(true)

  const [
    activitiesError,
    setActivitiesError,
  ] = useState('')

  const [
    activitiesRefresh,
    setActivitiesRefresh,
  ] = useState(0)


  // ==========================================
  // APPLICATION INTERFACE STATE
  // ==========================================

  const [page, setPage] =
    useState('Dashboard')

  const [hubTab, setHubTab] =
    useState({})

  const [search, setSearch] =
    useState('')

  const [sidebarOpen, setSidebarOpen] =
    useState(false)

  const [sidebarCollapsed, setSidebarCollapsed] =
    useState(false)

  const navigateTo = useCallback((target) => {
    const mapped = LEGACY_ROUTE_MAP[target]
    if (mapped) {
      setPage(mapped.page)
      if (mapped.tab) {
        setHubTab((prev) => ({ ...prev, [mapped.page]: mapped.tab }))
      }
      return
    }
    setPage(target)
  }, [])

  const [feedback, setFeedback] =
    useState(null)

  const [onboardingOpen, setOnboardingOpen] =
    useState(false)

  const [dashboardRefresh, setDashboardRefresh] =
    useState(0)

  const onboardingCheckedRef = useRef(false)


  // ==========================================
  // NOTIFICATION MANAGEMENT
  // ==========================================

  const notify = useCallback(
    (message, type = 'success') => {

      setFeedback({
        id: `${Date.now()}-${Math.random()}`,
        message,
        type,
      })

    },
    []
  )


  useEffect(() => {
    if (onboardingCheckedRef.current) return undefined
    let active = true
    getOnboardingProfile(token)
      .then((profile) => {
        if (!active) return
        onboardingCheckedRef.current = true
        // Auto-open 5-step onboarding only for brand-new accounts with no existing records.
        // Existing students with saved data keep immediate access and see a non-blocking banner.
        if (!profile.onboarding_completed && !profile.has_existing_data) {
          setOnboardingOpen(true)
        }
      })
      .catch(() => {
        // Non-fatal: Dashboard handles errors and setup prompt cleanly.
      })
    return () => {
      active = false
    }
  }, [token])

  // ==========================================
  // SETTINGS LOAD WARNING
  // ==========================================

  useEffect(() => {
    if (!settingsLoadError) return undefined
    const timer = window.setTimeout(() => {
      notify(
        'Unable to load saved preferences. You can retry from Settings.',
        'error'
      )
    }, 0)
    return () => window.clearTimeout(timer)
  }, [settingsLoadError, notify])


  // ==========================================
  // REFRESH DATABASE RECORDS
  // ==========================================

  const refreshDsaProblems = useCallback(() => {

    setDsaRefresh((current) => current + 1)

  }, [])


  const refreshSkills = useCallback(() => {

    setSkillsRefresh((current) => current + 1)

  }, [])


  const refreshApplications = useCallback(() => {

    setApplicationsRefresh(
      (current) => current + 1
    )

  }, [])


  const refreshActivities = useCallback(() => {

    setActivitiesRefresh(
      (current) => current + 1
    )

  }, [])


  // ==========================================
  // LOAD DSA PROBLEMS
  // ==========================================

  useEffect(() => {

    let active = true

    async function loadDsaProblems() {

      setDsaLoading(true)
      setDsaError('')

      try {

        const result = await getDsaProblems(token)

        if (!Array.isArray(result)) {

          throw new Error(
            'Unexpected DSA response from backend.'
          )
        }

        if (active) {

          setDatabaseProblems(
            result.map(formatDsaProblem)
          )
        }

      } catch (error) {

        if (active) {

          setDsaError(error.message)

          notify(
            'Unable to load DSA statistics.',
            'error'
          )
        }

      } finally {

        if (active) {

          setDsaLoading(false)
        }
      }
    }

    loadDsaProblems()

    return () => {

      active = false
    }

  }, [token, dsaRefresh, notify])


  // ==========================================
  // LOAD SKILLS
  // ==========================================

  useEffect(() => {

    let active = true

    async function loadSkills() {

      setSkillsLoading(true)
      setSkillsError('')

      try {

        const result = await getSkills(token)

        if (!Array.isArray(result)) {

          throw new Error(
            'Unexpected Skills response from backend.'
          )
        }

        if (active) {

          setDatabaseSkills(
            result.map(formatSkill)
          )
        }

      } catch (error) {

        if (active) {

          setSkillsError(error.message)

          notify(
            'Unable to load Skills statistics.',
            'error'
          )
        }

      } finally {

        if (active) {

          setSkillsLoading(false)
        }
      }
    }

    loadSkills()

    return () => {

      active = false
    }

  }, [token, skillsRefresh, notify])


  // ==========================================
  // LOAD JOB APPLICATIONS
  // ==========================================

  useEffect(() => {

    let active = true

    async function loadApplications() {

      setApplicationsLoading(true)
      setApplicationsError('')

      try {

        const result = await getApplications(token)

        if (!Array.isArray(result)) {

          throw new Error(
            'Unexpected applications response from backend.'
          )
        }

        if (active) {

          setDatabaseApplications(result)
        }

      } catch (error) {

        if (active) {

          setApplicationsError(error.message)

          notify(
            'Unable to load application statistics.',
            'error'
          )
        }

      } finally {

        if (active) {

          setApplicationsLoading(false)
        }
      }
    }

    loadApplications()

    return () => {

      active = false
    }

  }, [token, applicationsRefresh, notify])


  // ==========================================
  // LOAD ACTIVITY HISTORY
  // ==========================================

  useEffect(() => {

    let active = true

    async function loadActivities() {

      setActivitiesError('')

      try {

        const result = await getActivities(token)

        if (!Array.isArray(result)) {

          throw new Error(
            'Unexpected activity response from backend.'
          )
        }

        if (active) {

          setDatabaseActivities(
            result.map(formatActivity)
          )
        }

      } catch (error) {

        if (active) {

          setActivitiesError(
            error.message ||
            'Unable to load activities.'
          )

          notify(
            'Unable to load activity history.',
            'error'
          )
        }

      } finally {

        if (active) {

          setActivitiesLoading(false)
        }
      }
    }

    loadActivities()

    return () => {

      active = false
    }

  }, [token, activitiesRefresh, notify])


  // ==========================================
  // LOCAL STORAGE
  // ==========================================

  useEffect(() => {

    try {

      window.localStorage.setItem(
        storageKey,
        JSON.stringify(data)
      )

    } catch (error) {

      console.error(
        'Unable to save PlacementPath data:',
        error
      )
    }

  }, [data, storageKey])


  // ==========================================
  // AUTOMATICALLY DISMISS NOTIFICATIONS
  // ==========================================

  useEffect(() => {

    if (!feedback) return undefined

    const timer = window.setTimeout(() => {

      setFeedback(null)

    }, 3500)

    return () => window.clearTimeout(timer)

  }, [feedback])


  // ==========================================
  // KEYBOARD SHORTCUT
  // ==========================================

  useEffect(() => {

    function handleShortcut(event) {

      if (
        (event.metaKey || event.ctrlKey) &&
        event.key.toLowerCase() === 'k'
      ) {

        event.preventDefault()

        document
          .querySelector('.topbar-search input')
          ?.focus()
      }
    }

    window.addEventListener(
      'keydown',
      handleShortcut
    )

    return () => {

      window.removeEventListener(
        'keydown',
        handleShortcut
      )
    }

  }, [])


  // ==========================================
  // UPDATE LOCAL STUDENT DATA
  // ==========================================

  const updateData = (key, value) => {

    setData((current) => ({

      ...current,

      [key]:
        typeof value === 'function'
          ? value(current[key])
          : value,

    }))
  }


  // ==========================================
  // RECORD STUDENT ACTIVITY IN DATABASE
  // ==========================================

  const recordActivity = async (type, label) => {

    try {

      const activity = await createActivity(
        token,
        {
          activity_type: type,
          label: label,
        }
      )

      const entry = formatActivity(activity)

      setDatabaseActivities((current) => [

        entry,

        ...current.filter(
          (item) => item.id !== entry.id
        ),

      ].slice(0, 2000))

      refreshActivities()

    } catch (error) {

      console.error(
        'Unable to record activity:',
        error
      )

      notify(
        'Your action was completed, but activity history could not be saved.',
        'error'
      )
    }
  }


  // ==========================================
  // DASHBOARD STATISTICS
  // ==========================================

  const activeApplications =

    databaseApplications.filter(

      (application) =>

        ['Applied', 'Assessment', 'Interview']
          .includes(application.status)

    ).length


  const dashboardData = {

    ...data,

    problems: databaseProblems,

    skills: databaseSkills,

    applications: databaseApplications,

    activityLog: databaseActivities,
  }


  // ==========================================
  // SHARED PAGE PROPERTIES
  // ==========================================

  const sharedProps = {

    data: {
      ...data,
      activityLog: databaseActivities,
    },

    updateData,

    recordActivity,

    notify,

    search,

    onNavigate: navigateTo,

    token,

    refreshDsaProblems,

    refreshSkills,

    refreshApplications,

    refreshActivities,
  }


  // ==========================================
  // DASHBOARD PROPERTIES
  // ==========================================

  const dashboardProps = {

    ...sharedProps,

    data: dashboardData,

    dsaLoading,

    dsaError,

    skillsLoading,

    skillsError,

    applicationsLoading,

    applicationsError,

    activitiesLoading,

    activitiesError,

    onOpenOnboarding: () => setOnboardingOpen(true),

    dashboardRefresh,
  }


  // ==========================================
  // DASHBOARD LOADING AND ERROR HANDLING
  // ==========================================

  const dashboardContent = (

    <>

      {

        dsaLoading ||
        skillsLoading ||
        applicationsLoading ||
        activitiesLoading

        ? (

          <div
            style={{
              padding: '16px',
              marginBottom: '16px',
              fontSize: '14px',
            }}
          >

            Loading your latest placement statistics...

          </div>

        ) : (

          dsaError ||
          skillsError ||
          applicationsError ||
          activitiesError

        ) ? (

          <div
            style={{
              padding: '16px',
              marginBottom: '16px',
              color: '#dc2626',
            }}
          >

            {dsaError && (

              <p>

                Unable to retrieve DSA statistics:
                {' '}{dsaError}

              </p>

            )}


            {skillsError && (

              <p>

                Unable to retrieve Skills statistics:
                {' '}{skillsError}

              </p>

            )}


            {applicationsError && (

              <p>

                Unable to retrieve application statistics:
                {' '}{applicationsError}

              </p>

            )}


            {activitiesError && (

              <p>

                Unable to retrieve activity history:
                {' '}{activitiesError}

              </p>

            )}


            <button

              type="button"

              onClick={() => {

                if (dsaError) {

                  refreshDsaProblems()
                }

                if (skillsError) {

                  refreshSkills()
                }

                if (applicationsError) {

                  refreshApplications()
                }

                if (activitiesError) {

                  refreshActivities()
                }
              }}

              style={{
                marginTop: '10px',
                padding: '8px 16px',
                background: '#6c4fc8',
                color: 'white',
                border: 'none',
                borderRadius: '8px',
                cursor: 'pointer',
              }}

            >

              Try again

            </button>

          </div>

        ) : (

          <DashboardPage {...dashboardProps} />

        )

      }

    </>

  )


  // ==========================================
  // PAGE NAVIGATION
  // ==========================================

  const pages = {

    Dashboard: dashboardContent,

    'My Preparation':

      <PreparationHubPage
        key={`prep-${hubTab['My Preparation'] || 'roadmap'}`}
        initialTab={hubTab['My Preparation'] || 'roadmap'}
        {...sharedProps}
      />,

    'My Progress':

      <ProgressHubPage
        key={`prog-${hubTab['My Progress'] || 'readiness'}`}
        initialTab={hubTab['My Progress'] || 'readiness'}
        {...sharedProps}
      />,

    'Interview Preparation':

      <InterviewsPage {...sharedProps} />,

    Opportunities:

      <OpportunitiesHubPage
        key={`opp-${hubTab.Opportunities || 'discover'}`}
        initialTab={hubTab.Opportunities || 'discover'}
        {...sharedProps}
      />,

    'My Profile':

      <ProfileHubPage
        key={`prof-${hubTab['My Profile'] || 'portfolio'}`}
        initialTab={hubTab['My Profile'] || 'portfolio'}
        {...sharedProps}
      />,

    'AI Mentor':

      <AiAssistantPage {...sharedProps} />,

    Settings:

      <SettingsPage {...sharedProps} />,
  }


  // ==========================================
  // APPLICATION THEME
  // ==========================================

  const currentTheme =
    data.profile.theme === 'Dark'
      ? 'dark'
      : 'light'


  // ==========================================
  // MAIN APPLICATION INTERFACE
  // ==========================================

  return (

    <div
      className={`app-shell theme-${currentTheme} ${sidebarCollapsed ? 'shell-collapsed' : ''}`}
    >

      <Sidebar

        page={page}

        profile={data.profile}

        applicationsCount={activeApplications}

        onNavigate={navigateTo}

        open={sidebarOpen}

        onClose={() => setSidebarOpen(false)}

        collapsed={sidebarCollapsed}

        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}

      />


      <div className="main-area">

        <Topbar

          page={page}

          search={search}

          onSearch={setSearch}

          onMenu={() => setSidebarOpen(true)}

          profile={data.profile}

          onNavigate={navigateTo}

          onLogout={onLogout}

        />


        {/* Main page content */}

        <main

          className="page-content"

          key={page}

        >

          <Suspense fallback={<div className="page-loading">Loading module...</div>}>
            {pages[page] || dashboardContent}
          </Suspense>

        </main>


        {/* Footer */}

        <footer className="app-footer">

          <span>

            © {new Date().getFullYear()} PlacementPath

          </span>

          <span>

            Made for your next big step

            <Sparkles size={13} />

          </span>

        </footer>

      </div>


      {/* Onboarding Wizard */}

      {onboardingOpen && (

        <OnboardingWizard

          token={token}

          notify={notify}

          onClose={() => setOnboardingOpen(false)}

          onCompleted={(_result, savedPayload) => {

            setOnboardingOpen(false)

            if (savedPayload) {

              updateData('profile', (current) => ({

                ...current,

                name: savedPayload.name || current.name,

                college: savedPayload.college ?? current.college,

                graduationYear: savedPayload.graduation_year ?? current.graduationYear,

                targetRole: savedPayload.target_role ?? current.targetRole,

              }))

            }

            refreshSkills()

            refreshActivities()

            setDashboardRefresh((n) => n + 1)

          }}

        />

      )}


      {/* Notifications */}

      {feedback && (

        <ToastMessage

          key={feedback.id}

          message={feedback.message}

          type={feedback.type}

          onClose={() => setFeedback(null)}

        />

      )}

    </div>

  )
}


export default App