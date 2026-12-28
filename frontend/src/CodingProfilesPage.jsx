import { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Code2,
  ExternalLink,
  Info,
  Link2,
  Pencil,
  Plus,
  RefreshCw,
  ShieldAlert,
  Target,
  Trash2,
  Trophy,
  X,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  PageHeading,
  ProgressBar,
  StatCard,
} from './components.jsx'

import {
  connectCodingProfile,
  disconnectCodingProfile,
  getCodingProfilesSummary,
  syncCodingProfile,
  updateCodingProfile,
} from './services/api.js'

import './CodingProfilesPage.css'

const USERNAME_REGEX = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/

const PLATFORM_META = {
  leetcode: {
    badge: 'LC',
    accent: 'orange',
    shortNote: 'Public GraphQL sync',
  },
  geeksforgeeks: {
    badge: 'GFG',
    accent: 'green',
    shortNote: 'Profile link + manual tracking',
  },
  hackerrank: {
    badge: 'HR',
    accent: 'blue',
    shortNote: 'Profile link + manual tracking',
  },
}

function formatTimestamp(isoString) {
  if (!isoString) return 'Not synced yet'

  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return 'Unknown'

  return date.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

function parseOptionalInt(raw) {
  const trimmed = String(raw ?? '').trim()
  if (!trimmed) return null
  const num = Number(trimmed)
  if (!Number.isInteger(num)) return Number.NaN
  return num
}

function ConnectProfileDialog({
  availablePlatforms,
  initialPlatform,
  onConnect,
  onClose,
  submitting,
}) {
  const [platform, setPlatform] = useState(
    initialPlatform || availablePlatforms[0]?.id || 'leetcode'
  )
  const [username, setUsername] = useState('')
  const [targetSolved, setTargetSolved] = useState('')
  const [easySolved, setEasySolved] = useState('')
  const [mediumSolved, setMediumSolved] = useState('')
  const [hardSolved, setHardSolved] = useState('')
  const [totalSolved, setTotalSolved] = useState('')
  const [error, setError] = useState('')

  const selectedPlatform = availablePlatforms.find((item) => item.id === platform)
  const isManual = selectedPlatform && !selectedPlatform.supports_auto_sync

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    const cleanedUsername = username.trim().replace(/^@/, '')
    if (!cleanedUsername || !USERNAME_REGEX.test(cleanedUsername)) {
      setError(
        'Enter a valid handle using letters, numbers, dots, underscores, or hyphens.'
      )
      return
    }

    const parsedTarget = parseOptionalInt(targetSolved)
    if (
      parsedTarget !== null &&
      (Number.isNaN(parsedTarget) || parsedTarget < 1 || parsedTarget > 10000)
    ) {
      setError('Goal must be a whole number between 1 and 10,000.')
      return
    }

    const payload = {
      platform,
      username: cleanedUsername,
      target_solved: parsedTarget,
    }

    if (isManual) {
      const parsedEasy = parseOptionalInt(easySolved)
      const parsedMedium = parseOptionalInt(mediumSolved)
      const parsedHard = parseOptionalInt(hardSolved)
      const parsedTotal = parseOptionalInt(totalSolved)

      for (const [label, val] of [
        ['Easy solved', parsedEasy],
        ['Medium solved', parsedMedium],
        ['Hard solved', parsedHard],
        ['Total solved', parsedTotal],
      ]) {
        if (val !== null && (Number.isNaN(val) || val < 0 || val > 50000)) {
          setError(`${label} must be a non-negative whole number.`)
          return
        }
      }

      const sumBreakdown =
        (parsedEasy || 0) + (parsedMedium || 0) + (parsedHard || 0)
      if (parsedTotal !== null && parsedTotal < sumBreakdown) {
        setError('Total solved cannot be less than Easy + Medium + Hard.')
        return
      }

      if (parsedEasy !== null) payload.easy_solved = parsedEasy
      if (parsedMedium !== null) payload.medium_solved = parsedMedium
      if (parsedHard !== null) payload.hard_solved = parsedHard
      if (parsedTotal !== null) payload.total_solved = parsedTotal
    }

    try {
      await onConnect(payload)
    } catch (err) {
      setError(err.message || 'Unable to connect coding profile.')
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !submitting) onClose()
      }}
    >
      <section
        className="form-dialog coding-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="connect-profile-title"
      >
        <div className="dialog-heading">
          <h2 id="connect-profile-title">Connect coding profile</h2>
          <button
            type="button"
            className="icon-button"
            aria-label="Close dialog"
            disabled={submitting}
            onClick={onClose}
          >
            <X size={19} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="dialog-fields">
            <label className="form-field field-wide">
              <span>
                Platform <i>*</i>
              </span>
              <select
                value={platform}
                disabled={submitting}
                onChange={(event) => {
                  setPlatform(event.target.value)
                  setError('')
                }}
              >
                {availablePlatforms.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.display_name} (
                    {item.supports_auto_sync ? 'Public auto-sync' : 'Manual tracking'}
                    )
                  </option>
                ))}
              </select>
            </label>

            <label className="form-field field-wide">
              <span>
                Public username / handle <i>*</i>
              </span>
              <input
                type="text"
                required
                maxLength={100}
                disabled={submitting}
                placeholder={selectedPlatform?.username_hint || 'Enter username'}
                value={username}
                onChange={(event) => setUsername(event.target.value)}
              />
            </label>

            <label className="form-field field-wide">
              <span>Target solved goal (optional)</span>
              <input
                type="number"
                min={1}
                max={10000}
                step={1}
                disabled={submitting}
                placeholder="e.g. 250"
                value={targetSolved}
                onChange={(event) => setTargetSolved(event.target.value)}
              />
            </label>

            {isManual && (
              <>
                <div className="field-wide coding-manual-divider">
                  <strong>Optional current solved counts</strong>
                  <span>Leave blank to update later; total auto-calculates from difficulty counts if omitted.</span>
                </div>

                <label className="form-field">
                  <span>Easy solved</span>
                  <input
                    type="number"
                    min={0}
                    max={50000}
                    step={1}
                    disabled={submitting}
                    placeholder="0"
                    value={easySolved}
                    onChange={(event) => setEasySolved(event.target.value)}
                  />
                </label>

                <label className="form-field">
                  <span>Medium solved</span>
                  <input
                    type="number"
                    min={0}
                    max={50000}
                    step={1}
                    disabled={submitting}
                    placeholder="0"
                    value={mediumSolved}
                    onChange={(event) => setMediumSolved(event.target.value)}
                  />
                </label>

                <label className="form-field">
                  <span>Hard solved</span>
                  <input
                    type="number"
                    min={0}
                    max={50000}
                    step={1}
                    disabled={submitting}
                    placeholder="0"
                    value={hardSolved}
                    onChange={(event) => setHardSolved(event.target.value)}
                  />
                </label>

                <label className="form-field">
                  <span>Total solved</span>
                  <input
                    type="number"
                    min={0}
                    max={50000}
                    step={1}
                    disabled={submitting}
                    placeholder="Auto-summed"
                    value={totalSolved}
                    onChange={(event) => setTotalSolved(event.target.value)}
                  />
                </label>
              </>
            )}
          </div>

          {selectedPlatform && (
            <div className="coding-dialog-note">
              <Info size={15} />
              <span>{selectedPlatform.integration_note}</span>
            </div>
          )}

          {error && (
            <div className="form-error" role="alert">
              {error}
            </div>
          )}

          <div className="dialog-actions">
            <Button
              type="button"
              variant="subtle"
              disabled={submitting}
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button type="submit" icon={Link2} disabled={submitting}>
              {submitting
                ? platform === 'leetcode'
                  ? 'Syncing LeetCode...'
                  : 'Connecting...'
                : platform === 'leetcode'
                  ? 'Connect & sync'
                  : 'Connect profile'}
            </Button>
          </div>
        </form>
      </section>
    </div>
  )
}

