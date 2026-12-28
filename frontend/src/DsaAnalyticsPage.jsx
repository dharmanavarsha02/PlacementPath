import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpRight,
  BarChart3,
  BookOpen,
  CalendarClock,
  CheckCircle2,
  Code2,
  ExternalLink,
  Flame,
  Info,
  Plus,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
  Target,
  X,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  PageHeading,
  PanelHeading,
  ProgressBar,
  StatCard,
} from './components.jsx'

import {
  createDsaProblem,
  getDsaAnalyticsOverview,
  logDsaRevision,
  updateDsaTargets,
} from './services/api.js'

import './DsaAnalyticsPage.css'

const WeeklyProgressChart = lazy(() =>
  import('./charts.jsx').then((module) => ({
    default: module.WeeklyProgressChart,
  }))
)

const MonthlyDifficultyChart = lazy(() =>
  import('./charts.jsx').then((module) => ({
    default: module.MonthlyDifficultyChart,
  }))
)

const TopicMasteryChart = lazy(() =>
  import('./charts.jsx').then((module) => ({
    default: module.TopicMasteryChart,
  }))
)

const CONFIDENCE_OPTIONS = [
  { value: 1, label: '1 · Forgot' },
  { value: 2, label: '2 · Hard' },
  { value: 3, label: '3 · Okay' },
  { value: 4, label: '4 · Good' },
  { value: 5, label: '5 · Mastered' },
]

function formatShortDate(isoString) {
  if (!isoString) return '—'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  })
}

function TargetsDialog({ initialTargets, onSave, onClose, saving }) {
  const [form, setForm] = useState({
    daily_target: String(initialTargets.daily_target ?? 2),
    weekly_target: String(initialTargets.weekly_target ?? 10),
    monthly_target: String(initialTargets.monthly_target ?? 40),
    total_target: String(initialTargets.total_target ?? 150),
    target_easy_pct: String(initialTargets.target_easy_pct ?? 30),
    target_medium_pct: String(initialTargets.target_medium_pct ?? 50),
    target_hard_pct: String(initialTargets.target_hard_pct ?? 20),
  })
  const [error, setError] = useState('')

  const pctSum =
    (Number(form.target_easy_pct) || 0) +
    (Number(form.target_medium_pct) || 0) +
    (Number(form.target_hard_pct) || 0)

  function updateField(name, value) {
    setForm((current) => ({ ...current, [name]: value }))
    setError('')
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    const payload = {
      daily_target: Number(form.daily_target),
      weekly_target: Number(form.weekly_target),
      monthly_target: Number(form.monthly_target),
      total_target: Number(form.total_target),
      target_easy_pct: Number(form.target_easy_pct),
      target_medium_pct: Number(form.target_medium_pct),
      target_hard_pct: Number(form.target_hard_pct),
    }

    if (
      payload.target_easy_pct +
        payload.target_medium_pct +
        payload.target_hard_pct !==
      100
    ) {
      setError('Easy, Medium, and Hard target percentages must add up to 100%.')
      return
    }

    try {
      await onSave(payload)
    } catch (err) {
      setError(err.message || 'Unable to save DSA targets.')
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !saving) onClose()
      }}
    >
      <section
        className="form-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dsa-targets-title"
      >
        <div className="dialog-heading">
          <h2 id="dsa-targets-title">Student-defined DSA targets</h2>
          <button
            type="button"
            className="icon-button"
            aria-label="Close dialog"
            disabled={saving}
            onClick={onClose}
          >
            <X size={19} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="dialog-fields">
            <label className="form-field">
              <span>Daily target (1–50)</span>
              <input
                type="number"
                min={1}
                max={50}
                required
                disabled={saving}
                value={form.daily_target}
                onChange={(e) => updateField('daily_target', e.target.value)}
              />
            </label>

            <label className="form-field">
              <span>Weekly target (1–200)</span>
              <input
                type="number"
                min={1}
                max={200}
                required
                disabled={saving}
                value={form.weekly_target}
                onChange={(e) => updateField('weekly_target', e.target.value)}
              />
            </label>

            <label className="form-field">
              <span>Monthly target (1–1000)</span>
              <input
                type="number"
                min={1}
                max={1000}
                required
                disabled={saving}
                value={form.monthly_target}
                onChange={(e) => updateField('monthly_target', e.target.value)}
              />
            </label>

            <label className="form-field">
              <span>Overall goal (1–5000)</span>
              <input
                type="number"
                min={1}
                max={5000}
                required
                disabled={saving}
                value={form.total_target}
                onChange={(e) => updateField('total_target', e.target.value)}
              />
            </label>

            <div className="field-wide analytics-mix-divider">
              <strong>Target difficulty mix</strong>
              <span className={pctSum === 100 ? 'mix-valid' : 'mix-invalid'}>
                Total: {pctSum}% (must equal 100%)
              </span>
            </div>

            <label className="form-field">
              <span>Easy %</span>
              <input
                type="number"
                min={0}
                max={100}
                required
                disabled={saving}
                value={form.target_easy_pct}
                onChange={(e) => updateField('target_easy_pct', e.target.value)}
              />
            </label>

            <label className="form-field">
              <span>Medium %</span>
              <input
                type="number"
                min={0}
                max={100}
                required
                disabled={saving}
                value={form.target_medium_pct}
                onChange={(e) => updateField('target_medium_pct', e.target.value)}
              />
            </label>

            <label className="form-field field-wide">
              <span>Hard %</span>
              <input
                type="number"
                min={0}
                max={100}
                required
                disabled={saving}
                value={form.target_hard_pct}
                onChange={(e) => updateField('target_hard_pct', e.target.value)}
              />
            </label>
          </div>

          {error && (
            <div className="form-error" role="alert">
              {error}
            </div>
          )}

          <div className="dialog-actions">
            <Button
              type="button"
              variant="subtle"
              disabled={saving}
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saving || pctSum !== 100}>
              {saving ? 'Saving...' : 'Save targets'}
            </Button>
          </div>
        </form>
      </section>
    </div>
  )
}

