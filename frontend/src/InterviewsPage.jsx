import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  Award,
  BarChart3,
  BookOpen,
  CheckCircle2,
  ChevronRight,
  Circle,
  Clock3,
  Info,
  MessageSquareText,
  Play,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
  Trophy,
  Users,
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

import { interviewQuestions } from './data.js'

import {
  completeInterviewQuestion,
  completeMockInterviewSession,
  createMockInterviewSession,
  deleteMockInterviewSession,
  getInterviewAnalytics,
  getInterviewProgress,
  getMockInterviewSession,
  removeInterviewProgress,
  submitMockInterviewAnswer,
} from './services/api.js'

import { InterviewStudioPanel } from './CareerHubPanels.jsx'
import './InterviewsPage.css'

const InterviewScoreTrendChart = lazy(() =>
  import('./charts.jsx').then((module) => ({
    default: module.InterviewScoreTrendChart,
  }))
)

const InterviewCategoryChart = lazy(() =>
  import('./charts.jsx').then((module) => ({
    default: module.InterviewCategoryChart,
  }))
)

const TABS = [
  { id: 'studio', label: 'Practice Studio (11 Domains)', icon: MessageSquareText },
  { id: 'mock', label: 'AI Mock Interview', icon: Sparkles },
  { id: 'analytics', label: 'History & Progress', icon: BarChart3 },
  { id: 'bank', label: 'Study Question Bank', icon: BookOpen },
]

