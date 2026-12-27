import { lazy, Suspense, useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ExternalLink,
  Flame,
  Gauge,
  Info,
  Link2,
  RotateCcw,
  Target,
} from 'lucide-react'

import { Button, PanelHeading, ProgressBar } from './components.jsx'
import { getLearningStreak, getWeeklyActivity } from './data.js'
import DsaAnalyticsPage from './DsaAnalyticsPage.jsx'
import ReadinessPage from './ReadinessPage.jsx'
import { getUnifiedProgress } from './services/api.js'

import './HubLayout.css'
import './ProgressHubPage.css'

const DsaChart = lazy(() =>
  import('./charts.jsx').then((module) => ({ default: module.DsaChart }))
)
const StudyChart = lazy(() =>
  import('./charts.jsx').then((module) => ({ default: module.StudyChart }))
)

const TABS = [
  { id: 'unified', label: 'Preparation Progress', icon: Target },
  { id: 'readiness', label: 'Placement Readiness', icon: Gauge },
  { id: 'dsa-analytics', label: 'DSA Analytics & Revisions', icon: BarChart3 },
  { id: 'weekly-activity', label: 'Weekly Activity Charts', icon: Activity },
]

function masteryBadgeClass(classification) {
  const key = String(classification || '').toLowerCase()
  if (key.includes('proficient') || key.includes('proficiency')) return 'prog-band-proficient'
  if (key.includes('revision')) return 'prog-band-revision'
  if (key.includes('practis')) return 'prog-band-practising'
  if (key.includes('learn')) return 'prog-band-learning'
  return 'prog-band-not-started'
}

