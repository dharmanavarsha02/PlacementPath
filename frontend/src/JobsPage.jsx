import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  Bookmark,
  BookmarkCheck,
  BriefcaseBusiness,
  Building2,
  Calendar,
  CheckCircle2,
  Clock,
  Compass,
  ExternalLink,
  Filter,
  Globe,
  IndianRupee,
  Info,
  MapPin,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Sparkles,
  Target,
  Trash2,
  X,
  Zap,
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
  applyJobLearningTask,
  applyJobMissingSkill,
  deleteManualJobOpportunity,
  discoverJobs,
  importJobOpportunity,
  saveJobOpportunity,
  syncPublicJobFeeds,
  trackJobInApplications,
  unsaveJobOpportunity,
} from './services/api.js'

import './JobsPage.css'

const ROLE_OPTIONS = [
  'All',
  'Software Developer',
  'Backend Developer',
  'Frontend Developer',
  'Full Stack Developer',
  'Data Analyst',
  'Machine Learning Engineer',
]

const TYPE_OPTIONS = ['All', 'Internship', 'Full-Time', 'Apprenticeship']
const EXPERIENCE_OPTIONS = ['All', 'Internship', 'Fresher', 'Entry-Level (0-2 yrs)', 'Junior']
const WORK_MODE_OPTIONS = ['All', 'Remote', 'Hybrid', 'On-site']

const INITIAL_FILTERS = {
  q: '',
  role: 'All',
  opportunity_type: 'All',
  experience_level: 'All',
  work_mode: 'All',
  location: '',
  skill: '',
  has_compensation: false,
  saved_only: false,
  include_expired: false,
}

const INITIAL_IMPORT_FORM = {
  title: '',
  company_name: '',
  location: 'Bengaluru, India',
  country: 'India',
  opportunity_type: 'Internship',
  experience_level: 'Internship',
  work_mode: 'Hybrid',
  compensation_text: '',
  required_skills: '',
  apply_url: '',
  application_deadline: '',
  source_name: 'Official Company Careers',
  description: '',
}

