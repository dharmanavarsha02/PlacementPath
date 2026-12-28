import { useEffect, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Calculator,
  Check,
  CheckCircle2,
  Clock,
  Code2,
  Cpu,
  ExternalLink,
  FolderGit2,
  History,
  Info,
  Layers,
  MessageSquare,
  Plus,
  RotateCcw,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  X,
  Zap,
} from 'lucide-react'

import { Button, ProgressBar } from './components.jsx'
import DsaPage from './DsaPage.jsx'
import SkillsPage from './SkillsPage.jsx'
import {
  createCommunicationSession,
  createDevelopmentMilestone,
  deleteDevelopmentMilestone,
  getPreparationOverview,
  getPreparationTrackDetail,
  getProblemAttempts,
  recordCodingAttempt,
  toggleTopicResource,
  updateDevelopmentMilestone,
  updateEnabledTracks,
  updateTrackFocus,
} from './services/api.js'

import './HubLayout.css'
import './PreparationHubPage.css'

const TRACK_ICONS = {
  dsa: Code2,
  aptitude: Calculator,
  development: FolderGit2,
  ai_tech: Sparkles,
  core_cs: Cpu,
  communication: MessageSquare,
}

const ATTEMPT_STATUS_OPTIONS = [
  { value: 'solved_independently', label: 'Solved independently', hint: 'Revision scheduled in 7 days (escalates 7 -> 14 -> 30 -> 60d)' },
  { value: 'solved_with_hints', label: 'Solved with hints', hint: 'Reattempt scheduled in 3 days' },
  { value: 'solved_after_solution', label: 'Solved after viewing solution', hint: 'Reattempt scheduled in 1 day' },
  { value: 'attempted_unable', label: 'Attempted but unable to solve', hint: 'Recommends prerequisites & an easier related problem' },
  { value: 'needs_revision', label: 'Needs revision', hint: 'Scheduled for revision in 2 days' },
]

const STATUS_LABELS = {
  not_started: 'Not started',
  attempted_unable: 'Unable to solve',
  solved_independently: 'Solved independently',
  solved_with_hints: 'Solved with hints',
  solved_after_solution: 'After solution',
  needs_revision: 'Needs revision',
}