function formatShortDate(iso) {
  if (!iso) return 'Not synced'
  const dt = new Date(iso)
  if (Number.isNaN(dt.getTime())) return 'Unknown'
  return dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

function UnifiedProgressSection({ token, onNavigate }) {
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadTick, setReloadTick] = useState(0)
  const [showMethod, setShowMethod] = useState(false)

  useEffect(() => {
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const res = await getUnifiedProgress(token)
        if (active) setSummary(res)
      } catch (err) {
        if (active) setError(err.message || 'Unable to load preparation progress.')
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => {
      active = false
    }
  }, [token, reloadTick])

  if (loading && !summary) {
    return (
      <section className="panel prog-state-panel">
        Loading your unified preparation progress...
      </section>
    )
  }

  if (error && !summary) {
    return (
      <section className="panel prog-state-panel">
        <p className="prog-error-text">{error}</p>
        <Button type="button" onClick={() => setReloadTick((n) => n + 1)}>
          Retry
        </Button>
      </section>
    )
  }

  return (
    <div className="prog-shell">
      {/* 1. CLEAN 4-METRIC KPI STRIP (ACTUAL STORED ACTIVITY ONLY) */}
      <div className="prog-kpi-grid">
        <section className="panel prog-kpi-card">
          <span className="prog-kpi-label">Overall Roadmap Progress</span>
          <strong>{summary.overall_roadmap_completion_percent}%</strong>
          <ProgressBar value={summary.overall_roadmap_completion_percent} color="purple" size="thin" />
          <small>Average across your enabled learning tracks</small>
        </section>

        <section className="panel prog-kpi-card">
          <span className="prog-kpi-label">Unique Coding Problems Solved</span>
          <strong>{summary.unique_coding_problems_solved}</strong>
          <small>
            {summary.independently_solved_count} independent · {summary.assisted_solutions_count} assisted ·{' '}
            {summary.total_coding_attempts} attempt(s)
          </small>
        </section>

        <section className="panel prog-kpi-card">
          <span className="prog-kpi-label">Pending Revisions</span>
          <strong>{summary.pending_revisions.length}</strong>
          <small>
            {summary.needs_revision_count} problem(s) flagged for reattempt · deduplicated queue
          </small>
        </section>

        <section className="panel prog-kpi-card">
          <span className="prog-kpi-label">Study Consistency</span>
          <strong className="prog-streak-inline">
            <Flame size={18} color="#d97706" /> {summary.current_streak_days}d streak
          </strong>
          <small>
            {summary.active_days_last_7}/7 active days · {summary.weekly_activity_count_7d} logged events (7d)
          </small>
        </section>
      </div>

      {/* 2. INDIVIDUAL LEARNING TRACK PROGRESS */}
      <section className="panel prog-card">
        <div className="prog-card-head">
          <div>
            <h2>Learning Track Progress</h2>
            <p>Completion across all six PlacementPath tracks based on verified concepts, problems, and milestones.</p>
          </div>
          <Button type="button" variant="secondary" icon={ArrowRight} onClick={() => onNavigate?.('My Preparation')}>
            Open My Preparation
          </Button>
        </div>

        <div className="prog-tracks-grid">
          {summary.track_progress.map((track) => (
            <div key={track.slug} className={`prog-track-card ${track.enabled ? '' : 'is-disabled'}`}>
              <div className="prog-track-top">
                <strong>{track.label}</strong>
                <span>{track.completion_percent}%</span>
              </div>
              <ProgressBar value={track.completion_percent} color="purple" size="thin" />
              <div className="prog-track-meta">
                <span>
                  {track.completed_topics}/{track.total_topics} proficient · Focus: {track.current_topic_title}
                </span>
                {!track.enabled && <span className="prog-disabled-tag">Paused</span>}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 3. WEAK TOPICS + DEDUPLICATED PENDING REVISIONS */}
      <div className="prog-two-col">
        <section className="panel prog-card">
          <div className="prog-card-head">
            <div>
              <h2>Weak Topics & Focus Areas</h2>
              <p>Topics currently needing concept review or independent problem solving.</p>
            </div>
          </div>

          {summary.weak_topics.length === 0 ? (
            <div className="prog-empty-box">
              <CheckCircle2 size={16} />
              <div>
                <strong>No weak topics flagged yet</strong>
                <p>
                  Start practising DSA topics in My Preparation — any topic with low independent recall or overdue revisions will surface here.
                </p>
              </div>
            </div>
          ) : (
            <ul className="prog-list">
              {summary.weak_topics.slice(0, 6).map((wt) => (
                <li key={wt.topic_slug} className="prog-list-item">
                  <div>
                    <div className="prog-item-top">
                      <strong>{wt.title}</strong>
                      <span className={`prog-band-pill ${masteryBadgeClass(wt.classification)}`}>
                        {wt.classification} ({wt.score}%)
                      </span>
                    </div>
                    <small>{wt.reason}</small>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="panel prog-card">
          <div className="prog-card-head">
            <div>
              <h2>Pending Revisions Queue</h2>
              <p>Spaced-repetition reattempts synced with Dashboard & My Preparation.</p>
            </div>
          </div>

          {summary.pending_revisions.length === 0 ? (
            <div className="prog-empty-box">
              <RotateCcw size={16} />
              <div>
                <strong>Your revision queue is clear</strong>
                <p>
                  Problems solved with hints (3d), after solution (1d), or independently (7d+) appear here automatically when scheduled.
                </p>
              </div>
            </div>
          ) : (
            <ul className="prog-list">
              {summary.pending_revisions.slice(0, 6).map((rev) => (
                <li key={`${rev.source_type}-${rev.key}`} className="prog-list-item">
                  <div style={{ minWidth: 0 }}>
                    <div className="prog-item-top">
                      <strong>{rev.title}</strong>
                      <span className={`prog-urgency-pill urgency-${rev.urgency.toLowerCase().replace(/\s+/g, '-')}`}>
                        {rev.urgency}
                      </span>
                    </div>
                    <small>
                      {rev.topic_name}
                      {rev.difficulty ? ` · ${rev.difficulty}` : ''} — {rev.reason}
                    </small>
                  </div>
                  {rev.url && (
                    <a
                      href={rev.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="prog-ext-btn"
                      aria-label={`Open ${rev.title}`}
                    >
                      <ExternalLink size={13} />
                    </a>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* 4. DSA 17-TOPIC MASTERY BREAKDOWN */}
      <section className="panel prog-card">
        <div className="prog-card-head">
          <div>
            <h2>DSA Topic-Wise Mastery (17 Topics)</h2>
            <p>Transparent multi-factor evaluation — never based solely on raw problem counts.</p>
          </div>
          <button
            type="button"
            className="prog-method-toggle"
            onClick={() => setShowMethod((v) => !v)}
          >
            <Info size={13} />
            {showMethod ? 'Hide formula' : 'How mastery is calculated'}
          </button>
        </div>

        {showMethod && (
          <div className="prog-method-box">
            {summary.mastery_methodology}
          </div>
        )}

        <div className="prog-dsa-grid">
          {summary.dsa_topic_mastery.map((item) => (
            <div key={item.slug} className="prog-dsa-tile">
              <div className="prog-dsa-tile-top">
                <span className="prog-dsa-num">{item.order}</span>
                <strong>{item.title}</strong>
                <span className="prog-dsa-score">{item.score}%</span>
              </div>
              <div className="prog-dsa-tile-mid">
                <span className={`prog-band-pill ${masteryBadgeClass(item.classification)}`}>
                  {item.classification}
                </span>
                <small>{item.level_band}</small>
              </div>
              <ProgressBar value={item.score} color="purple" size="thin" />
            </div>
          ))}
        </div>
      </section>

      {/* 5. MANUALLY LOGGED ACTIVITY VS EXTERNAL CODING PROFILES (ZERO DOUBLE COUNTING) */}
      <section className="panel prog-card">
        <div className="prog-card-head">
          <div>
            <h2>Manually Logged Progress vs. External Coding Profiles</h2>
            <p>External platform totals are displayed separately so PlacementPath never double-counts your work.</p>
          </div>
          <Button
            type="button"
            variant="secondary"
            icon={Link2}
            onClick={() => onNavigate?.('Coding Profiles')}
          >
            Manage Coding Profiles
          </Button>
        </div>

        <div className="prog-split-grid">
          <div className="prog-source-panel">
            <span className="prog-source-kicker">PlacementPath Recorded Activity</span>
            <strong>{summary.manually_logged_summary}</strong>
            <p>
              Development milestones completed: <strong>{summary.development_milestones_completed}</strong> ·
              Communication practice sessions logged: <strong>{summary.communication_sessions_logged}</strong>
            </p>
          </div>

          <div className="prog-source-panel">
            <span className="prog-source-kicker">External Coding Platforms (Separate)</span>
            {summary.external_profiles.length === 0 ? (
              <p style={{ margin: '4px 0 0' }}>
                No external coding profiles linked yet. Link LeetCode, HackerRank, or GeeksforGeeks in My Profile → Coding Profiles.
              </p>
            ) : (
              <ul className="prog-ext-list">
                {summary.external_profiles.map((cp) => (
                  <li key={`${cp.platform}-${cp.username}`}>
                    <div>
                      <strong>
                        {cp.platform.toUpperCase()} (@{cp.username})
                      </strong>
                      <span>
                        {cp.total_solved != null ? `${cp.total_solved} solved` : 'No stats synced'} ·{' '}
                        {cp.sync_mode === 'auto_public' ? 'Public GraphQL' : 'Manual link'} ·{' '}
                        {formatShortDate(cp.last_synced)}
                      </span>
                      <small>{cp.limitation_note}</small>
                    </div>
                    <a
                      href={cp.profile_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="prog-ext-btn"
                      aria-label={`Open ${cp.platform} profile`}
                    >
                      <ExternalLink size={13} />
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="prog-disclaimer-line">
          <AlertTriangle size={13} />
          <span>{summary.external_sync_disclaimer}</span>
        </div>
      </section>
    </div>
  )
}

function WeeklyActivitySection({ data }) {
  const [period, setPeriod] = useState('current')
  const activityLog = data?.activityLog || []
  const currentWeek = getWeeklyActivity(activityLog)
  const previousWeek = getWeeklyActivity(activityLog, 7)
  const activeSeries = period === 'current' ? currentWeek : previousWeek
  const streak = getLearningStreak(activityLog)
  const sessionsCount = activeSeries.reduce((sum, day) => sum + day.sessions, 0)
  const solvedCount = activeSeries.reduce((sum, day) => sum + day.problems, 0)

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <section className="panel" style={{ padding: '18px 20px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          <PanelHeading
            title="Weekly DSA & Study Session Charts"
            subtitle="Computed directly from your recorded preparation activity in PostgreSQL."
          />
          <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 12, color: '#6b7085', marginRight: 8 }}>
              <Flame size={14} color="#d97706" />
              <strong>{streak}d</strong> streak · <strong>{solvedCount}</strong> solved · <strong>{sessionsCount}</strong> sessions
            </span>
            <button
              type="button"
              className={`hub-tab-btn ${period === 'current' ? 'active' : ''}`}
              onClick={() => setPeriod('current')}
            >
              This Week
            </button>
            <button
              type="button"
              className={`hub-tab-btn ${period === 'previous' ? 'active' : ''}`}
              onClick={() => setPeriod('previous')}
            >
              Last Week
            </button>
          </div>
        </div>
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
        <section className="panel" style={{ padding: '18px 20px' }}>
          <PanelHeading
            title="DSA Problems Logged Per Day"
            subtitle="Daily count of solved DSA activities"
          />
          <div style={{ height: 220, marginTop: 12 }}>
            <Suspense fallback={<div className="page-loading">Loading chart...</div>}>
              <DsaChart data={activeSeries} />
            </Suspense>
          </div>
        </section>

        <section className="panel" style={{ padding: '18px 20px' }}>
          <PanelHeading
            title="Study Sessions & Tasks Per Day"
            subtitle="Completed tasks, revisions, and study events"
          />
          <div style={{ height: 220, marginTop: 12 }}>
            <Suspense fallback={<div className="page-loading">Loading chart...</div>}>
              <StudyChart data={activeSeries} />
            </Suspense>
          </div>
        </section>
      </div>
    </div>
  )
}

export function ProgressHubPage({ initialTab = 'unified', ...sharedProps }) {
  const [activeTab, setActiveTab] = useState(initialTab || 'unified')

  return (
    <div className="hub-shell">
      <nav className="hub-tabs-bar" aria-label="My Progress sections">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`hub-tab-btn ${activeTab === id ? 'active' : ''}`}
            onClick={() => setActiveTab(id)}
          >
            <Icon size={15} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      {activeTab === 'unified' && (
        <UnifiedProgressSection token={sharedProps.token} onNavigate={sharedProps.onNavigate} />
      )}
      {activeTab === 'readiness' && <ReadinessPage {...sharedProps} />}
      {activeTab === 'dsa-analytics' && <DsaAnalyticsPage {...sharedProps} />}
      {activeTab === 'weekly-activity' && <WeeklyActivitySection data={sharedProps.data} />}
    </div>
  )
}

export default ProgressHubPage
