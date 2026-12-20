import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity, ArrowDownRight, ArrowUpRight, Award, BriefcaseBusiness, Check,
  CheckCircle2, ChevronRight, Circle, Clock3, Code2, ExternalLink, FileText,
  Flame, GraduationCap, Link2, MoreHorizontal, Plus, Search, Sparkles, Target,
  Trash2, TrendingUp, Users, Zap,
} from 'lucide-react'

import {
  Button, EmptyState, FilterSelect, FormDialog, PageHeading, PanelHeading,
  ProgressBar, StatCard,
} from './components.jsx'

import {
  getLearningStreak,
  getWeeklyActivity,
  interviewQuestions,
} from './data.js'

import { checkBackendHealth } from './services/api.js'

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

const makeId = () =>
  window.crypto?.randomUUID?.() ||
  `${Date.now()}-${Math.random().toString(16).slice(2)}`

const includesQuery = (item, query) =>
  Object.values(item).some((value) =>
    String(value ?? '').toLowerCase().includes(query.toLowerCase())
  )

const removeConfirmed = (message) => window.confirm(message)

const dsaFormFields = [
  { name: 'title', label: 'Problem title', required: true, placeholder: 'e.g. Merge Intervals' },
  { name: 'topic', label: 'Topic', type: 'select', options: ['Arrays', 'Strings', 'Linked List', 'Trees', 'Graphs', 'Dynamic Programming', 'Stacks & Queues', 'Other'] },
  { name: 'difficulty', label: 'Difficulty', type: 'select', options: ['Easy', 'Medium', 'Hard'] },
  { name: 'status', label: 'Status', type: 'select', options: ['Solved', 'Attempted', 'Revision'] },
  { name: 'link', label: 'Problem link', placeholder: 'https://...' },
  { name: 'notes', label: 'Notes', type: 'textarea', placeholder: 'Add a quick note or key insight' },
]

function SearchBox({ value, onChange, placeholder = 'Search...' }) {
  return (
    <label className="table-search">
      <Search size={16} />
      <input
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
      />
      <span>/</span>
    </label>
  )
}

function StatusBadge({ children }) {
  return (
    <span className={`status-badge status-${children.toLowerCase().replaceAll(' ', '-')}`}>
      {children}
    </span>
  )
}


// ==================================================
// DASHBOARD PAGE
// ==================================================