function formatDateTime(isoValue) {
  if (!isoValue) return 'Not synced yet'
  const date = new Date(isoValue)
  if (Number.isNaN(date.getTime())) return 'Recently updated'
  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function getScoreTone(score) {
  if (score >= 75) return 'high'
  if (score >= 50) return 'mid'
  return 'low'
}

export function JobsPage({
  token,
  notify,
  search = '',
  onNavigate,
  refreshSkills,
  refreshApplications,
  refreshActivities,
  initialSavedOnly = false,
}) {
  const [filters, setFilters] = useState(() => ({
    ...INITIAL_FILTERS,
    saved_only: Boolean(initialSavedOnly),
  }))
  const [discovery, setDiscovery] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [syncing, setSyncing] = useState(false)
  const [syncSummary, setSyncSummary] = useState(null)

  const [importOpen, setImportOpen] = useState(false)
  const [importForm, setImportForm] = useState(INITIAL_IMPORT_FORM)
  const [importing, setImporting] = useState(false)
  const [importError, setImportError] = useState('')

  const [busyOppId, setBusyOppId] = useState(null)
  const [expandedIds, setExpandedIds] = useState({})
  const [addedSkills, setAddedSkills] = useState({})
  const [addedRoadmapSkills, setAddedRoadmapSkills] = useState({})

  const effectiveQuery = filters.q.trim() || search.trim()

  const loadOpportunities = useCallback(async (activeFilters) => {
    if (!token) return
    setLoading(true)
    setError('')
    try {
      const result = await discoverJobs(token, activeFilters)
      setDiscovery(result)
    } catch (err) {
      setError(err.message || 'Unable to load job opportunities.')
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadOpportunities({
        ...filters,
        q: effectiveQuery,
      })
    }, 180)
    return () => window.clearTimeout(timer)
  }, [filters, effectiveQuery, loadOpportunities])

  const activeFilterCount = useMemo(() => {
    let count = 0
    if (filters.q.trim()) count += 1
    if (filters.role !== 'All') count += 1
    if (filters.opportunity_type !== 'All') count += 1
    if (filters.experience_level !== 'All') count += 1
    if (filters.work_mode !== 'All') count += 1
    if (filters.location.trim()) count += 1
    if (filters.skill.trim()) count += 1
    if (filters.has_compensation) count += 1
    if (filters.saved_only) count += 1
    if (filters.include_expired) count += 1
    return count
  }, [filters])

  async function handleSyncFeeds() {
    if (syncing) return
    setSyncing(true)
    setSyncSummary(null)
    try {
      const result = await syncPublicJobFeeds(token)
      setSyncSummary(result)
      notify(result.message, result.providers_succeeded.length > 0 ? 'success' : 'error')
      await loadOpportunities({ ...filters, q: effectiveQuery })
    } catch (err) {
      notify(err.message || 'Unable to sync public job feeds.', 'error')
    } finally {
      setSyncing(false)
    }
  }

  async function handleImportSubmit(event) {
    event.preventDefault()
    if (importing) return
    setImportError('')

    if (!importForm.title.trim() || !importForm.company_name.trim() || !importForm.apply_url.trim()) {
      setImportError('Please provide the role title, company name, and official apply URL.')
      return
    }

    setImporting(true)
    try {
      const payload = {
        title: importForm.title.trim(),
        company_name: importForm.company_name.trim(),
        location: importForm.location.trim() || 'India',
        country: importForm.country.trim() || 'India',
        opportunity_type: importForm.opportunity_type,
        experience_level: importForm.experience_level,
        work_mode: importForm.work_mode,
        compensation_text: importForm.compensation_text.trim() || null,
        required_skills: importForm.required_skills,
        apply_url: importForm.apply_url.trim(),
        application_deadline: importForm.application_deadline || null,
        source_name: importForm.source_name.trim() || 'Official Company Careers',
        description: importForm.description.trim() || null,
      }
      const created = await importJobOpportunity(token, payload)
      notify(`Imported "${created.title}" at ${created.company_name}.`, 'success')
      setImportForm(INITIAL_IMPORT_FORM)
      setImportOpen(false)
      refreshActivities?.()
      await loadOpportunities({ ...filters, q: effectiveQuery })
    } catch (err) {
      setImportError(err.message || 'Could not import opportunity.')
    } finally {
      setImporting(false)
    }
  }

  async function handleToggleSave(opp) {
    setBusyOppId(opp.id)
    try {
      if (opp.is_saved) {
        await unsaveJobOpportunity(token, opp.id)
        notify(`Removed "${opp.title}" from saved opportunities.`, 'success')
      } else {
        await saveJobOpportunity(token, opp.id)
        notify(`Saved "${opp.title}" at ${opp.company_name}.`, 'success')
      }
      await loadOpportunities({ ...filters, q: effectiveQuery })
    } catch (err) {
      notify(err.message || 'Could not update saved state.', 'error')
    } finally {
      setBusyOppId(null)
    }
  }

  async function handleTrackApplication(opp) {
    setBusyOppId(opp.id)
    try {
      const res = await trackJobInApplications(token, opp.id)
      notify(res.message, 'success')
      refreshApplications?.()
      refreshActivities?.()
      await loadOpportunities({ ...filters, q: effectiveQuery })
    } catch (err) {
      notify(err.message || 'Could not track application.', 'error')
    } finally {
      setBusyOppId(null)
    }
  }

  async function handleDeleteManual(opp) {
    setBusyOppId(opp.id)
    try {
      await deleteManualJobOpportunity(token, opp.id)
      notify(`Deleted imported listing "${opp.title}".`, 'success')
      await loadOpportunities({ ...filters, q: effectiveQuery })
    } catch (err) {
      notify(err.message || 'Could not delete imported listing.', 'error')
    } finally {
      setBusyOppId(null)
    }
  }

  async function handleAddMissingSkill(skillName) {
    try {
      const res = await applyJobMissingSkill(token, skillName)
      setAddedSkills((prev) => ({ ...prev, [skillName.toLowerCase()]: true }))
      notify(res.message, 'success')
      refreshSkills?.()
      await loadOpportunities({ ...filters, q: effectiveQuery })
    } catch (err) {
      notify(err.message || 'Unable to add skill.', 'error')
    }
  }

  async function handleAddRoadmapMilestone(skillName, opp) {
    try {
      const res = await applyJobLearningTask(token, {
        title: `Build placement-ready fundamentals in ${skillName}`,
        description: `Targeted missing skill identified from ${opp.title} at ${opp.company_name} (${opp.source_name}).`,
        week_number: 1,
      })
      setAddedRoadmapSkills((prev) => ({ ...prev, [skillName.toLowerCase()]: true }))
      notify(res.message, 'success')
    } catch (err) {
      notify(err.message || 'Unable to add learning roadmap task.', 'error')
    }
  }

  const configuredProviders = (discovery?.providers || []).filter((p) => p.configured).length
  const totalProviders = (discovery?.providers || []).length
  const opportunities = discovery?.opportunities || []

  return (
    <div className="jobs-page">
      <PageHeading
        eyebrow="JOB & INTERNSHIP DISCOVERY"
        title="Job & Internship Discovery"
        description="Discover fresher, internship, and entry-level opportunities scored transparently against your Skills Tracker and latest Resume Analysis."
        action={
          <div className="jobs-header-actions">
            <Button
              variant="secondary"
              icon={RefreshCw}
              onClick={handleSyncFeeds}
              disabled={syncing}
            >
              {syncing ? 'Syncing public feeds...' : 'Sync public feeds'}
            </Button>
            <Button
              variant="primary"
              icon={Plus}
              onClick={() => {
                setImportError('')
                setImportOpen(true)
              }}
            >
              Import official listing
            </Button>
          </div>
        }
      />

      {/* KPI STRIP */}
      <section className="stats-grid jobs-kpi-grid">
        <StatCard
          icon={Compass}
          label="Matching Opportunities"
          value={discovery ? discovery.total_matching : '—'}
          meta={
            discovery?.expired_hidden_count
              ? `${discovery.expired_hidden_count} expired hidden`
              : 'Sorted by compatibility score'
          }
          accent="purple"
        />
        <StatCard
          icon={BookmarkCheck}
          label="Saved Opportunities"
          value={discovery ? discovery.saved_count : '—'}
          meta="Bookmarked for follow-up"
          accent="blue"
        />
        <StatCard
          icon={Sparkles}
          label="Profile Skills Matched"
          value={discovery ? discovery.student_skills_count : '—'}
          meta={
            discovery?.resume_skills_used
              ? 'Skills Tracker + Resume Analysis'
              : 'Skills Tracker (analyze resume for boost)'
          }
          accent="green"
        />
        <StatCard
          icon={Globe}
          label="Permitted Feeds"
          value={totalProviders ? `${configuredProviders}/${totalProviders}` : '—'}
          meta={`Last sync: ${formatDateTime(discovery?.last_feed_sync_at)}`}
          accent="amber"
        />
      </section>

      {/* DATA SOURCES & SCORING ATTRIBUTION */}
      <section className="panel jobs-providers-panel">
        <div className="jobs-scoring-banner">
          <Info size={16} />
          <div>
            <strong>Explainable Matching ({discovery?.target_role || 'Software Developer'}):</strong>{' '}
            <span>
              {discovery?.scoring_note ||
                '60% Skill Overlap + 25% Role Alignment + 15% Fresher/India Eligibility Fit.'}
            </span>
          </div>
        </div>

        {syncSummary && (
          <div
            className={`jobs-sync-banner ${
              syncSummary.provider_errors?.length ? 'has-warning' : ''
            }`}
          >
            <CheckCircle2 size={15} />
            <div>
              <strong>{syncSummary.message}</strong>
              {syncSummary.provider_errors?.length > 0 && (
                <p className="jobs-sync-warnings">
                  Feed notices: {syncSummary.provider_errors.join(' · ')}
                </p>
              )}
            </div>
          </div>
        )}

        <div className="jobs-providers-row">
          {(discovery?.providers || []).map((provider) => (
            <div key={provider.id} className="jobs-provider-chip">
              <div className="jobs-provider-head">
                <strong>{provider.name}</strong>
                <span className={`jobs-provider-badge ${provider.configured ? 'active' : 'optional'}`}>
                  {provider.configured ? 'Active' : 'Credentials optional'}
                </span>
              </div>
              <p>{provider.status_note}</p>
              <a
                href={provider.attribution_url}
                target="_blank"
                rel="noopener noreferrer"
                className="jobs-attribution-link"
              >
                Source attribution <ExternalLink size={12} />
              </a>
            </div>
          ))}
        </div>
      </section>

      {/* FILTER TOOLBAR */}
      <section className="panel jobs-filter-panel">
        <PanelHeading
          title="Filter opportunities"
          subtitle="Narrow by role, location, experience level, work mode, skills, compensation, or deadlines"
          action={
            activeFilterCount > 0 ? (
              <Button
                variant="secondary"
                icon={RotateCcw}
                onClick={() => setFilters(INITIAL_FILTERS)}
              >
                Reset filters ({activeFilterCount})
              </Button>
            ) : null
          }
        />

        <div className="jobs-filter-grid">
          <label className="jobs-filter-field jobs-filter-wide">
            <span>Search keyword</span>
            <div className="jobs-input-wrap">
              <Search size={15} />
              <input
                type="text"
                placeholder="Role, company, tech stack..."
                value={filters.q}
                onChange={(e) => setFilters((f) => ({ ...f, q: e.target.value }))}
              />
            </div>
          </label>

          <label className="jobs-filter-field">
            <span>Target role</span>
            <select
              value={filters.role}
              onChange={(e) => setFilters((f) => ({ ...f, role: e.target.value }))}
            >
              {ROLE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt === 'All' ? 'All roles (use profile)' : opt}
                </option>
              ))}
            </select>
          </label>

          <label className="jobs-filter-field">
            <span>Opportunity type</span>
            <select
              value={filters.opportunity_type}
              onChange={(e) => setFilters((f) => ({ ...f, opportunity_type: e.target.value }))}
            >
              {TYPE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt === 'All' ? 'All types' : opt}
                </option>
              ))}
            </select>
          </label>

          <label className="jobs-filter-field">
            <span>Experience level</span>
            <select
              value={filters.experience_level}
              onChange={(e) => setFilters((f) => ({ ...f, experience_level: e.target.value }))}
            >
              {EXPERIENCE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt === 'All' ? 'All levels' : opt}
                </option>
              ))}
            </select>
          </label>

          <label className="jobs-filter-field">
            <span>Work mode</span>
            <select
              value={filters.work_mode}
              onChange={(e) => setFilters((f) => ({ ...f, work_mode: e.target.value }))}
            >
              {WORK_MODE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt === 'All' ? 'All modes' : opt}
                </option>
              ))}
            </select>
          </label>

          <label className="jobs-filter-field">
            <span>Location</span>
            <input
              type="text"
              placeholder="India, Bengaluru, Remote..."
              value={filters.location}
              onChange={(e) => setFilters((f) => ({ ...f, location: e.target.value }))}
            />
          </label>

          <label className="jobs-filter-field">
            <span>Required skill</span>
            <input
              type="text"
              placeholder="Python, React, SQL..."
              value={filters.skill}
              onChange={(e) => setFilters((f) => ({ ...f, skill: e.target.value }))}
            />
          </label>
        </div>

        <div className="jobs-toggle-row">
          <button
            type="button"
            className={`jobs-toggle-chip ${filters.has_compensation ? 'active' : ''}`}
            onClick={() =>
              setFilters((f) => ({ ...f, has_compensation: !f.has_compensation }))
            }
          >
            <IndianRupee size={13} />
            Stipend / Salary disclosed
          </button>

          <button
            type="button"
            className={`jobs-toggle-chip ${filters.saved_only ? 'active' : ''}`}
            onClick={() => setFilters((f) => ({ ...f, saved_only: !f.saved_only }))}
          >
            <Bookmark size={13} />
            Saved only
          </button>

          <button
            type="button"
            className={`jobs-toggle-chip ${filters.include_expired ? 'active' : ''}`}
            onClick={() =>
              setFilters((f) => ({ ...f, include_expired: !f.include_expired }))
            }
          >
            <Clock size={13} />
            Include expired
            {discovery?.expired_hidden_count > 0 && !filters.include_expired && (
              <span className="jobs-toggle-count">{discovery.expired_hidden_count}</span>
            )}
          </button>
        </div>
      </section>

      {/* LISTINGS FEED */}
      {loading ? (
        <section className="panel jobs-state-panel">
          <RefreshCw size={17} className="jobs-spin" />
          <span>Scoring opportunities against your profile and resume skills...</span>
        </section>
      ) : error ? (
        <section className="panel jobs-state-panel jobs-error-panel">
          <div className="jobs-error-copy">
            <AlertCircle size={17} />
            <span>{error}</span>
          </div>
          <Button
            variant="secondary"
            onClick={() => loadOpportunities({ ...filters, q: effectiveQuery })}
          >
            Try again
          </Button>
        </section>
      ) : opportunities.length === 0 ? (
        <section className="panel">
          <EmptyState
            icon={Filter}
            title={
              activeFilterCount > 0
                ? 'No opportunities match these filters'
                : 'No job listings loaded yet'
            }
            message={
              activeFilterCount > 0
                ? 'Try widening your filters or toggling "Include expired" to inspect archived deadlines.'
                : 'Click "Sync public feeds" to fetch real openings from permitted public APIs, or use "Import official listing" to save a verified company career or campus placement link.'
            }
            action={
              <div className="jobs-empty-actions">
                {activeFilterCount > 0 ? (
                  <Button variant="secondary" onClick={() => setFilters(INITIAL_FILTERS)}>
                    Reset filters
                  </Button>
                ) : (
                  <>
                    <Button variant="primary" icon={RefreshCw} onClick={handleSyncFeeds}>
                      Sync public feeds
                    </Button>
                    <Button
                      variant="secondary"
                      icon={Plus}
                      onClick={() => setImportOpen(true)}
                    >
                      Import official listing
                    </Button>
                  </>
                )}
              </div>
            }
          />
        </section>
      ) : (
        <section className="jobs-list">
          {opportunities.map((opp) => {
            const scoreTone = getScoreTone(opp.compatibility_score)
            const isExpanded = Boolean(expandedIds[opp.id])
            const desc = opp.description || ''
            const showExpand = desc.length > 240
            const isBusy = busyOppId === opp.id

            return (
              <article
                key={opp.id}
                className={`panel job-card ${opp.is_expired ? 'job-card-expired' : ''}`}
              >
                <div className="job-card-top">
                  <div className="job-card-main">
                    <div className="job-card-badges">
                      <span className="job-badge badge-type">{opp.opportunity_type}</span>
                      <span className="job-badge badge-exp">{opp.experience_level}</span>
                      <span className="job-badge badge-mode">{opp.work_mode}</span>
                      {opp.is_manual_import && (
                        <span className="job-badge badge-manual">Manual Import</span>
                      )}
                      {opp.is_expired ? (
                        <span className="job-badge badge-expired">
                          Expired · {opp.application_deadline}
                        </span>
                      ) : opp.application_deadline ? (
                        <span
                          className={`job-badge ${
                            opp.days_until_deadline !== null && opp.days_until_deadline <= 7
                              ? 'badge-urgent'
                              : 'badge-deadline'
                          }`}
                        >
                          <Calendar size={11} />
                          {opp.days_until_deadline === 0
                            ? 'Closes today'
                            : opp.days_until_deadline !== null && opp.days_until_deadline <= 14
                              ? `Closes in ${opp.days_until_deadline}d (${opp.application_deadline})`
                              : `Deadline: ${opp.application_deadline}`}
                        </span>
                      ) : null}
                    </div>

                    <h3 className="job-title">{opp.title}</h3>

                    <div className="job-meta-row">
                      <span>
                        <Building2 size={13} />
                        <strong>{opp.company_name}</strong>
                      </span>
                      <span>
                        <MapPin size={13} />
                        {opp.location}
                      </span>
                      {opp.compensation_text && (
                        <span className="job-comp-chip">
                          <IndianRupee size={13} />
                          {opp.compensation_text}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* EXPLAINABLE COMPATIBILITY SCORE */}
                  <div className={`job-score-card tone-${scoreTone}`}>
                    <div className="job-score-head">
                      <span>Match score</span>
                      <strong>{opp.compatibility_score}%</strong>
                    </div>
                    <ProgressBar
                      value={opp.compatibility_score}
                      color={scoreTone === 'high' ? 'green' : scoreTone === 'mid' ? 'purple' : 'amber'}
                      size="small"
                    />
                    <small>{opp.compatibility_breakdown.explanation}</small>
                  </div>
                </div>

                {desc && (
                  <div className="job-description">
                    <p>{showExpand && !isExpanded ? `${desc.slice(0, 240)}...` : desc}</p>
                    {showExpand && (
                      <button
                        type="button"
                        className="text-button"
                        onClick={() =>
                          setExpandedIds((prev) => ({ ...prev, [opp.id]: !prev[opp.id] }))
                        }
                      >
                        {isExpanded ? 'Show less' : 'Read more'}
                      </button>
                    )}
                  </div>
                )}

                {/* SKILL MATCHING & ONE-CLICK INTEGRATIONS */}
                <div className="job-skills-box">
                  {opp.required_skills.length === 0 ? (
                    <span className="job-no-skills">
                      Source listing did not publish structured technical skill tags.
                    </span>
                  ) : (
                    <>
                      {opp.matched_skills.length > 0 && (
                        <div className="job-skill-group">
                          <span className="job-skill-label matched">
                            Matched ({opp.matched_skills.length})
                          </span>
                          <div className="job-chip-wrap">
                            {opp.matched_skills.map((skill) => (
                              <span key={skill} className="job-skill-chip chip-matched">
                                <CheckCircle2 size={12} />
                                {skill}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {opp.missing_skills.length > 0 && (
                        <div className="job-skill-group">
                          <span className="job-skill-label missing">
                            Missing skills ({opp.missing_skills.length})
                          </span>
                          <div className="job-chip-wrap">
                            {opp.missing_skills.map((skill) => {
                              const key = skill.toLowerCase()
                              const skillAdded = Boolean(addedSkills[key])
                              const roadmapAdded = Boolean(addedRoadmapSkills[key])
                              return (
                                <span key={skill} className="job-missing-pill">
                                  <span>{skill}</span>
                                  <button
                                    type="button"
                                    className="job-mini-action"
                                    title={`Add ${skill} to Skills Tracker`}
                                    disabled={skillAdded}
                                    onClick={() => handleAddMissingSkill(skill)}
                                  >
                                    <Zap size={11} />
                                    {skillAdded ? 'In Skills' : '+ Skill'}
                                  </button>
                                  <button
                                    type="button"
                                    className="job-mini-action"
                                    title={`Add ${skill} milestone to Learning Roadmap`}
                                    disabled={roadmapAdded}
                                    onClick={() => handleAddRoadmapMilestone(skill, opp)}
                                  >
                                    <Target size={11} />
                                    {roadmapAdded ? 'In Roadmap' : '+ Roadmap'}
                                  </button>
                                </span>
                              )
                            })}
                          </div>
                        </div>
                      )}
                    </>
                  )}
                </div>

                {/* FOOTER: SOURCE ATTRIBUTION & ACTIONS */}
                <div className="job-card-footer">
                  <div className="job-attribution">
                    <span>
                      Source:{' '}
                      {opp.source_url ? (
                        <a
                          href={opp.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          {opp.source_name}
                        </a>
                      ) : (
                        <strong>{opp.source_name}</strong>
                      )}
                    </span>
                    <span className="job-dot">·</span>
                    <span>Updated {formatDateTime(opp.last_synced_at)}</span>
                  </div>

                  <div className="job-actions">
                    <button
                      type="button"
                      className={`job-action-btn ${opp.is_saved ? 'saved' : ''}`}
                      disabled={isBusy}
                      onClick={() => handleToggleSave(opp)}
                    >
                      {opp.is_saved ? <BookmarkCheck size={14} /> : <Bookmark size={14} />}
                      {opp.is_saved ? 'Saved' : 'Save'}
                    </button>

                    {opp.tracked_application_id ? (
                      <button
                        type="button"
                        className="job-action-btn tracked"
                        onClick={() => onNavigate?.('Applications')}
                      >
                        <BriefcaseBusiness size={14} />
                        Tracked in Applications
                      </button>
                    ) : (
                      <button
                        type="button"
                        className="job-action-btn"
                        disabled={isBusy}
                        onClick={() => handleTrackApplication(opp)}
                      >
                        <BriefcaseBusiness size={14} />
                        Track in Applications
                      </button>
                    )}

                    <a
                      href={opp.apply_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="button button-primary job-apply-link"
                    >
                      Apply officially
                      <ExternalLink size={14} />
                    </a>

                    {opp.is_manual_import && (
                      <button
                        type="button"
                        className="icon-button job-delete-btn"
                        aria-label={`Delete imported listing ${opp.title}`}
                        title="Delete imported listing"
                        disabled={isBusy}
                        onClick={() => handleDeleteManual(opp)}
                      >
                        <Trash2 size={15} />
                      </button>
                    )}
                  </div>
                </div>
              </article>
            )
          })}
        </section>
      )}

      {/* MANUAL OFFICIAL LISTING IMPORT MODAL */}
      {importOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Import official job listing">
          <div className="modal-card jobs-import-modal">
            <div className="modal-head">
              <div>
                <h2>Import Official Opportunity</h2>
                <p className="jobs-modal-sub">
                  Add a verified internship, campus placement drive, or company career portal link to score against your resume and skills.
                </p>
              </div>
              <button
                type="button"
                className="icon-button"
                aria-label="Close modal"
                onClick={() => setImportOpen(false)}
              >
                <X size={18} />
              </button>
            </div>

            <form className="jobs-import-form" onSubmit={handleImportSubmit}>
              {importError && (
                <div className="jobs-form-error">
                  <AlertCircle size={15} />
                  <span>{importError}</span>
                </div>
              )}

              <div className="jobs-form-grid">
                <label className="form-field">
                  <span>Role / Job Title *</span>
                  <input
                    required
                    type="text"
                    placeholder="e.g., Software Engineer Intern (Backend)"
                    value={importForm.title}
                    onChange={(e) => setImportForm((f) => ({ ...f, title: e.target.value }))}
                  />
                </label>

                <label className="form-field">
                  <span>Company Name *</span>
                  <input
                    required
                    type="text"
                    placeholder="e.g., Razorpay, Atlassian, TCS Digital"
                    value={importForm.company_name}
                    onChange={(e) => setImportForm((f) => ({ ...f, company_name: e.target.value }))}
                  />
                </label>

                <label className="form-field jobs-form-span-2">
                  <span>Official Apply URL *</span>
                  <input
                    required
                    type="url"
                    placeholder="https://careers.company.com/jobs/..."
                    value={importForm.apply_url}
                    onChange={(e) => setImportForm((f) => ({ ...f, apply_url: e.target.value }))}
                  />
                </label>

                <label className="form-field">
                  <span>Location</span>
                  <input
                    type="text"
                    placeholder="Bengaluru, India"
                    value={importForm.location}
                    onChange={(e) => setImportForm((f) => ({ ...f, location: e.target.value }))}
                  />
                </label>

                <label className="form-field">
                  <span>Country</span>
                  <input
                    type="text"
                    placeholder="India"
                    value={importForm.country}
                    onChange={(e) => setImportForm((f) => ({ ...f, country: e.target.value }))}
                  />
                </label>

                <label className="form-field">
                  <span>Opportunity Type</span>
                  <select
                    value={importForm.opportunity_type}
                    onChange={(e) =>
                      setImportForm((f) => ({ ...f, opportunity_type: e.target.value }))
                    }
                  >
                    {TYPE_OPTIONS.filter((o) => o !== 'All').map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="form-field">
                  <span>Experience Level</span>
                  <select
                    value={importForm.experience_level}
                    onChange={(e) =>
                      setImportForm((f) => ({ ...f, experience_level: e.target.value }))
                    }
                  >
                    {EXPERIENCE_OPTIONS.filter((o) => o !== 'All').map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="form-field">
                  <span>Work Mode</span>
                  <select
                    value={importForm.work_mode}
                    onChange={(e) => setImportForm((f) => ({ ...f, work_mode: e.target.value }))}
                  >
                    {WORK_MODE_OPTIONS.filter((o) => o !== 'All').map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="form-field">
                  <span>Stipend / Salary (optional)</span>
                  <input
                    type="text"
                    placeholder="e.g., ₹40,000/month or ₹12 LPA"
                    value={importForm.compensation_text}
                    onChange={(e) =>
                      setImportForm((f) => ({ ...f, compensation_text: e.target.value }))
                    }
                  />
                </label>

                <label className="form-field">
                  <span>Application Deadline (optional)</span>
                  <input
                    type="date"
                    value={importForm.application_deadline}
                    onChange={(e) =>
                      setImportForm((f) => ({ ...f, application_deadline: e.target.value }))
                    }
                  />
                </label>

                <label className="form-field">
                  <span>Source Attribution</span>
                  <input
                    type="text"
                    placeholder="Official Company Careers / Campus Portal"
                    value={importForm.source_name}
                    onChange={(e) => setImportForm((f) => ({ ...f, source_name: e.target.value }))}
                  />
                </label>

                <label className="form-field jobs-form-span-2">
                  <span>Required Skills (comma-separated)</span>
                  <input
                    type="text"
                    placeholder="Python, FastAPI, PostgreSQL, Docker, React, Git"
                    value={importForm.required_skills}
                    onChange={(e) =>
                      setImportForm((f) => ({ ...f, required_skills: e.target.value }))
                    }
                  />
                </label>

                <label className="form-field jobs-form-span-2">
                  <span>Role Description / Eligibility Notes</span>
                  <textarea
                    rows={3}
                    placeholder="Paste key responsibilities, batch eligibility (e.g. 2026/2027 B.Tech CS), or tech stack..."
                    value={importForm.description}
                    onChange={(e) => setImportForm((f) => ({ ...f, description: e.target.value }))}
                  />
                </label>
              </div>

              <div className="modal-actions">
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setImportOpen(false)}
                >
                  Cancel
                </Button>
                <Button type="submit" variant="primary" disabled={importing}>
                  {importing ? 'Importing...' : 'Save opportunity'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

export default JobsPage
