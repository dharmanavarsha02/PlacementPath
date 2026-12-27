import { useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  BarChart3,
  Bot,
  CalendarDays,
  CheckCircle2,
  Clock,
  Code2,
  ExternalLink,
  Flame,
  Info,
  Lightbulb,
  MessageSquareText,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  User as UserIcon,
} from 'lucide-react'

import { Button, ProgressBar } from './components.jsx'
import {
  deleteMentorChatSession,
  generateMentorDailyPlan,
  getMentorChatSession,
  getMentorChatSessions,
  getMentorDsaProblems,
  getMentorIntelligence,
  getMentorWeeklyReview,
  requestMentorDsaGuidance,
  sendMentorChat,
  updateMentorPreferences,
} from './services/api.js'

import './AiAssistantPage.css'

const TABS = [
  { id: 'chat', label: 'AI Mentor Chat', icon: MessageSquareText },
  { id: 'planner', label: 'Smart Planner & Guidance', icon: CalendarDays },
  { id: 'dsa-coach', label: 'Guided DSA Coach', icon: Code2 },
  { id: 'weekly', label: 'Weekly Review', icon: BarChart3 },
]

const STUDY_MODES = [
  { value: 'standard', label: 'Standard', desc: 'Full daily study budget' },
  { value: 'light', label: 'Light Day', desc: 'Capped at <= 45 min' },
  { value: 'exam_period', label: 'Exam Period', desc: 'Capped at <= 30 min (revision-first)' },
]

const GUIDANCE_STAGES = [
  { stage: 1, short: '1. Understand', desc: 'Restate inputs, outputs & edge cases' },
  { stage: 2, short: '2. Concept', desc: 'Identify data structure & pattern' },
  { stage: 3, short: '3. Small Hint', desc: 'Nudge without giving away the answer' },
  { stage: 4, short: '4. Approach', desc: 'Step-by-step strategy & complexity' },
  { stage: 5, short: '5. Pseudocode', desc: 'Language-agnostic logic outline' },
  { stage: 6, short: '6. Solution', desc: 'Requires explicit confirmation' },
]

function renderInlineFormatting(text) {
  const parts = String(text).split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={index}>{part.slice(2, -2)}</strong>
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return <code key={index}>{part.slice(1, -1)}</code>
    }
    return part
  })
}

function FormattedMessage({ content }) {
  const lines = String(content || '').split('\n')
  return (
    <div className="mentor-msg-formatted">
      {lines.map((line, index) => {
        const trimmed = line.trim()
        if (!trimmed) return <div className="mentor-msg-gap" key={index} />
        if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
          return (
            <div className="mentor-msg-bullet" key={index}>
              <span className="mentor-bullet-dot">•</span>
              <span>{renderInlineFormatting(trimmed.slice(2))}</span>
            </div>
          )
        }
        return <p key={index}>{renderInlineFormatting(trimmed)}</p>
      })}
    </div>
  )
}

function formatShortTime(iso) {
  if (!iso) return ''
  const dt = new Date(iso)
  if (Number.isNaN(dt.getTime())) return ''
  return dt.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
}