function formatShortDateTime(isoString) {
  if (!isoString) return '—'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function InterviewsPage({
  token,
  recordActivity,
  notify,
  refreshActivities,
}) {
  const [activeTab, setActiveTab] = useState('mock')

  // AI Interview Analytics & Sessions state
  const [analytics, setAnalytics] = useState(null)
  const [analyticsLoading, setAnalyticsLoading] = useState(true)
  const [analyticsError, setAnalyticsError] = useState('')
  const [analyticsReload, setAnalyticsReload] = useState(0)

  // Session Setup controls
  const [targetRole, setTargetRole] = useState('Software Developer')
  const [selectedCategory, setSelectedCategory] = useState('Mixed')
  const [selectedDifficulty, setSelectedDifficulty] = useState('Mixed')
  const [questionCount, setQuestionCount] = useState(3)
  const [startingSession, setStartingSession] = useState(false)

  // Active mock session runner
  const [activeSession, setActiveSession] = useState(null)
  const [currentAnswerIndex, setCurrentAnswerIndex] = useState(0)
  const [answerDraft, setAnswerDraft] = useState('')
  const [evaluating, setEvaluating] = useState(false)
  const [finishing, setFinishing] = useState(false)
  const [showReference, setShowReference] = useState(false)

  // Existing Question Bank state (preserved 100%)
  const [bankCategory, setBankCategory] = useState('DSA')
  const [bankQuestionIndex, setBankQuestionIndex] = useState(0)
  const [revealed, setRevealed] = useState([])
  const [completedQuestions, setCompletedQuestions] = useState([])
  const [bankLoading, setBankLoading] = useState(true)
  const [bankSaving, setBankSaving] = useState(false)
  const [bankError, setBankError] = useState('')
  const [bankRetry, setBankRetry] = useState(0)
  const busyRef = useRef(false)

  const reloadAnalytics = useCallback(() => {
    setAnalyticsReload((c) => c + 1)
  }, [])

  // Load AI Interview analytics
  useEffect(() => {
    let active = true

    async function fetchAnalytics() {
      try {
        const res = await getInterviewAnalytics(token)
        if (!active) return
        setAnalytics(res)
        setTargetRole((prev) => prev || res.default_target_role)
        setAnalyticsError('')
      } catch (err) {
        if (active) {
          setAnalyticsError(err.message || 'Unable to load interview analytics.')
        }
      } finally {
        if (active) {
          setAnalyticsLoading(false)
        }
      }
    }

    if (token) {
      fetchAnalytics()
    }

    return () => {
      active = false
    }
  }, [token, analyticsReload])

  // Load existing question-bank progress from PostgreSQL
  useEffect(() => {
    let active = true

    async function loadBankProgress() {
      try {
        const result = await getInterviewProgress(token)
        if (!Array.isArray(result)) {
          throw new Error('Unexpected interview progress response.')
        }
        const ids = result.map((item) =>
          String(typeof item === 'object' ? item.question_id : item)
        )
        if (active) {
          setCompletedQuestions([...new Set(ids)])
          setBankError('')
        }
      } catch (err) {
        if (active) {
          setBankError(err.message || 'Unable to load question bank progress.')
        }
      } finally {
        if (active) {
          setBankLoading(false)
        }
      }
    }

    if (token) {
      loadBankProgress()
    }

    return () => {
      active = false
    }
  }, [token, bankRetry])

  // Start new mock interview session
  async function handleStartSession(event) {
    event.preventDefault()
    if (startingSession) return
    setStartingSession(true)

    try {
      const session = await createMockInterviewSession(token, {
        target_role: targetRole || null,
        category: selectedCategory,
        difficulty: selectedDifficulty,
        question_count: Number(questionCount) || 3,
      })
      setActiveSession(session)
      setCurrentAnswerIndex(0)
      setAnswerDraft('')
      setShowReference(false)
      notify(
        `Started ${session.category} mock interview (${session.total_questions} questions).`
      )
      reloadAnalytics()
    } catch (err) {
      notify(err.message || 'Unable to start mock interview session.', 'error')
    } finally {
      setStartingSession(false)
    }
  }

  // Submit answer for rubric evaluation
  async function handleSubmitAnswer(event) {
    event.preventDefault()
    if (!activeSession || evaluating) return

    const currentAnswer = activeSession.answers[currentAnswerIndex]
    if (!currentAnswer) return

    const trimmed = answerDraft.trim()
    if (trimmed.length < 5) {
      notify('Write at least a brief sentence before submitting.', 'error')
      return
    }

    setEvaluating(true)
    try {
      const updatedSession = await submitMockInterviewAnswer(
        token,
        activeSession.id,
        currentAnswer.id,
        trimmed
      )
      setActiveSession(updatedSession)
      const evaluated = updatedSession.answers[currentAnswerIndex]
      setShowReference(false)
      notify(
        `Evaluated: ${evaluated?.score ?? 0}/100` +
          (updatedSession.status === 'completed'
            ? ` · Session complete (avg ${updatedSession.average_score}/100)!`
            : '')
      )
      reloadAnalytics()
      if (updatedSession.status === 'completed') {
        refreshActivities?.()
      }
    } catch (err) {
      notify(err.message || 'Unable to evaluate answer.', 'error')
    } finally {
      setEvaluating(false)
    }
  }

  async function handleFinishEarly() {
    if (!activeSession || finishing) return
    setFinishing(true)
    try {
      const updated = await completeMockInterviewSession(token, activeSession.id)
      setActiveSession(updated)
      notify(`Session completed (average score: ${updated.average_score ?? 0}/100).`)
      reloadAnalytics()
      refreshActivities?.()
    } catch (err) {
      notify(err.message || 'Unable to complete session.', 'error')
    } finally {
      setFinishing(false)
    }
  }

  async function handleOpenPastSession(sessionId) {
    try {
      const detail = await getMockInterviewSession(token, sessionId)
      setActiveSession(detail)
      const firstUnanswered = detail.answers.findIndex((a) => a.score === null)
      const idx = firstUnanswered >= 0 ? firstUnanswered : 0
      setCurrentAnswerIndex(idx)
      setAnswerDraft(detail.answers[idx]?.user_answer || '')
      setShowReference(false)
      setActiveTab('mock')
    } catch (err) {
      notify(err.message || 'Unable to open mock session.', 'error')
    }
  }

  async function handleDeleteSession(sessionId, event) {
    event.stopPropagation()
    if (!window.confirm('Delete this mock interview session?')) return
    try {
      await deleteMockInterviewSession(token, sessionId)
      if (activeSession?.id === sessionId) {
        setActiveSession(null)
      }
      notify('Mock interview session deleted.')
      reloadAnalytics()
    } catch (err) {
      notify(err.message || 'Unable to delete session.', 'error')
    }
  }

  function handleSwitchQuestion(nextIdx) {
    if (!activeSession) return
    const bounded = Math.max(
      0,
      Math.min(activeSession.answers.length - 1, nextIdx)
    )
    setCurrentAnswerIndex(bounded)
    setAnswerDraft(activeSession.answers[bounded]?.user_answer || '')
    setShowReference(false)
  }

  // Existing Question Bank toggle handler
  async function toggleBankCompleted(id) {
    if (!token || bankLoading || bankError || busyRef.current) return
    const questionId = String(id)
    const alreadyCompleted = completedQuestions.includes(questionId)

    busyRef.current = true
    setBankSaving(true)

    try {
      if (alreadyCompleted) {
        await removeInterviewProgress(token, questionId)
        setCompletedQuestions((items) => items.filter((item) => item !== questionId))
        notify?.('Question marked as incomplete.')
      } else {
        await completeInterviewQuestion(token, questionId)
        setCompletedQuestions((items) => [...new Set([...items, questionId])])
        recordActivity?.(
          'interview-question-completed',
          `Completed ${bankCategory} interview question`
        )
        notify?.('Interview question completed.')
      }
    } catch (err) {
      notify?.(err.message, 'error')
    } finally {
      busyRef.current = false
      setBankSaving(false)
    }
  }

  // Question Bank calculations
  const bankCategories = Object.keys(interviewQuestions)
  const allBankQuestions = Object.values(interviewQuestions).flat()
  const bankQuestions = interviewQuestions[bankCategory] || []
  const currentBankQuestion = bankQuestions[bankQuestionIndex]
  const bankCompletedCount = allBankQuestions.filter((q) =>
    completedQuestions.includes(String(q.id))
  ).length
  const bankProgress = allBankQuestions.length
    ? Math.round((bankCompletedCount / allBankQuestions.length) * 100)
    : 0

  const currentMockAnswer = activeSession?.answers?.[currentAnswerIndex] || null
  const draftWordCount = answerDraft.trim()
    ? answerDraft.trim().split(/\s+/).length
    : 0

  return (
    <>
      <PageHeading
        eyebrow="PRACTICE WITH PURPOSE"
        title="AI Interview Preparation"
        description="Run role-based technical & HR mock interviews across Java, DSA, DBMS, OS, Computer Networks, OOP, and Behavioral rounds with instant rubric feedback."
        action={
          activeSession && (
            <Button
              variant="secondary"
              onClick={() => {
                setActiveSession(null)
                setAnswerDraft('')
                setActiveTab('mock')
              }}
            >
              New mock session
            </Button>
          )
        }
      />

      {/* Tabs */}
      <div className="iv-tabs" role="tablist" aria-label="Interview preparation modes">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={activeTab === id}
            className={`iv-tab ${activeTab === id ? 'active' : ''}`}
            onClick={() => setActiveTab(id)}
          >
            <Icon size={15} />
            <span>{label}</span>
          </button>
        ))}
      </div>

      {/* TAB 0: INDIVIDUAL INTERVIEW PRACTICE STUDIO */}
      {activeTab === 'studio' && (
        <InterviewStudioPanel token={token} notify={notify} />
      )}

      {/* TAB 1: AI MOCK INTERVIEW */}
      {activeTab === 'mock' && (
        <>
          {analyticsLoading ? (
            <section className="panel iv-state-panel" role="status">
              <RefreshCw size={18} className="spin-icon" />
              <span>Loading AI Interview Preparation...</span>
            </section>
          ) : analyticsError ? (
            <section className="panel iv-state-panel iv-error-panel" role="alert">
              <AlertCircle size={18} />
              <div>
                <strong>Unable to load interview workspace</strong>
                <p>{analyticsError}</p>
              </div>
              <Button
                variant="secondary"
                onClick={() => {
                  setAnalyticsLoading(true)
                  reloadAnalytics()
                }}
              >
                Try again
              </Button>
            </section>
          ) : !activeSession ? (
            <div className="iv-setup-layout">
              <section className="panel iv-setup-panel">
                <PanelHeading
                  title="Configure your mock interview"
                  subtitle="Questions are tailored to your target role, domain focus, and difficulty"
                />

                <form className="iv-setup-form" onSubmit={handleStartSession}>
                  <div className="iv-setup-grid">
                    <label className="form-field">
                      <span>Target role</span>
                      <select
                        value={targetRole}
                        disabled={startingSession}
                        onChange={(e) => setTargetRole(e.target.value)}
                      >
                        {(analytics?.available_roles || ['Software Developer']).map(
                          (role) => (
                            <option key={role} value={role}>
                              {role}
                            </option>
                          )
                        )}
                      </select>
                    </label>

                    <label className="form-field">
                      <span>Interview topic / round</span>
                      <select
                        value={selectedCategory}
                        disabled={startingSession}
                        onChange={(e) => setSelectedCategory(e.target.value)}
                      >
                        {(analytics?.available_categories || ['Mixed']).map(
                          (cat) => (
                            <option key={cat} value={cat}>
                              {cat === 'Mixed' ? 'Mixed (Full Technical + HR Loop)' : cat}
                            </option>
                          )
                        )}
                      </select>
                    </label>

                    <label className="form-field">
                      <span>Difficulty level</span>
                      <select
                        value={selectedDifficulty}
                        disabled={startingSession}
                        onChange={(e) => setSelectedDifficulty(e.target.value)}
                      >
                        {['Mixed', 'Beginner', 'Intermediate', 'Advanced'].map(
                          (diff) => (
                            <option key={diff} value={diff}>
                              {diff}
                            </option>
                          )
                        )}
                      </select>
                    </label>

                    <label className="form-field">
                      <span>Number of questions</span>
                      <select
                        value={questionCount}
                        disabled={startingSession}
                        onChange={(e) => setQuestionCount(Number(e.target.value))}
                      >
                        {[3, 5, 7].map((n) => (
                          <option key={n} value={n}>
                            {n} questions
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>

                  <div className="iv-rubric-banner">
                    <Info size={15} />
                    <span>{analytics?.rubric_note}</span>
                  </div>

                  <div className="iv-setup-actions">
                    <Button type="submit" icon={Play} disabled={startingSession}>
                      {startingSession ? 'Preparing questions...' : 'Start mock interview'}
                    </Button>
                  </div>
                </form>
              </section>

              <section className="panel iv-recent-side">
                <PanelHeading
                  title="Recent mock sessions"
                  subtitle="Resume an active round or review past feedback"
                />
                {analytics?.recent_sessions?.length > 0 ? (
                  <div className="iv-history-list">
                    {analytics.recent_sessions.slice(0, 5).map((s) => (
                      <div
                        key={s.id}
                        role="button"
                        tabIndex={0}
                        className="iv-history-row"
                        onClick={() => handleOpenPastSession(s.id)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault()
                            handleOpenPastSession(s.id)
                          }
                        }}
                      >
                        <div className="iv-history-copy">
                          <strong>
                            {s.category} · {s.target_role}
                          </strong>
                          <span>
                            {s.answered_questions}/{s.total_questions} answered ·{' '}
                            {s.average_score !== null ? `${s.average_score}/100` : 'Not scored'} ·{' '}
                            {formatShortDateTime(s.started_at)}
                          </span>
                        </div>
                        <span
                          className={`band-pill ${
                            s.status === 'completed' ? 'band-strong' : 'band-developing'
                          }`}
                        >
                          {s.status === 'completed' ? 'Completed' : 'In progress'}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="inline-empty">
                    No mock interview sessions yet. Configure a session on the left to begin.
                  </p>
                )}
              </section>
            </div>
          ) : (
            <div className="iv-runner-stack">
              {/* Session Header & Question Stepper */}
              <section className="panel iv-session-bar">
                <div className="iv-session-meta">
                  <div>
                    <span className="iv-session-kicker">
                      MOCK INTERVIEW · {activeSession.target_role.toUpperCase()}
                    </span>
                    <h2>
                      {activeSession.category} Round ({activeSession.difficulty})
                    </h2>
                  </div>
                  <div className="iv-session-badges">
                    <span className="topic-chip">
                      {activeSession.answered_questions} / {activeSession.total_questions} answered
                    </span>
                    {activeSession.average_score !== null && (
                      <span className="band-pill band-developing">
                        Avg: {activeSession.average_score}/100
                      </span>
                    )}
                    {activeSession.status === 'in_progress' && (
                      <Button
                        type="button"
                        variant="subtle"
                        disabled={finishing}
                        onClick={handleFinishEarly}
                      >
                        {finishing ? 'Finishing...' : 'Finish session'}
                      </Button>
                    )}
                  </div>
                </div>

                <ProgressBar
                  value={Math.round(
                    (activeSession.answered_questions / activeSession.total_questions) *
                      100
                  )}
                  size="small"
                />

                <div className="iv-question-pills">
                  {activeSession.answers.map((ans, idx) => (
                    <button
                      key={ans.id}
                      type="button"
                      className={`iv-q-pill ${
                        idx === currentAnswerIndex ? 'current' : ''
                      } ${ans.score !== null ? 'scored' : ''}`}
                      onClick={() => handleSwitchQuestion(idx)}
                    >
                      Q{ans.question_order}
                      {ans.score !== null ? ` · ${ans.score}` : ''}
                    </button>
                  ))}
                </div>
              </section>

              {/* Completed Session Summary Banner */}
              {activeSession.status === 'completed' && (
                <section className="panel iv-summary-panel">
                  <div className="iv-summary-head">
                    <div className="iv-summary-score">
                      <Trophy size={20} />
                      <div>
                        <span>FINAL MOCK SCORE</span>
                        <strong>{activeSession.average_score ?? 0} / 100</strong>
                      </div>
                    </div>
                    <p>{activeSession.overall_feedback}</p>
                  </div>

                  <div className="iv-summary-cols">
                    <div>
                      <h3>Strengths</h3>
                      {activeSession.strengths.length > 0 ? (
                        <ul>
                          {activeSession.strengths.map((s) => (
                            <li key={s}>{s}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="inline-empty">Keep practicing to build 70+ domain strengths.</p>
                      )}
                    </div>
                    <div>
                      <h3>Focus areas for next round</h3>
                      {activeSession.improvement_areas.length > 0 ? (
                        <ul>
                          {activeSession.improvement_areas.map((imp) => (
                            <li key={imp}>{imp}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="inline-empty">Strong performance across all questions.</p>
                      )}
                    </div>
                  </div>
                </section>
              )}

              {/* Active Question Card & Evaluation */}
              {currentMockAnswer && (
                <section className="panel iv-question-stage">
                  <div className="iv-q-topline">
                    <div className="iv-q-tags">
                      <span className="topic-chip">
                        Question {currentMockAnswer.question_order} of{' '}
                        {activeSession.total_questions}
                      </span>
                      <span className="topic-chip">{currentMockAnswer.category}</span>
                      <span className="topic-chip">{currentMockAnswer.difficulty}</span>
                    </div>
                    {currentMockAnswer.score !== null && (
                      <span
                        className={`band-pill ${
                          currentMockAnswer.score >= 75
                            ? 'band-strong'
                            : currentMockAnswer.score >= 50
                              ? 'band-developing'
                              : 'band-weak'
                        }`}
                      >
                        Score: {currentMockAnswer.score}/100
                      </span>
                    )}
                  </div>

                  <h3 className="iv-prompt-text">{currentMockAnswer.question_text}</h3>

                  <form onSubmit={handleSubmitAnswer}>
                    <label className="form-field">
                      <span>Your interview response</span>
                      <textarea
                        rows={6}
                        maxLength={5000}
                        disabled={evaluating}
                        placeholder="Structure your answer clearly: define key concepts, explain how it works, include time/space complexity or a concrete example..."
                        value={answerDraft}
                        onChange={(e) => setAnswerDraft(e.target.value)}
                      />
                    </label>

                    <div className="iv-answer-footer">
                      <span className="iv-word-count">
                        {draftWordCount} words · aim for 40–200 concise words
                      </span>
                      <div className="iv-answer-actions">
                        <Button
                          type="button"
                          variant="subtle"
                          disabled={currentAnswerIndex === 0}
                          onClick={() => handleSwitchQuestion(currentAnswerIndex - 1)}
                        >
                          Previous
                        </Button>
                        <Button
                          type="submit"
                          icon={Send}
                          disabled={evaluating || answerDraft.trim().length < 5}
                        >
                          {evaluating
                            ? 'Evaluating...'
                            : currentMockAnswer.score !== null
                              ? 'Re-evaluate answer'
                              : 'Submit & evaluate'}
                        </Button>
                        {currentAnswerIndex < activeSession.answers.length - 1 && (
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={() => handleSwitchQuestion(currentAnswerIndex + 1)}
                          >
                            Next question
                          </Button>
                        )}
                      </div>
                    </div>
                  </form>

                  {/* Evaluation Feedback Card */}
                  {currentMockAnswer.score !== null && (
                    <div className="iv-eval-box">
                      <div className="iv-eval-scores">
                        <div>
                          <span>Concept Coverage (55%)</span>
                          <strong>{currentMockAnswer.concept_coverage_score}/100</strong>
                          <ProgressBar
                            value={currentMockAnswer.concept_coverage_score ?? 0}
                            size="small"
                          />
                        </div>
                        <div>
                          <span>Clarity & Structure (25%)</span>
                          <strong>{currentMockAnswer.clarity_structure_score}/100</strong>
                          <ProgressBar
                            value={currentMockAnswer.clarity_structure_score ?? 0}
                            size="small"
                            color="blue"
                          />
                        </div>
                        <div>
                          <span>Depth & Examples (20%)</span>
                          <strong>{currentMockAnswer.depth_examples_score}/100</strong>
                          <ProgressBar
                            value={currentMockAnswer.depth_examples_score ?? 0}
                            size="small"
                          />
                        </div>
                      </div>

                      <p className="iv-eval-feedback">{currentMockAnswer.feedback}</p>

                      <div className="iv-concepts-row">
                        <div>
                          <h4>Covered concepts ({currentMockAnswer.matched_concepts.length})</h4>
                          <div className="iv-chip-wrap">
                            {currentMockAnswer.matched_concepts.length > 0 ? (
                              currentMockAnswer.matched_concepts.map((c) => (
                                <span className="iv-chip chip-hit" key={c}>
                                  <CheckCircle2 size={12} /> {c}
                                </span>
                              ))
                            ) : (
                              <span className="inline-empty">None matched yet</span>
                            )}
                          </div>
                        </div>
                        <div>
                          <h4>Missed concepts ({currentMockAnswer.missed_concepts.length})</h4>
                          <div className="iv-chip-wrap">
                            {currentMockAnswer.missed_concepts.length > 0 ? (
                              currentMockAnswer.missed_concepts.map((c) => (
                                <span className="iv-chip chip-miss" key={c}>
                                  <XCircle size={12} /> {c}
                                </span>
                              ))
                            ) : (
                              <span className="iv-chip chip-hit">All key concepts covered</span>
                            )}
                          </div>
                        </div>
                      </div>

                      {currentMockAnswer.improvement_tips.length > 0 && (
                        <div className="iv-tips-box">
                          <h4>Personalized improvement tips</h4>
                          <ul>
                            {currentMockAnswer.improvement_tips.map((tip) => (
                              <li key={tip}>{tip}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {currentMockAnswer.reference_answer && (
                        <div className="iv-ref-wrap">
                          <button
                            type="button"
                            className="answer-toggle"
                            onClick={() => setShowReference((prev) => !prev)}
                          >
                            {showReference
                              ? 'Hide model reference answer'
                              : 'Reveal model reference answer'}
                            <ChevronRight
                              size={15}
                              className={showReference ? 'rotated' : ''}
                            />
                          </button>

                          {showReference && (
                            <div className="answer-box" style={{ marginTop: 10 }}>
                              <strong>Model reference answer</strong>
                              <p>{currentMockAnswer.reference_answer}</p>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                </section>
              )}
            </div>
          )}
        </>
      )}

      {/* TAB 2: HISTORY & PROGRESS ANALYTICS */}
      {activeTab === 'analytics' && analytics && (
        <>
          <div className="stats-grid">
            <StatCard
              icon={MessageSquareText}
              label="Completed sessions"
              value={analytics.completed_sessions}
              meta={`${analytics.total_sessions} total started`}
              accent="purple"
            />
            <StatCard
              icon={CheckCircle2}
              label="Evaluated answers"
              value={analytics.total_evaluated_answers}
              meta="Rubric-scored responses"
              accent="blue"
            />
            <StatCard
              icon={Award}
              label="Overall avg score"
              value={
                analytics.overall_average_score !== null
                  ? `${analytics.overall_average_score} / 100`
                  : '—'
              }
              meta={
                analytics.weakest_category
                  ? `Focus next: ${analytics.weakest_category}`
                  : 'Complete a mock round'
              }
              accent="green"
            />
            <StatCard
              icon={Trophy}
              label="Best session"
              value={
                analytics.best_session_score !== null
                  ? `${analytics.best_session_score} / 100`
                  : '—'
              }
              meta="Highest mock round average"
              accent="orange"
            />
          </div>

          <div className="iv-analytics-grid">
            <section className="panel iv-analytics-panel">
              <PanelHeading
                title="Mock interview score progression"
                subtitle="Average score across your completed mock sessions"
              />
              {analytics.score_trend.length > 0 ? (
                <div className="iv-chart-box">
                  <Suspense fallback={<div className="chart-loading" />}>
                    <InterviewScoreTrendChart data={analytics.score_trend} />
                  </Suspense>
                </div>
              ) : (
                <EmptyState
                  icon={Clock3}
                  title="No completed sessions yet"
                  message="Finish a mock interview round to visualize your score trend."
                />
              )}
            </section>

            <section className="panel iv-analytics-panel">
              <PanelHeading
                title="Performance by interview domain"
                subtitle="Average rubric score across Java, DSA, DBMS, OS, CN, OOP & HR"
              />
              {analytics.category_performance.length > 0 ? (
                <div className="iv-chart-box">
                  <Suspense fallback={<div className="chart-loading" />}>
                    <InterviewCategoryChart data={analytics.category_performance} />
                  </Suspense>
                </div>
              ) : (
                <EmptyState
                  icon={BarChart3}
                  title="No domain scores yet"
                  message="Answer mock interview questions to compare strengths across CS domains."
                />
              )}
            </section>
          </div>

          <section className="panel iv-analytics-panel">
            <PanelHeading
              title="Mock interview history"
              subtitle="Click any session to inspect answers, missed concepts, and feedback"
            />
            {analytics.recent_sessions.length > 0 ? (
              <div className="iv-history-list">
                {analytics.recent_sessions.map((s) => (
                  <div
                    key={s.id}
                    role="button"
                    tabIndex={0}
                    className="iv-history-row"
                    onClick={() => handleOpenPastSession(s.id)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        handleOpenPastSession(s.id)
                      }
                    }}
                  >
                    <div className="iv-history-copy">
                      <strong>
                        {s.category} Round ({s.difficulty}) — {s.target_role}
                      </strong>
                      <span>
                        {s.answered_questions}/{s.total_questions} answered ·{' '}
                        {s.average_score !== null ? `Score ${s.average_score}/100` : 'Unscored'} ·{' '}
                        {formatShortDateTime(s.started_at)}
                      </span>
                    </div>
                    <span
                      className={`band-pill ${
                        s.status === 'completed' ? 'band-strong' : 'band-developing'
                      }`}
                    >
                      {s.status === 'completed' ? 'Completed' : 'In progress'}
                    </span>
                    <button
                      type="button"
                      className="icon-button delete-action"
                      aria-label={`Delete mock session ${s.id}`}
                      onClick={(e) => handleDeleteSession(s.id, e)}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                icon={MessageSquareText}
                title="No interview history yet"
                message="Start your first AI Mock Interview session to track improvement over time."
                action={
                  <Button icon={Play} onClick={() => setActiveTab('mock')}>
                    Start mock interview
                  </Button>
                }
              />
            )}
          </section>
        </>
      )}

      {/* TAB 3: EXISTING STUDY QUESTION BANK (100% PRESERVED) */}
      {activeTab === 'bank' && (
        <>
          {bankLoading && (
            <p role="status">Loading interview progress...</p>
          )}

          {bankError && (
            <div className="panel" role="alert" style={{ padding: 16, marginBottom: 14 }}>
              <p>{bankError}</p>
              <Button
                variant="secondary"
                onClick={() => setBankRetry((value) => value + 1)}
              >
                Try again
              </Button>
            </div>
          )}

          <div className="interview-progress">
            <div className="interview-progress-icon">
              <Users size={20} />
            </div>
            <div className="interview-progress-copy">
              <strong>
                {bankLoading || bankError
                  ? 'Progress unavailable'
                  : `${bankCompletedCount} of ${allBankQuestions.length} study questions completed`}
              </strong>
              <span>Your question bank checklist progress</span>
            </div>
            <div className="interview-progress-number">
              {bankLoading || bankError ? '—' : `${bankProgress}%`}
            </div>
            <div className="interview-progress-bar">
              <ProgressBar value={bankProgress} />
            </div>
          </div>

          <div className="interview-layout">
            <aside className="panel category-panel">
              <PanelHeading title="Categories" />
              <div className="category-list">
                {bankCategories.map((item) => {
                  const count = interviewQuestions[item].filter((q) =>
                    completedQuestions.includes(String(q.id))
                  ).length

                  return (
                    <button
                      className={bankCategory === item ? 'category-active' : ''}
                      key={item}
                      onClick={() => {
                        setBankCategory(item)
                        setBankQuestionIndex(0)
                      }}
                    >
                      <span>{item}</span>
                      <small>
                        {bankLoading || bankError ? '—' : count}/
                        {interviewQuestions[item].length}
                      </small>
                    </button>
                  )
                })}
              </div>
            </aside>

            <div className="question-content">
              <div className="question-heading">
                <div>
                  <span>QUESTION SET</span>
                  <h2>{bankCategory}</h2>
                </div>
                <span>{bankQuestions.length} questions</span>
              </div>

              {currentBankQuestion ? (
                <>
                  <article
                    className={`panel question-card ${
                      completedQuestions.includes(String(currentBankQuestion.id))
                        ? 'question-complete'
                        : ''
                    }`}
                  >
                    <div className="question-topline">
                      <span>
                        QUESTION {String(bankQuestionIndex + 1).padStart(2, '0')}
                      </span>

                      <button
                        className="question-done"
                        disabled={bankLoading || bankSaving || !!bankError || !token}
                        onClick={() => toggleBankCompleted(currentBankQuestion.id)}
                      >
                        {completedQuestions.includes(String(currentBankQuestion.id)) ? (
                          <CheckCircle2 size={17} />
                        ) : (
                          <Circle size={17} />
                        )}
                        <span>
                          {bankSaving
                            ? 'Saving...'
                            : completedQuestions.includes(
                                  String(currentBankQuestion.id)
                                )
                              ? 'Completed'
                              : 'Mark complete'}
                        </span>
                      </button>
                    </div>

                    <h3>{currentBankQuestion.question}</h3>

                    {revealed.includes(currentBankQuestion.id) && (
                      <div className="answer-box">
                        <strong>Suggested answer</strong>
                        <p>{currentBankQuestion.answer}</p>
                      </div>
                    )}

                    <button
                      className="answer-toggle"
                      onClick={() =>
                        setRevealed((items) =>
                          items.includes(currentBankQuestion.id)
                            ? items.filter((id) => id !== currentBankQuestion.id)
                            : [...items, currentBankQuestion.id]
                        )
                      }
                    >
                      {revealed.includes(currentBankQuestion.id)
                        ? 'Hide answer'
                        : 'Reveal answer'}
                      <ChevronRight
                        size={15}
                        className={
                          revealed.includes(currentBankQuestion.id) ? 'rotated' : ''
                        }
                      />
                    </button>
                  </article>

                  <div className="question-pagination">
                    <Button
                      variant="secondary"
                      disabled={bankQuestionIndex === 0}
                      onClick={() => setBankQuestionIndex((index) => index - 1)}
                    >
                      <ChevronRight size={15} className="flip-horizontal" />
                      Previous
                    </Button>
                    <span>
                      {bankQuestionIndex + 1} of {bankQuestions.length}
                    </span>
                    <Button
                      variant="secondary"
                      disabled={bankQuestionIndex === bankQuestions.length - 1}
                      onClick={() => setBankQuestionIndex((index) => index + 1)}
                    >
                      Next question
                      <ChevronRight size={15} />
                    </Button>
                  </div>
                </>
              ) : (
                <EmptyState
                  icon={Users}
                  title="No questions available"
                  message="Select another category."
                />
              )}
            </div>
          </div>
        </>
      )}
    </>
  )
}

export default InterviewsPage
