import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  BookmarkCheck,
  BriefcaseBusiness,
  Calculator,
  CheckCircle2,
  Code2,
  FileSearch,
  Flame,
  FolderGit2,
  Gauge,
  Info,
  MessageSquareText,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Zap,
} from 'lucide-react'

import {
  Button,
  PageHeading,
  PanelHeading,
  ProgressBar,
} from './components.jsx'

import {
  getPlacementReadiness,
  recordReadinessSnapshot,
} from './services/api.js'

import './ReadinessPage.css'

const ReadinessPillarChart = lazy(() =>
  import('./charts.jsx').then((m) => ({ default: m.ReadinessPillarChart }))
)

const ReadinessTrendChart = lazy(() =>
  import('./charts.jsx').then((m) => ({ default: m.ReadinessTrendChart }))
)

const PILLAR_ICONS = {
  dsa: Code2,
  skills: Zap,
  consistency: Flame,
  interviews: MessageSquareText,
  resume: FileSearch,
  portfolio: FolderGit2,
  applications: BriefcaseBusiness,
}

function getBandTone(score) {
  if (score >= 80) return 'ready'
  if (score >= 60) return 'capable'
  if (score >= 35) return 'building'
  return 'starting'
}

function getProgressColor(status) {
  if (status === 'Strong') return 'green'
  if (status === 'Developing') return 'purple'
  if (status === 'Needs Focus') return 'amber'
  return 'blue'
}

function ScoreGauge({ score, band, delta }) {
  const safeScore = Math.max(0, Math.min(100, Number(score) || 0))
  const radius = 56
  const circumference = 2 * Math.PI * radius
  const dashOffset = circumference - (safeScore / 100) * circumference
  const tone = getBandTone(safeScore)

  return (
    <div className={`rd-gauge rd-tone-${tone}`}>
      <svg viewBox="0 0 140 140" className="rd-gauge-svg" aria-label={`Placement readiness score ${safeScore} out of 100`}>
        <circle className="rd-gauge-track" cx="70" cy="70" r={radius} />
        <circle
          className="rd-gauge-fill"
          cx="70"
          cy="70"
          r={radius}
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          transform="rotate(-90 70 70)"
        />
      </svg>
      <div className="rd-gauge-center">
        <strong>{safeScore}</strong>
        <span>out of 100</span>
      </div>
      <div className={`rd-band-pill tone-${tone}`}>{band}</div>
      {delta !== null && delta !== undefined && (
        <div className={`rd-delta ${delta >= 0 ? 'pos' : 'neg'}`}>
          {delta >= 0 ? `+${delta}` : delta} pts vs. previous snapshot
        </div>
      )}
    </div>
  )
}

