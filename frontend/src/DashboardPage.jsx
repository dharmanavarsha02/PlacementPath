import { useEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  CalendarClock,
  Check,
  CheckCircle2,
  Clock,
  ExternalLink,
  Flame,
  Plus,
  RefreshCw,
  RotateCcw,
  SkipForward,
  SlidersHorizontal,
  Sparkles,
  Target,
  Undo2,
} from 'lucide-react'

import { Button, FormDialog, ProgressBar } from './components.jsx'
import {
  createCustomDailyTask,
  customizeDashboardPlan,
  getDashboardToday,
  performDailyTaskAction,
  regenerateDashboardToday,
} from './services/api.js'
import './DashboardPage.css'

const STUDY_TIME_OPTIONS = [30, 45, 60, 90, 120, 150, 180]

function getGreeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

function formatReadableDate(isoDate) {
  if (!isoDate) return ''
  const parsed = new Date(`${isoDate}T12:00:00`)
  if (Number.isNaN(parsed.getTime())) return isoDate
  return parsed.toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
  })
}

export function DashboardPage({
  token,
  notify,
  search = '',
  onNavigate,
  onOpenOnboarding,
  refreshActivities,
  refreshDsaProblems,
  dashboardRefresh = 0,
}) {
  const [command, setCommand] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadTick, setReloadTick] = useState(0)

  const [busyTaskId, setBusyTaskId] = useState(null)
  const [regenerating, setRegenerating] = useState(false)
  const [showCustomize, setShowCustomize] = useState(false)
  const [savingCustomize, setSavingCustomize] = useState(false)
  const [addDialogOpen, setAddDialogOpen] = useState(false)

  const [customMinutes, setCustomMinutes] = useState(90)
  const [customTracks, setCustomTracks] = useState([])

  const actionBusyRef = useRef(false)

  useEffect(() => {
    let active = true
    async function loadToday() {
      setLoading(true)
      setError('')
      try {
        const result = await getDashboardToday(token)
        if (!active) return
        setCommand(result)
        setCustomMinutes(result.daily_study_minutes || 90)
        setCustomTracks(result.enabled_tracks || [])
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to load today’s preparation plan.')
        }
      } finally {
        if (active) setLoading(false)
      }
    }
    loadToday()
    return () => {
      active = false
    }
  }, [token, reloadTick, dashboardRefresh])

  async function refreshCommandCentre() {
    try {
      const updated = await getDashboardToday(token)
      setCommand(updated)
      setCustomMinutes(updated.daily_study_minutes || 90)
      setCustomTracks(updated.enabled_tracks || [])
    } catch (err) {
      notify?.(err.message || 'Unable to refresh daily plan.', 'error')
    }
  }

  async function handleTaskAction(task, action) {
    if (actionBusyRef.current) return
    actionBusyRef.current = true
    setBusyTaskId(task.id)
    try {
      await performDailyTaskAction(token, task.id, action)
      await refreshCommandCentre()
      if (action === 'complete') {
        notify?.(`Completed "${task.title}". Progress updated.`)
        refreshActivities?.()
        if (task.source_problem_id) {
          refreshDsaProblems?.()
        }
      } else if (action === 'undo') {
        notify?.(`Restored "${task.title}" to pending.`)
      } else if (action === 'reschedule') {
        notify?.(`Rescheduled "${task.title}" to tomorrow.`)
      } else if (action === 'skip') {
        notify?.(`Skipped "${task.title}" for today.`)
      }
    } catch (err) {
      notify?.(err.message || 'Unable to update task.', 'error')
    } finally {
      actionBusyRef.current = false
      setBusyTaskId(null)
    }
  }

  async function handleRegenerate() {
    if (regenerating) return
    setRegenerating(true)
    try {
      const updated = await regenerateDashboardToday(token)
      setCommand(updated)
      notify?.('Today’s preparation plan refreshed.')
    } catch (err) {
      notify?.(err.message || 'Unable to regenerate daily plan.', 'error')
    } finally {
      setRegenerating(false)
    }
  }

  async function handleSaveCustomize(event) {
    event.preventDefault()
    if (customTracks.length === 0) {
      notify?.('Select at least one learning track.', 'error')
      return
    }
    setSavingCustomize(true)
    try {
      const updated = await customizeDashboardPlan(token, {
        daily_study_minutes: Number(customMinutes),
        enabled_tracks: customTracks,
        regenerate_today: true,
      })
      setCommand(updated)
      setShowCustomize(false)
      notify?.('Daily study time and learning tracks updated.')
    } catch (err) {
      notify?.(err.message || 'Unable to save plan preferences.', 'error')
    } finally {
      setSavingCustomize(false)
    }
  }

  async function handleCreateCustomTask(values) {
    try {
      const payload = {
        title: values.title.trim(),
        category: values.category || 'Personal',
        track_slug: 'personal',
        topic: values.topic?.trim() || null,
        estimated_minutes: Number(values.estimated_minutes) || 30,
        platform: values.platform?.trim() || 'Personal Task',
        resource_url: values.link?.trim() || null,
      }
      await createCustomDailyTask(token, payload)
      setAddDialogOpen(false)
      await refreshCommandCentre()
      notify?.('Custom preparation task added to today’s plan.')
    } catch (err) {
      notify?.(err.message || 'Unable to add task.', 'error')
    }
  }

  function toggleCustomTrack(slug) {
    setCustomTracks((prev) => {
      if (prev.includes(slug)) {
        return prev.length > 1 ? prev.filter((item) => item !== slug) : prev
      }
      return [...prev, slug]
    })
  }

  if (loading && !command) {
    return (
      <div className="cmd-shell">
        <section className="panel cmd-state-panel">
          <p>Building your daily preparation command centre...</p>
        </section>
      </div>
    )
  }

  if (error && !command) {
    return (
      <div className="cmd-shell">
        <section className="panel cmd-state-panel">
          <p className="cmd-error-text">{error}</p>
          <Button type="button" onClick={() => setReloadTick((n) => n + 1)}>
            Retry
          </Button>
        </section>
      </div>
    )
  }

  const firstName = (command.student_name || 'Student').trim().split(/\s+/)[0]
  const query = search.trim().toLowerCase()
  const filteredTasks = (command.tasks || []).filter((task) => {
    if (!query) return true
    return [task.title, task.category, task.topic, task.platform]
      .filter(Boolean)
      .some((val) => String(val).toLowerCase().includes(query))
  })

  const activeTasks = filteredTasks.filter((t) => t.status !== 'skipped')
  const skippedTasks = filteredTasks.filter((t) => t.status === 'skipped')
  const focus = command.current_focus
  const weekly = command.weekly_summary
  const advice = command.mentor_advice

  return (
    <div className="cmd-shell">
      {/* 1. COMPACT GREETING & GOAL STRIP */}
      <header className="cmd-header-strip">
        <div className="cmd-header-left">
          <h1>
            {getGreeting()}, {firstName}
          </h1>
          <div className="cmd-meta-pills">
            <span className="cmd-pill cmd-pill-role">
              <Target size={12} />
              {command.target_role || 'Target role not set'}
            </span>
            {command.days_until_placement !== null && command.days_until_placement !== undefined ? (
              <span className="cmd-pill">
                <CalendarClock size={12} />
                {command.days_until_placement > 0
                  ? `${command.days_until_placement} days to placement`
                  : 'Placement season active'}
              </span>
            ) : (
              <button
                type="button"
                className="cmd-pill cmd-pill-action"
                onClick={() => onOpenOnboarding?.()}
              >
                <CalendarClock size={12} />
                Set target date
              </button>
            )}
            <span className="cmd-pill">
              <Clock size={12} />
              {command.daily_study_minutes} min/day
            </span>
          </div>
        </div>

        <div className="cmd-header-actions">
          <Button
            type="button"
            variant="secondary"
            icon={SlidersHorizontal}
            onClick={() => onOpenOnboarding?.()}
          >
            {command.onboarding_completed ? 'Edit Goals' : 'Complete Setup'}
          </Button>
          {focus?.next_task_url ? (
            <a
              className="button button-primary cmd-continue-link"
              href={focus.next_task_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              <span>Continue Learning</span>
              <ExternalLink size={14} />
            </a>
          ) : (
            <Button
              type="button"
              icon={ArrowRight}
              onClick={() => onNavigate?.(focus?.target_page || 'My Preparation')}
            >
              Continue Learning
            </Button>
          )}
        </div>
      </header>

      {/* NON-BLOCKING SETUP PROMPT FOR EXISTING OR SKIPPED USERS */}
      {!command.onboarding_completed && (
        <section className="cmd-setup-banner" aria-label="Personalisation prompt">
          <div className="cmd-setup-copy">
            <Sparkles size={16} />
            <div>
              <strong>
                {command.has_existing_data
                  ? 'Personalise your daily study plan in 2 minutes'
                  : 'Complete your 5-step onboarding to tailor Today’s Preparation Plan'}
              </strong>
              <span>
                {command.has_existing_data
                  ? 'Set your target role, skill comfort levels, and daily study time. All existing DSA problems, skills, and resumes remain untouched.'
                  : 'Tell PlacementPath your role, skill level, and study schedule so every daily task fits your timeline.'}
              </span>
            </div>
          </div>
          <Button type="button" icon={ArrowRight} onClick={() => onOpenOnboarding?.()}>
            Complete Setup
          </Button>
        </section>
      )}

      {/* 2. PRIMARY ABOVE-THE-FOLD SECTION: TODAY'S PREPARATION PLAN */}
      <section className="panel cmd-plan-panel" aria-label="Today's Preparation Plan">
        <div className="cmd-plan-top">
          <div className="cmd-plan-heading">
            <div className="cmd-plan-title-row">
              <h2>Today’s Preparation Plan</h2>
              <span className="cmd-date-chip">{formatReadableDate(command.today_date)}</span>
            </div>
            <p>
              <strong>
                {command.completed_count}/{command.active_count} completed
              </strong>{' '}
              ({command.completion_percent}%) ·{' '}
              {command.estimated_remaining_minutes > 0
                ? `${command.estimated_remaining_minutes} min remaining today`
                : 'All planned tasks done for today'}
            </p>
          </div>

          <div className="cmd-plan-controls">
            <Button
              type="button"
              variant="secondary"
              icon={SlidersHorizontal}
              onClick={() => setShowCustomize((prev) => !prev)}
            >
              Customize Plan
            </Button>
            <Button
              type="button"
              variant="secondary"
              icon={RefreshCw}
              disabled={regenerating}
              onClick={handleRegenerate}
            >
              {regenerating ? 'Refreshing...' : 'Refresh Plan'}
            </Button>
            <Button
              type="button"
              icon={Plus}
              onClick={() => setAddDialogOpen(true)}
            >
              Add Task
            </Button>
          </div>
        </div>

        <div className="cmd-plan-progress-wrap">
          <ProgressBar value={command.completion_percent} color="purple" size="thin" />
        </div>

        {/* COLLAPSIBLE INLINE CUSTOMIZE BAR */}
        {showCustomize && (
          <form className="cmd-customize-bar" onSubmit={handleSaveCustomize}>
            <div className="cmd-customize-row">
              <div className="cmd-customize-group">
                <label htmlFor="daily-minutes-select">Daily study time</label>
                <select
                  id="daily-minutes-select"
                  value={customMinutes}
                  onChange={(e) => setCustomMinutes(Number(e.target.value))}
                >
                  {STUDY_TIME_OPTIONS.map((mins) => (
                    <option key={mins} value={mins}>
                      {mins} minutes / day
                    </option>
                  ))}
                </select>
              </div>

              <div className="cmd-customize-group cmd-customize-tracks">
                <span>Active learning tracks</span>
                <div className="cmd-track-chips">
                  {(command.available_tracks || []).map((track) => {
                    const active = customTracks.includes(track.slug)
                    return (
                      <button
                        key={track.slug}
                        type="button"
                        className={`cmd-track-chip ${active ? 'active' : ''}`}
                        onClick={() => toggleCustomTrack(track.slug)}
                      >
                        {active && <Check size={11} />}
                        {track.short_label}
                      </button>
                    )
                  })}
                </div>
              </div>

              <div className="cmd-customize-actions">
                <Button type="button" variant="subtle" onClick={() => setShowCustomize(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={savingCustomize}>
                  {savingCustomize ? 'Updating...' : 'Save & Update Plan'}
                </Button>
              </div>
            </div>
          </form>
        )}

        {/* ACTIONABLE DAILY TASK TABLE */}
        {activeTasks.length === 0 ? (
          <div className="cmd-empty-plan">
            <strong>No active tasks scheduled for today</strong>
            <p>
              Generate a personalised daily plan from your enabled tracks or add your own custom study task.
            </p>
            <div className="cmd-empty-actions">
              <Button type="button" icon={Sparkles} onClick={handleRegenerate} disabled={regenerating}>
                Generate Today’s Plan
              </Button>
              <Button type="button" variant="secondary" icon={Plus} onClick={() => setAddDialogOpen(true)}>
                Add Custom Task
              </Button>
            </div>
          </div>
        ) : (
          <div className="cmd-task-list" role="list">
            <div className="cmd-task-list-head" aria-hidden="true">
              <span>Task & Topic</span>
              <span>Category</span>
              <span>Platform</span>
              <span>Time</span>
              <span>Actions</span>
            </div>

            {activeTasks.map((task) => {
              const isDone = task.status === 'completed' || task.completed
              const isBusy = busyTaskId === task.id

              return (
                <div
                  key={task.id}
                  role="listitem"
                  className={`cmd-task-row ${isDone ? 'is-completed' : ''}`}
                >
                  <div className="cmd-task-main">
                    <button
                      type="button"
                      className={`cmd-check-btn ${isDone ? 'checked' : ''}`}
                      aria-label={isDone ? `Mark ${task.title} incomplete` : `Complete ${task.title}`}
                      disabled={isBusy}
                      onClick={() => handleTaskAction(task, isDone ? 'undo' : 'complete')}
                    >
                      {isDone && <Check size={12} />}
                    </button>
                    <div className="cmd-task-copy">
                      <div className="cmd-task-title-line">
                        <strong>{task.title}</strong>
                        {task.difficulty && (
                          <span className={`cmd-diff-badge diff-${task.difficulty.toLowerCase()}`}>
                            {task.difficulty}
                          </span>
                        )}
                        {task.source_problem_id && (
                          <span className="cmd-revision-tag">Revision</span>
                        )}
                      </div>
                      {task.topic && <span className="cmd-task-topic">{task.topic}</span>}
                    </div>
                  </div>

                  <div className="cmd-task-category">
                    <span className="cmd-cat-pill">{task.category}</span>
                  </div>

                  <div className="cmd-task-platform">
                    <span>{task.platform}</span>
                  </div>

                  <div className="cmd-task-time">
                    <Clock size={12} />
                    <span>{task.estimated_minutes} min</span>
                  </div>

                  <div className="cmd-task-actions">
                    {task.resource_url ? (
                      <a
                        className="cmd-btn-start"
                        href={task.resource_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        title={`Open on ${task.platform}`}
                      >
                        <span>Start</span>
                        <ExternalLink size={12} />
                      </a>
                    ) : (
                      <button
                        type="button"
                        className="cmd-btn-start cmd-btn-start-local"
                        onClick={() =>
                          onNavigate?.(
                            task.track_slug === 'communication'
                              ? 'Interview Preparation'
                              : 'My Preparation'
                          )
                        }
                      >
                        <span>Open</span>
                        <ArrowRight size={12} />
                      </button>
                    )}

                    <button
                      type="button"
                      className={`cmd-action-chip ${isDone ? 'cmd-action-undo' : 'cmd-action-done'}`}
                      disabled={isBusy}
                      onClick={() => handleTaskAction(task, isDone ? 'undo' : 'complete')}
                      title={isDone ? 'Mark pending again' : 'Mark completed'}
                    >
                      {isDone ? <Undo2 size={12} /> : <CheckCircle2 size={12} />}
                      <span>{isDone ? 'Undo' : 'Done'}</span>
                    </button>

                    {!isDone && (
                      <>
                        <button
                          type="button"
                          className="cmd-action-icon"
                          disabled={isBusy}
                          onClick={() => handleTaskAction(task, 'reschedule')}
                          title="Reschedule to tomorrow"
                          aria-label={`Reschedule ${task.title} to tomorrow`}
                        >
                          <CalendarClock size={13} />
                        </button>
                        <button
                          type="button"
                          className="cmd-action-icon"
                          disabled={isBusy}
                          onClick={() => handleTaskAction(task, 'skip')}
                          title="Skip for today"
                          aria-label={`Skip ${task.title}`}
                        >
                          <SkipForward size={13} />
                        </button>
                      </>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}

        {/* SKIPPED TASKS STRIP */}
        {skippedTasks.length > 0 && (
          <div className="cmd-skipped-bar">
            <span>Skipped today ({skippedTasks.length}):</span>
            <div className="cmd-skipped-items">
              {skippedTasks.map((task) => (
                <button
                  key={task.id}
                  type="button"
                  className="cmd-skipped-chip"
                  disabled={busyTaskId === task.id}
                  onClick={() => handleTaskAction(task, 'undo')}
                  title="Restore to today's plan"
                >
                  <span>{task.title}</span>
                  <RotateCcw size={11} />
                </button>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* 3. COMPACT SUPPORTING ROW BELOW TODAY'S PLAN */}
      <div className="cmd-bottom-grid">
        {/* CURRENT FOCUS & WEEKLY SUMMARY */}
        <section className="panel cmd-subcard">
          <div className="cmd-subcard-head">
            <h3>Current Focus & Weekly Summary</h3>
            <button
              type="button"
              className="cmd-link-btn"
              onClick={() => onNavigate?.('My Progress')}
            >
              Full Progress <ArrowRight size={12} />
            </button>
          </div>

          <div className="cmd-focus-box">
            <span className="cmd-focus-track">{focus?.track_label || 'Placement Preparation'}</span>
            <strong>{focus?.topic || 'Choose your next topic'}</strong>
            {focus?.next_task_title && (
              <small>
                Next up: {focus.next_task_title}
                {focus.next_task_platform ? ` · ${focus.next_task_platform}` : ''}
              </small>
            )}
          </div>

          <div className="cmd-mini-stats">
            <div>
              <strong>{weekly?.tasks_completed_7d ?? 0}</strong>
              <span>Tasks done (7d)</span>
            </div>
            <div>
              <strong>{weekly?.active_days_last_7 ?? 0}/7</strong>
              <span>Active days</span>
            </div>
            <div>
              <strong className="cmd-streak-val">
                <Flame size={14} /> {weekly?.current_streak_days ?? 0}d
              </strong>
              <span>Streak</span>
            </div>
          </div>

          <div className="cmd-dsa-source-split">
            <div className="cmd-source-row">
              <span>Manually logged DSA solved</span>
              <strong>{weekly?.manually_logged_dsa_solved ?? 0}</strong>
            </div>
            <div className="cmd-source-row">
              <span>Synced external platform solved</span>
              <strong>{weekly?.external_synced_dsa_solved ?? 0}</strong>
            </div>
            <small className="cmd-source-note">{weekly?.external_sync_note}</small>
          </div>
        </section>

        {/* UPCOMING REVISIONS */}
        <section className="panel cmd-subcard">
          <div className="cmd-subcard-head">
            <h3>Upcoming Revisions</h3>
            <button
              type="button"
              className="cmd-link-btn"
              onClick={() => onNavigate?.('DSA Analytics')}
            >
              DSA Analytics <ArrowRight size={12} />
            </button>
          </div>

          {command.upcoming_revisions?.length > 0 ? (
            <ul className="cmd-revision-list">
              {command.upcoming_revisions.map((item) => (
                <li key={item.problem_id} className="cmd-revision-item">
                  <div className="cmd-revision-copy">
                    <div className="cmd-revision-top">
                      <strong>{item.title}</strong>
                      <span className={`cmd-urgency urgency-${item.urgency.toLowerCase().replace(/\s+/g, '-')}`}>
                        {item.urgency}
                      </span>
                    </div>
                    <small>
                      {item.topic} · {item.difficulty} — {item.reason}
                    </small>
                  </div>
                  {item.problem_link && (
                    <a
                      href={item.problem_link}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="cmd-rev-link"
                      aria-label={`Open ${item.title}`}
                    >
                      <ExternalLink size={13} />
                    </a>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <div className="cmd-subcard-empty">
              <p>No spaced-repetition revisions are overdue right now.</p>
              <small>
                As you solve and log DSA problems in My Preparation, PlacementPath automatically schedules revisions here.
              </small>
            </div>
          )}
        </section>

        {/* AI MENTOR DAILY RECOMMENDATION */}
        <section className="panel cmd-subcard cmd-mentor-card">
          <div className="cmd-subcard-head">
            <h3>AI Mentor Recommendation</h3>
            <span className="cmd-provider-pill" title="Active AI Mentor engine">
              {advice?.provider_label || 'Deterministic Fallback'}
            </span>
          </div>

          <div className="cmd-mentor-body">
            <strong>{advice?.headline}</strong>
            <p>{advice?.message}</p>
            {advice?.reason_for_recommendation && (
              <div className="cmd-mentor-reason">
                <strong>Why:</strong> {advice.reason_for_recommendation}
              </div>
            )}
            {advice?.weak_topic_alert && (
              <div className="cmd-mentor-alert">{advice.weak_topic_alert}</div>
            )}
            {advice?.weekly_insight && (
              <small className="cmd-mentor-insight">Weekly pulse: {advice.weekly_insight}</small>
            )}
          </div>

          <div className="cmd-mentor-footer">
            <span className="cmd-mentor-prompt">
              Try asking: “{advice?.suggested_question || 'What should I revise this week?'}”
            </span>
            <div className="cmd-mentor-btns">
              {advice?.target_page && advice.target_page !== 'AI Mentor' && (
                <Button
                  type="button"
                  variant="subtle"
                  icon={ArrowRight}
                  onClick={() => onNavigate?.(advice.target_page)}
                >
                  {advice.suggested_next_action || `Open ${advice.target_page}`}
                </Button>
              )}
              <Button
                type="button"
                variant="secondary"
                icon={Sparkles}
                onClick={() => onNavigate?.('AI Mentor')}
              >
                Open AI Mentor
              </Button>
            </div>
          </div>
        </section>
      </div>

      {/* COMPACT PHASE 6 CAREER & PLACEMENT PULSE */}
      {command.career_pulse && (
        <section className="panel cmd-career-pulse" aria-label="Career & placement highlights">
          <div className="cmd-subcard-head">
            <div>
              <h3>Career &amp; Placement Pulse</h3>
              <small className="cmd-pulse-sub">
                Readiness {command.career_pulse.readiness_score}/100 ({command.career_pulse.readiness_band}) · {command.career_pulse.saved_opportunities_count} saved opportunity(ies)
              </small>
            </div>
            <div className="cmd-mentor-btns">
              <Button type="button" variant="subtle" onClick={() => onNavigate?.('My Profile')}>
                Career Profile &amp; Resume
              </Button>
              <Button type="button" variant="subtle" onClick={() => onNavigate?.('Opportunities')}>
                Opportunities &amp; Prep
              </Button>
            </div>
          </div>

          <div className="cmd-pulse-grid">
            <div className="cmd-pulse-box">
              <span>Upcoming Deadlines</span>
              {command.career_pulse.upcoming_deadlines?.length ? (
                <ul>
                  {command.career_pulse.upcoming_deadlines.map((d) => (
                    <li key={d.application_id}>
                      <strong>{d.company_name}</strong> ({d.job_role}) · {d.event_date}
                    </li>
                  ))}
                </ul>
              ) : (
                <p>No application deadlines in the next 30 days.</p>
              )}
            </div>

            <div className="cmd-pulse-box">
              <span>Scheduled Interviews</span>
              {command.career_pulse.scheduled_interviews?.length ? (
                <ul>
                  {command.career_pulse.scheduled_interviews.map((iv) => (
                    <li key={iv.application_id}>
                      <strong>{iv.company_name}</strong> · {iv.status} ({iv.event_date})
                    </li>
                  ))}
                </ul>
              ) : (
                <p>No interviews scheduled yet — practise in Interview Preparation.</p>
              )}
            </div>

            <div className="cmd-pulse-box">
              <span>Resume &amp; Company Prep</span>
              <p>{command.career_pulse.resume_priority}</p>
              {command.career_pulse.active_company_plans?.length > 0 && (
                <small>
                  Active prep: {command.career_pulse.active_company_plans.map((p) => p.company_name).join(', ')}
                </small>
              )}
            </div>
          </div>
        </section>
      )}

      {/* ADD CUSTOM DAILY TASK MODAL */}
      {addDialogOpen && (
        <FormDialog
          title="Add Custom Daily Task"
          saveLabel="Add to Today"
          onClose={() => setAddDialogOpen(false)}
          onSave={handleCreateCustomTask}
          fields={[
            {
              name: 'title',
              label: 'Task Title',
              required: true,
              placeholder: 'e.g. Solve Valid Parentheses on LeetCode',
            },
            {
              name: 'category',
              label: 'Category',
              type: 'select',
              options: [
                'DSA',
                'Aptitude',
                'Development',
                'AI & Tech',
                'Core CS',
                'Communication',
                'Personal',
              ],
            },
            {
              name: 'topic',
              label: 'Topic (optional)',
              placeholder: 'e.g. Stacks, DBMS Indexing',
            },
            {
              name: 'platform',
              label: 'Source Platform',
              defaultValue: 'Personal Task',
              placeholder: 'e.g. LeetCode, HackerRank, Personal Task',
            },
            {
              name: 'estimated_minutes',
              label: 'Estimated Minutes',
              type: 'number',
              min: 5,
              max: 240,
              defaultValue: '30',
            },
            {
              name: 'link',
              label: 'Resource or Problem URL (optional)',
              type: 'url',
              placeholder: 'https://leetcode.com/problems/...',
            },
          ]}
        />
      )}
    </div>
  )
}

export default DashboardPage
