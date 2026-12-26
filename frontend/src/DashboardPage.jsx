import {
  lazy,
  Suspense,
  useEffect,
  useRef,
  useState,
} from 'react'

import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  BriefcaseBusiness,
  Check,
  CheckCircle2,
  ChevronRight,
  Code2,
  FileText,
  Flame,
  Link2,
  MoreHorizontal,
  Plus,
  Search,
  Sparkles,
  Target,
  Trash2,
  TrendingUp,
  Zap,
} from 'lucide-react'

import {
  Button,
  FormDialog,
  PanelHeading,
  ProgressBar,
  StatCard,
} from './components.jsx'

import {
  getLearningStreak,
  getWeeklyActivity,
  getDailyDsaProgress,
  interviewQuestions,
} from './data.js'

import {
  checkBackendHealth,
  getRoadmapTasks,
  getInterviewProgress,
  getDailyTasks,
  createDailyTask,
  updateDailyTaskStatus,
  deleteDailyTask,
} from './services/api.js'


const DsaChart = lazy(() =>
  import('./charts.jsx').then((module) => ({
    default: module.DsaChart,
  }))
)

const StudyChart = lazy(() =>
  import('./charts.jsx').then((module) => ({
    default: module.StudyChart,
  }))
)


// ==========================================
// HELPER FUNCTIONS
// ==========================================

function getTodayDate() {

  const now = new Date()

  const year = now.getFullYear()

  const month = String(
    now.getMonth() + 1
  ).padStart(2, '0')

  const day = String(
    now.getDate()
  ).padStart(2, '0')

  return `${year}-${month}-${day}`

}


const includesQuery = (item, query) =>
  Object.values(item).some((value) =>
    String(value ?? '')
      .toLowerCase()
      .includes(query.toLowerCase())
  )


// ==========================================
// SEARCH COMPONENT
// ==========================================

function SearchBox({
  value,
  onChange,
  placeholder = 'Search...',
}) {

  return (

    <label className="table-search">

      <Search size={16} />

      <input
        value={value}
        onChange={(event) =>
          onChange(event.target.value)
        }
        placeholder={placeholder}
      />

      <span>/</span>

    </label>

  )

}


// ==========================================
// DASHBOARD PAGE
// ==========================================

