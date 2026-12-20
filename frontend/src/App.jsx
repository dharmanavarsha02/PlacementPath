import { useCallback, useEffect, useState } from 'react'
import { Sparkles, Target } from 'lucide-react'

import {
  Sidebar,
  ToastMessage,
  Topbar,
  ProgressBar,
} from './components.jsx'

import {
  createActivityEntry,
  initialData,
  normalizeData,
} from './data.js'

import {
  DashboardPage,
  ApplicationsPage,
  InterviewsPage,
  ResumePage,
  SettingsPage,
} from './pages.jsx'

import DsaPage from './DsaPage.jsx'
import SkillsPage from './SkillsPage.jsx'
import RoadmapPage from './RoadmapPage.jsx'

import {
  getCurrentUser,
  getDsaProblems,
  getSkills,
  getRoadmapTasks,
} from './services/api.js'

import Auth from './Auth.jsx'
import './App.css'

const STORAGE_KEY = 'placementpath-data-v1'


// Load existing student data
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
    console.error('Unable to load saved data:', error)

    return normalizeData(initialData, initialData)
  }
}


// Convert database DSA records to frontend format
function formatDsaProblem(problem) {
  return {
    ...problem,
    link: problem.problem_link || '',
    notes: problem.notes || '',
    createdAt: problem.created_at,
  }
}


// Convert database Skills records to frontend format
function formatSkill(skill) {
  return {
    id: skill.id,
    name: skill.skill_name,
    level: skill.proficiency,
    status: skill.status,
  }
}


// Convert database Roadmap records to frontend format
function formatRoadmapTask(task) {
  return {
    id: task.id,
    title: task.title,
    description: task.description || '',
    week: `Week ${task.week_number}`,
    week_number: task.week_number,
    done: task.completed,
    completed: task.completed,
    due_date: task.due_date,
  }
}


// Authentication management
function App() {

  const [user, setUser] = useState(null)
  const [token, setToken] = useState(null)


  // Login
  async function handleLogin(accessToken) {

    if (!accessToken) {
      throw new Error('No access token received.')
    }

    const currentUser = await getCurrentUser(
      accessToken
    )

    setToken(accessToken)
    setUser(currentUser)
  }


  // Logout
  function handleLogout() {
    setToken(null)
    setUser(null)
  }


  // Display authentication page
  if (!user || !token) {
    return <Auth onLogin={handleLogin} />
  }


  // Display authenticated workspace
  return (
    <Workspace
      key={user.id ?? user.email}
      user={user}
      token={token}
      onLogout={handleLogout}
    />
  )
}