function EditProfileDialog({ profile, onSave, onClose, submitting }) {
  const isManual = !profile.supports_auto_sync
  const [username, setUsername] = useState(profile.username || '')
  const [targetSolved, setTargetSolved] = useState(
    profile.target_solved != null ? String(profile.target_solved) : ''
  )
  const [easySolved, setEasySolved] = useState(
    profile.easy_solved != null ? String(profile.easy_solved) : ''
  )
  const [mediumSolved, setMediumSolved] = useState(
    profile.medium_solved != null ? String(profile.medium_solved) : ''
  )
  const [hardSolved, setHardSolved] = useState(
    profile.hard_solved != null ? String(profile.hard_solved) : ''
  )
  const initialSum =
    (profile.easy_solved || 0) +
    (profile.medium_solved || 0) +
    (profile.hard_solved || 0)
  const [totalSolved, setTotalSolved] = useState(
    profile.total_solved != null ? String(profile.total_solved) : ''
  )
  const [customTotal, setCustomTotal] = useState(
    profile.total_solved != null && profile.total_solved > initialSum
  )
  const [error, setError] = useState('')

  function handleDifficultyChange(nextEasy, nextMedium, nextHard) {
    setEasySolved(nextEasy)
    setMediumSolved(nextMedium)
    setHardSolved(nextHard)
    if (!customTotal) {
      const e = parseOptionalInt(nextEasy)
      const m = parseOptionalInt(nextMedium)
      const h = parseOptionalInt(nextHard)
      const anyFilled =
        String(nextEasy).trim() !== '' ||
        String(nextMedium).trim() !== '' ||
        String(nextHard).trim() !== ''
      if (anyFilled && !Number.isNaN(e) && !Number.isNaN(m) && !Number.isNaN(h)) {
        setTotalSolved(String((e || 0) + (m || 0) + (h || 0)))
      } else if (!anyFilled) {
        setTotalSolved('')
      }
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    const cleanedUsername = username.trim().replace(/^@/, '')
    if (!cleanedUsername || !USERNAME_REGEX.test(cleanedUsername)) {
      setError(
        'Enter a valid handle using letters, numbers, dots, underscores, or hyphens.'
      )
      return
    }

    const parsedTarget = parseOptionalInt(targetSolved)
    if (
      parsedTarget !== null &&
      (Number.isNaN(parsedTarget) || parsedTarget < 1 || parsedTarget > 10000)
    ) {
      setError('Goal must be a whole number between 1 and 10,000.')
      return
    }

    const payload = {
      username: cleanedUsername,
      target_solved: parsedTarget,
    }

    if (isManual) {
      const parsedEasy = parseOptionalInt(easySolved)
      const parsedMedium = parseOptionalInt(mediumSolved)
      const parsedHard = parseOptionalInt(hardSolved)
      const parsedTotal = parseOptionalInt(totalSolved)

      for (const [label, val] of [
        ['Easy solved', parsedEasy],
        ['Medium solved', parsedMedium],
        ['Hard solved', parsedHard],
        ['Total solved', parsedTotal],
      ]) {
        if (val !== null && (Number.isNaN(val) || val < 0 || val > 50000)) {
          setError(`${label} must be a non-negative whole number.`)
          return
        }
      }

      const sumBreakdown =
        (parsedEasy || 0) + (parsedMedium || 0) + (parsedHard || 0)
      if (parsedTotal !== null && parsedTotal < sumBreakdown) {
        setError('Total solved cannot be less than Easy + Medium + Hard.')
        return
      }

      payload.easy_solved = parsedEasy
      payload.medium_solved = parsedMedium
      payload.hard_solved = parsedHard
      payload.total_solved = parsedTotal
    }

    try {
      await onSave(profile.id, payload)
    } catch (err) {
      setError(err.message || 'Unable to update coding profile.')
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !submitting) onClose()
      }}
    >
      <section
        className="form-dialog coding-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="edit-profile-title"
      >
        <div className="dialog-heading">
          <h2 id="edit-profile-title">
            {isManual
              ? `Update ${profile.platform_name} progress`
              : `Edit ${profile.platform_name} settings`}
          </h2>
          <button
            type="button"
            className="icon-button"
            aria-label="Close dialog"
            disabled={submitting}
            onClick={onClose}
          >
            <X size={19} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="dialog-fields">
            <label className="form-field field-wide">
              <span>
                Public username <i>*</i>
              </span>
              <input
                type="text"
                required
                maxLength={100}
                disabled={submitting}
                value={username}
                onChange={(event) => setUsername(event.target.value)}
              />
            </label>

            <label className="form-field field-wide">
              <span>Solved problems goal (leave blank to clear)</span>
              <input
                type="number"
                min={1}
                max={10000}
                step={1}
                disabled={submitting}
                placeholder="e.g. 200"
                value={targetSolved}
                onChange={(event) => setTargetSolved(event.target.value)}
              />
            </label>

            {isManual ? (
              <>
                <div className="field-wide coding-manual-divider">
                  <strong>Manual problem counts</strong>
                  <span>Enter counts from your public {profile.platform_name} profile.</span>
                </div>

                <label className="form-field">
                  <span>Easy solved</span>
                  <input
                    type="number"
                    min={0}
                    max={50000}
                    step={1}
                    disabled={submitting}
                    value={easySolved}
                    onChange={(event) =>
                      handleDifficultyChange(
                        event.target.value,
                        mediumSolved,
                        hardSolved
                      )
                    }
                  />
                </label>

                <label className="form-field">
                  <span>Medium solved</span>
                  <input
                    type="number"
                    min={0}
                    max={50000}
                    step={1}
                    disabled={submitting}
                    value={mediumSolved}
                    onChange={(event) =>
                      handleDifficultyChange(
                        easySolved,
                        event.target.value,
                        hardSolved
                      )
                    }
                  />
                </label>

                <label className="form-field">
                  <span>Hard solved</span>
                  <input
                    type="number"
                    min={0}
                    max={50000}
                    step={1}
                    disabled={submitting}
                    value={hardSolved}
                    onChange={(event) =>
                      handleDifficultyChange(
                        easySolved,
                        mediumSolved,
                        event.target.value
                      )
                    }
                  />
                </label>

                <label className="form-field">
                  <span>Total solved</span>
                  <input
                    type="number"
                    min={0}
                    max={50000}
                    step={1}
                    disabled={submitting}
                    placeholder="Auto-summed"
                    value={totalSolved}
                    onChange={(event) => {
                      const val = event.target.value
                      setTotalSolved(val)
                      setCustomTotal(val.trim() !== '')
                    }}
                  />
                </label>
              </>
            ) : (
              <div className="field-wide coding-dialog-note">
                <Info size={15} />
                <span>
                  LeetCode solved counts are synchronized directly from your public
                  profile and cannot be edited manually. Changing the handle will
                  re-sync automatically.
                </span>
              </div>
            )}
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
              disabled={submitting}
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? 'Saving...' : 'Save changes'}
            </Button>
          </div>
        </form>
      </section>
    </div>
  )
}