function formatShortDate(iso) {
  if (!iso) return ''
  const dt = new Date(iso)
  if (Number.isNaN(dt.getTime())) return ''
  return dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

function masteryClass(classification) {
  const key = String(classification || 'Not started').toLowerCase()
  if (key.includes('proficient') || key.includes('proficiency')) return 'band-proficient'
  if (key.includes('revision')) return 'band-revision'
  if (key.includes('practis')) return 'band-practising'
  if (key.includes('learn')) return 'band-learning'
  return 'band-not-started'
}

function AttemptModal({ problem, token, onClose, onSaved, notify }) {
  const [status, setStatus] = useState(
    problem.latest_status && problem.latest_status !== 'not_started'
      ? problem.latest_status
      : 'solved_independently'
  )
  const [timeSpent, setTimeSpent] = useState(String(problem.estimated_minutes || 25))
  const [assistance, setAssistance] = useState('none')
  const [personalDiff, setPersonalDiff] = useState(3)
  const [approach, setApproach] = useState('')
  const [notes, setNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [history, setHistory] = useState([])
  const [loadingHistory, setLoadingHistory] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getProblemAttempts(token, problem.problem_key)
      .then((rows) => {
        if (active) setHistory(Array.isArray(rows) ? rows : [])
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoadingHistory(false)
      })
    return () => {
      active = false
    }
  }, [token, problem.problem_key])

  function handleStatusChange(nextStatus) {
    setStatus(nextStatus)
    if (nextStatus === 'solved_independently') setAssistance('none')
    else if (nextStatus === 'solved_with_hints') setAssistance('hints')
    else if (nextStatus === 'solved_after_solution') setAssistance('solution')
  }

  async function handleSubmit(event) {
    event.preventDefault()
    const mins = Number(timeSpent)
    if (!Number.isInteger(mins) || mins < 1 || mins > 360) {
      setError('Time spent must be between 1 and 360 minutes.')
      return
    }
    setSubmitting(true)
    setError('')
    try {
      const result = await recordCodingAttempt(token, {
        problem_key: problem.problem_key,
        attempt_status: status,
        time_spent_minutes: mins,
        assistance_required: assistance,
        personal_difficulty: Number(personalDiff),
        approach_used: approach.trim() || null,
        notes: notes.trim() || null,
      })
      notify?.(result.revision_schedule_note || 'Coding attempt recorded.')
      onSaved?.(result)
    } catch (err) {
      setError(err.message || 'Unable to record coding attempt.')
    } finally {
      setSubmitting(false)
    }
  }

  const selectedMeta = ATTEMPT_STATUS_OPTIONS.find((opt) => opt.value === status)

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <section className="prep-attempt-modal" role="dialog" aria-modal="true" aria-labelledby="attempt-modal-title">
        <div className="dialog-heading">
          <div>
            <h2 id="attempt-modal-title">Record Attempt — {problem.title}</h2>
            <p className="prep-modal-sub">
              {problem.platform} #{problem.platform_problem_id} · {problem.topic_name} ({problem.difficulty})
            </p>
          </div>
          <button type="button" className="icon-button" aria-label="Close dialog" onClick={onClose}>
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="prep-attempt-form">
          <div className="form-field">
            <span>Attempt Outcome *</span>
            <select value={status} onChange={(e) => handleStatusChange(e.target.value)}>
              {ATTEMPT_STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            {selectedMeta && <small className="prep-schedule-hint">{selectedMeta.hint}</small>}
          </div>

          <div className="prep-attempt-grid">
            <label className="form-field">
              <span>Time Spent (minutes) *</span>
              <input
                type="number"
                min={1}
                max={360}
                required
                value={timeSpent}
                onChange={(e) => setTimeSpent(e.target.value)}
              />
            </label>

            <label className="form-field">
              <span>Assistance Required</span>
              <select value={assistance} onChange={(e) => setAssistance(e.target.value)}>
                <option value="none">None (Independent)</option>
                <option value="hints">Hints</option>
                <option value="editorial">Editorial</option>
                <option value="solution">Full Solution</option>
              </select>
            </label>

            <label className="form-field">
              <span>Personal Difficulty (1 easy – 5 hard)</span>
              <select value={personalDiff} onChange={(e) => setPersonalDiff(Number(e.target.value))}>
                <option value={1}>1 — Very Easy</option>
                <option value={2}>2 — Comfortable</option>
                <option value={3}>3 — Moderate</option>
                <option value={4}>4 — Challenging</option>
                <option value={5}>5 — Very Hard</option>
              </select>
            </label>

            <label className="form-field">
              <span>Approach / Pattern Used</span>
              <input
                maxLength={250}
                placeholder="e.g. Frequency HashMap, Sliding Window"
                value={approach}
                onChange={(e) => setApproach(e.target.value)}
              />
            </label>
          </div>

          <label className="form-field">
            <span>Personal Notes / Edge Cases to Remember</span>
            <textarea
              rows={2}
              maxLength={2000}
              placeholder="Key insight, time/space complexity, or mistake to avoid on revision..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </label>

          {error && <div className="form-error" role="alert">{error}</div>}

          <div className="dialog-actions">
            <Button type="button" variant="subtle" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" icon={Check} disabled={submitting}>
              {submitting ? 'Saving Attempt...' : 'Save Attempt'}
            </Button>
          </div>
        </form>

        <div className="prep-attempt-history">
          <h4>
            <History size={13} /> Attempt History ({history.length})
          </h4>
          {loadingHistory ? (
            <p className="prep-muted">Loading attempt history...</p>
          ) : history.length === 0 ? (
            <p className="prep-muted">
              No attempts logged yet. Opening the external link never marks a problem solved automatically.
            </p>
          ) : (
            <ul>
              {history.map((att) => (
                <li key={att.id}>
                  <span className="prep-hist-num">#{att.attempt_number}</span>
                  <strong>{STATUS_LABELS[att.attempt_status] || att.attempt_status}</strong>
                  <span>{att.time_spent_minutes} min</span>
                  <span>{formatShortDate(att.attempted_at)}</span>
                  {att.next_revision_at && (
                    <span className="prep-hist-rev">Revise {formatShortDate(att.next_revision_at)}</span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  )
}

export function PreparationHubPage({
  initialTab = 'tracks',
  token,
  notify,
  onNavigate,
  refreshDsaProblems,
  refreshActivities,
  ...sharedProps
}) {
  // Preserve legacy route deep-links (`dsa` custom tracker or `skills`) while defaulting to Unified Tracks
  const [viewMode, setViewMode] = useState(
    initialTab === 'skills' ? 'skills' : initialTab === 'dsa-custom' ? 'dsa-custom' : 'tracks'
  )
  const [overview, setOverview] = useState(null)
  const [selectedTrackSlug, setSelectedTrackSlug] = useState(
    initialTab === 'dsa' ? 'dsa' : 'dsa'
  )
  const [trackDetail, setTrackDetail] = useState(null)
  const [selectedTopicSlug, setSelectedTopicSlug] = useState('')
  const [loadingOverview, setLoadingOverview] = useState(true)
  const [loadingTrack, setLoadingTrack] = useState(false)
  const [error, setError] = useState('')
  const [reloadTick, setReloadTick] = useState(0)

  const [manageTracksOpen, setManageTracksOpen] = useState(false)
  const [draftEnabledTracks, setDraftEnabledTracks] = useState([])
  const [savingTracks, setSavingTracks] = useState(false)

  const [attemptModalProblem, setAttemptModalProblem] = useState(null)
  const [attemptFeedback, setAttemptFeedback] = useState(null)
  const [busyResourceKey, setBusyResourceKey] = useState('')
  const [showMasteryInfo, setShowMasteryInfo] = useState(false)

  // Development milestone quick form
  const [msProject, setMsProject] = useState('')
  const [msTitle, setMsTitle] = useState('')
  const [msRepo, setMsRepo] = useState('')
  const [msSubmitting, setMsSubmitting] = useState(false)

  // Communication practice session quick form
  const [commPrompt, setCommPrompt] = useState('')
  const [commMinutes, setCommMinutes] = useState('15')
  const [commConfidence, setCommConfidence] = useState('3')
  const [commNotes, setCommNotes] = useState('')
  const [commSubmitting, setCommSubmitting] = useState(false)

  // Load 6-track overview
  useEffect(() => {
    let active = true
    async function loadOverview() {
      setLoadingOverview(true)
      setError('')
      try {
        const res = await getPreparationOverview(token)
        if (!active) return
        setOverview(res)
        setDraftEnabledTracks(res.enabled_tracks || [])
        setSelectedTrackSlug((prev) => {
          if (prev && res.tracks.some((t) => t.slug === prev)) return prev
          return res.enabled_tracks?.[0] || 'dsa'
        })
      } catch (err) {
        if (active) setError(err.message || 'Unable to load preparation roadmap.')
      } finally {
        if (active) setLoadingOverview(false)
      }
    }
    loadOverview()
    return () => {
      active = false
    }
  }, [token, reloadTick])

  // Load active track detail
  useEffect(() => {
    if (!selectedTrackSlug || viewMode !== 'tracks') return undefined
    let active = true
    async function loadTrack() {
      setLoadingTrack(true)
      try {
        const detail = await getPreparationTrackDetail(token, selectedTrackSlug)
        if (!active) return
        setTrackDetail(detail)
        setSelectedTopicSlug((prev) => {
          if (prev && detail.topics.some((t) => t.slug === prev)) return prev
          return detail.current_topic_slug || detail.topics[0]?.slug || ''
        })
      } catch (err) {
        if (active) notify?.(err.message || 'Unable to load track details.', 'error')
      } finally {
        if (active) setLoadingTrack(false)
      }
    }
    loadTrack()
    return () => {
      active = false
    }
  }, [token, selectedTrackSlug, viewMode, reloadTick, notify])

  async function refreshCurrentTrack() {
    try {
      const [ov, detail] = await Promise.all([
        getPreparationOverview(token),
        getPreparationTrackDetail(token, selectedTrackSlug),
      ])
      setOverview(ov)
      setTrackDetail(detail)
    } catch (err) {
      notify?.(err.message || 'Unable to refresh track state.', 'error')
    }
  }

  async function handleSaveEnabledTracks() {
    if (draftEnabledTracks.length === 0) {
      notify?.('Keep at least one learning track enabled.', 'error')
      return
    }
    setSavingTracks(true)
    try {
      const updated = await updateEnabledTracks(token, draftEnabledTracks)
      setOverview(updated)
      setManageTracksOpen(false)
      if (!draftEnabledTracks.includes(selectedTrackSlug)) {
        setSelectedTrackSlug(draftEnabledTracks[0])
      }
      notify?.('Preparation tracks updated.')
    } catch (err) {
      notify?.(err.message || 'Unable to update tracks.', 'error')
    } finally {
      setSavingTracks(false)
    }
  }

  async function handleSetFocus(topicSlug, level = null) {
    try {
      const updated = await updateTrackFocus(token, selectedTrackSlug, {
        topic_slug: topicSlug,
        level: level || undefined,
      })
      setTrackDetail(updated)
      setSelectedTopicSlug(topicSlug)
      notify?.('Current learning focus updated.')
    } catch (err) {
      notify?.(err.message || 'Unable to update focus topic.', 'error')
    }
  }

  async function handleToggleResource(topic, resource) {
    setBusyResourceKey(resource.key)
    try {
      const res = await toggleTopicResource(token, {
        track_slug: topic.track_slug,
        topic_slug: topic.slug,
        resource_key: resource.key,
        completed: !resource.completed,
      })
      await refreshCurrentTrack()
      refreshActivities?.()
      notify?.(
        res.completed
          ? `Marked "${resource.title}" completed.${res.dashboard_tasks_synced > 0 ? ' Dashboard task synced.' : ''}`
          : `Marked "${resource.title}" incomplete.`
      )
    } catch (err) {
      notify?.(err.message || 'Unable to update resource progress.', 'error')
    } finally {
      setBusyResourceKey('')
    }
  }

  async function handleAddMilestone(event) {
    event.preventDefault()
    if (!msProject.trim() || !msTitle.trim()) {
      notify?.('Enter both a project name and milestone title.', 'error')
      return
    }
    setMsSubmitting(true)
    try {
      await createDevelopmentMilestone(token, {
        topic_slug: selectedTopicSlug,
        project_name: msProject.trim(),
        milestone_title: msTitle.trim(),
        repository_url: msRepo.trim() || null,
        status: 'in_progress',
      })
      setMsProject('')
      setMsTitle('')
      setMsRepo('')
      await refreshCurrentTrack()
      refreshActivities?.()
      notify?.('Development project milestone added.')
    } catch (err) {
      notify?.(err.message || 'Unable to add project milestone.', 'error')
    } finally {
      setMsSubmitting(false)
    }
  }

  async function handleCycleMilestoneStatus(ms) {
    const nextStatus =
      ms.status === 'planned'
        ? 'in_progress'
        : ms.status === 'in_progress'
          ? 'completed'
          : 'in_progress'
    try {
      await updateDevelopmentMilestone(token, ms.id, { status: nextStatus })
      await refreshCurrentTrack()
      refreshActivities?.()
      notify?.(`Milestone updated to ${nextStatus.replace('_', ' ')}.`)
    } catch (err) {
      notify?.(err.message || 'Unable to update milestone.', 'error')
    }
  }

  async function handleDeleteMilestone(milestoneId) {
    try {
      await deleteDevelopmentMilestone(token, milestoneId)
      await refreshCurrentTrack()
      notify?.('Milestone removed.')
    } catch (err) {
      notify?.(err.message || 'Unable to remove milestone.', 'error')
    }
  }

  async function handleLogCommSession(event) {
    event.preventDefault()
    if (!commPrompt.trim()) {
      notify?.('Enter the topic or prompt you practised.', 'error')
      return
    }
    setCommSubmitting(true)
    try {
      await createCommunicationSession(token, {
        topic_slug: selectedTopicSlug,
        prompt_title: commPrompt.trim(),
        duration_minutes: Number(commMinutes) || 15,
        confidence_rating: Number(commConfidence) || 3,
        improvement_notes: commNotes.trim() || null,
      })
      setCommPrompt('')
      setCommNotes('')
      await refreshCurrentTrack()
      refreshActivities?.()
      notify?.('Communication practice session logged.')
    } catch (err) {
      notify?.(err.message || 'Unable to log practice session.', 'error')
    } finally {
      setCommSubmitting(false)
    }
  }

  if (viewMode === 'dsa-custom') {
    return (
      <div className="hub-shell">
        <div className="prep-mode-bar">
          <Button type="button" variant="secondary" icon={Layers} onClick={() => setViewMode('tracks')}>
            Back to Structured Tracks
          </Button>
          <span className="prep-mode-hint">Personal custom DSA log (synced with My Progress)</span>
        </div>
        <DsaPage
          token={token}
          notify={notify}
          onNavigate={onNavigate}
          refreshDsaProblems={refreshDsaProblems}
          refreshActivities={refreshActivities}
          {...sharedProps}
        />
      </div>
    )
  }

  if (viewMode === 'skills') {
    return (
      <div className="hub-shell">
        <div className="prep-mode-bar">
          <Button type="button" variant="secondary" icon={Layers} onClick={() => setViewMode('tracks')}>
            Back to Structured Tracks
          </Button>
          <span className="prep-mode-hint">Personal technical skills tracker</span>
        </div>
        <SkillsPage
          token={token}
          notify={notify}
          onNavigate={onNavigate}
          refreshDsaProblems={refreshDsaProblems}
          refreshActivities={refreshActivities}
          {...sharedProps}
        />
      </div>
    )
  }

  if (loadingOverview && !overview) {
    return (
      <div className="prep-shell">
        <section className="panel prep-state-panel">Loading your structured learning tracks...</section>
      </div>
    )
  }

  if (error && !overview) {
    return (
      <div className="prep-shell">
        <section className="panel prep-state-panel">
          <p className="prep-error-text">{error}</p>
          <Button type="button" onClick={() => setReloadTick((n) => n + 1)}>
            Retry
          </Button>
        </section>
      </div>
    )
  }

  const enabledTracksList = (overview?.tracks || []).filter((t) => t.enabled)
  const disabledTracksList = (overview?.tracks || []).filter((t) => !t.enabled)
  const activeTopic =
    trackDetail?.topics?.find((t) => t.slug === selectedTopicSlug) ||
    trackDetail?.topics?.[0] ||
    null

  return (
    <div className="prep-shell">
      {/* TOP HEADER & TRACK BAR */}
      <header className="prep-header">
        <div>
          <h1>My Preparation</h1>
          <p>
            Select a learning track, study verified concepts, practise external problems, and log attempts to build real mastery.
          </p>
        </div>
        <div className="prep-header-actions">
          <Button
            type="button"
            variant="secondary"
            icon={SlidersHorizontal}
            onClick={() => setManageTracksOpen((prev) => !prev)}
          >
            Manage Tracks
          </Button>
          <Button
            type="button"
            variant="subtle"
            icon={Code2}
            onClick={() => setViewMode('dsa-custom')}
          >
            Custom DSA Log
          </Button>
          <Button
            type="button"
            variant="subtle"
            icon={Zap}
            onClick={() => setViewMode('skills')}
          >
            Skills
          </Button>
        </div>
      </header>

      {/* MANAGE ENABLED TRACKS INLINE DRAWER */}
      {manageTracksOpen && (
        <section className="panel prep-manage-tracks" aria-label="Manage learning tracks">
          <div className="prep-manage-top">
            <div>
              <strong>Enabled Learning Tracks</strong>
              <span>Choose which tracks appear prominently in My Preparation and Today’s Preparation Plan.</span>
            </div>
            <div className="prep-manage-btns">
              <Button type="button" variant="subtle" onClick={() => setManageTracksOpen(false)}>
                Cancel
              </Button>
              <Button type="button" disabled={savingTracks} onClick={handleSaveEnabledTracks}>
                {savingTracks ? 'Saving...' : 'Save Track Preferences'}
              </Button>
            </div>
          </div>
          <div className="prep-track-pref-grid">
            {(overview?.tracks || []).map((t) => {
              const checked = draftEnabledTracks.includes(t.slug)
              return (
                <button
                  key={t.slug}
                  type="button"
                  className={`prep-pref-chip ${checked ? 'active' : ''}`}
                  onClick={() =>
                    setDraftEnabledTracks((prev) =>
                      prev.includes(t.slug)
                        ? prev.length > 1
                          ? prev.filter((item) => item !== t.slug)
                          : prev
                        : [...prev, t.slug]
                    )
                  }
                >
                  <span className="prep-pref-check">{checked ? <Check size={11} /> : null}</span>
                  <span>
                    <strong>{t.label}</strong>
                    <small>{t.total_topics} topics</small>
                  </span>
                </button>
              )
            })}
          </div>
        </section>
      )}

      {/* ENABLED TRACK TABS */}
      <nav className="prep-track-strip" aria-label="Enabled learning tracks">
        {enabledTracksList.map((track) => {
          const Icon = TRACK_ICONS[track.slug] || BookOpen
          const isSelected = selectedTrackSlug === track.slug
          return (
            <button
              key={track.slug}
              type="button"
              className={`prep-track-tab ${isSelected ? 'active' : ''}`}
              onClick={() => {
                setSelectedTrackSlug(track.slug)
                setSelectedTopicSlug('')
                setAttemptFeedback(null)
              }}
            >
              <div className="prep-track-tab-top">
                <Icon size={15} />
                <strong>{track.short_label}</strong>
                <span className="prep-track-pct">{track.completion_percent}%</span>
              </div>
              <span className="prep-track-sub">{track.current_topic_title}</span>
              {track.due_revisions_count > 0 && (
                <span className="prep-track-rev-pill">
                  {track.due_revisions_count} rev due
                </span>
              )}
            </button>
          )
        })}
        {disabledTracksList.length > 0 && (
          <button
            type="button"
            className="prep-track-tab prep-track-add-more"
            onClick={() => setManageTracksOpen(true)}
          >
            <Plus size={14} />
            <span>+{disabledTracksList.length} disabled track(s)</span>
          </button>
        )}
      </nav>

      {/* ACTIVE TRACK WORKSPACE */}
      {loadingTrack && !trackDetail ? (
        <section className="panel prep-state-panel">Loading track roadmap...</section>
      ) : trackDetail && activeTopic ? (
        <div className="prep-workspace-grid">
          {/* LEFT: STRUCTURED TOPIC ROADMAP */}
          <aside className="panel prep-roadmap-col" aria-label={`${trackDetail.label} topics`}>
            <div className="prep-roadmap-head">
              <div>
                <h2>{trackDetail.label}</h2>
                <span>
                  {trackDetail.topics.length} structured topics · {trackDetail.completion_percent}% overall
                </span>
              </div>
              <ProgressBar value={trackDetail.completion_percent} color="purple" size="thin" />
            </div>

            {/* Level selector so experienced students never start from zero */}
            <div className="prep-level-row">
              <label htmlFor="track-level-select">Current Level:</label>
              <select
                id="track-level-select"
                value={trackDetail.current_level}
                onChange={(e) => handleSetFocus(activeTopic.slug, e.target.value)}
              >
                <option value="Beginner">Beginner</option>
                <option value="Intermediate">Intermediate</option>
                <option value="Advanced">Advanced</option>
              </select>
            </div>

            <div className="prep-topic-list" role="list">
              {trackDetail.topics.map((topic) => {
                const isSelected = topic.slug === activeTopic.slug
                return (
                  <button
                    key={topic.slug}
                    type="button"
                    role="listitem"
                    className={`prep-topic-btn ${isSelected ? 'selected' : ''}`}
                    onClick={() => {
                      setSelectedTopicSlug(topic.slug)
                      setAttemptFeedback(null)
                    }}
                  >
                    <span className="prep-topic-order">{topic.order}</span>
                    <div className="prep-topic-meta">
                      <strong>
                        {topic.title}
                        {topic.is_current_focus && <span className="prep-focus-dot" title="Current focus topic" />}
                      </strong>
                      <div className="prep-topic-badges">
                        <span className={`prep-mastery-pill ${masteryClass(topic.mastery.classification)}`}>
                          {topic.mastery.classification}
                        </span>
                        <span className="prep-topic-score">{topic.mastery.score}%</span>
                      </div>
                    </div>
                  </button>
                )
              })}
            </div>
          </aside>

          {/* RIGHT: ACTIVE TOPIC LEARNING & PRACTICE STUDIO */}
          <section className="prep-detail-col" aria-label="Topic detail">
            {/* TOPIC HEADER CARD */}
            <section className="panel prep-topic-hero">
              <div className="prep-topic-hero-top">
                <div>
                  <div className="prep-hero-kicker">
                    <span>Topic #{activeTopic.order}</span>
                    <span>·</span>
                    <span>{activeTopic.level_band}</span>
                    <span className={`prep-mastery-pill ${masteryClass(activeTopic.mastery.classification)}`}>
                      {activeTopic.mastery.classification} ({activeTopic.mastery.score}%)
                    </span>
                  </div>
                  <h2>{activeTopic.title}</h2>
                  <p>{activeTopic.concept_overview}</p>
                </div>
                <div className="prep-hero-actions">
                  {!activeTopic.is_current_focus && (
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => handleSetFocus(activeTopic.slug)}
                    >
                      Set as Current Topic
                    </Button>
                  )}
                  {activeTopic.next_topic_slug && (
                    <Button
                      type="button"
                      icon={ArrowRight}
                      onClick={() => {
                        setSelectedTopicSlug(activeTopic.next_topic_slug)
                        setAttemptFeedback(null)
                      }}
                    >
                      Next: {activeTopic.next_topic_title}
                    </Button>
                  )}
                </div>
              </div>

              {/* Next Recommended Action + Mastery Explanation Toggle */}
              <div className="prep-next-action-bar">
                <div className="prep-next-action-copy">
                  <strong>Recommended Next Action:</strong> {activeTopic.recommended_next_action}
                </div>
                <button
                  type="button"
                  className="prep-info-toggle"
                  onClick={() => setShowMasteryInfo((s) => !s)}
                >
                  <Info size={13} />
                  {showMasteryInfo ? 'Hide calculation' : 'How mastery is calculated'}
                </button>
              </div>

              {showMasteryInfo && (
                <div className="prep-mastery-explain">
                  <strong>Transparent Calculation ({activeTopic.mastery.score}%):</strong>{' '}
                  {activeTopic.mastery.explanation}
                  <p>{overview?.mastery_methodology}</p>
                </div>
              )}

              <div className="prep-meta-grid">
                <div>
                  <span className="prep-meta-label">Subtopics</span>
                  <div className="prep-chip-row">
                    {activeTopic.subtopics.map((sub) => (
                      <span key={sub} className="prep-subtopic-chip">{sub}</span>
                    ))}
                  </div>
                </div>
                <div>
                  <span className="prep-meta-label">Prerequisites</span>
                  {activeTopic.prerequisites.length === 0 ? (
                    <span className="prep-muted">None — great entry point</span>
                  ) : (
                    <div className="prep-chip-row">
                      {activeTopic.prerequisites.map((pr) => (
                        <button
                          key={pr.slug}
                          type="button"
                          className={`prep-prereq-chip ${pr.status === 'Demonstrated proficiency' || pr.status === 'Practising' ? 'met' : ''}`}
                          onClick={() => setSelectedTopicSlug(pr.slug)}
                        >
                          {pr.title} ({pr.status})
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              <div className="prep-criteria-line">
                <strong>Completion Criteria:</strong> {activeTopic.completion_criteria}
              </div>
            </section>

            {/* ATTEMPT FEEDBACK BANNER (e.g. Revision Scheduled or Prerequisite Recommendation) */}
            {attemptFeedback && (
              <section className="panel prep-attempt-feedback" role="status">
                <div className="prep-fb-main">
                  <CheckCircle2 size={16} />
                  <div>
                    <strong>{attemptFeedback.revision_schedule_note}</strong>
                    {attemptFeedback.prerequisite_recommendation && (
                      <p>{attemptFeedback.prerequisite_recommendation}</p>
                    )}
                    {attemptFeedback.easier_problem_recommendation && (
                      <div className="prep-easier-rec">
                        <span>
                          Suggested easier warm-up:{' '}
                          <strong>{attemptFeedback.easier_problem_recommendation.title}</strong> (
                          {attemptFeedback.easier_problem_recommendation.difficulty} ·{' '}
                          {attemptFeedback.easier_problem_recommendation.platform})
                        </span>
                        <a
                          href={attemptFeedback.easier_problem_recommendation.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="cmd-btn-start"
                        >
                          Solve Warm-up <ExternalLink size={12} />
                        </a>
                      </div>
                    )}
                  </div>
                </div>
                <button
                  type="button"
                  className="icon-button"
                  aria-label="Dismiss notice"
                  onClick={() => setAttemptFeedback(null)}
                >
                  <X size={15} />
                </button>
              </section>
            )}

            {/* 1. LEARNING RESOURCES */}
            <section className="panel prep-section-card">
              <div className="prep-section-head">
                <h3>1. Learn Concepts & Practice Guides</h3>
                <span>
                  {activeTopic.resources.filter((r) => r.completed).length}/{activeTopic.resources.length} completed
                </span>
              </div>

              <div className="prep-resource-list">
                {activeTopic.resources.map((res) => (
                  <div key={res.key} className={`prep-resource-row ${res.completed ? 'is-done' : ''}`}>
                    <div className="prep-resource-copy">
                      <div className="prep-res-title-row">
                        <strong>{res.title}</strong>
                        <span className="prep-platform-pill">{res.platform}</span>
                        {res.is_premium && <span className="prep-premium-pill">Premium</span>}
                      </div>
                      {res.description && <p>{res.description}</p>}
                      <small>
                        <Clock size={11} /> ~{res.estimated_minutes} min · {res.resource_type.replace('_', ' ')}
                        {res.next_revision_at && ` · Revise ${formatShortDate(res.next_revision_at)}`}
                      </small>
                    </div>
                    <div className="prep-resource-actions">
                      {res.url && (
                        <a
                          href={res.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="cmd-btn-start"
                        >
                          Open Resource <ExternalLink size={12} />
                        </a>
                      )}
                      <button
                        type="button"
                        className={`cmd-action-chip ${res.completed ? 'cmd-action-undo' : 'cmd-action-done'}`}
                        disabled={busyResourceKey === res.key}
                        onClick={() => handleToggleResource(activeTopic, res)}
                      >
                        {res.completed ? <RotateCcw size={12} /> : <CheckCircle2 size={12} />}
                        <span>{res.completed ? 'Learned' : 'Mark Learned'}</span>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* 2. CURATED CODING PROBLEMS (DSA TRACK) */}
            {activeTopic.problems.length > 0 && (
              <section className="panel prep-section-card">
                <div className="prep-section-head">
                  <div>
                    <h3>2. Curated Coding Problems</h3>
                    <small>
                      Solve directly on LeetCode, HackerRank, or GeeksforGeeks — opening a link never auto-marks it solved.
                    </small>
                  </div>
                  <span>
                    {activeTopic.problems.filter((p) => p.solved_uniquely).length}/{activeTopic.problems.length} unique solved
                  </span>
                </div>

                <div className="prep-problem-list">
                  {activeTopic.problems.map((prob) => (
                    <div
                      key={prob.problem_key}
                      className={`prep-problem-row ${prob.solved_independently ? 'is-indep' : prob.solved_uniquely ? 'is-assisted' : ''}`}
                    >
                      <div className="prep-problem-main">
                        <div className="prep-prob-title-line">
                          <strong>{prob.title}</strong>
                          <span className={`cmd-diff-badge diff-${prob.difficulty.toLowerCase()}`}>
                            {prob.difficulty}
                          </span>
                          <span className="prep-platform-pill">
                            {prob.platform}
                            {prob.platform_problem_id ? ` #${prob.platform_problem_id}` : ''}
                          </span>
                          {prob.is_premium && <span className="prep-premium-pill">Premium</span>}
                        </div>
                        <div className="prep-prob-subline">
                          <span>{prob.subtopic}</span>
                          <span>·</span>
                          <span>~{prob.estimated_minutes} min</span>
                          <span>·</span>
                          <span className={`prep-status-text status-${prob.latest_status}`}>
                            {STATUS_LABELS[prob.latest_status] || prob.latest_status}
                          </span>
                          {prob.attempt_count > 0 && (
                            <>
                              <span>·</span>
                              <span>{prob.attempt_count} attempt(s)</span>
                            </>
                          )}
                          {prob.next_revision_at && (
                            <>
                              <span>·</span>
                              <span className={prob.revision_due ? 'prep-rev-due-text' : ''}>
                                {prob.revision_due ? 'Revision due' : `Revise ${formatShortDate(prob.next_revision_at)}`}
                              </span>
                            </>
                          )}
                        </div>
                      </div>

                      <div className="prep-problem-actions">
                        <a
                          href={prob.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="cmd-btn-start"
                        >
                          Solve Problem <ExternalLink size={12} />
                        </a>
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => setAttemptModalProblem(prob)}
                        >
                          {prob.attempt_count > 0 ? 'Log Reattempt' : 'Record Attempt'}
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* DEVELOPMENT PROJECT MILESTONES (DEVELOPMENT TRACK) */}
            {trackDetail.slug === 'development' && (
              <section className="panel prep-section-card">
                <div className="prep-section-head">
                  <div>
                    <h3>2. Project Milestones & Repository Links</h3>
                    <small>Track real engineering deliverables for {activeTopic.title} and your portfolio projects.</small>
                  </div>
                </div>

                <form className="prep-inline-form" onSubmit={handleAddMilestone}>
                  <input
                    placeholder="Project name (e.g. PlacementPath)"
                    value={msProject}
                    onChange={(e) => setMsProject(e.target.value)}
                    maxLength={150}
                    required
                  />
                  <input
                    placeholder="Milestone (e.g. Add JWT auth & integration tests)"
                    value={msTitle}
                    onChange={(e) => setMsTitle(e.target.value)}
                    maxLength={220}
                    required
                  />
                  <input
                    type="url"
                    placeholder="Repository URL (optional, https://github.com/user/repo)"
                    value={msRepo}
                    onChange={(e) => setMsRepo(e.target.value)}
                  />
                  <Button type="submit" icon={Plus} disabled={msSubmitting}>
                    {msSubmitting ? 'Adding...' : 'Add Milestone'}
                  </Button>
                </form>

                {trackDetail.development_milestones.length === 0 ? (
                  <p className="prep-muted" style={{ marginTop: 10 }}>
                    No development milestones logged yet. Add a concrete feature or testing milestone above.
                  </p>
                ) : (
                  <div className="prep-milestone-list">
                    {trackDetail.development_milestones.map((ms) => (
                      <div key={ms.id} className={`prep-resource-row ${ms.status === 'completed' ? 'is-done' : ''}`}>
                        <div className="prep-resource-copy">
                          <div className="prep-res-title-row">
                            <strong>{ms.milestone_title}</strong>
                            <span className="prep-platform-pill">{ms.project_name}</span>
                            <span className={`prep-mastery-pill ${ms.status === 'completed' ? 'band-proficient' : 'band-practising'}`}>
                              {ms.status.replace('_', ' ')}
                            </span>
                          </div>
                          {ms.repository_url && (
                            <small>
                              <a href={ms.repository_url} target="_blank" rel="noopener noreferrer">
                                {ms.repository_url} <ExternalLink size={10} />
                              </a>
                            </small>
                          )}
                        </div>
                        <div className="prep-resource-actions">
                          <button
                            type="button"
                            className={`cmd-action-chip ${ms.status === 'completed' ? 'cmd-action-undo' : 'cmd-action-done'}`}
                            onClick={() => handleCycleMilestoneStatus(ms)}
                          >
                            <CheckCircle2 size={12} />
                            <span>{ms.status === 'completed' ? 'Completed' : 'Mark Complete'}</span>
                          </button>
                          <button
                            type="button"
                            className="cmd-action-icon"
                            aria-label="Delete milestone"
                            onClick={() => handleDeleteMilestone(ms.id)}
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            )}

            {/* COMMUNICATION PRACTICE LOG (COMMUNICATION TRACK) */}
            {trackDetail.slug === 'communication' && (
              <section className="panel prep-section-card">
                <div className="prep-section-head">
                  <div>
                    <h3>2. Record Speaking & HR Practice Session</h3>
                    <small>{trackDetail.communication_disclaimer}</small>
                  </div>
                </div>

                <div className="prep-comm-disclaimer">
                  <AlertCircle size={14} />
                  <span>{trackDetail.communication_disclaimer}</span>
                </div>

                <form className="prep-comm-form" onSubmit={handleLogCommSession}>
                  <input
                    placeholder={`Prompt practised for ${activeTopic.title} (e.g. 60s JAM on Clean Code)`}
                    value={commPrompt}
                    onChange={(e) => setCommPrompt(e.target.value)}
                    maxLength={220}
                    required
                  />
                  <div className="prep-comm-row">
                    <label className="form-field">
                      <span>Minutes</span>
                      <input
                        type="number"
                        min={1}
                        max={180}
                        value={commMinutes}
                        onChange={(e) => setCommMinutes(e.target.value)}
                      />
                    </label>
                    <label className="form-field">
                      <span>Self-Confidence (1–5)</span>
                      <select value={commConfidence} onChange={(e) => setCommConfidence(e.target.value)}>
                        <option value="1">1 — Needs practice</option>
                        <option value="2">2 — Hesitant</option>
                        <option value="3">3 — Clear basics</option>
                        <option value="4">4 — Confident</option>
                        <option value="5">5 — Interview-ready</option>
                      </select>
                    </label>
                    <label className="form-field" style={{ flex: 2 }}>
                      <span>Improvement Notes</span>
                      <input
                        placeholder="e.g. Reduce filler words, quantify project latency impact"
                        value={commNotes}
                        onChange={(e) => setCommNotes(e.target.value)}
                      />
                    </label>
                    <Button type="submit" icon={Plus} disabled={commSubmitting}>
                      {commSubmitting ? 'Logging...' : 'Log Session'}
                    </Button>
                  </div>
                </form>

                {trackDetail.communication_sessions.length > 0 && (
                  <div className="prep-milestone-list">
                    {trackDetail.communication_sessions.map((s) => (
                      <div key={s.id} className="prep-resource-row">
                        <div className="prep-resource-copy">
                          <div className="prep-res-title-row">
                            <strong>{s.prompt_title}</strong>
                            <span className="prep-platform-pill">{s.duration_minutes} min</span>
                            <span className="prep-mastery-pill band-practising">
                              Confidence {s.confidence_rating}/5
                            </span>
                          </div>
                          {s.improvement_notes && <p>{s.improvement_notes}</p>}
                          <small>Practised {formatShortDate(s.practiced_at)}</small>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            )}
          </section>
        </div>
      ) : null}

      {/* GRANULAR CODING ATTEMPT MODAL */}
      {attemptModalProblem && (
        <AttemptModal
          problem={attemptModalProblem}
          token={token}
          notify={notify}
          onClose={() => setAttemptModalProblem(null)}
          onSaved={async (result) => {
            setAttemptModalProblem(null)
            setAttemptFeedback(result)
            await refreshCurrentTrack()
            refreshDsaProblems?.()
            refreshActivities?.()
          }}
        />
      )}
    </div>
  )
}

export default PreparationHubPage
