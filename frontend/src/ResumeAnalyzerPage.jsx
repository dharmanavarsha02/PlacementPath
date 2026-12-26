import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  Award,
  BriefcaseBusiness,
  CheckCircle2,
  Code2,
  Compass,
  FileSearch,
  FileText,
  GitCompare,
  GraduationCap,
  Info,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Trash2,
  TrendingUp,
  Upload,
  XCircle,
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
  analyzeResume,
  applyResumeLearningTask,
  applyResumeMissingSkill,
  compareResumeVersions,
  deleteResumeAnalysis,
  getResumeAnalysisDetail,
  getResumeAnalyzerStatus,
  uploadResume,
} from './services/api.js'

import './ResumeAnalyzerPage.css'

const ResumeScoreBreakdownChart = lazy(() =>
  import('./charts.jsx').then((module) => ({
    default: module.ResumeScoreBreakdownChart,
  }))
)

const ResumeVersionTrendChart = lazy(() =>
  import('./charts.jsx').then((module) => ({
    default: module.ResumeVersionTrendChart,
  }))
)

function formatDateTime(isoString) {
  if (!isoString) return '—'
  const d = new Date(isoString)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

function DeltaBadge({ value }) {
  const cls = value > 0 ? 'delta-pos' : value < 0 ? 'delta-neg' : 'delta-flat'
  return (
    <span className={`resume-delta-badge ${cls}`}>
      {value > 0 ? `+${value}` : value} pts
    </span>
  )
}

export default function ResumeAnalyzerPage({
  token,
  notify,
  onNavigate,
  refreshSkills,
  refreshActivities,
}) {
  const [statusData, setStatusData] = useState(null)
  const [selectedAnalysis, setSelectedAnalysis] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadCount, setReloadCount] = useState(0)

  // Upload & analyze form
  const fileInputRef = useRef(null)
  const [uploading, setUploading] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [targetRole, setTargetRole] = useState('Software Developer')
  const [jobTitle, setJobTitle] = useState('')
  const [jobDescription, setJobDescription] = useState('')

  // Version compare state
  const [baseVersionId, setBaseVersionId] = useState('')
  const [targetVersionId, setTargetVersionId] = useState('')
  const [comparison, setComparison] = useState(null)
  const [comparing, setComparing] = useState(false)

  // Action busy keys
  const [busyAction, setBusyAction] = useState('')

  const reloadStatus = useCallback(() => {
    setReloadCount((c) => c + 1)
  }, [])

  useEffect(() => {
    let active = true

    async function loadStatus() {
      try {
        const res = await getResumeAnalyzerStatus(token)
        if (!active) return
        setStatusData(res)
        setTargetRole((prev) => prev || res.default_target_role)
        setSelectedAnalysis((prev) => prev || res.latest_analysis || null)
        if (res.history && res.history.length >= 2) {
          setTargetVersionId((prev) => prev || String(res.history[0].id))
          setBaseVersionId((prev) => prev || String(res.history[1].id))
        }
        setError('')
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to load Smart Resume Analyzer.')
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadStatus()

    return () => {
      active = false
    }
  }, [token, reloadCount])

  async function handlePdfUpload(event) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return

    if (!file.name.toLowerCase().endsWith('.pdf')) {
      notify('Please upload a PDF file.', 'error')
      return
    }
    if (file.size > 10 * 1024 * 1024) {
      notify('Resume PDF must be 10 MB or smaller.', 'error')
      return
    }

    setUploading(true)
    try {
      const uploaded = await uploadResume(token, file)
      notify(`Uploaded "${uploaded.resume_name}". Ready to analyze.`)
      const refreshed = await getResumeAnalyzerStatus(token)
      setStatusData(refreshed)
    } catch (err) {
      notify(err.message || 'Resume upload failed.', 'error')
    } finally {
      setUploading(false)
    }
  }

  async function handleAnalyze(event) {
    event.preventDefault()
    if (analyzing) return
    setAnalyzing(true)

    try {
      const created = await analyzeResume(token, {
        target_role: targetRole || null,
        job_title: jobTitle.trim() || null,
        job_description: jobDescription.trim() || null,
      })
      setSelectedAnalysis(created)
      setComparison(null)
      notify(
        `Resume v${created.version_number} analyzed: ${created.overall_score}/100 compatibility estimate.`
      )
      const refreshed = await getResumeAnalyzerStatus(token)
      setStatusData(refreshed)
      if (refreshed.history.length >= 2) {
        setTargetVersionId(String(refreshed.history[0].id))
        setBaseVersionId(String(refreshed.history[1].id))
      }
      refreshActivities?.()
    } catch (err) {
      notify(err.message || 'Resume analysis failed.', 'error')
    } finally {
      setAnalyzing(false)
    }
  }

  async function handleSelectHistory(analysisId) {
    setBusyAction(`load-${analysisId}`)
    try {
      const detail = await getResumeAnalysisDetail(token, analysisId)
      setSelectedAnalysis(detail)
    } catch (err) {
      notify(err.message || 'Unable to load analysis version.', 'error')
    } finally {
      setBusyAction('')
    }
  }

  async function handleDeleteHistory(analysisId, event) {
    event.stopPropagation()
    if (!window.confirm('Delete this saved resume analysis version?')) return
    setBusyAction(`del-${analysisId}`)
    try {
      await deleteResumeAnalysis(token, analysisId)
      notify('Analysis version deleted.')
      const refreshed = await getResumeAnalyzerStatus(token)
      setStatusData(refreshed)
      if (selectedAnalysis?.id === analysisId) {
        setSelectedAnalysis(refreshed.latest_analysis || null)
      }
      setComparison(null)
    } catch (err) {
      notify(err.message || 'Unable to delete analysis.', 'error')
    } finally {
      setBusyAction('')
    }
  }

  async function handleCompareVersions(event) {
    event.preventDefault()
    if (!baseVersionId || !targetVersionId || comparing) return
    setComparing(true)
    try {
      const result = await compareResumeVersions(
        token,
        baseVersionId,
        targetVersionId
      )
      setComparison(result)
    } catch (err) {
      notify(err.message || 'Unable to compare resume versions.', 'error')
    } finally {
      setComparing(false)
    }
  }

  async function handleAddSkill(skillName) {
    const key = `skill-${skillName}`
    if (busyAction) return
    setBusyAction(key)
    try {
      const res = await applyResumeMissingSkill(token, skillName)
      notify(res.message)
      if (selectedAnalysis) {
        const refreshed = await getResumeAnalysisDetail(token, selectedAnalysis.id)
        setSelectedAnalysis(refreshed)
      }
      refreshSkills?.()
    } catch (err) {
      notify(err.message || 'Unable to add skill.', 'error')
    } finally {
      setBusyAction('')
    }
  }

  async function handleAddRoadmapTask(rec) {
    const key = `task-${rec.skill_name}`
    if (busyAction) return
    setBusyAction(key)
    try {
      const res = await applyResumeLearningTask(token, {
        title: rec.task_title,
        description: rec.task_description,
        week_number: rec.recommended_week,
      })
      notify(res.message)
      if (selectedAnalysis) {
        const refreshed = await getResumeAnalysisDetail(token, selectedAnalysis.id)
        setSelectedAnalysis(refreshed)
      }
    } catch (err) {
      notify(err.message || 'Unable to add roadmap task.', 'error')
    } finally {
      setBusyAction('')
    }
  }

  const history = statusData?.history || []
  const trendData = [...history]
    .reverse()
    .map((item) => ({
      versionLabel: `v${item.version_number}`,
      overall_score: item.overall_score,
    }))

  const breakdownChartData = (selectedAnalysis?.score_breakdown || []).map(
    (item) => ({
      ...item,
      shortLabel: item.label.split(' ')[0],
    })
  )

  return (
    <>
      <PageHeading
        eyebrow="CAREER INTELLIGENCE"
        title="Smart Resume Analyzer"
        description="Extract skills and sections from your uploaded PDF resume, compare against target job descriptions, and track improvements across versions."
        action={
          <div className="heading-actions">
            <Button
              variant="secondary"
              icon={FileText}
              onClick={() => onNavigate?.('Resume & Portfolio')}
            >
              Resume & Portfolio
            </Button>
            <Button
              icon={Upload}
              disabled={uploading || analyzing}
              onClick={() => fileInputRef.current?.click()}
            >
              {uploading
                ? 'Uploading...'
                : statusData?.has_uploaded_resume
                  ? 'Replace PDF'
                  : 'Upload PDF'}
            </Button>
          </div>
        }
      />

      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,application/pdf"
        hidden
        onChange={handlePdfUpload}
      />

      {loading ? (
        <section className="panel ra-state-panel" role="status">
          <RefreshCw size={18} className="spin-icon" />
          <span>Loading Smart Resume Analyzer...</span>
        </section>
      ) : error ? (
        <section className="panel ra-state-panel ra-error-panel" role="alert">
          <AlertCircle size={18} />
          <div>
            <strong>Unable to load Resume Analyzer</strong>
            <p>{error}</p>
          </div>
          <Button
            variant="secondary"
            onClick={() => {
              setLoading(true)
              reloadStatus()
            }}
          >
            Try again
          </Button>
        </section>
      ) : (
        <>
          {/* Upload + Job Description Analysis Form */}
          <section className="panel ra-form-panel">
            <PanelHeading
              title="Analyze your resume against a target role or job description"
              subtitle="Reuses your securely stored PDF resume from Resume & Portfolio"
              action={
                <span
                  className={`ra-file-pill ${
                    statusData.has_uploaded_resume ? 'file-ready' : 'file-missing'
                  }`}
                >
                  <FileText size={13} />
                  {statusData.has_uploaded_resume
                    ? statusData.resume_name
                    : 'No PDF uploaded yet'}
                </span>
              }
            />

            <form className="ra-analyze-form" onSubmit={handleAnalyze}>
              <div className="ra-form-row">
                <label className="form-field">
                  <span>Target role</span>
                  <select
                    value={targetRole}
                    disabled={analyzing}
                    onChange={(e) => setTargetRole(e.target.value)}
                  >
                    {(statusData.available_roles || []).map((role) => (
                      <option key={role} value={role}>
                        {role}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="form-field">
                  <span>Job title / company label (optional)</span>
                  <input
                    type="text"
                    maxLength={200}
                    disabled={analyzing}
                    placeholder="e.g. SDE Intern — Product Company"
                    value={jobTitle}
                    onChange={(e) => setJobTitle(e.target.value)}
                  />
                </label>
              </div>

              <label className="form-field">
                <span>Target job description (optional — paste for exact JD keyword matching)</span>
                <textarea
                  rows={4}
                  maxLength={15000}
                  disabled={analyzing}
                  placeholder="Paste the role's responsibilities and required qualifications here to compare your resume skills & keywords..."
                  value={jobDescription}
                  onChange={(e) => setJobDescription(e.target.value)}
                />
              </label>

              <div className="ra-form-footer">
                <span className="ra-form-hint">
                  <Info size={13} />
                  Text is extracted locally on the backend; your PDF remains private to your account.
                </span>
                <Button
                  type="submit"
                  icon={FileSearch}
                  disabled={analyzing || uploading || !statusData.has_uploaded_resume}
                >
                  {analyzing ? 'Analyzing PDF...' : 'Run resume analysis'}
                </Button>
              </div>
            </form>
          </section>

          {selectedAnalysis ? (
            <>
              {/* Transparency Disclaimer */}
              <section className="ra-disclaimer-banner" aria-label="Compatibility score disclaimer">
                <ShieldAlert size={16} />
                <div>
                  <strong>Explainable estimate (v{selectedAnalysis.version_number} · {selectedAnalysis.resume_name}):</strong>{' '}
                  {selectedAnalysis.disclaimer}
                </div>
              </section>

              {/* Score KPIs */}
              <div className="stats-grid">
                <StatCard
                  icon={Sparkles}
                  label="Compatibility estimate"
                  value={`${selectedAnalysis.overall_score} / 100`}
                  meta={`v${selectedAnalysis.version_number} · ${selectedAnalysis.target_role}`}
                  accent="purple"
                />
                <StatCard
                  icon={Code2}
                  label="Skill match"
                  value={`${selectedAnalysis.skill_match_score}%`}
                  meta={`${selectedAnalysis.matched_skills.length} matched · ${selectedAnalysis.missing_skills.length} missing`}
                  accent="green"
                />
                <StatCard
                  icon={FileText}
                  label="Structure & impact"
                  value={`${selectedAnalysis.structure_score}% / ${selectedAnalysis.impact_score}%`}
                  meta={`${selectedAnalysis.page_count} pg · ${selectedAnalysis.word_count} words`}
                  accent="blue"
                />
                <StatCard
                  icon={TrendingUp}
                  label="Extracted skills"
                  value={selectedAnalysis.extracted_skills.length}
                  meta={`${selectedAnalysis.sections_detected.quantified_metrics_count} metrics · ${selectedAnalysis.sections_detected.action_verbs_count} action verbs`}
                  accent="orange"
                />
              </div>

              {/* Score Breakdown Chart + Formula Cards */}
              <div className="ra-two-col">
                <section className="panel ra-panel">
                  <PanelHeading
                    title="Compatibility score breakdown"
                    subtitle="Transparent weighted components adding up to your overall estimate"
                  />
                  <div className="ra-chart-box">
                    <Suspense fallback={<div className="chart-loading" />}>
                      <ResumeScoreBreakdownChart data={breakdownChartData} />
                    </Suspense>
                  </div>
                  <div className="ra-breakdown-list">
                    {selectedAnalysis.score_breakdown.map((comp) => (
                      <div className="ra-breakdown-row" key={comp.label}>
                        <div className="ra-breakdown-head">
                          <strong>
                            {comp.label} ({comp.weight_percent}% weight)
                          </strong>
                          <span>
                            {comp.score}/100 (+{comp.weighted_contribution})
                          </span>
                        </div>
                        <ProgressBar value={comp.score} size="small" />
                        <small>{comp.explanation}</small>
                      </div>
                    ))}
                  </div>
                </section>

                {/* Skill & Keyword Matching */}
                <section className="panel ra-panel">
                  <PanelHeading
                    title="Skill & keyword comparison"
                    subtitle={
                      selectedAnalysis.job_title
                        ? `Compared against ${selectedAnalysis.job_title}`
                        : `Compared against ${selectedAnalysis.target_role} requirements`
                    }
                  />

                  <div className="ra-match-group">
                    <h3>Matched technical skills ({selectedAnalysis.matched_skills.length})</h3>
                    {selectedAnalysis.matched_skills.length > 0 ? (
                      <div className="ra-chip-wrap">
                        {selectedAnalysis.matched_skills.map((skill) => (
                          <span className="ra-chip chip-matched" key={skill}>
                            <CheckCircle2 size={12} /> {skill}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="inline-empty">No required target skills detected yet.</p>
                    )}
                  </div>

                  <div className="ra-match-group">
                    <h3>Missing target skills ({selectedAnalysis.missing_skills.length})</h3>
                    {selectedAnalysis.missing_skills.length > 0 ? (
                      <div className="ra-chip-wrap">
                        {selectedAnalysis.missing_skills.map((skill) => (
                          <span className="ra-chip chip-missing" key={skill}>
                            <XCircle size={12} /> {skill}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="inline-empty">All benchmarked skills were detected in your resume.</p>
                    )}
                  </div>

                  {(selectedAnalysis.matched_keywords.length > 0 ||
                    selectedAnalysis.missing_keywords.length > 0) && (
                    <div className="ra-match-group">
                      <h3>Job description keywords</h3>
                      <div className="ra-chip-wrap">
                        {selectedAnalysis.matched_keywords.map((kw) => (
                          <span className="ra-chip chip-matched" key={`m-${kw}`}>
                            {kw}
                          </span>
                        ))}
                        {selectedAnalysis.missing_keywords.map((kw) => (
                          <span className="ra-chip chip-kw-missing" key={`u-${kw}`}>
                            + {kw}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="ra-match-group">
                    <h3>All technical skills extracted from PDF ({selectedAnalysis.extracted_skills.length})</h3>
                    <div className="ra-chip-wrap">
                      {selectedAnalysis.extracted_skills.map((skill) => (
                        <span className="topic-chip" key={`ex-${skill}`}>
                          {skill}
                        </span>
                      ))}
                    </div>
                  </div>
                </section>
              </div>

              {/* Automatically Detected Resume Sections */}
              <section className="panel ra-panel">
                <PanelHeading
                  title="Automatically extracted resume structure"
                  subtitle="Detected Education, Experience, Projects, Certifications, and header hygiene signals"
                  action={
                    <div className="ra-hygiene-pills">
                      <span
                        className={`band-pill ${
                          selectedAnalysis.sections_detected.has_github_link
                            ? 'band-strong'
                            : 'band-weak'
                        }`}
                      >
                        GitHub: {selectedAnalysis.sections_detected.has_github_link ? 'Found' : 'Missing'}
                      </span>
                      <span
                        className={`band-pill ${
                          selectedAnalysis.sections_detected.has_linkedin_link
                            ? 'band-strong'
                            : 'band-weak'
                        }`}
                      >
                        LinkedIn: {selectedAnalysis.sections_detected.has_linkedin_link ? 'Found' : 'Missing'}
                      </span>
                    </div>
                  }
                />
                <div className="ra-sections-grid">
                  {[
                    {
                      key: 'education',
                      label: 'Education',
                      icon: GraduationCap,
                      data: selectedAnalysis.sections_detected.education,
                    },
                    {
                      key: 'experience',
                      label: 'Experience / Internships',
                      icon: BriefcaseBusiness,
                      data: selectedAnalysis.sections_detected.experience,
                    },
                    {
                      key: 'projects',
                      label: 'Projects',
                      icon: Code2,
                      data: selectedAnalysis.sections_detected.projects,
                    },
                    {
                      key: 'certifications',
                      label: 'Certifications',
                      icon: Award,
                      data: selectedAnalysis.sections_detected.certifications,
                    },
                  ].map(({ key, label, icon: Icon, data }) => (
                    <article className="ra-section-card" key={key}>
                      <div className="ra-section-head">
                        <div>
                          <Icon size={15} />
                          <strong>{label}</strong>
                        </div>
                        <span
                          className={`band-pill ${
                            data.present ? 'band-strong' : 'band-weak'
                          }`}
                        >
                          {data.present ? 'Detected' : 'Not found'}
                        </span>
                      </div>
                      {data.items.length > 0 ? (
                        <ul>
                          {data.items.slice(0, 4).map((line, i) => (
                            <li key={`${key}-${i}`}>{line}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="ra-section-empty">
                          {data.present
                            ? 'Section signals detected in resume text.'
                            : `Add a clear "${label}" heading if applicable.`}
                        </p>
                      )}
                    </article>
                  ))}
                </div>
              </section>

              {/* Actionable Suggestions & Learning Recommendations */}
              <div className="ra-two-col">
                <section className="panel ra-panel">
                  <PanelHeading
                    title="Personalized improvement suggestions"
                    subtitle="Actionable, truthful steps to strengthen clarity and alignment"
                  />
                  <div className="ra-suggestions-list">
                    {selectedAnalysis.suggestions.map((sug, idx) => (
                      <article className="ra-suggestion-card" key={`${sug.title}-${idx}`}>
                        <div className="ra-suggestion-top">
                          <span
                            className={`priority-pill priority-${sug.priority.toLowerCase()}`}
                          >
                            {sug.priority}
                          </span>
                          <span className="topic-chip">{sug.category}</span>
                        </div>
                        <strong>{sug.title}</strong>
                        <p>{sug.detail}</p>
                      </article>
                    ))}
                  </div>
                </section>

                <section className="panel ra-panel">
                  <PanelHeading
                    title="Learning tasks for missing skills"
                    subtitle="Send missing skills directly to Skills Tracker or Learning Roadmap"
                  />
                  {selectedAnalysis.learning_recommendations.length > 0 ? (
                    <div className="ra-learning-list">
                      {selectedAnalysis.learning_recommendations.map((rec) => (
                        <article className="ra-learning-card" key={rec.skill_name}>
                          <strong>{rec.skill_name}</strong>
                          <p>{rec.task_description}</p>
                          <div className="ra-learning-actions">
                            <Button
                              type="button"
                              variant={rec.already_in_skills ? 'subtle' : 'small'}
                              icon={rec.already_in_skills ? CheckCircle2 : Plus}
                              disabled={
                                rec.already_in_skills ||
                                busyAction === `skill-${rec.skill_name}`
                              }
                              onClick={() => handleAddSkill(rec.skill_name)}
                            >
                              {rec.already_in_skills ? 'In Skills' : 'Add to Skills'}
                            </Button>

                            <Button
                              type="button"
                              variant={rec.already_in_roadmap ? 'subtle' : 'secondary'}
                              icon={rec.already_in_roadmap ? CheckCircle2 : Compass}
                              disabled={
                                rec.already_in_roadmap ||
                                busyAction === `task-${rec.skill_name}`
                              }
                              onClick={() => handleAddRoadmapTask(rec)}
                            >
                              {rec.already_in_roadmap ? 'In Roadmap' : 'Add to Roadmap'}
                            </Button>
                          </div>
                        </article>
                      ))}
                    </div>
                  ) : (
                    <EmptyState
                      icon={CheckCircle2}
                      title="No missing skill tasks needed"
                      message="Your resume already covers the required skills for this analysis."
                    />
                  )}
                </section>
              </div>
            </>
          ) : (
            <section className="panel">
              <EmptyState
                icon={FileSearch}
                title={
                  statusData.has_uploaded_resume
                    ? 'Ready to analyze your resume'
                    : 'Upload your PDF resume to begin'
                }
                message={
                  statusData.has_uploaded_resume
                    ? `Click "Run resume analysis" above to extract skills and score "${statusData.resume_name}".`
                    : 'Upload a text-based PDF resume using the Upload PDF button above (or from Resume & Portfolio).'
                }
                action={
                  !statusData.has_uploaded_resume && (
                    <Button
                      icon={Upload}
                      onClick={() => fileInputRef.current?.click()}
                    >
                      Upload PDF resume
                    </Button>
                  )
                }
              />
            </section>
          )}

          {/* History & Version Comparison */}
          {history.length > 0 && (
            <div className="ra-two-col">
              <section className="panel ra-panel">
                <PanelHeading
                  title="Resume version history"
                  subtitle={`${history.length} saved analysis version(s) — click any version to inspect`}
                />

                {trendData.length >= 2 && (
                  <div className="ra-chart-box" style={{ height: 175, marginBottom: 14 }}>
                    <Suspense fallback={<div className="chart-loading" />}>
                      <ResumeVersionTrendChart data={trendData} />
                    </Suspense>
                  </div>
                )}

                <div className="ra-history-list">
                  {history.map((item) => (
                    <div
                      key={item.id}
                      role="button"
                      tabIndex={0}
                      className={`ra-history-row ${
                        selectedAnalysis?.id === item.id ? 'active' : ''
                      }`}
                      onClick={() => handleSelectHistory(item.id)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault()
                          handleSelectHistory(item.id)
                        }
                      }}
                    >
                      <div className="ra-history-badge">v{item.version_number}</div>
                      <div className="ra-history-copy">
                        <strong>
                          {item.job_title || item.target_role} · {item.overall_score}/100
                        </strong>
                        <span>
                          {item.resume_name} · {item.matched_skills_count} matched /{' '}
                          {item.missing_skills_count} missing · {formatDateTime(item.created_at)}
                        </span>
                      </div>
                      <button
                        type="button"
                        className="icon-button delete-action"
                        aria-label={`Delete version ${item.version_number}`}
                        disabled={busyAction === `del-${item.id}`}
                        onClick={(e) => handleDeleteHistory(item.id, e)}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              </section>

              <section className="panel ra-panel">
                <PanelHeading
                  title="Compare resume versions"
                  subtitle="Measure concrete score and skill gains across resume revisions"
                />

                {history.length >= 2 ? (
                  <>
                    <form className="ra-compare-controls" onSubmit={handleCompareVersions}>
                      <label className="form-field">
                        <span>Base version</span>
                        <select
                          value={baseVersionId}
                          onChange={(e) => setBaseVersionId(e.target.value)}
                        >
                          {history.map((item) => (
                            <option key={`b-${item.id}`} value={item.id}>
                              v{item.version_number} — {item.overall_score}/100 ({item.resume_name})
                            </option>
                          ))}
                        </select>
                      </label>

                      <label className="form-field">
                        <span>Newer version</span>
                        <select
                          value={targetVersionId}
                          onChange={(e) => setTargetVersionId(e.target.value)}
                        >
                          {history.map((item) => (
                            <option key={`t-${item.id}`} value={item.id}>
                              v{item.version_number} — {item.overall_score}/100 ({item.resume_name})
                            </option>
                          ))}
                        </select>
                      </label>

                      <Button
                        type="submit"
                        icon={GitCompare}
                        disabled={
                          comparing ||
                          !baseVersionId ||
                          !targetVersionId ||
                          baseVersionId === targetVersionId
                        }
                      >
                        {comparing ? 'Comparing...' : 'Compare'}
                      </Button>
                    </form>

                    {comparison ? (
                      <div className="ra-compare-result">
                        <div className="ra-compare-summary">
                          <strong>
                            v{comparison.base_version.version_number}{' '}
                            <ArrowRight size={13} /> v{comparison.target_version.version_number}
                          </strong>
                          <DeltaBadge value={comparison.overall_delta} />
                          {comparison.resume_file_changed && (
                            <span className="band-pill band-developing">
                              Updated PDF file
                            </span>
                          )}
                        </div>
                        <p>{comparison.summary}</p>

                        <div className="ra-delta-grid">
                          <div>
                            <span>Skill Match</span>
                            <DeltaBadge value={comparison.skill_match_delta} />
                          </div>
                          <div>
                            <span>Keywords</span>
                            <DeltaBadge value={comparison.keyword_match_delta} />
                          </div>
                          <div>
                            <span>Structure</span>
                            <DeltaBadge value={comparison.structure_delta} />
                          </div>
                          <div>
                            <span>Impact</span>
                            <DeltaBadge value={comparison.impact_delta} />
                          </div>
                        </div>

                        {comparison.resolved_missing_skills.length > 0 && (
                          <div className="ra-match-group">
                            <h3>Resolved missing skills</h3>
                            <div className="ra-chip-wrap">
                              {comparison.resolved_missing_skills.map((s) => (
                                <span className="ra-chip chip-matched" key={`res-${s}`}>
                                  + {s}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {comparison.newly_added_skills.length > 0 && (
                          <div className="ra-match-group">
                            <h3>Newly detected skills</h3>
                            <div className="ra-chip-wrap">
                              {comparison.newly_added_skills.map((s) => (
                                <span className="topic-chip" key={`new-${s}`}>
                                  {s}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    ) : (
                      <p className="inline-empty">
                        Select two saved versions above and click Compare to see score and skill deltas.
                      </p>
                    )}
                  </>
                ) : (
                  <EmptyState
                    icon={GitCompare}
                    title="Analyze a second version to compare"
                    message="Upload an improved PDF or analyze against another job description to track score and skill improvements side-by-side."
                  />
                )}
              </section>
            </div>
          )}
        </>
      )}
    </>
  )
}