export function ReadinessPage({
  token,
  notify,
  onNavigate,
  refreshActivities,
}) {
  const [selectedRole, setSelectedRole] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [savingSnap, setSavingSnap] = useState(false)

  const [reloadTick, setReloadTick] = useState(0)

  const refreshReadiness = useCallback(() => {
    setReloadTick((t) => t + 1)
  }, [])

  useEffect(() => {
    if (!token) return undefined
    let active = true

    getPlacementReadiness(token, selectedRole || null)
      .then((result) => {
        if (active) {
          setData(result)
          setError('')
        }
      })
      .catch((err) => {
        if (active) {
          setError(err.message || 'Unable to compute Placement Readiness overview.')
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [token, selectedRole, reloadTick])

  async function handleSaveSnapshot() {
    if (savingSnap) return
    setSavingSnap(true)
    try {
      const snap = await recordReadinessSnapshot(token)
      notify(
        `Saved today's readiness snapshot (${snap.overall_score}/100 · ${snap.readiness_band}).`,
        'success'
      )
      refreshActivities?.()
      refreshReadiness()
    } catch (err) {
      notify(err.message || 'Unable to save readiness snapshot.', 'error')
    } finally {
      setSavingSnap(false)
    }
  }

  return (
    <div className="rd-page">
      <PageHeading
        eyebrow="UNIFIED PREPARATION INDICATOR"
        title="Placement Readiness Dashboard"
        description="A transparent, weighted synthesis of your DSA preparation, technical skills, coding consistency, interviews, resume, portfolio, and application activity."
        action={
          <div className="rd-header-actions">
            <select
              aria-label="Preview readiness for target role"
              className="rd-role-select"
              value={selectedRole}
              onChange={(e) => setSelectedRole(e.target.value)}
            >
              <option value="">Profile target role ({data?.target_role || 'Default'})</option>
              {(data?.available_roles || []).map((role) => (
                <option key={role} value={role}>
                  Preview: {role}
                </option>
              ))}
            </select>
            <Button
              variant="secondary"
              icon={BookmarkCheck}
              onClick={handleSaveSnapshot}
              disabled={savingSnap || loading}
            >
              {savingSnap ? 'Saving...' : 'Save snapshot'}
            </Button>
            <Button
              variant="primary"
              icon={RefreshCw}
              onClick={refreshReadiness}
              disabled={loading}
            >
              Refresh
            </Button>
          </div>
        }
      />

      {loading && !data ? (
        <section className="panel rd-state-panel">
          <RefreshCw size={17} className="rd-spin" />
          <span>Calculating explainable readiness score from your live PlacementPath data...</span>
        </section>
      ) : error ? (
        <section className="panel rd-state-panel rd-error-panel">
          <div className="rd-error-copy">
            <AlertCircle size={17} />
            <span>{error}</span>
          </div>
          <Button variant="secondary" onClick={refreshReadiness}>
            Try again
          </Button>
        </section>
      ) : data ? (
        <>
          {/* HERO OVERVIEW */}
          <section className="panel rd-hero">
            <ScoreGauge
              score={data.overall_score}
              band={data.readiness_band}
              delta={data.score_delta}
            />

            <div className="rd-hero-details">
              <div className="rd-hero-head">
                <div>
                  <span className="rd-kicker">EXPLAINABLE READINESS BREAKDOWN</span>
                  <h2>
                    Target Role: <span>{data.target_role}</span>
                  </h2>
                </div>
                <span className="rd-computed-chip">
                  <Gauge size={13} />
                  7 real-data pillars · 100% deterministic
                </span>
              </div>

              <div className="rd-formula-box">
                <Calculator size={15} />
                <div>
                  <strong>How this score is calculated:</strong>{' '}
                  <span>{data.formula_summary}</span>
                </div>
              </div>

              <div className="rd-disclaimer-box">
                <ShieldAlert size={15} />
                <span>{data.disclaimer}</span>
              </div>

              <div className="rd-highlights-row">
                <div className="rd-highlight-group">
                  <span className="rd-highlight-label strength">
                    <CheckCircle2 size={13} /> Strongest Pillars
                  </span>
                  <div className="rd-pill-wrap">
                    {data.strengths.length > 0 ? (
                      data.strengths.map((item) => (
                        <span key={item} className="rd-pill pill-strong">
                          {item}
                        </span>
                      ))
                    ) : (
                      <span className="rd-pill pill-muted">
                        Build any pillar to 70+ to highlight strengths
                      </span>
                    )}
                  </div>
                </div>

                <div className="rd-highlight-group">
                  <span className="rd-highlight-label focus">
                    <Sparkles size={13} /> Highest-Leverage Focus
                  </span>
                  <div className="rd-pill-wrap">
                    {data.focus_areas.length > 0 ? (
                      data.focus_areas.map((item) => (
                        <span key={item} className="rd-pill pill-focus">
                          {item}
                        </span>
                      ))
                    ) : (
                      <span className="rd-pill pill-strong">
                        All 7 pillars are above 65 — keep momentum!
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          </section>

          {/* VISUAL CHARTS */}
          <section className="rd-charts-grid">
            <div className="panel rd-chart-panel">
              <PanelHeading
                title="7-Pillar Readiness Profile"
                subtitle="Raw score (0–100) per preparation dimension — hover for weight & contribution"
              />
              <div className="rd-chart-box">
                <Suspense fallback={<div className="rd-chart-loading">Loading chart...</div>}>
                  <ReadinessPillarChart data={data.pillars} />
                </Suspense>
              </div>
            </div>

            <div className="panel rd-chart-panel">
              <PanelHeading
                title="Readiness Score History"
                subtitle="Persisted daily snapshots stored in PostgreSQL as your preparation evolves"
                action={
                  <span className="rd-snap-count">
                    <TrendingUp size={13} />
                    {data.history.length} snapshot{data.history.length === 1 ? '' : 's'}
                  </span>
                }
              />
              <div className="rd-chart-box">
                {data.history.length > 0 ? (
                  <Suspense fallback={<div className="rd-chart-loading">Loading chart...</div>}>
                    <ReadinessTrendChart data={data.history} />
                  </Suspense>
                ) : (
                  <div className="rd-chart-loading">
                    Click &ldquo;Save snapshot&rdquo; to start recording your daily readiness trend.
                  </div>
                )}
              </div>
              {data.history.length === 1 && (
                <p className="rd-history-note">
                  <Info size={13} />
                  Today&apos;s baseline snapshot ({data.history[0].overall_score}/100) is recorded. As you practice across days, your longitudinal trend line will grow automatically.
                </p>
              )}
            </div>
          </section>

          {/* 7-PILLAR TRANSPARENT BREAKDOWN CARDS */}
          <section className="rd-section-block">
            <div className="rd-section-title">
              <h2>Detailed Pillar Breakdown</h2>
              <p>Every score links directly to your live records with its exact formula and weighted contribution.</p>
            </div>

            <div className="rd-pillars-grid">
              {data.pillars.map((pillar) => {
                const Icon = PILLAR_ICONS[pillar.key] || Gauge
                const statusClass = pillar.status.toLowerCase().replace(/\s+/g, '-')

                return (
                  <article key={pillar.key} className="panel rd-pillar-card">
                    <div className="rd-pillar-head">
                      <div className="rd-pillar-title-wrap">
                        <div className={`rd-pillar-icon status-${statusClass}`}>
                          <Icon size={17} />
                        </div>
                        <div>
                          <h3>{pillar.name}</h3>
                          <span className="rd-weight-tag">
                            {pillar.weight_percent}% weight · +{pillar.weighted_contribution} pts
                          </span>
                        </div>
                      </div>
                      <span className={`rd-status-badge status-${statusClass}`}>
                        {pillar.status}
                      </span>
                    </div>

                    <div className="rd-pillar-score-row">
                      <strong>{pillar.score}/100</strong>
                      <div className="rd-pillar-bar-wrap">
                        <ProgressBar
                          value={pillar.score}
                          color={getProgressColor(pillar.status)}
                          size="small"
                        />
                      </div>
                    </div>

                    <p className="rd-pillar-summary">{pillar.summary}</p>

                    <div className="rd-metrics-grid">
                      {pillar.metrics.map((metric) => (
                        <div key={metric.label} className="rd-metric-chip">
                          <span>{metric.label}</span>
                          <strong>{metric.value}</strong>
                        </div>
                      ))}
                    </div>

                    <div className="rd-pillar-formula">
                      <strong>Formula:</strong> {pillar.formula}
                    </div>

                    <div className="rd-pillar-footer">
                      <button
                        type="button"
                        className="rd-jump-btn"
                        onClick={() => onNavigate?.(pillar.target_page)}
                      >
                        {pillar.action_label}
                        <ArrowRight size={14} />
                      </button>
                    </div>
                  </article>
                )
              })}
            </div>
          </section>

          {/* PERSONALIZED NEXT-BEST-STEP RECOMMENDATIONS */}
          <section className="panel rd-recs-panel">
            <PanelHeading
              title="Personalized Next-Best Steps"
              subtitle="Prioritized strictly by your lowest-scoring, highest-weight preparation dimensions"
            />

            {data.recommendations.length === 0 ? (
              <div className="rd-all-strong">
                <CheckCircle2 size={18} />
                <span>
                  All 7 preparation pillars are in strong territory. Keep practicing mock interviews and tracking applications consistently!
                </span>
              </div>
            ) : (
              <div className="rd-recs-grid">
                {data.recommendations.map((rec, idx) => (
                  <div key={`${rec.pillar}-${idx}`} className="rd-rec-card">
                    <div className="rd-rec-top">
                      <span className={`rd-priority-pill prio-${rec.priority.toLowerCase()}`}>
                        {rec.priority} Priority
                      </span>
                      <span className="rd-rec-pillar">{rec.pillar}</span>
                      <span className="rd-rec-impact">{rec.estimated_impact}</span>
                    </div>
                    <h4>{rec.title}</h4>
                    <p>{rec.reason}</p>
                    <button
                      type="button"
                      className="rd-jump-btn"
                      onClick={() => onNavigate?.(rec.target_page)}
                    >
                      {rec.action_label}
                      <ArrowRight size={14} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      ) : null}
    </div>
  )
}

export default ReadinessPage