// Main student workspace
function Workspace({ user, token, onLogout }) {

  const userId = user.id ?? user.email

  const storageKey = `${STORAGE_KEY}-${userId}`


  // Existing local student data
  const [data, setData] = useState(() => {

    const savedData = loadData(userId)

    return {
      ...savedData,

      profile: {
        ...savedData.profile,

        name:
          user.name ?? savedData.profile.name,

        email:
          user.email ?? savedData.profile.email,

        college:
          user.college ?? savedData.profile.college,

        graduationYear:
          user.graduation_year ??
          savedData.profile.graduationYear,

        targetRole:
          user.target_role ??
          savedData.profile.targetRole,
      },
    }
  })


  // ==========================================
  // DSA DATABASE STATE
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
  // SKILLS DATABASE STATE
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
  // ROADMAP DATABASE STATE
  // ==========================================

  const [databaseRoadmap, setDatabaseRoadmap] =
    useState([])

  const [roadmapLoading, setRoadmapLoading] =
    useState(true)

  const [roadmapError, setRoadmapError] =
    useState('')

  const [roadmapRefresh, setRoadmapRefresh] =
    useState(0)


  // ==========================================
  // APPLICATION STATE
  // ==========================================

  const [page, setPage] =
    useState('Dashboard')

  const [search, setSearch] =
    useState('')

  const [sidebarOpen, setSidebarOpen] =
    useState(false)

  const [feedback, setFeedback] =
    useState(null)


  // Notification management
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


  // Refresh DSA records
  const refreshDsaProblems = useCallback(() => {

    setDsaRefresh((current) => current + 1)

  }, [])


  // Refresh Skills records
  const refreshSkills = useCallback(() => {

    setSkillsRefresh((current) => current + 1)

  }, [])


  // Refresh Roadmap records
  const refreshRoadmap = useCallback(() => {

    setRoadmapRefresh((current) => current + 1)

  }, [])


  // ==========================================
  // FETCH DSA PROBLEMS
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
  // FETCH SKILLS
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
  // FETCH LEARNING ROADMAP
  // ==========================================

  useEffect(() => {

    let active = true

    async function loadRoadmapTasks() {

      setRoadmapLoading(true)
      setRoadmapError('')

      try {

        const result = await getRoadmapTasks(token)

        if (!Array.isArray(result)) {
          throw new Error(
            'Unexpected Roadmap response from backend.'
          )
        }

        if (active) {

          setDatabaseRoadmap(
            result.map(formatRoadmapTask)
          )

        }

      } catch (error) {

        if (active) {

          setRoadmapError(error.message)

          notify(
            'Unable to load Roadmap statistics.',
            'error'
          )

        }

      } finally {

        if (active) {
          setRoadmapLoading(false)
        }

      }
    }

    loadRoadmapTasks()

    return () => {
      active = false
    }

  }, [token, roadmapRefresh, notify])


  // ==========================================
  // LOCAL STORAGE MANAGEMENT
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


  // Automatically dismiss notifications
  useEffect(() => {

    if (!feedback) return undefined

    const timer = window.setTimeout(() => {

      setFeedback(null)

    }, 3500)

    return () => window.clearTimeout(timer)

  }, [feedback])


  // Keyboard shortcut for search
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


  // Update local student data
  const updateData = (key, value) => {

    setData((current) => ({

      ...current,

      [key]:
        typeof value === 'function'
          ? value(current[key])
          : value,

    }))

  }


  // Record student activity
  const recordActivity = (type, label) => {

    const entry = createActivityEntry(
      type,
      label
    )

    updateData('activityLog', (items) =>

      [entry, ...items].slice(0, 2000)

    )

  }


  // ==========================================
  // DASHBOARD STATISTICS
  // ==========================================

  // Calculate active applications
  const activeApplications = data.applications.filter(

    (application) =>

      ['Applied', 'Assessment', 'Interview'].includes(
        application.status
      )

  ).length


  // Calculate completed roadmap tasks
  const completedRoadmapTasks =
    databaseRoadmap.filter(
      (task) => task.done
    ).length


  // Calculate roadmap percentage
  const roadmapProgress = databaseRoadmap.length

    ? Math.round(
        completedRoadmapTasks /
        databaseRoadmap.length * 100
      )

    : 0


  // Combine database records with existing local data
  const dashboardData = {

    ...data,

    problems: databaseProblems,

    skills: databaseSkills,

    roadmap: {

      ...data.roadmap,

      milestones: databaseRoadmap,

    },

  }


  // Shared properties for all pages
  const sharedProps = {

    data,

    updateData,

    recordActivity,

    notify,

    search,

    onNavigate: setPage,

    token,

    refreshDsaProblems,

    refreshSkills,

    refreshRoadmap,

  }


  // Dashboard-specific properties
  const dashboardProps = {

    ...sharedProps,

    data: dashboardData,

    dsaLoading,

    dsaError,

    skillsLoading,

    skillsError,

    roadmapLoading,

    roadmapError,

  }


  // ==========================================
  // DASHBOARD CONTENT
  // ==========================================

  const dashboardContent = (

    <>

      {dsaLoading || skillsLoading ? (

        <div
          style={{
            padding: '24px',
            fontSize: '14px',
          }}
        >

          Loading your placement statistics...

        </div>

      ) : dsaError || skillsError ? (

        <div
          className="panel"
          style={{
            padding: '24px',
          }}
        >

          {dsaError && (

            <p style={{ color: '#dc2626' }}>
              Unable to retrieve DSA statistics:
              {' '}{dsaError}
            </p>

          )}

          {skillsError && (

            <p style={{ color: '#dc2626' }}>
              Unable to retrieve Skills statistics:
              {' '}{skillsError}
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

            }}

            style={{
              marginTop: '10px',
              padding: '10px 18px',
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

      )}


      {/* Learning Roadmap Dashboard Card */}

      <section
        className="panel"
        style={{
          marginTop: '20px',
          padding: '24px',
        }}
      >

        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '12px',
            flexWrap: 'wrap',
            marginBottom: '18px',
          }}
        >

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
            }}
          >

            <Target
              size={22}
              color="#7955cc"
            />

            <h2
              style={{
                fontSize: '18px',
                margin: 0,
              }}
            >
              Learning Roadmap
            </h2>

          </div>

          <button

            type="button"

            className="text-button"

            onClick={() =>
              setPage('Learning Roadmap')
            }

          >
            View roadmap →
          </button>

        </div>


        {roadmapLoading ? (

          <p>Loading roadmap progress...</p>

        ) : roadmapError ? (

          <>

            <p style={{ color: '#dc2626' }}>
              {roadmapError}
            </p>

            <button
              type="button"
              className="text-button"
              onClick={refreshRoadmap}
            >
              Try again
            </button>

          </>

        ) : (

          <>

            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                marginBottom: '12px',
                gap: '12px',
              }}
            >

              <span>

                {completedRoadmapTasks} of{' '}
                {databaseRoadmap.length} tasks completed

              </span>

              <strong
                style={{
                  color: '#7955cc',
                  fontSize: '20px',
                }}
              >

                {roadmapProgress}%

              </strong>

            </div>


            <ProgressBar
              value={roadmapProgress}
            />


            <p
              style={{
                marginTop: '14px',
                fontSize: '13px',
                opacity: 0.8,
              }}
            >

              {databaseRoadmap.length === 0

                ? 'Add your first weekly learning goal.'

                : roadmapProgress === 100

                  ? 'All learning goals completed!'

                  : `${
                      databaseRoadmap.length -
                      completedRoadmapTasks
                    } learning tasks remaining.`}

            </p>

          </>

        )}

      </section>

    </>

  )


  // ==========================================
  // PAGE NAVIGATION
  // ==========================================

  const pages = {

    Dashboard: dashboardContent,

    'DSA Tracker': (
      <DsaPage {...sharedProps} />
    ),

    Skills: (
      <SkillsPage {...sharedProps} />
    ),

    'Learning Roadmap': (
      <RoadmapPage {...sharedProps} />
    ),

    Applications: (
      <ApplicationsPage {...sharedProps} />
    ),

    'Mock Interviews': (
      <InterviewsPage {...sharedProps} />
    ),

    'Resume & Portfolio': (
      <ResumePage {...sharedProps} />
    ),

    Settings: (
      <SettingsPage {...sharedProps} />
    ),

  }


  // ==========================================
  // APPLICATION USER INTERFACE
  // ==========================================

  return (

    <div
      className={`app-shell theme-${(
        data.profile.theme || 'Light'
      ).toLowerCase()}`}
    >

      {/* Sidebar */}

      <Sidebar

        page={page}

        profile={data.profile}

        applicationsCount={activeApplications}

        onNavigate={setPage}

        open={sidebarOpen}

        onClose={() => setSidebarOpen(false)}

      />


      <div className="main-area">

        {/* Topbar */}

        <Topbar

          page={page}

          search={search}

          onSearch={setSearch}

          onMenu={() => setSidebarOpen(true)}

          profile={data.profile}

          onNavigate={setPage}

        />


        {/* Logout button */}

        <div
          style={{
            display: 'flex',
            justifyContent: 'flex-end',
            padding: '12px 24px',
          }}
        >

          <button

            type="button"

            onClick={onLogout}

            style={{
              background: '#6c4fc8',
              color: 'white',
              border: 'none',
              borderRadius: '8px',
              padding: '10px 20px',
              cursor: 'pointer',
            }}

          >

            Logout

          </button>

        </div>


        {/* Main page content */}

        <main
          className="page-content"
          key={page}
        >

          {pages[page] || dashboardContent}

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


      {/* Toast notifications */}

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