export default function AiAssistantPage({
  token,
  notify,
  onNavigate,
  refreshActivities,
}) {
  const [activeTab, setActiveTab] = useState('chat')

  // Intelligence overview
  const [overview, setOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadTick, setReloadTick] = useState(0)

  // Chat state
  const [sessions, setSessions] = useState([])
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [messages, setMessages] = useState([])
  const [chatInput, setChatInput] = useState('')
  const [chatSending, setChatSending] = useState(false)
  const [sessionLoading, setSessionLoading] = useState(false)
  const [chatError, setChatError] = useState('')
  const [lastFallbackNote, setLastFallbackNote] = useState('')
  const messagesEndRef = useRef(null)

  // Smart planner state
  const [studyMode, setStudyMode] = useState('standard')
  const [planMinutes, setPlanMinutes] = useState(90)
  const [planResult, setPlanResult] = useState(null)
  const [planLoading, setPlanLoading] = useState(false)
  const [applyingPlan, setApplyingPlan] = useState(false)

  // Guided DSA Coach state
  const [dsaProblems, setDsaProblems] = useState([])
  const [problemFilter, setProblemFilter] = useState('')
  const [selectedProblemKey, setSelectedProblemKey] = useState('lc-group-anagrams')
  const [requestedStage, setRequestedStage] = useState(1)
  const [confirmStage6, setConfirmStage6] = useState(false)
  const [guidanceResult, setGuidanceResult] = useState(null)
  const [guidanceLoading, setGuidanceLoading] = useState(false)
  const [guidanceError, setGuidanceError] = useState('')

  // Weekly Review state
  const [weeklyReview, setWeeklyReview] = useState(null)
  const [weeklyLoading, setWeeklyLoading] = useState(false)

  // Load initial intelligence + sessions
  useEffect(() => {
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const [intelRes, sessRes] = await Promise.all([
          getMentorIntelligence(token),
          getMentorChatSessions(token),
        ])
        if (!active) return
        setOverview(intelRes)
        setStudyMode(intelRes.intelligence.study_mode || 'standard')
        setPlanMinutes(intelRes.intelligence.daily_study_minutes || 90)
        const list = Array.isArray(sessRes) ? sessRes : []
        setSessions(list)
        if (list.length > 0) {
          setActiveSessionId((prev) => prev ?? list[0].id)
        }
      } catch (err) {
        if (active) setError(err.message || 'Unable to load AI Mentor intelligence.')
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => {
      active = false
    }
  }, [token, reloadTick])

  // Load active chat session messages
  useEffect(() => {
    if (!activeSessionId) return undefined
    let active = true
    async function loadSession() {
      setSessionLoading(true)
      try {
        const detail = await getMentorChatSession(token, activeSessionId)
        if (active) setMessages(detail.messages || [])
      } catch (err) {
        if (active) notify?.(err.message || 'Unable to load conversation.', 'error')
      } finally {
        if (active) setSessionLoading(false)
      }
    }
    loadSession()
    return () => {
      active = false
    }
  }, [token, activeSessionId, notify])

  // Lazy load DSA problems for Guided Coach tab
  useEffect(() => {
    if (activeTab !== 'dsa-coach' || dsaProblems.length > 0) return undefined
    let active = true
    getMentorDsaProblems(token)
      .then((rows) => {
        if (!active || !Array.isArray(rows)) return
        setDsaProblems(rows)
        if (rows.length > 0 && !rows.some((r) => r.problem_key === selectedProblemKey)) {
          setSelectedProblemKey(rows[0].problem_key)
        }
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [activeTab, dsaProblems.length, token, selectedProblemKey])

  // Lazy load Weekly Review tab
  useEffect(() => {
    if (activeTab !== 'weekly') return undefined
    let active = true
    async function loadWeekly() {
      setWeeklyLoading(true)
      try {
        const res = await getMentorWeeklyReview(token)
        if (active) setWeeklyReview(res)
      } catch (err) {
        if (active) notify?.(err.message || 'Unable to load weekly review.', 'error')
      } finally {
        if (active) setWeeklyLoading(false)
      }
    }
    loadWeekly()
    return () => {
      active = false
    }
  }, [activeTab, token, notify])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const refreshSessions = useCallback(async () => {
    try {
      const list = await getMentorChatSessions(token)
      setSessions(Array.isArray(list) ? list : [])
    } catch {
      // ignore non-fatal list error
    }
  }, [token])

  async function handleSendChat(customPrompt = null) {
    const text = (customPrompt ?? chatInput).trim()
    if (!text || chatSending) return
    setChatSending(true)
    setChatError('')
    setLastFallbackNote('')
    try {
      const res = await sendMentorChat(token, {
        session_id: activeSessionId,
        message: text,
      })
      setChatInput('')
      setActiveSessionId(res.session_id)
      setMessages((prev) => [...prev, res.user_message, res.assistant_message])
      if (res.provider_note) setLastFallbackNote(res.provider_note)
      await refreshSessions()
    } catch (err) {
      setChatError(err.message || 'Unable to reach AI Mentor.')
    } finally {
      setChatSending(false)
    }
  }

  async function handleDeleteSession(sessionId) {
    try {
      await deleteMentorChatSession(token, sessionId)
      const remaining = sessions.filter((s) => s.id !== sessionId)
      setSessions(remaining)
      if (activeSessionId === sessionId) {
        setActiveSessionId(remaining[0]?.id ?? null)
        if (remaining.length === 0) setMessages([])
      }
      notify?.('Conversation deleted.')
    } catch (err) {
      notify?.(err.message || 'Unable to delete conversation.', 'error')
    }
  }

  async function handleStudyModeQuickSave(nextMode) {
    setStudyMode(nextMode)
    try {
      const updated = await updateMentorPreferences(token, { study_mode: nextMode })
      setOverview(updated)
      notify?.(`Study mode updated to ${nextMode.replace('_', ' ')}.`)
    } catch (err) {
      notify?.(err.message || 'Unable to update study mode.', 'error')
    }
  }

  async function handleGeneratePlan(applyToDashboard = false) {
    if (applyToDashboard) setApplyingPlan(true)
    else setPlanLoading(true)
    try {
      const res = await generateMentorDailyPlan(token, {
        available_minutes: Number(planMinutes),
        study_mode: studyMode,
        apply_to_dashboard: applyToDashboard,
      })
      setPlanResult(res)
      if (applyToDashboard) {
        notify?.(
          `Synced ${res.dashboard_tasks_created} task(s) to Today’s Preparation Plan (${res.preserved_completed_count} completed task(s) preserved).`
        )
        refreshActivities?.()
        const refreshed = await getMentorIntelligence(token)
        setOverview(refreshed)
      }
    } catch (err) {
      notify?.(err.message || 'Unable to generate daily plan.', 'error')
    } finally {
      setPlanLoading(false)
      setApplyingPlan(false)
    }
  }

  async function handleRequestGuidance(stageToFetch) {
    if (!selectedProblemKey || guidanceLoading) return
    setGuidanceLoading(true)
    setGuidanceError('')
    setRequestedStage(stageToFetch)
    try {
      const res = await requestMentorDsaGuidance(token, {
        problem_key: selectedProblemKey,
        stage: stageToFetch,
        explicit_solution_confirmed: stageToFetch === 6 ? confirmStage6 : false,
      })
      setGuidanceResult(res)
    } catch (err) {
      setGuidanceError(err.message || 'Unable to generate DSA guidance.')
    } finally {
      setGuidanceLoading(false)
    }
  }

  if (loading && !overview) {
    return (
      <div className="mentor-shell">
        <section className="panel mentor-state-panel">Loading AI Mentor intelligence...</section>
      </div>
    )
  }

  if (error && !overview) {
    return (
      <div className="mentor-shell">
        <section className="panel mentor-state-panel">
          <p className="mentor-error-text">{error}</p>
          <Button type="button" onClick={() => setReloadTick((n) => n + 1)}>
            Retry
          </Button>
        </section>
      </div>
    )
  }

  const intel = overview.intelligence
  const provider = overview.provider_status
  const filteredProblems = dsaProblems.filter((p) => {
    const q = problemFilter.trim().toLowerCase()
    if (!q) return true
    return (
      p.title.toLowerCase().includes(q) ||
      p.topic_name.toLowerCase().includes(q) ||
      p.platform.toLowerCase().includes(q)
    )
  })
  const selectedProblem = dsaProblems.find((p) => p.problem_key === selectedProblemKey) || null

  return (
    <div className="mentor-shell">
      {/* HEADER + LIVE ENGINE STATUS */}
      <header className="mentor-header">
        <div>
          <h1>AI Mentor</h1>
          <p>
            Personalised preparation intelligence grounded in your real PlacementPath progress, coding attempts, and revision history.
          </p>
        </div>
        <div className="mentor-engine-badge" title={provider.note}>
          <Sparkles size={13} />
          <span>{provider.status_label}</span>
        </div>
      </header>

      {/* LIVE CONTEXT SUMMARY STRIP */}
      <section className="panel mentor-context-strip" aria-label="Live student context">
        <div className="mentor-ctx-item">
          <span>Target Role</span>
          <strong>{intel.target_role || 'Not set'}</strong>
        </div>
        <div className="mentor-ctx-item">
          <span>Study Mode & Budget</span>
          <strong>
            {intel.study_mode.replace('_', ' ')} · {intel.daily_study_minutes}m/day
          </strong>
        </div>
        <div className="mentor-ctx-item">
          <span>Unique DSA Solved</span>
          <strong>
            {intel.unique_problems_solved} ({intel.independently_solved} indep · {intel.assisted_solutions} assisted)
          </strong>
        </div>
        <div className="mentor-ctx-item">
          <span>Due Revisions</span>
          <strong>{intel.overdue_revisions_count} due · {intel.upcoming_revisions_count} upcoming</strong>
        </div>
        <div className="mentor-ctx-item">
          <span>Readiness</span>
          <strong>{intel.readiness_score}/100 ({intel.readiness_band})</strong>
        </div>
      </section>

      {/* 4-TAB NAVIGATION */}
      <nav className="mentor-tabs-bar" aria-label="AI Mentor modules">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`mentor-tab-btn ${activeTab === id ? 'active' : ''}`}
            onClick={() => setActiveTab(id)}
          >
            <Icon size={15} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      {/* ==========================================
          TAB 1: AI MENTOR CHAT
      ========================================== */}
      {activeTab === 'chat' && (
        <div className="mentor-chat-grid">
          {/* Session Memory Sidebar */}
          <aside className="panel mentor-sessions-col" aria-label="Conversation history">
            <div className="mentor-sessions-head">
              <strong>Conversations</strong>
              <Button
                type="button"
                variant="secondary"
                icon={Plus}
                onClick={() => {
                  setActiveSessionId(null)
                  setMessages([])
                  setChatError('')
                }}
              >
                New Chat
              </Button>
            </div>

            {sessions.length === 0 ? (
              <p className="mentor-muted">
                Start your first conversation using any suggested question on the right.
              </p>
            ) : (
              <ul className="mentor-session-list">
                {sessions.map((s) => (
                  <li key={s.id} className={activeSessionId === s.id ? 'active' : ''}>
                    <button
                      type="button"
                      className="mentor-session-btn"
                      onClick={() => setActiveSessionId(s.id)}
                    >
                      <strong>{s.title}</strong>
                      <small>{s.message_count} messages</small>
                    </button>
                    <button
                      type="button"
                      className="mentor-session-del"
                      aria-label={`Delete conversation ${s.title}`}
                      onClick={() => handleDeleteSession(s.id)}
                    >
                      <Trash2 size={13} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </aside>

          {/* Main Conversation Workspace */}
          <section className="panel mentor-chat-main">
            <div className="mentor-starters">
              <span>Suggested questions:</span>
              <div className="mentor-starter-pills">
                {(overview.suggested_prompts || []).map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    className="mentor-starter-pill"
                    disabled={chatSending}
                    onClick={() => handleSendChat(prompt)}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>

            {lastFallbackNote && (
              <div className="mentor-notice-bar">
                <Info size={14} />
                <span>{lastFallbackNote}</span>
              </div>
            )}

            <div className="mentor-messages-box" aria-live="polite">
              {sessionLoading ? (
                <div className="mentor-empty-chat">Loading conversation history...</div>
              ) : messages.length === 0 ? (
                <div className="mentor-empty-chat">
                  <Bot size={26} color="#6256d6" />
                  <h3>Ask your PlacementPath AI Mentor</h3>
                  <p>
                    Every answer pulls your live progress from PostgreSQL, clearly separates recorded facts from recommendations, and never modifies your data without your confirmation.
                  </p>
                </div>
              ) : (
                messages.map((msg) => (
                  <article
                    key={msg.id}
                    className={`mentor-msg ${msg.role === 'user' ? 'is-user' : 'is-assistant'}`}
                  >
                    <div className="mentor-msg-avatar">
                      {msg.role === 'user' ? <UserIcon size={14} /> : <Bot size={14} />}
                    </div>
                    <div className="mentor-msg-bubble">
                      <div className="mentor-msg-meta">
                        <strong>{msg.role === 'user' ? 'You' : 'PlacementPath Mentor'}</strong>
                        {msg.role === 'assistant' && (
                          <span className="mentor-source-tag">
                            {msg.engine_source === 'ai_provider'
                              ? `AI (${msg.provider || 'LLM'})`
                              : 'Deterministic Intelligence'}
                          </span>
                        )}
                        <small>{formatShortTime(msg.created_at)}</small>
                      </div>

                      <FormattedMessage content={msg.content} />

                      {msg.role === 'assistant' && msg.recorded_facts?.length > 0 && (
                        <div className="mentor-structured-box mentor-facts-box">
                          <span>Recorded Facts (From Your Database)</span>
                          <ul>
                            {msg.recorded_facts.map((fact, idx) => (
                              <li key={idx}>{fact}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {msg.role === 'assistant' && msg.recommendations?.length > 0 && (
                        <div className="mentor-structured-box mentor-recs-box">
                          <span>Recommended Next Steps</span>
                          <ul>
                            {msg.recommendations.map((rec, idx) => (
                              <li key={idx}>{rec}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {msg.role === 'assistant' && msg.action_links?.length > 0 && (
                        <div className="mentor-action-links">
                          {msg.action_links.map((lk, idx) =>
                            lk.external_url ? (
                              <a
                                key={idx}
                                href={lk.external_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="mentor-action-chip"
                              >
                                <span>{lk.label}</span>
                                <ExternalLink size={11} />
                              </a>
                            ) : (
                              <button
                                key={idx}
                                type="button"
                                className="mentor-action-chip"
                                onClick={() => onNavigate?.(lk.target_page)}
                              >
                                <span>{lk.label}</span>
                                <ArrowRight size={11} />
                              </button>
                            )
                          )}
                        </div>
                      )}
                    </div>
                  </article>
                ))
              )}
              <div ref={messagesEndRef} />
            </div>

            {chatError && (
              <div className="mentor-error-bar" role="alert">
                <AlertCircle size={14} />
                <span>{chatError}</span>
              </div>
            )}

            <form
              className="mentor-chat-composer"
              onSubmit={(e) => {
                e.preventDefault()
                handleSendChat()
              }}
            >
              <input
                value={chatInput}
                maxLength={2000}
                disabled={chatSending}
                placeholder="Ask about your daily plan, weak DSA topics, revisions, projects, or readiness..."
                onChange={(e) => setChatInput(e.target.value)}
              />
              <Button type="submit" icon={Send} disabled={chatSending || !chatInput.trim()}>
                {chatSending ? 'Thinking...' : 'Send'}
              </Button>
            </form>

            <div className="mentor-honest-footer">
              <ShieldCheck size={13} />
              <span>{overview.honest_limitations_note}</span>
            </div>
          </section>
        </div>
      )}

      {/* ==========================================
          TAB 2: SMART PLANNER & ADAPTIVE GUIDANCE
      ========================================== */}
      {activeTab === 'planner' && (
        <div className="mentor-planner-stack">
          <section className="panel mentor-card">
            <div className="mentor-card-head">
              <div>
                <h2>Intelligent Daily Study Planner</h2>
                <p>
                  Adapts to your available study time, exam periods, overdue revisions, weak topics, and enabled tracks — always preserving completed tasks.
                </p>
              </div>
            </div>

            <div className="mentor-mode-grid">
              {STUDY_MODES.map((m) => (
                <button
                  key={m.value}
                  type="button"
                  className={`mentor-mode-card ${studyMode === m.value ? 'selected' : ''}`}
                  onClick={() => handleStudyModeQuickSave(m.value)}
                >
                  <strong>{m.label}</strong>
                  <small>{m.desc}</small>
                </button>
              ))}
            </div>

            <div className="mentor-plan-controls">
              <label className="form-field">
                <span>Available Study Time (minutes)</span>
                <select
                  value={planMinutes}
                  onChange={(e) => setPlanMinutes(Number(e.target.value))}
                >
                  {[30, 45, 60, 90, 120, 150, 180].map((m) => (
                    <option key={m} value={m}>
                      {m} min / day
                    </option>
                  ))}
                </select>
              </label>

              <div className="mentor-plan-btns">
                <Button
                  type="button"
                  variant="secondary"
                  icon={RefreshCw}
                  disabled={planLoading || applyingPlan}
                  onClick={() => handleGeneratePlan(false)}
                >
                  {planLoading ? 'Generating...' : 'Preview Smart Plan'}
                </Button>
                <Button
                  type="button"
                  icon={CheckCircle2}
                  disabled={planLoading || applyingPlan}
                  onClick={() => handleGeneratePlan(true)}
                >
                  {applyingPlan ? 'Syncing...' : 'Sync to Dashboard'}
                </Button>
              </div>
            </div>

            {planResult && (
              <div className="mentor-plan-output">
                <div className="mentor-plan-summary">
                  <strong>{planResult.summary}</strong>
                  <span className="mentor-source-tag">
                    Budget: {planResult.total_planned_minutes}/{planResult.effective_budget_minutes} min
                  </span>
                </div>

                {planResult.tasks.length === 0 ? (
                  <p className="mentor-muted">
                    Your effective study budget for today is already met by your {planResult.preserved_completed_count} completed task(s).
                  </p>
                ) : (
                  <div className="mentor-plan-task-list">
                    {planResult.tasks.map((task, idx) => (
                      <div key={idx} className="mentor-plan-task-row">
                        <div>
                          <div className="mentor-plan-task-top">
                            <strong>{task.title}</strong>
                            <span className="mentor-pill-neutral">{task.category}</span>
                            <span className="mentor-pill-neutral">{task.platform}</span>
                            <span className="mentor-pill-neutral">
                              <Clock size={10} /> {task.estimated_minutes}m
                            </span>
                          </div>
                          <p className="mentor-task-reason">
                            <strong>Why recommended:</strong> {task.reason}
                          </p>
                        </div>
                        {task.resource_url && (
                          <a
                            href={task.resource_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="cmd-btn-start"
                          >
                            Start <ExternalLink size={12} />
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>

          {/* ADAPTIVE RECOMMENDATIONS */}
          <section className="panel mentor-card">
            <div className="mentor-card-head">
              <div>
                <h2>Adaptive Learning Recommendations</h2>
                <p>Transparent rules responding to your revisions, failures, assisted solves, and track consistency.</p>
              </div>
            </div>

            <div className="mentor-rec-grid">
              {(overview.adaptive_recommendations || []).map((rec, idx) => (
                <article key={`${rec.rule_id}-${idx}`} className="mentor-rec-card">
                  <div className="mentor-rec-top">
                    <span className={`mentor-prio prio-${rec.priority.toLowerCase()}`}>
                      {rec.priority} Priority
                    </span>
                    <span className="mentor-rule-tag">{rec.category}</span>
                  </div>
                  <h3>{rec.title}</h3>
                  <p>{rec.reason}</p>
                  <small className="mentor-fact-basis">
                    <strong>Based on:</strong> {rec.fact_basis}
                  </small>
                  <div className="mentor-rec-actions">
                    {rec.external_url ? (
                      <a
                        href={rec.external_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="cmd-btn-start"
                      >
                        {rec.action_label} <ExternalLink size={12} />
                      </a>
                    ) : (
                      <Button
                        type="button"
                        variant="secondary"
                        icon={ArrowRight}
                        onClick={() => onNavigate?.(rec.target_page)}
                      >
                        {rec.action_label}
                      </Button>
                    )}
                  </div>
                </article>
              ))}
            </div>
          </section>
        </div>
      )}

      {/* ==========================================
          TAB 3: GUIDED DSA COACH (6-STAGE LADDER)
      ========================================== */}
      {activeTab === 'dsa-coach' && (
        <section className="panel mentor-card">
          <div className="mentor-card-head">
            <div>
              <h2>Guided DSA Coach — 6-Stage Progressive Assistance</h2>
              <p>
                Get progressive hints without spoiling the learning process. Complete code explanations require explicit confirmation.
              </p>
            </div>
            {selectedProblem && (
              <a
                href={selectedProblem.url}
                target="_blank"
                rel="noopener noreferrer"
                className="cmd-btn-start"
              >
                Open {selectedProblem.platform} <ExternalLink size={12} />
              </a>
            )}
          </div>

          <div className="mentor-notice-bar">
            <ShieldCheck size={14} />
            <span>
              Guided assistance is logged separately from your attempt records and <strong>never marks a problem solved automatically</strong>.
            </span>
          </div>

          <div className="mentor-coach-picker">
            <label className="form-field">
              <span>Filter DSA Problem</span>
              <input
                placeholder="Search by title or topic (e.g. Hashing, Group Anagrams)..."
                value={problemFilter}
                onChange={(e) => setProblemFilter(e.target.value)}
              />
            </label>
            <label className="form-field">
              <span>Select Curated Problem ({filteredProblems.length})</span>
              <select
                value={selectedProblemKey}
                onChange={(e) => {
                  setSelectedProblemKey(e.target.value)
                  setGuidanceResult(null)
                  setConfirmStage6(false)
                }}
              >
                {filteredProblems.map((p) => (
                  <option key={p.problem_key} value={p.problem_key}>
                    [{p.topic_name}] {p.title} ({p.difficulty} · {p.platform})
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="mentor-stage-grid">
            {GUIDANCE_STAGES.map((st) => (
              <button
                key={st.stage}
                type="button"
                disabled={guidanceLoading}
                className={`mentor-stage-btn ${requestedStage === st.stage && guidanceResult ? 'active' : ''}`}
                onClick={() => handleRequestGuidance(st.stage)}
              >
                <strong>{st.short}</strong>
                <small>{st.desc}</small>
              </button>
            ))}
          </div>

          <label className="mentor-confirm-stage6">
            <input
              type="checkbox"
              checked={confirmStage6}
              onChange={(e) => setConfirmStage6(e.target.checked)}
            />
            <span>
              Explicitly confirm Stage 6 (Code Explanation & Solution) — I have attempted this problem independently first.
            </span>
          </label>

          {guidanceError && (
            <div className="mentor-error-bar" role="alert">
              <AlertCircle size={14} />
              <span>{guidanceError}</span>
            </div>
          )}

          {guidanceLoading && <p className="mentor-muted">Preparing Stage {requestedStage} coaching...</p>}

          {guidanceResult && !guidanceLoading && (
            <div className="mentor-guidance-output">
              <div className="mentor-guidance-head">
                <div>
                  <span className="mentor-source-tag">{guidanceResult.provider_label}</span>
                  <h3>
                    Stage {guidanceResult.stage}: {guidanceResult.stage_label} — {guidanceResult.problem_title}
                  </h3>
                </div>
                {guidanceResult.next_stage && (
                  <Button
                    type="button"
                    variant="secondary"
                    icon={Lightbulb}
                    onClick={() => handleRequestGuidance(guidanceResult.next_stage)}
                  >
                    Next: Stage {guidanceResult.next_stage} ({guidanceResult.next_stage_label})
                  </Button>
                )}
              </div>

              <FormattedMessage content={guidanceResult.guidance_content} />

              <div className="mentor-guidance-foot">
                <small>{guidanceResult.attempt_record_note}</small>
                <Button
                  type="button"
                  variant="subtle"
                  icon={ArrowRight}
                  onClick={() => onNavigate?.('My Preparation')}
                >
                  Log Real Attempt in My Preparation
                </Button>
              </div>
            </div>
          )}
        </section>
      )}

      {/* ==========================================
          TAB 4: WEEKLY PERFORMANCE REVIEW
      ========================================== */}
      {activeTab === 'weekly' && (
        <div className="mentor-planner-stack">
          {weeklyLoading || !weeklyReview ? (
            <section className="panel mentor-state-panel">Compiling your weekly performance review...</section>
          ) : (
            <>
              <section className="panel mentor-card">
                <div className="mentor-card-head">
                  <div>
                    <h2>Weekly Performance Review ({weeklyReview.period_label})</h2>
                    <p>{weeklyReview.comparison_note}</p>
                  </div>
                  <span className="mentor-source-tag">Actual PostgreSQL Activity Only</span>
                </div>

                <div className="mentor-weekly-kpis">
                  <div className="mentor-wk-card">
                    <span>Tasks Completed (7d)</span>
                    <strong>{weeklyReview.completed_tasks_7d}</strong>
                    <small>Prior 7d: {weeklyReview.completed_tasks_prev_7d}</small>
                  </div>
                  <div className="mentor-wk-card">
                    <span>Unique Problems Solved</span>
                    <strong>{weeklyReview.unique_problems_solved_total}</strong>
                    <small>{weeklyReview.problems_attempted_7d} attempt(s) this week</small>
                  </div>
                  <div className="mentor-wk-card">
                    <span>Independent vs Assisted</span>
                    <strong>
                      {weeklyReview.independent_solving_percent !== null
                        ? `${weeklyReview.independent_solving_percent}% / ${weeklyReview.assisted_solving_percent}%`
                        : 'No solves yet'}
                    </strong>
                    <small>Independent / Assisted ratio</small>
                  </div>
                  <div className="mentor-wk-card">
                    <span>Consistency</span>
                    <strong style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                      <Flame size={16} color="#d97706" /> {weeklyReview.current_streak_days}d streak
                    </strong>
                    <small>{weeklyReview.active_days_7d}/7 active days</small>
                  </div>
                </div>
              </section>

              <div className="mentor-weekly-two-col">
                <section className="panel mentor-card">
                  <h3>Areas Requiring Improvement</h3>
                  <ul className="mentor-simple-list">
                    {weeklyReview.areas_requiring_improvement.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>

                  <h3 style={{ marginTop: 12 }}>Recommended Priorities for Next Week</h3>
                  <ul className="mentor-simple-list">
                    {weeklyReview.next_week_priorities.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </section>

                <section className="panel mentor-card">
                  <h3>Active DSA Topic Mastery Snapshot</h3>
                  {weeklyReview.topic_mastery_highlights.length === 0 ? (
                    <p className="mentor-muted">
                      No DSA topic progress recorded yet. Complete concepts and log attempts in My Preparation to track mastery here.
                    </p>
                  ) : (
                    <div className="mentor-topic-bars">
                      {weeklyReview.topic_mastery_highlights.map((t) => (
                        <div key={t.title} className="mentor-topic-bar-row">
                          <div className="mentor-topic-bar-top">
                            <strong>{t.title}</strong>
                            <span>
                              {t.classification} · {t.score}%
                            </span>
                          </div>
                          <ProgressBar value={t.score} color="purple" size="thin" />
                        </div>
                      ))}
                    </div>
                  )}

                  <div className="mentor-wk-meta-foot">
                    <span>Milestones completed: <strong>{weeklyReview.completed_milestones_total}</strong></span>
                    <span>Comm sessions (7d): <strong>{weeklyReview.communication_sessions_7d}</strong></span>
                    <span>Pending revisions: <strong>{weeklyReview.pending_revisions_count}</strong></span>
                  </div>
                </section>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  )
}