function RevisionDialog({ item, onSubmit, onClose, saving }) {
  const [confidence, setConfidence] = useState(4)
  const [notes, setNotes] = useState('')
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    try {
      await onSubmit(item.problem_id, {
        confidence,
        notes: notes.trim() || null,
      })
    } catch (err) {
      setError(err.message || 'Unable to log revision.')
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !saving) onClose()
      }}
    >
      <section
        className="form-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="log-revision-title"
      >
        <div className="dialog-heading">
          <h2 id="log-revision-title">Log spaced repetition review</h2>
          <button
            type="button"
            className="icon-button"
            aria-label="Close dialog"
            disabled={saving}
            onClick={onClose}
          >
            <X size={19} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="revision-modal-summary">
            <strong>{item.title}</strong>
            <span>
              {item.topic} · {item.difficulty} · Completed revisions: {item.revision_count}
            </span>
          </div>

          <div className="form-field" style={{ marginTop: 14 }}>
            <span>How confidently did you recall the optimal approach?</span>
            <div className="confidence-picker">
              {CONFIDENCE_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  disabled={saving}
                  className={`confidence-btn ${
                    confidence === option.value ? 'active' : ''
                  }`}
                  onClick={() => setConfidence(option.value)}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>

          <label className="form-field" style={{ marginTop: 14 }}>
            <span>Revision takeaways (optional)</span>
            <textarea
              rows={3}
              disabled={saving}
              placeholder="Edge cases, time complexity, or pattern trigger to remember next time..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </label>

          <div className="analytics-info-inline">
            <Info size={14} />
            <span>
              Rating 1–2 schedules a 1-day review; rating 3 keeps the current interval;
              rating 4–5 expands your next review interval automatically.
            </span>
          </div>

          {error && (
            <div className="form-error" role="alert">
              {error}
            </div>
          )}

          <div className="dialog-actions">
            <Button
              type="button"
              variant="subtle"
              disabled={saving}
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button type="submit" icon={CheckCircle2} disabled={saving}>
              {saving ? 'Scheduling...' : 'Save review'}
            </Button>
          </div>
        </form>
      </section>
    </div>
  )
}