export function DashboardPage({
  data,
  recordActivity,
  notify,
  search = '',
  onNavigate,
  token,
}) {

  const [dialogOpen, setDialogOpen] =
    useState(false)

  const [taskSearch, setTaskSearch] =
    useState('')

  const [activityPeriod, setActivityPeriod] =
    useState('current')

  const [showAllActivity, setShowAllActivity] =
    useState(false)


  // ==========================================
  // DAILY TASK DATABASE STATE
  // ==========================================

  const [tasks, setTasks] =
    useState([])

  const [tasksLoading, setTasksLoading] =
    useState(true)

  const [tasksError, setTasksError] =
    useState('')

  const [tasksRetry, setTasksRetry] =
    useState(0)

  const [taskBusy, setTaskBusy] =
    useState(false)

  const [showAllTasks, setShowAllTasks] =
    useState(false)

  const [today, setToday] =
    useState(getTodayDate)

  const taskBusyRef = useRef(false)


  // ==========================================
  // BACKEND CONNECTION STATE
  // ==========================================

  const [backendStatus, setBackendStatus] =
    useState({
      state: 'checking',
      message: '',
    })

  const [healthCheckAttempt, setHealthCheckAttempt] =
    useState(0)


  // ==========================================
  // ROADMAP AND INTERVIEW DATABASE STATE
  // ==========================================

  const [roadmapTasks, setRoadmapTasks] =
    useState([])

  const [interviewProgress, setInterviewProgress] =
    useState([])

  const [progressLoading, setProgressLoading] =
    useState(true)

  const [progressError, setProgressError] =
    useState('')

  const [progressRetry, setProgressRetry] =
    useState(0)


  // ==========================================
  // STUDENT DATA
  // ==========================================

  const problems = data.problems || []

  const skills = data.skills || []

  const applications = data.applications || []

  const activityLog = data.activityLog || []


  // ==========================================
  // DSA STATISTICS
  // ==========================================

  const solved = problems.filter(
    (problem) => problem.status === 'Solved'
  ).length

  const dailyProgress = getDailyDsaProgress(
    activityLog,
    data.preferences?.dailyDsaGoal ??
    data.preferences?.daily_dsa_goal ??
    2
  )


  // ==========================================
  // DAILY TASK STATISTICS
  // ==========================================

  const todaysTasks = tasks.filter(
    (task) => task.due_date === today
  )

  const doneTasks = todaysTasks.filter(
    (task) => task.completed
  ).length

  const taskProgress = todaysTasks.length
    ? Math.round(
        doneTasks / todaysTasks.length * 100
      )
    : 0


  // ==========================================
  // ROADMAP STATISTICS
  // ==========================================

  const completedMilestones = roadmapTasks.filter(
    (task) => task.completed
  ).length

  const roadmapProgress = roadmapTasks.length
    ? Math.round(
        completedMilestones /
        roadmapTasks.length * 100
      )
    : 0


  // ==========================================
  // MOCK INTERVIEW STATISTICS
  // ==========================================

  const allQuestions =
    Object.values(interviewQuestions).flat()

  const completedQuestionIds = new Set(
    interviewProgress.map(
      (item) => String(item.question_id)
    )
  )

  const completedInterviews = allQuestions.filter(
    (question) =>
      completedQuestionIds.has(String(question.id))
  ).length

  const interviewPercentage = allQuestions.length
    ? Math.round(
        completedInterviews /
        allQuestions.length * 100
      )
    : 0


  // ==========================================
  // WEEKLY ACTIVITY
  // ==========================================

  const currentWeekActivity =
    getWeeklyActivity(activityLog)

  const previousWeekActivity =
    getWeeklyActivity(activityLog, 7)

  const activity =
    activityPeriod === 'current'
      ? currentWeekActivity
      : previousWeekActivity

  const sessionsThisPeriod = activity.reduce(
    (total, day) => total + day.sessions,
    0
  )

  const solvedThisWeek =
    currentWeekActivity.reduce(
      (total, day) => total + day.problems,
      0
    )

  const solvedPreviousWeek =
    previousWeekActivity.reduce(
      (total, day) => total + day.problems,
      0
    )

  const solvedDelta =
    solvedThisWeek - solvedPreviousWeek


  // ==========================================
  // APPLICATION STATISTICS
  // ==========================================

  const activeApplications = applications.filter(
    (application) =>
      ['Applied', 'Assessment', 'Interview']
        .includes(application.status)
  ).length


  // ==========================================
  // LEARNING STREAK
  // ==========================================

  const streak = getLearningStreak(activityLog)


  // ==========================================
  // TASK SEARCH
  // ==========================================

  const filteredTasks = todaysTasks.filter(
    (task) =>
      includesQuery(
        task,
        taskSearch || search
      )
  )

  const visibleTasks = showAllTasks
    ? filteredTasks
    : filteredTasks.slice(0, 5)


  // ==========================================
  // RECENT ACTIVITY
  // ==========================================

  const recent = [...activityLog]

    .sort(
      (left, right) =>
        new Date(right.timestamp) -
        new Date(left.timestamp)
    )

    .slice(
      0,
      showAllActivity ? 20 : 4
    )


  const activityLabels = {

    'problem-solved': {
      icon: Code2,
      detail: 'DSA practice',
      color: 'purple',
    },

    'task-completed': {
      icon: CheckCircle2,
      detail: 'Preparation task',
      color: 'green',
    },

    'skill-updated': {
      icon: Zap,
      detail: 'Skill progress',
      color: 'blue',
    },

    'milestone-completed': {
      icon: Target,
      detail: 'Roadmap milestone',
      color: 'purple',
    },

    'interview-question-completed': {
      icon: BriefcaseBusiness,
      detail: 'Mock interview',
      color: 'green',
    },

    'application-submitted': {
      icon: BriefcaseBusiness,
      detail: 'Application submitted',
      color: 'blue',
    },

    'application-updated': {
      icon: BriefcaseBusiness,
      detail: 'Application status',
      color: 'blue',
    },

    'portfolio-updated': {
      icon: FileText,
      detail: 'Portfolio update',
      color: 'purple',
    },

    'coding-profile-synced': {
      icon: Link2,
      detail: 'Coding profile',
      color: 'purple',
    },

    'dsa-revision-completed': {
      icon: CheckCircle2,
      detail: 'Spaced repetition review',
      color: 'green',
    },

    'ai-plan-applied': {
      icon: Sparkles,
      detail: 'AI Assistant plan',
      color: 'purple',
    },

    'resume-analyzed': {
      icon: FileText,
      detail: 'Resume Analyzer',
      color: 'blue',
    },

    'mock-interview-completed': {
      icon: BriefcaseBusiness,
      detail: 'AI Mock Interview',
      color: 'green',
    },

    'job-imported': {
      icon: BriefcaseBusiness,
      detail: 'Opportunity imported',
      color: 'purple',
    },

    'job-tracked': {
      icon: BriefcaseBusiness,
      detail: 'Opportunity tracked',
      color: 'green',
    },

    'readiness-snapshot': {
      icon: TrendingUp,
      detail: 'Readiness snapshot',
      color: 'purple',
    },

    'faculty-task-completed': {
      icon: CheckCircle2,
      detail: 'College task',
      color: 'green',
    },

  }


  // ==========================================
  // CHECK BACKEND HEALTH
  // ==========================================

  useEffect(() => {

    let active = true

    checkBackendHealth()

      .then((health) => {

        if (active) {

          setBackendStatus({
            state: 'connected',
            message: health.message || '',
          })

        }

      })

      .catch((error) => {

        if (active) {

          setBackendStatus({
            state: 'error',
            message: error.message,
          })

        }

      })

    return () => {

      active = false

    }

  }, [healthCheckAttempt])


  // ==========================================
  // UPDATE TODAY'S DATE AUTOMATICALLY
  // ==========================================

  useEffect(() => {

    function refreshDate() {

      setToday(getTodayDate())

    }

    const timer = window.setInterval(
      refreshDate,
      30000
    )

    window.addEventListener(
      'focus',
      refreshDate
    )

    return () => {

      window.clearInterval(timer)

      window.removeEventListener(
        'focus',
        refreshDate
      )

    }

  }, [])


  // ==========================================
  // LOAD DAILY TASKS FROM DATABASE
  // ==========================================

  useEffect(() => {

    let active = true

    async function loadTasks() {

      setTasksLoading(true)
      setTasksError('')

      try {

        const result = await getDailyTasks(
          token,
          today
        )

        if (!Array.isArray(result)) {

          throw new Error(
            'Unexpected daily tasks response.'
          )

        }

        if (active) {

          setTasks(result)

        }

      } catch (error) {

        if (active) {

          setTasksError(
            error.message ||
            'Unable to load daily tasks.'
          )

        }

      } finally {

        if (active) {

          setTasksLoading(false)

        }

      }

    }

    loadTasks()

    return () => {

      active = false

    }

  }, [token, today, tasksRetry])


  // ==========================================
  // LOAD ROADMAP AND INTERVIEW PROGRESS
  // ==========================================

  useEffect(() => {

    let active = true

    async function loadProgress() {

      setProgressLoading(true)
      setProgressError('')

      try {

        const [
          roadmapResult,
          interviewResult,
        ] = await Promise.all([

          getRoadmapTasks(token),

          getInterviewProgress(token),

        ])

        if (
          !Array.isArray(roadmapResult) ||
          !Array.isArray(interviewResult)
        ) {

          throw new Error(
            'Unexpected progress response.'
          )

        }

        if (active) {

          setRoadmapTasks(roadmapResult)

          setInterviewProgress(interviewResult)

        }

      } catch (error) {

        if (active) {

          setProgressError(
            error.message ||
            'Unable to load preparation progress.'
          )

        }

      } finally {

        if (active) {

          setProgressLoading(false)

        }

      }

    }

    loadProgress()

    return () => {

      active = false

    }

  }, [token, progressRetry])


  // ==========================================
  // FORMAT ACTIVITY DATE
  // ==========================================

  function activityDate(entry) {

    const date = new Date(
      `${entry.date}T12:00:00`
    )

    const daysAgo = Math.round(

      (
        new Date().setHours(12, 0, 0, 0) -
        date.getTime()
      ) / 86400000

    )

    if (daysAgo <= 0) return 'Today'

    if (daysAgo === 1) return 'Yesterday'

    return date.toLocaleDateString(
      'en-US',
      {
        month: 'short',
        day: 'numeric',
      }
    )

  }


  // ==========================================
  // DAILY TASK REQUEST HANDLER
  // ==========================================

  async function runTaskAction(action) {

    if (
      taskBusyRef.current ||
      tasksLoading ||
      tasksError
    ) {

      return

    }

    taskBusyRef.current = true

    setTaskBusy(true)

    try {

      await action()

    } catch (error) {

      notify(
        error.message ||
        'Unable to complete task operation.',
        'error'
      )

    } finally {

      taskBusyRef.current = false

      setTaskBusy(false)

      setTasksRetry(
        (attempt) => attempt + 1
      )

    }

  }


  // ==========================================
  // CREATE DAILY TASK
  // ==========================================

  async function addTask(values) {

    const title = values.title?.trim()

    if (!title) {

      notify(
        'Enter a task name.',
        'error'
      )

      return

    }

    if (title.length > 255) {

      notify(
        'Task name must not exceed 255 characters.',
        'error'
      )

      return

    }

    await runTaskAction(async () => {

      const dueDate = getTodayDate()

      const createdTask = await createDailyTask(
        token,
        {
          title,
          due_date: dueDate,
        }
      )

      setToday(dueDate)

      setTasks((items) => [

        createdTask,

        ...items.filter(
          (item) => item.id !== createdTask.id
        ),

      ])

      setDialogOpen(false)

      notify("Task added to today's plan.")

    })

  }


  // ==========================================
  // COMPLETE OR UNCOMPLETE DAILY TASK
  // ==========================================

  async function toggleTask(id) {

    const task = todaysTasks.find(
      (item) => item.id === id
    )

    if (!task) return

    const completed = !task.completed

    await runTaskAction(async () => {

      const updatedTask =
        await updateDailyTaskStatus(
          token,
          id,
          completed
        )

      setTasks((items) =>

        items.map((item) =>

          item.id === id

            ? updatedTask

            : item

        )

      )

      if (updatedTask.completed) {

        recordActivity(
          'task-completed',
          `Completed ${updatedTask.title}`
        )

        notify('Task completed.')

      } else {

        notify('Task marked as incomplete.')

      }

    })

  }


  // ==========================================
  // DELETE DAILY TASK
  // ==========================================

  async function deleteTask(id) {

    if (
      taskBusyRef.current ||
      tasksLoading ||
      tasksError
    ) {

      return

    }

    if (!window.confirm('Delete this task?')) {

      return

    }

    await runTaskAction(async () => {

      await deleteDailyTask(
        token,
        id
      )

      setTasks((items) =>

        items.filter(
          (task) => task.id !== id
        )

      )

      notify('Task deleted.')

    })

  }


  // ==========================================
  // RETRY BACKEND CONNECTION
  // ==========================================

  function retryBackendCheck() {

    setBackendStatus({
      state: 'checking',
      message: '',
    })

    setHealthCheckAttempt(
      (attempt) => attempt + 1
    )

  }


  // ==========================================
  // DASHBOARD INTERFACE
  // ==========================================

  return (

    <>

      {/* WELCOME BANNER */}

      <section className="welcome-banner">

        <div className="welcome-copy">

          <div className="welcome-kicker">

            <span className="live-dot" />

            YOUR PLACEMENT JOURNEY

          </div>

          <h1>

            Welcome back,{' '}

            {data.profile.name?.split(' ')[0] ||
              'Student'}{' '}

            <span>✦</span>

          </h1>

          <p>

            Track your preparation and stay placement-ready.

          </p>

          <div className="target-role">

            <Target size={15} />

            <span>Target role</span>

            <strong>

              {data.profile.targetRole ||
                'Not selected'}

            </strong>

            <button
              onClick={() => onNavigate('Settings')}
            >

              Edit

            </button>

          </div>


          <div

            className={
              `backend-connection backend-connection-${backendStatus.state}`
            }

            role="status"

            aria-live="polite"

          >

            <span className="backend-connection-indicator">

              <span className="backend-connection-dot" />

              {

                backendStatus.state === 'checking'

                  ? 'Checking backend...'

                  : backendStatus.state === 'connected'

                    ? 'Backend connected'

                    : 'Backend unavailable'

              }

            </span>


            {backendStatus.state === 'error' && (

              <span
                className="backend-connection-error"
                title={backendStatus.message}
              >

                {backendStatus.message}

              </span>

            )}


            <button

              type="button"

              className="backend-connection-retry"

              onClick={retryBackendCheck}

              disabled={
                backendStatus.state === 'checking'
              }

            >

              {

                backendStatus.state === 'checking'

                  ? 'Checking'

                  : 'Check again'

              }

            </button>

          </div>

        </div>


        <div
          className="welcome-art"
          aria-hidden="true"
        >

          <div className="orbit orbit-one" />

          <div className="orbit orbit-two" />

          <div className="welcome-spark">

            <Sparkles size={31} />

          </div>

          <div className="art-chip chip-one">

            <Check size={14} />

            Keep going

          </div>

          <div className="art-chip chip-two">

            <TrendingUp size={14} />

            On track

          </div>

        </div>

      </section>


      {/* MAIN STATISTICS */}

      <div className="stats-grid">

        <StatCard

          icon={Code2}

          label="DSA problems solved"

          value={solved}

          meta={
            `${dailyProgress.solved}/${dailyProgress.goal} logged today`
          }

          accent="purple"

        />


        <StatCard

          icon={Flame}

          label="Current streak"

          value={
            `${streak} ${streak === 1 ? 'day' : 'days'}`
          }

          meta="Based on learning activity"

          accent="orange"

        />


        <StatCard

          icon={Zap}

          label="Skills in progress"

          value={
            skills.filter(
              (skill) => skill.status === 'Learning'
            ).length
          }

          meta={
            `${skills.filter(
              (skill) => skill.status === 'Completed'
            ).length} completed`
          }

          accent="blue"

        />


        <StatCard

          icon={BriefcaseBusiness}

          label="Applications submitted"

          value={applications.length}

          meta={`${activeApplications} active`}

          accent="green"

        />

      </div>


      <div className="dashboard-grid">


        {/* DSA PROGRESS CHART */}

        <section className="panel chart-panel">

          <PanelHeading

            title="DSA progress"

            subtitle="Your logged solutions over the last 7 days"

            action={

              <button

                className="text-button"

                onClick={() =>
                  onNavigate('DSA Tracker')
                }

              >

                View tracker

                <ArrowUpRight size={14} />

              </button>

            }

          />


          <div className="chart-summary">

            <strong>{solved}</strong>

            <span>problems solved</span>

            <span className="chart-trend">

              {

                solvedDelta < 0

                  ? <ArrowDownRight size={14} />

                  : <ArrowUpRight size={14} />

              }

              {solvedDelta > 0 ? '+' : ''}

              {solvedDelta}

            </span>

            <small>vs. previous week</small>

          </div>


          <div className="chart-area">

            <Suspense
              fallback={
                <div className="chart-loading" />
              }
            >

              <DsaChart data={currentWeekActivity} />

            </Suspense>

          </div>

        </section>


        {/* STUDY ACTIVITY CHART */}

        <section className="panel activity-panel">

          <PanelHeading

            title="Study activity"

            subtitle="Learning activities logged each day"

            action={

              <button

                className="period-button"

                onClick={() =>

                  setActivityPeriod((period) =>

                    period === 'current'

                      ? 'previous'

                      : 'current'

                  )

                }

              >

                {

                  activityPeriod === 'current'

                    ? 'This week'

                    : 'Last week'

                }

                <ChevronRight size={14} />

              </button>

            }

          />


          <div className="hours-total">

            <strong>{sessionsThisPeriod}</strong>

            <span>activities</span>

            <div>

              <span className="positive">

                {

                  activityPeriod === 'current'

                    ? 'This week'

                    : 'Last week'

                }

              </span>

              <small> logged</small>

            </div>

          </div>


          <div className="chart-area bar-chart">

            <Suspense
              fallback={
                <div className="chart-loading" />
              }
            >

              <StudyChart data={activity} />

            </Suspense>

          </div>

        </section>


        {/* TECHNICAL SKILLS */}

        <section className="panel skills-panel">

          <PanelHeading

            title="Technical skills"

            subtitle="Your current proficiency"

            action={

              <button

                className="text-button"

                onClick={() =>
                  onNavigate('Skills')
                }

              >

                All skills

                <ArrowUpRight size={14} />

              </button>

            }

          />


          <div className="skill-progress-list">

            {skills.slice(0, 5).map(
              (skill, index) => (

                <div
                  className="skill-progress-row"
                  key={skill.id}
                >

                  <div
                    className={`skill-mini-icon mini-${index % 4}`}
                  >

                    {skill.name?.slice(0, 1)}

                  </div>

                  <span>{skill.name}</span>

                  <ProgressBar

                    value={skill.level}

                    color={
                      index === 1
                        ? 'blue'
                        : 'purple'
                    }

                    size="small"

                  />

                  <strong>{skill.level}%</strong>

                </div>

              )
            )}


            {skills.length === 0 && (

              <p className="inline-empty">

                No skills added yet.

              </p>

            )}

          </div>

        </section>


        {/* TODAY'S TASKS */}

        <section className="panel tasks-panel">

          <PanelHeading

            title="Today's tasks"

            subtitle={

              tasksLoading

                ? 'Loading your tasks...'

                : tasksError

                  ? 'Unable to load tasks'

                  : `${doneTasks} of ${todaysTasks.length} tasks completed`

            }

            action={

              <Button

                variant="small"

                icon={Plus}

                disabled={
                  taskBusy ||
                  tasksLoading ||
                  Boolean(tasksError)
                }

                onClick={() => {

                  if (
                    !taskBusyRef.current &&
                    !tasksLoading &&
                    !tasksError
                  ) {

                    setDialogOpen(true)

                  }

                }}

              >

                Add task

              </Button>

            }

          />


          {tasksLoading ? (

            <p className="inline-empty">

              Loading today's tasks...

            </p>

          ) : tasksError ? (

            <div>

              <p className="inline-empty">

                {tasksError}

              </p>

              <button

                className="text-button"

                onClick={() =>

                  setTasksRetry(
                    (attempt) => attempt + 1
                  )

                }

              >

                Try again

              </button>

            </div>

          ) : (

            <>

              <div className="task-completion">

                <ProgressBar value={taskProgress} />

                <span>{taskProgress}%</span>

              </div>


              {todaysTasks.length > 4 && (

                <SearchBox

                  value={taskSearch}

                  onChange={setTaskSearch}

                  placeholder="Find a task..."

                />

              )}


              <div className="task-list">

                {visibleTasks.map((task) => (

                  <div

                    className={
                      `task-row ${task.completed ? 'task-done' : ''}`
                    }

                    key={task.id}

                  >

                    <button

                      className="task-check"

                      aria-label={
                        task.completed
                          ? 'Mark task incomplete'
                          : 'Complete task'
                      }

                      aria-pressed={task.completed}

                      disabled={taskBusy}

                      onClick={() =>
                        toggleTask(task.id)
                      }

                    >

                      {task.completed && (
                        <Check size={12} />
                      )}

                    </button>

                    <span>{task.title}</span>

                    <small>Today</small>

                    <button

                      className="task-delete"

                      aria-label="Delete task"

                      disabled={taskBusy}

                      onClick={() =>
                        deleteTask(task.id)
                      }

                    >

                      <Trash2 size={14} />

                    </button>

                  </div>

                ))}


                {filteredTasks.length === 0 && (

                  <p className="inline-empty">

                    {

                      todaysTasks.length === 0

                        ? 'Add your first preparation task.'

                        : 'No tasks match your search.'

                    }

                  </p>

                )}

              </div>


              {filteredTasks.length > 5 && (

                <button

                  className="text-button"

                  onClick={() =>
                    setShowAllTasks(
                      (current) => !current
                    )
                  }

                >

                  {

                    showAllTasks

                      ? 'Show less'

                      : `View all ${filteredTasks.length} tasks`

                  }

                </button>

              )}

            </>

          )}

        </section>


        {/* PREPARATION PROGRESS */}

        <section className="panel skills-panel">

          <PanelHeading

            title="Preparation progress"

            subtitle="Your placement readiness activities"

          />


          <div className="skill-progress-list">


            {/* DAILY DSA GOAL */}

            <div className="skill-progress-row">

              <div className="skill-mini-icon mini-0">

                <Code2 size={16} />

              </div>

              <span>Daily DSA goal</span>

              <ProgressBar

                value={dailyProgress.progress}

                color="purple"

                size="small"

              />

              <strong>

                {dailyProgress.solved}/{dailyProgress.goal}

              </strong>

            </div>


            {progressLoading ? (

              <p className="inline-empty">

                Loading preparation progress...

              </p>

            ) : progressError ? (

              <div>

                <p className="inline-empty">

                  {progressError}

                </p>

                <button

                  className="text-button"

                  onClick={() =>
                    setProgressRetry(
                      (attempt) => attempt + 1
                    )
                  }

                >

                  Try again

                </button>

              </div>

            ) : (

              <>

                {/* ROADMAP PROGRESS */}

                <div className="skill-progress-row">

                  <div className="skill-mini-icon mini-1">

                    <Target size={16} />

                  </div>

                  <span>Learning roadmap</span>

                  <ProgressBar

                    value={roadmapProgress}

                    color="blue"

                    size="small"

                  />

                  <strong>

                    {roadmapProgress}%

                  </strong>

                </div>


                {/* MOCK INTERVIEW PROGRESS */}

                <div className="skill-progress-row">

                  <div className="skill-mini-icon mini-2">

                    <BriefcaseBusiness size={16} />

                  </div>

                  <span>Mock interviews</span>

                  <ProgressBar

                    value={interviewPercentage}

                    color="purple"

                    size="small"

                  />

                  <strong>

                    {completedInterviews}/{allQuestions.length}

                  </strong>

                </div>

              </>

            )}

          </div>

        </section>


        {/* RECENT ACTIVITY */}

        <section className="panel recent-panel">

          <PanelHeading

            title="Recent activity"

            subtitle="A little progress adds up"

            action={

              <button

                className="icon-button subtle-icon"

                aria-label={
                  showAllActivity
                    ? 'Show less activity'
                    : 'Show more activity'
                }

                aria-expanded={showAllActivity}

                onClick={() =>

                  setShowAllActivity(
                    (visible) => !visible
                  )

                }

              >

                <MoreHorizontal size={19} />

              </button>

            }

          />


          <div className="activity-feed">

            {recent.map((entry) => {

              const item =
                activityLabels[entry.type] || {

                  icon: Activity,

                  detail: 'Preparation activity',

                  color: 'purple',

                }

              return (

                <div
                  className="feed-item"
                  key={entry.id}
                >

                  <div
                    className={`feed-icon feed-${item.color}`}
                  >

                    <item.icon size={16} />

                  </div>

                  <div className="feed-copy">

                    <strong>{entry.label}</strong>

                    <span>{item.detail}</span>

                  </div>

                  <small>

                    {activityDate(entry)}

                  </small>

                </div>

              )

            })}


            {recent.length === 0 && (

              <p className="inline-empty">

                No activity yet. Complete a task or practice
                question to get started.

              </p>

            )}

          </div>

        </section>


        {/* WEEKLY FOCUS */}

        <section className="focus-card">

          <div className="focus-icon">

            <Target size={20} />

          </div>

          <div>

            <span>YOUR WEEKLY FOCUS</span>

            <strong>

              Build consistency, one day at a time.

            </strong>

            <p>

              {

                dailyProgress.completed

                  ? 'You have completed your daily DSA goal!'

                  : `Log ${dailyProgress.remaining} more DSA ${
                      dailyProgress.remaining === 1
                        ? 'problem'
                        : 'problems'
                    } to reach today's goal.`

              }

            </p>

          </div>


          <button

            onClick={() =>
              onNavigate('Learning Roadmap')
            }

            aria-label="Open roadmap"

          >

            <ArrowUpRight size={17} />

          </button>

        </section>

      </div>


      {/* ADD TASK DIALOG */}

      {dialogOpen && (

        <FormDialog

          title="Add a task"

          fields={[

            {

              name: 'title',

              label: 'Task name',

              required: true,

              placeholder:
                'What do you want to work on?',

            },

          ]}

          onSave={addTask}

          onClose={() => {

            if (!taskBusyRef.current) {

              setDialogOpen(false)

            }

          }}

          saveLabel={
            taskBusy
              ? 'Saving...'
              : 'Add task'
          }

        />

      )}

    </>

  )

}


export default DashboardPage