export function DashboardPage({
  data, updateData, recordActivity, notify, search, onNavigate
}) {
  const [dialogOpen, setDialogOpen] = useState(false)
  const [taskSearch, setTaskSearch] = useState('')
  const [activityPeriod, setActivityPeriod] = useState('current')
  const [showAllActivity, setShowAllActivity] = useState(false)
  const [backendStatus, setBackendStatus] = useState({
    state: 'checking',
    message: '',
  })
  const [healthCheckAttempt, setHealthCheckAttempt] = useState(0)

  const solved = data.problems.filter(
    (problem) => problem.status === 'Solved'
  ).length

  const doneTasks = data.tasks.filter((task) => task.done).length
  const currentWeekActivity = getWeeklyActivity(data.activityLog)
  const previousWeekActivity = getWeeklyActivity(data.activityLog, 7)

  const activity = activityPeriod === 'current'
    ? currentWeekActivity
    : previousWeekActivity

  const sessionsThisPeriod = activity.reduce(
    (total, day) => total + day.sessions, 0
  )

  const solvedThisWeek = currentWeekActivity.reduce(
    (total, day) => total + day.problems, 0
  )

  const solvedPreviousWeek = previousWeekActivity.reduce(
    (total, day) => total + day.problems, 0
  )

  const solvedDelta = solvedThisWeek - solvedPreviousWeek

  const activeApplications = data.applications.filter(
    (application) =>
      ['Applied', 'Assessment', 'Interview'].includes(application.status)
  ).length

  const streak = getLearningStreak(data.activityLog)

  const filteredTasks = data.tasks.filter(
    (task) => includesQuery(task, taskSearch || search)
  )

  const recent = [...data.activityLog]
    .sort((left, right) => new Date(right.timestamp) - new Date(left.timestamp))
    .slice(0, showAllActivity ? 20 : 4)

  const activityLabels = {
    'problem-solved': { icon: Code2, detail: 'DSA practice', color: 'purple' },
    'task-completed': { icon: CheckCircle2, detail: 'Preparation task', color: 'green' },
    'skill-updated': { icon: Zap, detail: 'Skill progress', color: 'blue' },
    'milestone-completed': { icon: Target, detail: 'Roadmap milestone', color: 'purple' },
    'interview-question-completed': { icon: BriefcaseBusiness, detail: 'Mock interview', color: 'green' },
    'application-submitted': { icon: BriefcaseBusiness, detail: 'Application submitted', color: 'blue' },
    'application-updated': { icon: BriefcaseBusiness, detail: 'Application status', color: 'blue' },
    'portfolio-updated': { icon: FileText, detail: 'Portfolio update', color: 'purple' },
  }

  useEffect(() => {
    let active = true

    checkBackendHealth()
      .then((health) => {
        if (active) {
          setBackendStatus({
            state: 'connected',
            message: health.message,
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

    return () => { active = false }
  }, [healthCheckAttempt])

  function activityDate(entry) {
    const date = new Date(`${entry.date}T12:00:00`)

    const daysAgo = Math.round(
      (new Date().setHours(12, 0, 0, 0) - date.getTime()) / 86400000
    )

    if (daysAgo <= 0) return 'Today'
    if (daysAgo === 1) return 'Yesterday'

    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
    })
  }

  function addTask(values) {
    updateData('tasks', (items) => [
      ...items,
      {
        id: makeId(),
        title: values.title.trim(),
        due: 'Today',
        done: false,
      },
    ])

    setDialogOpen(false)
    notify("Task added to today's plan.")
  }

  function toggleTask(id) {
    const task = data.tasks.find((item) => item.id === id)

    if (!task) return

    const done = !task.done

    updateData('tasks', (items) =>
      items.map((item) =>
        item.id === id
          ? {
              ...item,
              done,
              completedAt: done ? new Date().toISOString() : null,
            }
          : item
      )
    )

    if (done) {
      recordActivity('task-completed', `Completed ${task.title}`)
      notify('Task completed.')
    } else {
      notify('Task marked as incomplete.')
    }
  }

  function deleteTask(id) {
    if (removeConfirmed('Delete this task?')) {
      updateData('tasks', (items) =>
        items.filter((task) => task.id !== id)
      )
      notify('Task deleted.')
    }
  }

  function retryBackendCheck() {
    setBackendStatus({ state: 'checking', message: '' })
    setHealthCheckAttempt((attempt) => attempt + 1)
  }

  return (
    <>
      <section className="welcome-banner">
        <div className="welcome-copy">
          <div className="welcome-kicker">
            <span className="live-dot" />
            YOUR PLACEMENT JOURNEY
          </div>

          <h1>
            Welcome back, {data.profile.name.split(' ')[0]} <span>✦</span>
          </h1>

          <p>Track your preparation and stay placement-ready.</p>

          <div className="target-role">
            <Target size={15} />
            <span>Target role</span>
            <strong>{data.profile.targetRole}</strong>
            <button onClick={() => onNavigate('Settings')}>Edit</button>
          </div>

          <div
            className={`backend-connection backend-connection-${backendStatus.state}`}
            role="status"
            aria-live="polite"
          >
            <span className="backend-connection-indicator">
              <span className="backend-connection-dot" />

              {backendStatus.state === 'checking'
                ? 'Checking backend...'
                : backendStatus.state === 'connected'
                ? 'Backend connected'
                : 'Backend unavailable'}
            </span>

            {backendStatus.state === 'error' && (
              <span className="backend-connection-error" title={backendStatus.message}>
                {backendStatus.message}
              </span>
            )}

            <button
              type="button"
              className="backend-connection-retry"
              onClick={retryBackendCheck}
              disabled={backendStatus.state === 'checking'}
            >
              {backendStatus.state === 'checking' ? 'Checking' : 'Check again'}
            </button>
          </div>
        </div>

        <div className="welcome-art" aria-hidden="true">
          <div className="orbit orbit-one" />
          <div className="orbit orbit-two" />
          <div className="welcome-spark"><Sparkles size={31} /></div>
          <div className="art-chip chip-one"><Check size={14} /> Keep going</div>
          <div className="art-chip chip-two"><TrendingUp size={14} /> On track</div>
        </div>
      </section>

      <div className="stats-grid">
        <StatCard icon={Code2} label="DSA problems solved" value={solved} meta="of 450 goal" accent="purple" />

        <StatCard
          icon={Flame}
          label="Current streak"
          value={`${streak} ${streak === 1 ? 'day' : 'days'}`}
          meta="Based on learning activity"
          accent="orange"
        />

        <StatCard
          icon={Zap}
          label="Skills in progress"
          value={data.skills.filter((skill) => skill.status === 'Learning').length}
          meta={`${data.skills.filter((skill) => skill.status === 'Completed').length} completed`}
          accent="blue"
        />

        <StatCard
          icon={BriefcaseBusiness}
          label="Applications submitted"
          value={data.applications.length}
          meta={`${activeApplications} active`}
          accent="green"
        />
      </div>

      <div className="dashboard-grid">
        <section className="panel chart-panel">
          <PanelHeading
            title="DSA progress"
            subtitle="Your solved problems over the last 7 days"
            action={
              <button className="text-button" onClick={() => onNavigate('DSA Tracker')}>
                View tracker <ArrowUpRight size={14} />
              </button>
            }
          />

          <div className="chart-summary">
            <strong>{solved}</strong>
            <span>problems solved</span>
            <span className="chart-trend">
              {solvedDelta < 0 ? <ArrowDownRight size={14} /> : <ArrowUpRight size={14} />}
              {solvedDelta > 0 ? '+' : ''}{solvedDelta}
            </span>
            <small>vs. previous week</small>
          </div>

          <div className="chart-area">
            <Suspense fallback={<div className="chart-loading" />}>
              <DsaChart data={currentWeekActivity} />
            </Suspense>
          </div>
        </section>

        <section className="panel activity-panel">
          <PanelHeading
            title="Study activity"
            subtitle="Learning activities logged each day"
            action={
              <button
                className="period-button"
                onClick={() =>
                  setActivityPeriod((period) =>
                    period === 'current' ? 'previous' : 'current'
                  )
                }
              >
                {activityPeriod === 'current' ? 'This week' : 'Last week'}
                <ChevronRight size={14} />
              </button>
            }
          />

          <div className="hours-total">
            <strong>{sessionsThisPeriod}</strong>
            <span>activities</span>
            <div>
              <span className="positive">
                {activityPeriod === 'current' ? 'This week' : 'Last week'}
              </span>
              <small> logged</small>
            </div>
          </div>

          <div className="chart-area bar-chart">
            <Suspense fallback={<div className="chart-loading" />}>
              <StudyChart data={activity} />
            </Suspense>
          </div>
        </section>

        <section className="panel skills-panel">
          <PanelHeading
            title="Technical skills"
            subtitle="Your current proficiency"
            action={
              <button className="text-button" onClick={() => onNavigate('Skills')}>
                All skills <ArrowUpRight size={14} />
              </button>
            }
          />

          <div className="skill-progress-list">
            {data.skills.slice(0, 5).map((skill, index) => (
              <div className="skill-progress-row" key={skill.id}>
                <div className={`skill-mini-icon mini-${index % 4}`}>
                  {skill.name.slice(0, 1)}
                </div>
                <span>{skill.name}</span>
                <ProgressBar value={skill.level} color={index === 1 ? 'blue' : 'purple'} size="small" />
                <strong>{skill.level}%</strong>
              </div>
            ))}
          </div>
        </section>

        <section className="panel tasks-panel">
          <PanelHeading
            title="Today's tasks"
            subtitle={`${doneTasks} of ${data.tasks.length} tasks completed`}
            action={
              <Button variant="small" icon={Plus} onClick={() => setDialogOpen(true)}>
                Add task
              </Button>
            }
          />

          <div className="task-completion">
            <ProgressBar value={data.tasks.length ? doneTasks / data.tasks.length * 100 : 0} />
            <span>
              {data.tasks.length ? Math.round(doneTasks / data.tasks.length * 100) : 0}%
            </span>
          </div>

          {data.tasks.length > 4 && (
            <SearchBox value={taskSearch} onChange={setTaskSearch} placeholder="Find a task..." />
          )}

          <div className="task-list">
            {filteredTasks.slice(0, 5).map((task) => (
              <div className={`task-row ${task.done ? 'task-done' : ''}`} key={task.id}>
                <button
                  className="task-check"
                  aria-label={task.done ? 'Mark task incomplete' : 'Complete task'}
                  onClick={() => toggleTask(task.id)}
                >
                  {task.done && <Check size={12} />}
                </button>

                <span>{task.title}</span>
                <small>{task.due}</small>

                <button className="task-delete" onClick={() => deleteTask(task.id)}>
                  <Trash2 size={14} />
                </button>
              </div>
            ))}

            {filteredTasks.length === 0 && (
              <p className="inline-empty">No tasks match your search.</p>
            )}
          </div>
        </section>

        <section className="panel recent-panel">
          <PanelHeading
            title="Recent activity"
            subtitle="A little progress adds up"
            action={
              <button
                className="icon-button subtle-icon"
                aria-label={showAllActivity ? 'Show less activity' : 'Show more activity'}
                aria-expanded={showAllActivity}
                onClick={() => setShowAllActivity((visible) => !visible)}
              >
                <MoreHorizontal size={19} />
              </button>
            }
          />

          <div className="activity-feed">
            {recent.map((entry) => {
              const item = activityLabels[entry.type] || {
                icon: Activity,
                detail: 'Preparation activity',
                color: 'purple',
              }

              return (
                <div className="feed-item" key={entry.id}>
                  <div className={`feed-icon feed-${item.color}`}>
                    <item.icon size={16} />
                  </div>

                  <div className="feed-copy">
                    <strong>{entry.label}</strong>
                    <span>{item.detail}</span>
                  </div>

                  <small>{activityDate(entry)}</small>
                </div>
              )
            })}

            {recent.length === 0 && (
              <p className="inline-empty">No activity yet. Complete a task or practice question to get started.</p>
            )}
          </div>
        </section>

        <section className="focus-card">
          <div className="focus-icon"><Target size={20} /></div>
          <div>
            <span>YOUR WEEKLY FOCUS</span>
            <strong>Build consistency, one day at a time.</strong>
            <p>
              You're {Math.round(doneTasks / Math.max(data.tasks.length, 1) * 100)}%
              through today's plan. Keep it up!
            </p>
          </div>

          <button onClick={() => onNavigate('Learning Roadmap')} aria-label="Open roadmap">
            <ArrowUpRight size={17} />
          </button>
        </section>
      </div>

      {dialogOpen && (
        <FormDialog
          title="Add a task"
          fields={[
            {
              name: 'title',
              label: 'Task name',
              required: true,
              placeholder: 'What do you want to work on?',
            },
          ]}
          onSave={addTask}
          onClose={() => setDialogOpen(false)}
          saveLabel="Add task"
        />
      )}
    </>
  )
}


// ==================================================
// DSA TRACKER PAGE
// ==================================================

export function DsaPage({
  data, updateData, recordActivity, notify, search
}) {
  const [dialog, setDialog] = useState(null)
  const [localSearch, setLocalSearch] = useState('')
  const [topic, setTopic] = useState('All topics')
  const [difficulty, setDifficulty] = useState('All difficulties')
  const [status, setStatus] = useState('All statuses')

  const query = localSearch || search

  const problems = useMemo(() =>
    data.problems.filter((problem) =>
      (!query || includesQuery(problem, query)) &&
      (topic === 'All topics' || problem.topic === topic) &&
      (difficulty === 'All difficulties' || problem.difficulty === difficulty) &&
      (status === 'All statuses' || problem.status === status)
    ),
    [data.problems, query, topic, difficulty, status]
  )

  const solved = data.problems.filter(
    (problem) => problem.status === 'Solved'
  ).length

  function saveProblem(values) {
    const item = {
      ...values,
      id: dialog?.item?.id || makeId(),
      title: values.title.trim(),
    }

    updateData('problems', (items) =>
      dialog?.item
        ? items.map((problem) => problem.id === item.id ? item : problem)
        : [item, ...items]
    )

    if (item.status === 'Solved' && dialog?.item?.status !== 'Solved') {
      recordActivity('problem-solved', `Solved ${item.title}`)
    }

    setDialog(null)
    notify(dialog?.item ? 'Problem updated.' : 'Problem added.')
  }

  function deleteProblem(id) {
    if (removeConfirmed('Delete this problem from your tracker?')) {
      updateData('problems', (items) =>
        items.filter((problem) => problem.id !== id)
      )
      notify('Problem deleted.')
    }
  }

  const topics = [
    'All topics',
    ...new Set(data.problems.map((problem) => problem.topic)),
  ]

  return (
    <>
      <PageHeading
        eyebrow="PRACTICE & PROGRESS"
        title="DSA Tracker"
        description="Keep your problem-solving journey organized and on track."
        action={
          <Button icon={Plus} onClick={() => setDialog({})}>
            Add problem
          </Button>
        }
      />

      <div className="metric-strip">
        <div>
          <Code2 size={17} />
          <span>Total solved</span>
          <strong>{solved}</strong>
        </div>

        <div>
          <Clock3 size={17} />
          <span>In revision</span>
          <strong>
            {data.problems.filter((problem) => problem.status === 'Revision').length}
          </strong>
        </div>

        <div>
          <Target size={17} />
          <span>Monthly goal</span>
          <strong>{Math.min(100, Math.round(solved / 30 * 100))}%</strong>
        </div>

        <div className="metric-progress">
          <span>30 problem monthly goal</span>
          <ProgressBar value={Math.min(100, solved / 30 * 100)} />
        </div>
      </div>

      <section className="panel data-panel">
        <div className="table-toolbar">
          <div>
            <h2>Problem library</h2>
            <p>{problems.length} problems tracked</p>
          </div>

          <div className="toolbar-filters">
            <SearchBox value={localSearch} onChange={setLocalSearch} placeholder="Search problems..." />

            <FilterSelect
              label="Topic"
              value={topic}
              onChange={setTopic}
              options={topics.map((item) => ({ value: item, label: item }))}
            />

            <FilterSelect
              label="Difficulty"
              value={difficulty}
              onChange={setDifficulty}
              options={['All difficulties', 'Easy', 'Medium', 'Hard'].map(
                (item) => ({ value: item, label: item })
              )}
            />

            <FilterSelect
              label="Status"
              value={status}
              onChange={setStatus}
              options={['All statuses', 'Solved', 'Attempted', 'Revision'].map(
                (item) => ({ value: item, label: item })
              )}
            />
          </div>
        </div>

        {problems.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>PROBLEM</th>
                  <th>TOPIC</th>
                  <th>DIFFICULTY</th>
                  <th>STATUS</th>
                  <th>NOTES</th>
                  <th />
                </tr>
              </thead>

              <tbody>
                {problems.map((problem) => (
                  <tr key={problem.id}>
                    <td>
                      <div className="problem-title">
                        {problem.link ? (
                          <a href={problem.link} target="_blank" rel="noreferrer">
                            {problem.title}<ExternalLink size={12} />
                          </a>
                        ) : problem.title}
                      </div>
                    </td>

                    <td><span className="topic-chip">{problem.topic}</span></td>

                    <td>
                      <span className={`difficulty difficulty-${problem.difficulty.toLowerCase()}`}>
                        <i />{problem.difficulty}
                      </span>
                    </td>

                    <td><StatusBadge>{problem.status}</StatusBadge></td>
                    <td className="notes-cell">{problem.notes || '—'}</td>

                    <td>
                      <div className="row-actions">
                        <button title="Edit problem" onClick={() => setDialog({ item: problem })}>
                          Edit
                        </button>

                        <button className="delete-action" title="Delete problem" onClick={() => deleteProblem(problem.id)}>
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={Code2}
            title="No problems found"
            message="Try adjusting your filters or add a new problem to get started."
            action={<Button icon={Plus} onClick={() => setDialog({})}>Add problem</Button>}
          />
        )}
      </section>

      {dialog && (
        <FormDialog
          title={dialog.item ? 'Edit problem' : 'Add a problem'}
          fields={dsaFormFields}
          initial={dialog.item}
          onSave={saveProblem}
          onClose={() => setDialog(null)}
        />
      )}
    </>
  )
}


// ==================================================
// SKILLS PAGE
// ==================================================

export function SkillsPage({
  data, updateData, recordActivity, notify, search
}) {
  const [dialog, setDialog] = useState(null)

  const skills = data.skills.filter(
    (skill) => !search || includesQuery(skill, search)
  )

  const completed = data.skills.filter(
    (skill) => skill.status === 'Completed'
  ).length

  function saveSkill(values) {
    const item = {
      id: dialog?.item?.id || makeId(),
      name: values.name.trim(),
      level: Number(values.level),
      status: values.status,
    }

    updateData('skills', (items) =>
      dialog?.item
        ? items.map((skill) => skill.id === item.id ? item : skill)
        : [...items, item]
    )

    recordActivity('skill-updated', `Updated ${item.name} proficiency`)
    setDialog(null)
    notify(dialog?.item ? 'Skill updated.' : 'Skill added.')
  }

  function deleteSkill(id) {
    const skill = data.skills.find((item) => item.id === id)

    if (skill && removeConfirmed(`Remove ${skill.name} from your skills?`)) {
      updateData('skills', (items) => items.filter((item) => item.id !== id))
      notify('Skill removed.')
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="YOUR GROWTH"
        title="Technical skills"
        description="Build a well-rounded profile by tracking the skills that matter."
        action={<Button icon={Plus} onClick={() => setDialog({})}>Add skill</Button>}
      />

      <div className="skills-overview">
        <div className="skills-overview-icon"><Award size={21} /></div>

        <div>
          <strong>{data.skills.length} skills on your profile</strong>
          <span>{completed} completed · {data.skills.length - completed} currently in progress</span>
        </div>

        <div className="overview-right">
          <strong>
            {data.skills.length
              ? Math.round(data.skills.reduce((sum, skill) => sum + Number(skill.level), 0) / data.skills.length)
              : 0}%
          </strong>
          <span>average proficiency</span>
        </div>
      </div>

      {skills.length ? (
        <div className="skills-grid">
          {skills.map((skill, index) => (
            <article className="panel skill-card" key={skill.id}>
              <div className="skill-card-top">
                <div className={`skill-large-icon mini-${index % 4}`}>
                  {skill.name.slice(0, 1)}
                </div>

                <div className="skill-actions">
                  <button className="icon-button subtle-icon" onClick={() => setDialog({ item: skill })}>
                    <MoreHorizontal size={19} />
                  </button>

                  <button className="icon-button delete-action" onClick={() => deleteSkill(skill.id)}>
                    <Trash2 size={15} />
                  </button>
                </div>
              </div>

              <div className="skill-name-line">
                <h2>{skill.name}</h2>
                <StatusBadge>{skill.status}</StatusBadge>
              </div>

              <div className="skill-level">
                <span>Proficiency</span>
                <strong>{skill.level}%</strong>
              </div>

              <ProgressBar value={skill.level} color={index % 3 === 1 ? 'blue' : 'purple'} />

              <div className="skill-card-footer">
                <span>
                  {skill.level >= 80 ? 'Looking strong' : skill.level >= 60 ? 'Making progress' : 'Keep practicing'}
                </span>

                <button onClick={() => setDialog({ item: skill })}>
                  Update <ArrowUpRight size={13} />
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={Zap}
          title="No skills yet"
          message="Add the skills you are currently learning or have completed."
          action={<Button icon={Plus} onClick={() => setDialog({})}>Add skill</Button>}
        />
      )}

      {dialog && (
        <FormDialog
          title={dialog.item ? `Update ${dialog.item.name}` : 'Add a skill'}
          fields={[
            { name: 'name', label: 'Skill name', required: true, placeholder: 'e.g. TypeScript' },
            { name: 'level', label: 'Proficiency (0–100)', type: 'number', required: true, min: 0, max: 100, defaultValue: 25 },
            { name: 'status', label: 'Learning status', type: 'select', options: ['Learning', 'Completed'] },
          ]}
          initial={dialog.item}
          onSave={saveSkill}
          onClose={() => setDialog(null)}
        />
      )}
    </>
  )
}


// ==================================================
// LEARNING ROADMAP PAGE
// ==================================================

export function RoadmapPage({
  data, updateData, recordActivity, notify
}) {
  const [editing, setEditing] = useState(false)
  const [goalDialogOpen, setGoalDialogOpen] = useState(false)

  const roadmap = data.roadmap
  const complete = roadmap.milestones.filter((milestone) => milestone.done).length

  const progress = roadmap.milestones.length
    ? Math.round(complete / roadmap.milestones.length * 100)
    : 0

  const roles = [
    'Frontend Developer',
    'Backend Developer',
    'Full Stack Developer',
    'Software Engineer',
    'Data Analyst',
  ]

  function toggleMilestone(id) {
    const milestone = roadmap.milestones.find((item) => item.id === id)

    if (!milestone) return

    const done = !milestone.done

    updateData('roadmap', (current) => ({
      ...current,
      milestones: current.milestones.map(
        (item) => item.id === id ? { ...item, done } : item
      ),
    }))

    if (done) {
      recordActivity('milestone-completed', `Completed ${milestone.title}`)
      notify('Weekly goal completed.')
    } else {
      notify('Weekly goal marked as incomplete.')
    }
  }

  function addMilestone(values) {
    const milestone = {
      id: makeId(),
      title: values.title.trim(),
      week: values.week.trim(),
      done: false,
    }

    updateData('roadmap', (current) => ({
      ...current,
      milestones: [...current.milestones, milestone],
    }))

    setGoalDialogOpen(false)
    notify('Weekly goal added.')
  }

  function deleteMilestone(id) {
    const milestone = roadmap.milestones.find((item) => item.id === id)

    if (milestone && removeConfirmed(`Delete "${milestone.title}" from your roadmap?`)) {
      updateData('roadmap', (current) => ({
        ...current,
        milestones: current.milestones.filter((item) => item.id !== id),
      }))
      notify('Weekly goal deleted.')
    }
  }

  function saveRoadmap(values) {
    updateData('roadmap', (current) => ({
      ...current,
      role: values.role,
      level: values.level,
      hours: Number(values.hours),
      duration: Number(values.duration),
    }))

    setEditing(false)
    notify('Roadmap preferences updated.')
  }

  return (
    <>
      <PageHeading
        eyebrow="YOUR PERSONAL PLAN"
        title="Learning roadmap"
        description="A clear path from where you are to where you want to be."
        action={
          <div className="heading-actions">
            <Button icon={Plus} onClick={() => setGoalDialogOpen(true)}>Add weekly goal</Button>
            <Button variant="secondary" icon={Target} onClick={() => setEditing(true)}>Plan settings</Button>
          </div>
        }
      />

      <section className="roadmap-hero">
        <div className="roadmap-title">
          <div className="roadmap-icon"><Target size={21} /></div>
          <div>
            <span>PERSONALIZED ROADMAP FOR</span>
            <h2>{roadmap.role}</h2>
          </div>
        </div>

        <div className="roadmap-progress">
          <div>
            <span>Roadmap progress</span>
            <strong>{progress}%</strong>
          </div>
          <ProgressBar value={progress} />
          <small>{complete} of {roadmap.milestones.length} milestones complete</small>
        </div>

        <div className="roadmap-meta">
          <div><Clock3 size={17} /><span>Daily commitment<strong>{roadmap.hours} hrs / day</strong></span></div>
          <div><GraduationCap size={18} /><span>Current level<strong>{roadmap.level}</strong></span></div>
          <div><Activity size={17} /><span>Target duration<strong>{roadmap.duration} weeks</strong></span></div>
        </div>
      </section>

      <div className="roadmap-section-heading">
        <div>
          <h2>Your weekly milestones</h2>
          <p>Stay consistent, and check off each step as you go.</p>
        </div>
        <span className="roadmap-count">{complete}/{roadmap.milestones.length} done</span>
      </div>

      {roadmap.milestones.length ? (
        <div className="milestone-list">
          {roadmap.milestones.map((milestone, index) => (
            <article className={`milestone-card ${milestone.done ? 'milestone-done' : ''}`} key={milestone.id}>
              <button
                className={`milestone-check ${milestone.done ? 'checked' : ''}`}
                onClick={() => toggleMilestone(milestone.id)}
              >
                {milestone.done && <Check size={14} />}
              </button>

              <div className="milestone-index">{String(index + 1).padStart(2, '0')}</div>

              <div className="milestone-copy">
                <span>{milestone.week}</span>
                <strong>{milestone.title}</strong>
              </div>

              <StatusBadge>
                {milestone.done ? 'Completed' : index === complete ? 'In progress' : 'Upcoming'}
              </StatusBadge>

              <button className="icon-button delete-action" onClick={() => deleteMilestone(milestone.id)}>
                <Trash2 size={15} />
              </button>
            </article>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={Target}
          title="No weekly goals yet"
          message="Add a goal to start building your learning roadmap."
          action={<Button icon={Plus} onClick={() => setGoalDialogOpen(true)}>Add weekly goal</Button>}
        />
      )}

      {goalDialogOpen && (
        <FormDialog
          title="Add a weekly goal"
          fields={[
            { name: 'title', label: 'Goal or task', required: true, placeholder: 'e.g. Build a reusable React component' },
            { name: 'week', label: 'Week', required: true, placeholder: 'e.g. Week 2' },
          ]}
          onSave={addMilestone}
          onClose={() => setGoalDialogOpen(false)}
          saveLabel="Add goal"
        />
      )}

      {editing && (
        <FormDialog
          title="Roadmap preferences"
          fields={[
            { name: 'role', label: 'Target role', type: 'select', options: roles },
            { name: 'level', label: 'Current skill level', type: 'select', options: ['Beginner', 'Intermediate', 'Advanced'] },
            { name: 'hours', label: 'Daily study hours', type: 'number', min: 1, max: 12, required: true },
            { name: 'duration', label: 'Preparation duration (weeks)', type: 'number', min: 1, max: 52, required: true },
          ]}
          initial={roadmap}
          onSave={saveRoadmap}
          onClose={() => setEditing(false)}
        />
      )}
    </>
  )
}


// ==================================================
// APPLICATIONS PAGE
// ==================================================

const applicationFields = [
  { name: 'company', label: 'Company name', required: true },
  { name: 'role', label: 'Job role', required: true },
  { name: 'date', label: 'Application date', type: 'date', required: true },
  { name: 'deadline', label: 'Application deadline', type: 'date' },
  { name: 'status', label: 'Status', type: 'select', options: ['Applied', 'Assessment', 'Interview', 'Selected', 'Rejected'] },
  { name: 'link', label: 'Job description link', placeholder: 'https://...' },
  { name: 'notes', label: 'Notes', type: 'textarea' },
]

export function ApplicationsPage({
  data, updateData, recordActivity, notify, search
}) {
  const [dialog, setDialog] = useState(null)
  const [localSearch, setLocalSearch] = useState('')
  const [status, setStatus] = useState('All statuses')

  const query = localSearch || search

  const filtered = data.applications.filter(
    (application) =>
      (!query || includesQuery(application, query)) &&
      (status === 'All statuses' || application.status === status)
  )

  const statusOptions = [
    'All statuses', 'Applied', 'Assessment', 'Interview', 'Selected', 'Rejected',
  ]

  function saveApplication(values) {
    const item = {
      ...values,
      id: dialog?.item?.id || makeId(),
    }

    updateData('applications', (items) =>
      dialog?.item
        ? items.map((application) => application.id === item.id ? item : application)
        : [item, ...items]
    )

    recordActivity(
      dialog?.item ? 'application-updated' : 'application-submitted',
      dialog?.item
        ? `Updated ${item.company} status to ${item.status}`
        : `Applied to ${item.company}`
    )

    notify(dialog?.item ? 'Application updated.' : 'Application added.')
    setDialog(null)
  }

  function deleteApplication(id) {
    if (removeConfirmed('Delete this application?')) {
      updateData('applications', (items) =>
        items.filter((item) => item.id !== id)
      )
      notify('Application deleted.')
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="OPPORTUNITIES"
        title="Applications"
        description="Keep every opportunity and next step in one place."
        action={<Button icon={Plus} onClick={() => setDialog({})}>Add application</Button>}
      />

      <div className="application-stats">
        {statusOptions.slice(1).map((label, index) => (
          <div className="application-stat" key={label}>
            <span className={`application-stat-dot app-dot-${index}`} />
            {label}
            <strong>
              {data.applications.filter((application) => application.status === label).length}
            </strong>
          </div>
        ))}
      </div>

      <section className="panel data-panel">
        <div className="table-toolbar">
          <div>
            <h2>All applications</h2>
            <p>{filtered.length} opportunities tracked</p>
          </div>

          <div className="toolbar-filters">
            <SearchBox value={localSearch} onChange={setLocalSearch} placeholder="Search companies..." />

            <FilterSelect
              label="Application status"
              value={status}
              onChange={setStatus}
              options={statusOptions.map((item) => ({ value: item, label: item }))}
            />
          </div>
        </div>

        {filtered.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>COMPANY & ROLE</th>
                  <th>DATE APPLIED</th>
                  <th>DEADLINE</th>
                  <th>STATUS</th>
                  <th>NOTES</th>
                  <th />
                </tr>
              </thead>

              <tbody>
                {filtered.map((application) => (
                  <tr key={application.id}>
                    <td>
                      <div className="company-cell">
                        <div className="company-logo">
                          {application.company.slice(0, 1).toUpperCase()}
                        </div>

                        <div>
                          <strong>{application.company}</strong>
                          <span>{application.role}</span>
                        </div>
                      </div>
                    </td>

                    <td>{application.date || '—'}</td>
                    <td>{application.deadline || '—'}</td>
                    <td><StatusBadge>{application.status}</StatusBadge></td>
                    <td className="notes-cell">{application.notes || '—'}</td>

                    <td>
                      <div className="row-actions">
                        <button title="Edit application" onClick={() => setDialog({ item: application })}>
                          Edit
                        </button>

                        <button className="delete-action" title="Delete application" onClick={() => deleteApplication(application.id)}>
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={BriefcaseBusiness}
            title="No applications found"
            message="Add an opportunity or update your filters to see your applications."
            action={<Button icon={Plus} onClick={() => setDialog({})}>Add application</Button>}
          />
        )}
      </section>

      {dialog && (
        <FormDialog
          title={dialog.item ? 'Edit application' : 'Add an application'}
          fields={applicationFields}
          initial={dialog.item}
          onSave={saveApplication}
          onClose={() => setDialog(null)}
        />
      )}
    </>
  )
}


// ==================================================
// MOCK INTERVIEWS PAGE
// ==================================================

export function InterviewsPage({
  data, updateData, recordActivity, notify
}) {
  const [category, setCategory] = useState('DSA')
  const [questionIndex, setQuestionIndex] = useState(0)
  const [revealed, setRevealed] = useState([])

  const categories = Object.keys(interviewQuestions)
  const allQuestions = Object.values(interviewQuestions).flat()
  const completedCount = data.completedQuestions.length
  const questions = interviewQuestions[category] || []
  const currentQuestion = questions[questionIndex]

  function toggleCompleted(id) {
    const alreadyCompleted = data.completedQuestions.includes(id)

    updateData('completedQuestions', (items) =>
      alreadyCompleted
        ? items.filter((item) => item !== id)
        : [...items, id]
    )

    if (alreadyCompleted) {
      notify('Question marked as incomplete.')
    } else {
      recordActivity('interview-question-completed', `Completed ${category} interview question`)
      notify('Interview question completed.')
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="PRACTICE WITH PURPOSE"
        title="Mock interviews"
        description="Build confidence with focused questions across key interview topics."
      />

      <div className="interview-progress">
        <div className="interview-progress-icon"><Users size={20} /></div>

        <div className="interview-progress-copy">
          <strong>{completedCount} of {allQuestions.length} questions completed</strong>
          <span>Your preparation progress</span>
        </div>

        <div className="interview-progress-number">
          {allQuestions.length ? Math.round(completedCount / allQuestions.length * 100) : 0}%
        </div>

        <div className="interview-progress-bar">
          <ProgressBar value={allQuestions.length ? completedCount / allQuestions.length * 100 : 0} />
        </div>
      </div>

      <div className="interview-layout">
        <aside className="panel category-panel">
          <PanelHeading title="Categories" />

          <div className="category-list">
            {categories.map((item) => {
              const count = interviewQuestions[item].filter(
                (question) => data.completedQuestions.includes(question.id)
              ).length

              return (
                <button
                  className={category === item ? 'category-active' : ''}
                  key={item}
                  onClick={() => {
                    setCategory(item)
                    setQuestionIndex(0)
                  }}
                >
                  <span>{item}</span>
                  <small>{count}/{interviewQuestions[item].length}</small>
                </button>
              )
            })}
          </div>
        </aside>

        <div className="question-content">
          <div className="question-heading">
            <div>
              <span>QUESTION SET</span>
              <h2>{category}</h2>
            </div>
            <span>{questions.length} questions</span>
          </div>

          {currentQuestion ? (
            <>
              <article className={`panel question-card ${data.completedQuestions.includes(currentQuestion.id) ? 'question-complete' : ''}`}>
                <div className="question-topline">
                  <span>QUESTION {String(questionIndex + 1).padStart(2, '0')}</span>

                  <button className="question-done" onClick={() => toggleCompleted(currentQuestion.id)}>
                    {data.completedQuestions.includes(currentQuestion.id)
                      ? <CheckCircle2 size={17} />
                      : <Circle size={17} />}

                    <span>
                      {data.completedQuestions.includes(currentQuestion.id) ? 'Completed' : 'Mark complete'}
                    </span>
                  </button>
                </div>

                <h3>{currentQuestion.question}</h3>

                {revealed.includes(currentQuestion.id) && (
                  <div className="answer-box">
                    <strong>Suggested answer</strong>
                    <p>{currentQuestion.answer}</p>
                  </div>
                )}

                <button
                  className="answer-toggle"
                  onClick={() =>
                    setRevealed((items) =>
                      items.includes(currentQuestion.id)
                        ? items.filter((id) => id !== currentQuestion.id)
                        : [...items, currentQuestion.id]
                    )
                  }
                >
                  {revealed.includes(currentQuestion.id) ? 'Hide answer' : 'Reveal answer'}
                  <ChevronRight size={15} className={revealed.includes(currentQuestion.id) ? 'rotated' : ''} />
                </button>
              </article>

              <div className="question-pagination">
                <Button
                  variant="secondary"
                  disabled={questionIndex === 0}
                  onClick={() => setQuestionIndex((index) => index - 1)}
                >
                  <ChevronRight size={15} className="flip-horizontal" /> Previous
                </Button>

                <span>{questionIndex + 1} of {questions.length}</span>

                <Button
                  variant="secondary"
                  disabled={questionIndex === questions.length - 1}
                  onClick={() => setQuestionIndex((index) => index + 1)}
                >
                  Next question <ChevronRight size={15} />
                </Button>
              </div>
            </>
          ) : (
            <EmptyState icon={Users} title="No questions available" message="Select another category." />
          )}
        </div>
      </div>
    </>
  )
}


// ==================================================
// RESUME AND PORTFOLIO PAGE
// ==================================================

export function ResumePage({
  data, updateData, recordActivity, notify, search
}) {
  const [dialog, setDialog] = useState(null)
  const [resumePreviewUrl, setResumePreviewUrl] = useState('')

  const [profileLinks, setProfileLinks] = useState({
    github: data.portfolio.github,
    linkedin: data.portfolio.linkedin,
  })

  const fileInput = useRef(null)
  const portfolio = data.portfolio

  const projects = portfolio.projects.filter(
    (project) => !search || includesQuery(project, search)
  )

  const certifications = portfolio.certifications.filter(
    (cert) => !search || includesQuery(cert, search)
  )

  useEffect(() => () => {
    if (resumePreviewUrl) URL.revokeObjectURL(resumePreviewUrl)
  }, [resumePreviewUrl])

  function savePortfolioItem(values) {
    const key = dialog.type === 'project' ? 'projects' : 'certifications'

    const item = {
      ...values,
      id: dialog.item?.id || makeId(),
    }

    updateData('portfolio', (current) => ({
      ...current,
      [key]: dialog.item
        ? current[key].map((entry) => entry.id === item.id ? item : entry)
        : [...current[key], item],
    }))

    recordActivity(
      'portfolio-updated',
      `${dialog.item ? 'Updated' : 'Added'} ${dialog.type}: ${item.name}`
    )

    notify(
      `${dialog.type === 'project' ? 'Project' : 'Certification'} ${dialog.item ? 'updated' : 'added'}.`
    )

    setDialog(null)
  }

  function deletePortfolioItem(kind, id) {
    if (removeConfirmed(`Delete this ${kind}?`)) {
      const key = kind === 'project' ? 'projects' : 'certifications'

      updateData('portfolio', (current) => ({
        ...current,
        [key]: current[key].filter((item) => item.id !== id),
      }))

      notify(`${kind === 'project' ? 'Project' : 'Certification'} deleted.`)
    }
  }

  function handleFile(event) {
    const file = event.target.files?.[0]

    if (!file) return

    if (!/\.(pdf|doc|docx)$/i.test(file.name)) {
      notify('Choose a PDF, DOC, or DOCX resume file.', 'error')
      event.target.value = ''
      return
    }

    if (file.size > 10 * 1024 * 1024) {
      notify('Resume files must be 10 MB or smaller.', 'error')
      event.target.value = ''
      return
    }

    setResumePreviewUrl(
      file.name.toLowerCase().endsWith('.pdf')
        ? URL.createObjectURL(file)
        : ''
    )

    updateData('portfolio', (current) => ({
      ...current,
      resumeName: file.name,
    }))

    notify(
      file.name.toLowerCase().endsWith('.pdf')
        ? 'PDF resume preview is ready for this session.'
        : 'Resume filename saved. PDF files can be previewed in this session.'
    )
  }

  function saveLinks(event) {
    event.preventDefault()

    const invalidLink = Object.entries(profileLinks).find(([, value]) => {
      if (!value.trim()) return false

      try {
        return !['http:', 'https:'].includes(new URL(value).protocol)
      } catch {
        return true
      }
    })

    if (invalidLink) {
      notify('Enter a valid http:// or https:// profile URL.', 'error')
      return
    }

    updateData('portfolio', (current) => ({
      ...current,
      ...profileLinks,
    }))

    notify('Profile links saved.')
  }

  const fields = dialog?.type === 'project'
    ? [
        { name: 'name', label: 'Project name', required: true },
        { name: 'detail', label: 'Description', type: 'textarea', required: true },
      ]
    : [
        { name: 'name', label: 'Certification name', required: true },
        { name: 'issuer', label: 'Issuing organization', required: true },
      ]

  return (
    <>
      <PageHeading
        eyebrow="YOUR PROFESSIONAL BRAND"
        title="Resume & portfolio"
        description="Bring your experience, projects, and credentials together."
      />

      <div className="resume-grid">
        <section className="panel resume-upload-panel">
          <PanelHeading title="Your resume" subtitle="Keep your latest resume ready to share." />

          <input
            ref={fileInput}
            className="sr-only"
            type="file"
            accept=".pdf,.doc,.docx"
            onChange={handleFile}
          />

          <div className="resume-preview">
            {resumePreviewUrl ? (
              <iframe className="resume-pdf-preview" src={resumePreviewUrl} title="Uploaded resume PDF preview" />
            ) : (
              <div className="resume-paper">
                <div className="paper-head"><span>{data.profile.name}</span><i /></div>
                <div className="paper-line paper-long" />
                <div className="paper-line paper-short" />
                <div className="paper-section-line" />
                <div className="paper-line" />
                <div className="paper-line paper-long" />
                <div className="paper-section-line" />
                <div className="paper-line paper-long" />
                <div className="paper-line paper-short" />
              </div>
            )}

            <div className="preview-label"><FileText size={14} /> Resume preview</div>
          </div>

          <div className="upload-copy">
            <strong>{portfolio.resumeName || 'Your resume is ready for its next review'}</strong>
            <span>Filename saves locally; PDF preview is session-only · 10 MB max</span>
          </div>

          <Button variant="secondary" onClick={() => fileInput.current?.click()}>
            {portfolio.resumeName ? 'Replace resume' : 'Upload resume'}
          </Button>
        </section>

        <section className="panel profile-links-panel">
          <PanelHeading title="Profile links" subtitle="Help recruiters find your work." />

          <form className="profile-link-form" onSubmit={saveLinks}>
            <label className="form-field">
              <span>GitHub profile</span>

              <div className="link-input">
                <Link2 size={16} />
                <input
                  type="url"
                  value={profileLinks.github}
                  onChange={(event) =>
                    setProfileLinks((current) => ({
                      ...current,
                      github: event.target.value,
                    }))
                  }
                  placeholder="https://github.com/username"
                />
              </div>
            </label>

            <label className="form-field">
              <span>LinkedIn profile</span>

              <div className="link-input">
                <Link2 size={16} />
                <input
                  type="url"
                  value={profileLinks.linkedin}
                  onChange={(event) =>
                    setProfileLinks((current) => ({
                      ...current,
                      linkedin: event.target.value,
                    }))
                  }
                  placeholder="https://linkedin.com/in/username"
                />
              </div>
            </label>

            <div className="profile-link-footer">
              <p className="save-hint"><CheckCircle2 size={14} /> Changes are saved on this device</p>
              <Button type="submit" variant="secondary">Save links</Button>
            </div>
          </form>
        </section>
      </div>

      <section className="panel portfolio-section">
        <div className="section-title-row">
          <PanelHeading title="Projects" subtitle="Showcase the work you're proud of." />
          <Button variant="secondary" icon={Plus} onClick={() => setDialog({ type: 'project' })}>
            Add project
          </Button>
        </div>

        {projects.length ? (
          <div className="portfolio-items">
            {projects.map((project) => (
              <article className="portfolio-item" key={project.id}>
                <div className="portfolio-item-icon"><Code2 size={18} /></div>

                <div className="portfolio-item-copy">
                  <strong>{project.name}</strong>
                  <p>{project.detail}</p>
                </div>

                <div className="portfolio-item-actions">
                  <button onClick={() => setDialog({ type: 'project', item: project })}>Edit</button>

                  <button className="delete-action" onClick={() => deletePortfolioItem('project', project.id)}>
                    <Trash2 size={15} />
                  </button>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState icon={Code2} title="No projects added" message="Add your first project to build a stronger portfolio." />
        )}
      </section>

      <section className="panel portfolio-section certification-section">
        <div className="section-title-row">
          <PanelHeading title="Certifications" subtitle="Highlight courses and credentials you've earned." />

          <Button variant="secondary" icon={Plus} onClick={() => setDialog({ type: 'certification' })}>
            Add certification
          </Button>
        </div>

        {certifications.length ? (
          <div className="certification-list">
            {certifications.map((cert) => (
              <article className="certification-item" key={cert.id}>
                <div className="cert-icon"><Award size={18} /></div>

                <div>
                  <strong>{cert.name}</strong>
                  <span>{cert.issuer}</span>
                </div>

                <div className="portfolio-item-actions">
                  <button onClick={() => setDialog({ type: 'certification', item: cert })}>Edit</button>

                  <button className="delete-action" onClick={() => deletePortfolioItem('certification', cert.id)}>
                    <Trash2 size={15} />
                  </button>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState icon={Award} title="No certifications added" message="Your credentials and certificates will appear here." />
        )}
      </section>

      {dialog && (
        <FormDialog
          title={`${dialog.item ? 'Edit' : 'Add'} ${dialog.type}`}
          fields={fields}
          initial={dialog.item}
          onSave={savePortfolioItem}
          onClose={() => setDialog(null)}
        />
      )}
    </>
  )
}


// ==================================================
// SETTINGS PAGE
// ==================================================

export function SettingsPage({
  data, updateData, notify
}) {
  const [profile, setProfile] = useState(data.profile)

  const [preferences, setPreferences] = useState(
    data.preferences ?? {
      weeklyReminders: true,
      applicationUpdates: true,
    }
  )

  const [saved, setSaved] = useState(false)

  const roles = [
    'Frontend Developer',
    'Backend Developer',
    'Full Stack Developer',
    'Software Engineer',
    'Software Developer',
    'Data Analyst',
  ]

  function change(field, value) {
    setProfile((current) => ({
      ...current,
      [field]: value,
    }))

    setSaved(false)
  }

  function changePreference(field, value) {
    setPreferences((current) => ({
      ...current,
      [field]: value,
    }))

    setSaved(false)
  }

  function save(event) {
    event.preventDefault()

    if (!profile.name.trim() || !profile.email.trim()) {
      notify('Name and email are required.', 'error')
      return
    }

    updateData('profile', profile)
    updateData('preferences', preferences)
    setSaved(true)
    notify('Settings saved.')
  }

  return (
    <>
      <PageHeading
        eyebrow="PREFERENCES"
        title="Settings"
        description="Manage your personal information and experience."
      />

      <form className="settings-layout" onSubmit={save}>
        <section className="panel settings-panel">
          <PanelHeading
            title="Personal information"
            subtitle="Profile changes are currently saved on this device."
          />

          <div className="settings-avatar-row">
            <div className="avatar avatar-large">
              {profile.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}
            </div>

            <div>
              <strong>{profile.name}</strong>
              <span>Student profile</span>
            </div>
          </div>

          <div className="settings-fields">
            <label className="form-field">
              <span>Full name *</span>
              <input required value={profile.name} onChange={(event) => change('name', event.target.value)} />
            </label>

            <label className="form-field">
              <span>Email address *</span>
              <input required type="email" value={profile.email} onChange={(event) => change('email', event.target.value)} />
            </label>

            <label className="form-field">
              <span>College / university</span>
              <input value={profile.college} onChange={(event) => change('college', event.target.value)} />
            </label>

            <label className="form-field">
              <span>Graduation year</span>

              <select value={profile.graduationYear} onChange={(event) => change('graduationYear', event.target.value)}>
                {['2025', '2026', '2027', '2028', '2029'].map((year) => (
                  <option key={year}>{year}</option>
                ))}
              </select>
            </label>

            <label className="form-field field-wide">
              <span>Target role</span>

              <select value={profile.targetRole} onChange={(event) => change('targetRole', event.target.value)}>
                {roles.map((role) => (
                  <option key={role}>{role}</option>
                ))}
              </select>
            </label>
          </div>
        </section>

        <section className="panel settings-panel preferences-panel">
          <PanelHeading
            title="Preferences"
            subtitle="Make PlacementPath work for you."
          />

          <div className="preference-row">
            <div>
              <strong>Appearance</strong>
              <span>Choose your preferred theme</span>
            </div>

            <div className="theme-options">
              <button
                type="button"
                className={profile.theme === 'Light' ? 'theme-selected' : ''}
                onClick={() => change('theme', 'Light')}
              >
                Light
              </button>

              <button
                type="button"
                className={profile.theme === 'Dark' ? 'theme-selected' : ''}
                onClick={() => change('theme', 'Dark')}
              >
                Dark
              </button>
            </div>
          </div>

          <div className="preference-row">
            <div>
              <strong>Weekly progress reminders</strong>
              <span>Get a summary of your preparation</span>
            </div>

            <label className="switch">
              <input
                type="checkbox"
                checked={preferences.weeklyReminders}
                onChange={(event) => changePreference('weeklyReminders', event.target.checked)}
              />
              <span />
            </label>
          </div>

          <div className="preference-row">
            <div>
              <strong>Application updates</strong>
              <span>Stay updated on interview milestones</span>
            </div>

            <label className="switch">
              <input
                type="checkbox"
                checked={preferences.applicationUpdates}
                onChange={(event) => changePreference('applicationUpdates', event.target.checked)}
              />
              <span />
            </label>
          </div>

          <div className="privacy-note">
            <CheckCircle2 size={16} />
            <span>Authentication is connected to the backend. Preparation data and preferences are currently saved locally.</span>
          </div>
        </section>

        <div className="settings-actions">
          <span>
            {saved && <><CheckCircle2 size={15} /> Settings saved</>}
          </span>

          <Button type="submit" icon={Check}>
            Save changes
          </Button>
        </div>
      </form>
    </>
  )
}