export default function DsaAnalyticsPage({
  token,
  notify,
  onNavigate,
  refreshDsaProblems,
  refreshActivities,
}) {
  const [analytics, setAnalytics] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadCount, setReloadCount] = useState(0)

  const [targetsOpen, setTargetsOpen] = useState(false)
  const [savingTargets, setSavingTargets] = useState(false)

  const [reviewingItem, setReviewingItem] = useState(null)
  const [savingReview, setSavingReview] = useState(false)

  const [addingTitle, setAddingTitle] = useState('')

  const reloadAnalytics = useCallback(() => {
    setReloadCount((c) => c + 1)
  }, [])

  useEffect(() => {
    let active = true

    async function loadOverview() {
      try {
        const result = await getDsaAnalyticsOverview(token)
        if (active) {
          setAnalytics(result)
          setError('')
        }
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to load DSA analytics.')
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadOverview()

    return () => {
      active = false
    }
  }, [token, reloadCount])

  async function handleSaveTargets(payload) {
    setSavingTargets(true)
    try {
      await updateDsaTargets(token, payload)
      setTargetsOpen(false)
      notify('DSA coding targets updated.')
      reloadAnalytics()
    } finally {
      setSavingTargets(false)
    }
  }

  async function handleLogRevision(problemId, payload) {
    setSavingReview(true)
    try {
      const result = await logDsaRevision(token, problemId, payload)
      setReviewingItem(null)
      notify(result.message || 'Spaced repetition review saved.')
      reloadAnalytics()
      refreshDsaProblems?.()
      refreshActivities?.()
    } finally {
      setSavingReview(false)
    }
  }

  async function handleAddRecommendation(rec) {
    if (addingTitle) return
    setAddingTitle(rec.title)
    try {
      await createDsaProblem(token, {
        title: rec.title,
        topic: rec.topic,
        difficulty: rec.difficulty,
        status: 'Attempted',
        problem_link: rec.problem_link || null,
        notes: `Added from DSA Analytics recommendation: ${rec.reason}`,
      })
      notify(`Added "${rec.title}" to your DSA Tracker.`)
      reloadAnalytics()
      refreshDsaProblems?.()
    } catch (err) {
      notify(err.message || 'Unable to add problem to DSA Tracker.', 'error')
    } finally {
      setAddingTitle('')
    }
  }

  const overallTarget = analytics?.target_progress?.[3]

  return (
    <>
      <PageHeading
        eyebrow="INTELLIGENT ANALYTICS"
        title="DSA Analytics"
        description="Analyze topic mastery, weak areas, consistency trends, and spaced repetition revisions using your real problem-solving data."
        action={
          <div className="heading-actions">
            {analytics && (
              <Button
                variant="secondary"
                icon={SlidersHorizontal}
                onClick={() => setTargetsOpen(true)}
              >
                Edit targets
              </Button>
            )}
            <Button
              icon={Code2}
              onClick={() => onNavigate?.('DSA Tracker')}
            >
              DSA Tracker
            </Button>
          </div>
        }
      />

      {loading ? (
        <section className="panel analytics-state-panel" role="status">
          <RefreshCw size={18} className="spin-icon" />
          <span>Calculating your DSA analytics...</span>
        </section>
      ) : error ? (
        <section
          className="panel analytics-state-panel analytics-error-panel"
          role="alert"
        >
          <AlertCircle size={18} />
          <div>
            <strong>Unable to load DSA analytics</strong>
            <p>{error}</p>
          </div>
          <Button
            variant="secondary"
            onClick={() => {
              setLoading(true)
              reloadAnalytics()
            }}
          >
            Try again
          </Button>
        </section>
      ) : (
        <>
          {/* KPI Strip */}
          <div className="stats-grid">
            <StatCard
              icon={Code2}
              label="Tracked DSA solved"
              value={analytics.solved_count}
              meta={
                analytics.external_profiles_solved > 0
                  ? `${analytics.completion_rate}% of ${analytics.total_tracked} · ${analytics.external_profiles_solved} linked`
                  : `${analytics.completion_rate}% of ${analytics.total_tracked} tracked`
              }
              accent="purple"
            />

            <StatCard
              icon={Flame}
              label="Consistency score"
              value={`${analytics.consistency.consistency_score} / 100`}
              meta={`${analytics.consistency.current_streak_days}d streak · ${analytics.consistency.active_days_last_30}/30 active days`}
              accent="orange"
            />

            <StatCard
              icon={CalendarClock}
              label="Revisions due"
              value={analytics.due_revisions_count}
              meta={`${analytics.revision_queue.length} in 7-day queue`}
              accent="blue"
            />

            <StatCard
              icon={Target}
              label="Overall DSA goal"
              value={`${overallTarget?.progress_percent ?? 0}%`}
              meta={`${overallTarget?.completed ?? 0} of ${overallTarget?.target ?? 150} problems`}
              accent="green"
            />
          </div>

          {/* Student-Defined Targets Progress */}
          <section className="panel analytics-panel analytics-targets-panel">
            <PanelHeading
              title="Student-defined coding targets"
              subtitle="Live progress toward your daily, weekly, monthly, and total DSA goals"
              action={
                <button
                  type="button"
                  className="text-button"
                  onClick={() => setTargetsOpen(true)}
                >
                  Customize targets <ArrowUpRight size={13} />
                </button>
              }
            />
            <div className="analytics-targets-grid">
              {analytics.target_progress.map((item) => (
                <div className="analytics-target-card" key={item.label}>
                  <div className="analytics-target-top">
                    <span>{item.label}</span>
                    <strong>{item.progress_percent}%</strong>
                  </div>
                  <ProgressBar value={item.progress_percent} size="small" />
                  <small>
                    {item.completed} / {item.target} solved
                  </small>
                </div>
              ))}
            </div>
          </section>

          {/* Weekly & Monthly Charts */}
          <div className="analytics-two-col">
            <section className="panel analytics-panel">
              <PanelHeading
                title="Weekly solving progress"
                subtitle={`Last 8 weeks vs. weekly target (${analytics.targets.weekly_target} problems/week)`}
              />
              <div className="analytics-chart-box">
                <Suspense fallback={<div className="chart-loading" />}>
                  <WeeklyProgressChart
                    data={analytics.weekly_progress}
                    target={analytics.targets.weekly_target}
                  />
                </Suspense>
              </div>
            </section>

            <section className="panel analytics-panel">
              <PanelHeading
                title="Monthly difficulty trend"
                subtitle="Easy, Medium, and Hard problems solved over the last 6 months"
              />
              <div className="analytics-chart-box">
                <Suspense fallback={<div className="chart-loading" />}>
                  <MonthlyDifficultyChart data={analytics.monthly_progress} />
                </Suspense>
              </div>
            </section>
          </div>

          {/* 30-Day Consistency & Difficulty Mix */}
          <div className="analytics-two-col">
            <section className="panel analytics-panel">
              <PanelHeading
                title="30-day coding consistency"
                subtitle={`Active ${analytics.consistency.active_days_last_7}/7 days this week · Longest streak: ${analytics.consistency.longest_streak_days}d`}
              />
              <div className="consistency-grid" aria-label="Last 30 days coding activity">
                {analytics.consistency.daily_series_30d.map((day) => {
                  const level =
                    day.activities >= 3
                      ? 'lvl-3'
                      : day.activities === 2
                        ? 'lvl-2'
                        : day.activities === 1
                          ? 'lvl-1'
                          : 'lvl-0'
                  return (
                    <div
                      key={day.date}
                      className={`consistency-cell ${level}`}
                      title={`${day.label}: ${day.solved} solved, ${day.activities} coding activity`}
                    />
                  )
                })}
              </div>
              <div className="consistency-footer">
                <span>
                  Solved last 7d: <strong>{analytics.consistency.solved_last_7_days}</strong> ·
                  Last 30d: <strong>{analytics.consistency.solved_last_30_days}</strong>
                </span>
                <div className="consistency-legend">
                  <span>Less</span>
                  <i className="lvl-0" />
                  <i className="lvl-1" />
                  <i className="lvl-2" />
                  <i className="lvl-3" />
                  <span>More</span>
                </div>
              </div>
            </section>

            <section className="panel analytics-panel">
              <PanelHeading
                title="Difficulty balance vs. target mix"
                subtitle="Compares your solved Easy / Medium / Hard ratio against your goal"
              />
              <div className="difficulty-balance-list">
                {analytics.difficulty_analysis.map((item) => (
                  <div className="difficulty-balance-row" key={item.difficulty}>
                    <div className="difficulty-balance-head">
                      <span
                        className={`difficulty difficulty-${item.difficulty.toLowerCase()}`}
                      >
                        <i />
                        <strong>{item.difficulty}</strong>
                      </span>
                      <span className="difficulty-balance-counts">
                        {item.solved} solved · {item.attempted} attempted · {item.revision} revision
                      </span>
                    </div>
                    <ProgressBar
                      value={item.actual_share_percent}
                      size="small"
                      color={item.difficulty === 'Medium' ? 'blue' : 'purple'}
                    />
                    <div className="difficulty-balance-foot">
                      <span>Actual share: {item.actual_share_percent}%</span>
                      <span>Target: {item.target_share_percent}%</span>
                      <span
                        className={
                          item.gap_percent < -10 ? 'gap-under' : 'gap-ok'
                        }
                      >
                        {item.gap_percent >= 0 ? '+' : ''}
                        {item.gap_percent}% vs target
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </div>

          {/* Topic Mastery & Weak Topics */}
          <div className="analytics-two-col">
            <section className="panel analytics-panel">
              <PanelHeading
                title="Topic-wise mastery"
                subtitle="Calculated from completion rate, difficulty depth, and problem volume"
              />
              {analytics.topic_analysis.length > 0 ? (
                <>
                  <div
                    className="analytics-topic-chart"
                    style={{
                      height: Math.max(
                        170,
                        Math.min(340, analytics.topic_analysis.length * 34)
                      ),
                    }}
                  >
                    <Suspense fallback={<div className="chart-loading" />}>
                      <TopicMasteryChart data={analytics.topic_analysis} />
                    </Suspense>
                  </div>

                  <div className="table-scroll" style={{ marginTop: 12 }}>
                    <table className="analytics-compact-table">
                      <thead>
                        <tr>
                          <th>TOPIC</th>
                          <th>SOLVED</th>
                          <th>E / M / H</th>
                          <th>MASTERY</th>
                          <th>BAND</th>
                        </tr>
                      </thead>
                      <tbody>
                        {analytics.topic_analysis.map((topic) => (
                          <tr key={topic.topic}>
                            <td>
                              <strong>{topic.topic}</strong>
                            </td>
                            <td>
                              {topic.solved} / {topic.total}
                            </td>
                            <td>
                              {topic.easy_solved} / {topic.medium_solved} /{' '}
                              {topic.hard_solved}
                            </td>
                            <td>{topic.mastery_score}%</td>
                            <td>
                              <span
                                className={`band-pill band-${topic.strength_band.toLowerCase()}`}
                              >
                                {topic.strength_band}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : (
                <EmptyState
                  icon={BarChart3}
                  title="No tracked topics yet"
                  message="Add problems in your DSA Tracker to unlock topic-wise mastery analysis."
                  action={
                    <Button
                      icon={Plus}
                      onClick={() => onNavigate?.('DSA Tracker')}
                    >
                      Go to DSA Tracker
                    </Button>
                  }
                />
              )}
            </section>

            <section className="panel analytics-panel">
              <PanelHeading
                title="Weak topics & coverage gaps"
                subtitle="Prioritized areas to strengthen before technical interviews"
              />

              {analytics.weak_topics.length > 0 ? (
                <div className="weak-topics-list">
                  {analytics.weak_topics.map((wt) => (
                    <article className="weak-topic-card" key={wt.topic}>
                      <div className="weak-topic-head">
                        <div className="weak-topic-title">
                          <AlertTriangle size={14} />
                          <strong>{wt.topic}</strong>
                        </div>
                        <span className="band-pill band-weak">
                          {wt.mastery_score}% mastery
                        </span>
                      </div>
                      <ul>
                        {wt.reasons.map((reason) => (
                          <li key={reason}>{reason}</li>
                        ))}
                      </ul>
                      <p className="weak-topic-action">{wt.recommended_action}</p>
                    </article>
                  ))}
                </div>
              ) : analytics.topic_analysis.length > 0 ? (
                <div className="analytics-all-strong">
                  <CheckCircle2 size={16} />
                  <span>
                    No weak topics detected among your tracked topics. Expand into
                    uncovered core topics below or increase Hard problem volume.
                  </span>
                </div>
              ) : (
                <p className="inline-empty">
                  Start tracking DSA problems to identify weak topics automatically.
                </p>
              )}

              {analytics.uncovered_core_topics.length > 0 && (
                <div className="uncovered-topics-block">
                  <h3>Uncovered core placement topics</h3>
                  <div className="uncovered-chips">
                    {analytics.uncovered_core_topics.map((topic) => (
                      <span className="topic-chip" key={topic}>
                        {topic}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </section>
          </div>

          {/* Spaced Repetition Revision Queue & Recommendations */}
          <div className="analytics-two-col">
            <section className="panel analytics-panel">
              <PanelHeading
                title="Spaced repetition revision queue"
                subtitle="Review due problems and rate recall confidence (1–5) to adapt intervals"
              />

              {analytics.revision_queue.length > 0 ? (
                <div className="revision-queue-list">
                  {analytics.revision_queue.map((item) => (
                    <article className="revision-row" key={item.problem_id}>
                      <div className="revision-row-copy">
                        <div className="revision-row-top">
                          <span
                            className={`urgency-pill urgency-${item.urgency
                              .toLowerCase()
                              .replaceAll(' ', '-')}`}
                          >
                            {item.urgency}
                          </span>
                          <span className="topic-chip">{item.topic}</span>
                          <span
                            className={`difficulty difficulty-${item.difficulty.toLowerCase()}`}
                          >
                            <i />
                            {item.difficulty}
                          </span>
                        </div>
                        <strong>
                          {item.problem_link ? (
                            <a
                              href={item.problem_link}
                              target="_blank"
                              rel="noreferrer"
                            >
                              {item.title} <ExternalLink size={12} />
                            </a>
                          ) : (
                            item.title
                          )}
                        </strong>
                        <p>{item.reason}</p>
                        <small>
                          Due: {formatShortDate(item.next_revision_at)} · Reviews:{' '}
                          {item.revision_count}
                          {item.confidence_level
                            ? ` · Last confidence: ${item.confidence_level}/5`
                            : ''}
                        </small>
                      </div>

                      <Button
                        type="button"
                        variant="small"
                        onClick={() => setReviewingItem(item)}
                      >
                        Log review
                      </Button>
                    </article>
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={CalendarClock}
                  title="Revision queue is clear"
                  message="Solved and Revision problems appear here automatically when they are due within the next 7 days."
                />
              )}
            </section>

            <section className="panel analytics-panel">
              <PanelHeading
                title="Personalized problem recommendations"
                subtitle="Prioritized from your unfinished problems, weak topics, and target difficulty mix"
              />

              {analytics.recommendations.length > 0 ? (
                <div className="recommendation-list">
                  {analytics.recommendations.map((rec, index) => (
                    <article
                      className="recommendation-row"
                      key={`${rec.kind}-${rec.title}-${index}`}
                    >
                      <div className="recommendation-copy">
                        <div className="revision-row-top">
                          <span
                            className={`priority-pill priority-${rec.priority.toLowerCase()}`}
                          >
                            {rec.priority} priority
                          </span>
                          <span className="topic-chip">{rec.topic}</span>
                          <span
                            className={`difficulty difficulty-${rec.difficulty.toLowerCase()}`}
                          >
                            <i />
                            {rec.difficulty}
                          </span>
                        </div>
                        <strong>
                          {rec.problem_link ? (
                            <a
                              href={rec.problem_link}
                              target="_blank"
                              rel="noreferrer"
                            >
                              {rec.title} <ExternalLink size={12} />
                            </a>
                          ) : (
                            rec.title
                          )}
                        </strong>
                        <p>{rec.reason}</p>
                      </div>

                      {rec.kind === 'practice_suggestion' ? (
                        <Button
                          type="button"
                          variant="secondary"
                          icon={Plus}
                          disabled={addingTitle === rec.title}
                          onClick={() => handleAddRecommendation(rec)}
                        >
                          {addingTitle === rec.title ? 'Adding...' : 'Track'}
                        </Button>
                      ) : (
                        <Button
                          type="button"
                          variant="subtle"
                          onClick={() => onNavigate?.('DSA Tracker')}
                        >
                          Open
                        </Button>
                      )}
                    </article>
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={Sparkles}
                  title="No recommendations right now"
                  message="You are all caught up across your tracked DSA topics."
                />
              )}
            </section>
          </div>

          {/* Metric Calculation Transparency */}
          <section className="panel analytics-panel methodology-panel">
            <PanelHeading
              title="How these analytics are calculated"
              subtitle="Every metric is deterministically computed from your PostgreSQL DSA history"
              action={<BookOpen size={16} className="subtle-icon" />}
            />
            <div className="methodology-grid">
              {analytics.methodology.map((item) => (
                <article className="methodology-card" key={item.metric}>
                  <h3>{item.metric}</h3>
                  <code>{item.formula}</code>
                  <p>{item.explanation}</p>
                </article>
              ))}
            </div>
          </section>
        </>
      )}

      {targetsOpen && analytics && (
        <TargetsDialog
          initialTargets={analytics.targets}
          onSave={handleSaveTargets}
          onClose={() => setTargetsOpen(false)}
          saving={savingTargets}
        />
      )}

      {reviewingItem && (
        <RevisionDialog
          item={reviewingItem}
          onSubmit={handleLogRevision}
          onClose={() => setReviewingItem(null)}
          saving={savingReview}
        />
      )}
    </>
  )
}