export default function CodingProfilesPage({
  token,
  notify,
  search = '',
  refreshActivities,
}) {
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadCount, setReloadCount] = useState(0)

  const [connectDialogPlatform, setConnectDialogPlatform] = useState(null)
  const [editingProfile, setEditingProfile] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [syncingId, setSyncingId] = useState(null)
  const [disconnectingId, setDisconnectingId] = useState(null)

  const reloadSummary = useCallback(() => {
    setReloadCount((current) => current + 1)
  }, [])

  useEffect(() => {
    let active = true

    async function fetchSummary() {
      try {
        const result = await getCodingProfilesSummary(token)
        if (active) {
          setSummary(result)
          setError('')
        }
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to load connected coding profiles.')
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    fetchSummary()

    return () => {
      active = false
    }
  }, [token, reloadCount])

  const profiles = summary?.profiles || []
  const platforms = summary?.platforms || []
  const connectedIds = new Set(profiles.map((profile) => profile.platform))
  const availablePlatforms = platforms.filter((item) => !connectedIds.has(item.id))

  const normalizedQuery = search.trim().toLowerCase()
  const filteredProfiles = profiles.filter((profile) => {
    if (!normalizedQuery) return true
    return (
      profile.platform_name.toLowerCase().includes(normalizedQuery) ||
      profile.username.toLowerCase().includes(normalizedQuery) ||
      profile.sync_mode.toLowerCase().includes(normalizedQuery)
    )
  })

  async function handleConnect(payload) {
    setSubmitting(true)
    try {
      const created = await connectCodingProfile(token, payload)
      setConnectDialogPlatform(null)
      notify(
        created.supports_auto_sync
          ? `Connected and synced ${created.platform_name} (@${created.username}).`
          : `Connected ${created.platform_name} (@${created.username}).`
      )
      reloadSummary()
      refreshActivities?.()
    } finally {
      setSubmitting(false)
    }
  }

  async function handleSync(profile) {
    if (syncingId !== null) return
    setSyncingId(profile.id)

    try {
      const updated = await syncCodingProfile(token, profile.id)
      notify(
        `Synced ${updated.platform_name}: ${updated.total_solved ?? 0} total solved.`
      )
      reloadSummary()
      refreshActivities?.()
    } catch (err) {
      notify(err.message || `Unable to sync ${profile.platform_name}.`, 'error')
      reloadSummary()
    } finally {
      setSyncingId(null)
    }
  }

  async function handleUpdate(profileId, payload) {
    setSubmitting(true)
    try {
      const updated = await updateCodingProfile(token, profileId, payload)
      setEditingProfile(null)
      notify(`Updated ${updated.platform_name} profile.`)
      reloadSummary()
      refreshActivities?.()
    } finally {
      setSubmitting(false)
    }
  }

  async function handleDisconnect(profile) {
    if (disconnectingId !== null) return
    const confirmed = window.confirm(
      `Disconnect your ${profile.platform_name} profile (@${profile.username})? Stored stats for this platform will be removed.`
    )
    if (!confirmed) return

    setDisconnectingId(profile.id)
    try {
      await disconnectCodingProfile(token, profile.id)
      notify(`Disconnected ${profile.platform_name} profile.`)
      reloadSummary()
    } catch (err) {
      notify(
        err.message || `Unable to disconnect ${profile.platform_name}.`,
        'error'
      )
    } finally {
      setDisconnectingId(null)
    }
  }

  const combinedTotal = summary?.combined_total_solved ?? 0
  const combinedEasy = summary?.combined_easy_solved ?? 0
  const combinedMedium = summary?.combined_medium_solved ?? 0
  const combinedHard = summary?.combined_hard_solved ?? 0
  const combinedTarget = summary?.combined_target_solved ?? 0
  const overallGoalProgress = summary?.overall_goal_progress_percent

  return (
    <>
      <PageHeading
        eyebrow="EXTERNAL PLATFORMS"
        title="Coding Profiles"
        description="Link your coding handles, synchronize public LeetCode statistics, and track problem-solving goals across platforms."
        action={
          availablePlatforms.length > 0 && (
            <Button
              icon={Plus}
              disabled={loading || submitting}
              onClick={() => setConnectDialogPlatform(availablePlatforms[0].id)}
            >
              Connect profile
            </Button>
          )
        }
      />

      {loading ? (
        <section className="panel coding-state-panel" role="status">
          <RefreshCw size={18} className="spin-icon" />
          <span>Loading your connected coding profiles...</span>
        </section>
      ) : error ? (
        <section className="panel coding-state-panel coding-error-panel" role="alert">
          <AlertCircle size={18} />
          <div>
            <strong>Unable to load coding profiles</strong>
            <p>{error}</p>
          </div>
          <Button
            variant="secondary"
            onClick={() => {
              setLoading(true)
              reloadSummary()
            }}
          >
            Try again
          </Button>
        </section>
      ) : (
        <>
          <div className="stats-grid">
            <StatCard
              icon={Code2}
              label="Total solved (linked)"
              value={combinedTotal}
              meta={`${combinedEasy}E · ${combinedMedium}M · ${combinedHard}H`}
              accent="purple"
            />

            <StatCard
              icon={Link2}
              label="Connected platforms"
              value={`${summary.connected_count} / ${platforms.length}`}
              meta={`${summary.auto_synced_count} auto-sync · ${summary.manual_count} manual`}
              accent="blue"
            />

            <StatCard
              icon={Target}
              label="Combined goal progress"
              value={
                overallGoalProgress !== null ? `${overallGoalProgress}%` : 'No goal'
              }
              meta={
                combinedTarget > 0
                  ? `${combinedTotal} of ${combinedTarget} target`
                  : 'Set per-platform targets'
              }
              accent="green"
            />

            <StatCard
              icon={Trophy}
              label="Medium & Hard solved"
              value={combinedMedium + combinedHard}
              meta={
                combinedTotal > 0
                  ? `${Math.round(((combinedMedium + combinedHard) / combinedTotal) * 100)}% of linked total`
                  : 'Sync or log progress to view'
              }
              accent="orange"
            />
          </div>

          <section className="coding-transparency-banner" aria-label="Account linking notice">
            <ShieldAlert size={17} />
            <div>
              <strong>Linked usernames vs. verified ownership:</strong> Connecting a
              username links a public profile for progress tracking and does not
              verify account ownership. LeetCode statistics are fetched from its
              public GraphQL endpoint; GeeksforGeeks and HackerRank use direct
              profile links with manual progress tracking because they do not offer
              official public statistics APIs.
            </div>
          </section>

          {filteredProfiles.length > 0 ? (
            <section className="coding-profiles-grid" aria-label="Connected coding profiles">
              {filteredProfiles.map((profile) => {
                const meta = PLATFORM_META[profile.platform] || {
                  badge: profile.platform.slice(0, 2).toUpperCase(),
                  accent: 'purple',
                  shortNote: profile.sync_mode,
                }
                const easy = profile.easy_solved ?? 0
                const medium = profile.medium_solved ?? 0
                const hard = profile.hard_solved ?? 0
                const breakdownSum = easy + medium + hard
                const isSyncing = syncingId === profile.id
                const isDisconnecting = disconnectingId === profile.id
                const cardBusy = isSyncing || isDisconnecting || submitting

                return (
                  <article className="panel coding-profile-card" key={profile.id}>
                    <div className="coding-card-header">
                      <div className="coding-platform-identity">
                        <div className={`coding-platform-badge badge-${meta.accent}`}>
                          {meta.badge}
                        </div>
                        <div className="coding-platform-titles">
                          <div className="coding-title-row">
                            <h2>{profile.platform_name}</h2>
                            <span
                              className={`coding-mode-pill ${
                                profile.supports_auto_sync
                                  ? 'mode-auto'
                                  : 'mode-manual'
                              }`}
                            >
                              {profile.supports_auto_sync
                                ? 'Public auto-sync'
                                : 'Manual tracking'}
                            </span>
                          </div>
                          <a
                            className="coding-handle-link"
                            href={profile.profile_url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            @{profile.username}
                            <ExternalLink size={12} />
                          </a>
                        </div>
                      </div>

                      <span
                        className="coding-ownership-pill"
                        title="Username is self-declared and not verified via platform OAuth"
                      >
                        {profile.is_verified ? 'Verified' : 'Unverified handle'}
                      </span>
                    </div>

                    <div className="coding-stats-body">
                      <div className="coding-total-block">
                        <span>Total solved</span>
                        <strong>
                          {profile.total_solved !== null ? profile.total_solved : '—'}
                        </strong>
                      </div>

                      <div className="coding-difficulty-grid">
                        <div className="coding-diff-item diff-easy">
                          <span>Easy</span>
                          <strong>
                            {profile.easy_solved !== null ? profile.easy_solved : '—'}
                          </strong>
                        </div>
                        <div className="coding-diff-item diff-medium">
                          <span>Medium</span>
                          <strong>
                            {profile.medium_solved !== null
                              ? profile.medium_solved
                              : '—'}
                          </strong>
                        </div>
                        <div className="coding-diff-item diff-hard">
                          <span>Hard</span>
                          <strong>
                            {profile.hard_solved !== null ? profile.hard_solved : '—'}
                          </strong>
                        </div>
                      </div>
                    </div>

                    {breakdownSum > 0 && (
                      <div
                        className="coding-stacked-bar"
                        aria-label={`Difficulty distribution: ${easy} Easy, ${medium} Medium, ${hard} Hard`}
                      >
                        <div
                          className="stack-easy"
                          style={{ width: `${(easy / breakdownSum) * 100}%` }}
                          title={`Easy: ${easy}`}
                        />
                        <div
                          className="stack-medium"
                          style={{ width: `${(medium / breakdownSum) * 100}%` }}
                          title={`Medium: ${medium}`}
                        />
                        <div
                          className="stack-hard"
                          style={{ width: `${(hard / breakdownSum) * 100}%` }}
                          title={`Hard: ${hard}`}
                        />
                      </div>
                    )}

                    <div className="coding-goal-section">
                      <div className="coding-goal-header">
                        <span>
                          <Target size={13} />
                          {profile.target_solved
                            ? `Goal: ${profile.total_solved ?? 0} / ${profile.target_solved} solved`
                            : 'No problem goal set yet'}
                        </span>
                        {profile.goal_progress_percent !== null && (
                          <strong>{profile.goal_progress_percent}%</strong>
                        )}
                      </div>
                      {profile.target_solved ? (
                        <ProgressBar
                          value={profile.goal_progress_percent ?? 0}
                          size="small"
                        />
                      ) : (
                        <button
                          type="button"
                          className="text-button"
                          disabled={cardBusy}
                          onClick={() => setEditingProfile(profile)}
                        >
                          Set a goal for {profile.platform_name}
                        </button>
                      )}
                    </div>

                    {profile.last_sync_error && (
                      <div className="coding-sync-warning" role="alert">
                        <AlertCircle size={14} />
                        <span>
                          Last refresh failed: {profile.last_sync_error} (showing
                          last saved stats)
                        </span>
                      </div>
                    )}

                    <div className="coding-card-footer">
                      <div className="coding-sync-meta">
                        <CheckCircle2 size={13} />
                        <span>
                          {profile.supports_auto_sync ? 'Synced: ' : 'Updated: '}
                          {formatTimestamp(profile.last_synced)}
                        </span>
                      </div>

                      <div className="coding-card-actions">
                        {profile.supports_auto_sync && (
                          <Button
                            type="button"
                            variant="secondary"
                            disabled={cardBusy}
                            onClick={() => handleSync(profile)}
                          >
                            <RefreshCw
                              size={14}
                              className={isSyncing ? 'spin-icon' : ''}
                            />
                            {isSyncing ? 'Syncing...' : 'Refresh'}
                          </Button>
                        )}

                        <Button
                          type="button"
                          variant="subtle"
                          icon={Pencil}
                          disabled={cardBusy}
                          onClick={() => setEditingProfile(profile)}
                        >
                          {profile.supports_auto_sync ? 'Edit' : 'Update stats'}
                        </Button>

                        <button
                          type="button"
                          className="icon-button delete-action"
                          aria-label={`Disconnect ${profile.platform_name}`}
                          title="Disconnect profile"
                          disabled={cardBusy}
                          onClick={() => handleDisconnect(profile)}
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </div>
                  </article>
                )
              })}
            </section>
          ) : profiles.length === 0 ? (
            <section className="panel">
              <EmptyState
                icon={Link2}
                title="No coding profiles connected yet"
                message="Connect your LeetCode account to automatically sync public solved counts, or link GeeksforGeeks and HackerRank to track goals in one place."
                action={
                  availablePlatforms.length > 0 && (
                    <Button
                      icon={Plus}
                      onClick={() => setConnectDialogPlatform('leetcode')}
                    >
                      Connect LeetCode
                    </Button>
                  )
                }
              />
            </section>
          ) : (
            <section className="panel">
              <EmptyState
                icon={Link2}
                title="No matching coding profiles"
                message="Try clearing your search query to view all connected profiles."
              />
            </section>
          )}

          {availablePlatforms.length > 0 && (
            <section className="coding-available-section">
              <div className="coding-section-header">
                <h2>Available platforms</h2>
                <p>Add additional coding profiles to centralize your preparation metrics.</p>
              </div>

              <div className="coding-available-grid">
                {availablePlatforms.map((platform) => {
                  const meta = PLATFORM_META[platform.id] || {
                    badge: platform.id.slice(0, 2).toUpperCase(),
                    accent: 'purple',
                  }
                  return (
                    <article className="panel coding-available-card" key={platform.id}>
                      <div className="coding-available-top">
                        <div className={`coding-platform-badge badge-${meta.accent}`}>
                          {meta.badge}
                        </div>
                        <div>
                          <h3>{platform.display_name}</h3>
                          <span
                            className={`coding-mode-pill ${
                              platform.supports_auto_sync
                                ? 'mode-auto'
                                : 'mode-manual'
                            }`}
                          >
                            {platform.supports_auto_sync
                              ? 'Public GraphQL sync'
                              : 'Link + manual tracking'}
                          </span>
                        </div>
                      </div>
                      <p>{platform.integration_note}</p>
                      <Button
                        type="button"
                        variant="secondary"
                        icon={Plus}
                        disabled={submitting}
                        onClick={() => setConnectDialogPlatform(platform.id)}
                      >
                        Connect {platform.display_name}
                      </Button>
                    </article>
                  )
                })}
              </div>
            </section>
          )}
        </>
      )}

      {connectDialogPlatform && availablePlatforms.length > 0 && (
        <ConnectProfileDialog
          availablePlatforms={availablePlatforms}
          initialPlatform={connectDialogPlatform}
          onConnect={handleConnect}
          onClose={() => setConnectDialogPlatform(null)}
          submitting={submitting}
        />
      )}

      {editingProfile && (
        <EditProfileDialog
          profile={editingProfile}
          onSave={handleUpdate}
          onClose={() => setEditingProfile(null)}
          submitting={submitting}
        />
      )}
    </>
  )
}
