import { useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowUpRight,
  BookOpen,
  Bot,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Code2,
  Compass,
  Cpu,
  ExternalLink,
  Layers,
  MessageSquareText,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
  Target,
  Trash2,
  User as UserIcon,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  PageHeading,
  PanelHeading,
  ProgressBar,
} from './components.jsx'

import {
  applyDailyStudyPlan,
  applyDynamicRoadmap,
  createDsaProblem,
  createSkill,
  deleteChatSession,
  generateDailyStudyPlan,
  generateDynamicRoadmap,
  getAssistantOverview,
  getChatSessionDetail,
  getChatSessions,
  getIntelligentDsaRecommendations,
  getSkillGapAnalysis,
  sendAssistantChat,
} from './services/api.js'

import './AiAssistantPage.css'

const TABS = [
  { id: 'chat', label: 'AI Mentor Chat', icon: MessageSquareText },
  { id: 'planner', label: 'Daily Study Planner', icon: CalendarDays },
  { id: 'skills', label: 'Skill Gap Analysis', icon: Layers },
  { id: 'roadmap', label: 'Dynamic Roadmap & DSA', icon: Compass },
]

const FOCUS_OPTIONS = [
  { value: 'balanced', label: 'Balanced placement prep' },
  { value: 'dsa', label: 'DSA intensive' },
  { value: 'skills', label: 'Role skill building' },
  { value: 'interviews', label: 'Interview readiness' },
  { value: 'revision', label: 'Spaced repetition revision' },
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
    <div className="ai-msg-formatted">
      {lines.map((line, index) => {
        const trimmed = line.trim()
        if (!trimmed) {
          return <div className="ai-msg-gap" key={index} />
        }
        if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
          return (
            <div className="ai-msg-bullet" key={index}>
              <span className="ai-bullet-dot">•</span>
              <span>{renderInlineFormatting(trimmed.slice(2))}</span>
            </div>
          )
        }
        return <p key={index}>{renderInlineFormatting(trimmed)}</p>
      })}
    </div>
  )
}

function formatMessageTime(isoString) {
  if (!isoString) return ''
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  })
}

export default function AiAssistantPage({
  token,
  notify,
  onNavigate,
  refreshDsaProblems,
  refreshSkills,
  refreshActivities,
}) {
  const [activeTab, setActiveTab] = useState('chat')

  // Overview state
  const [overview, setOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadCount, setReloadCount] = useState(0)

  // Chat state
  const [sessions, setSessions] = useState([])
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [messages, setMessages] = useState([])
  const [chatInput, setChatInput] = useState('')
  const [chatLoading, setChatLoading] = useState(false)
  const [sessionLoading, setSessionLoading] = useState(false)
  const [chatError, setChatError] = useState('')
  const messagesEndRef = useRef(null)
  const optimisticCounterRef = useRef(0)

  // Daily planner state
  const [availableMinutes, setAvailableMinutes] = useState(120)
  const [studyFocus, setStudyFocus] = useState('balanced')
  const [dailyPlan, setDailyPlan] = useState(null)
  const [planLoading, setPlanLoading] = useState(false)
  const [applyingPlan, setApplyingPlan] = useState(false)

  // Skill gap state
  const [selectedRole, setSelectedRole] = useState('')
  const [skillGaps, setSkillGaps] = useState(null)
  const [skillGapLoading, setSkillGapLoading] = useState(false)
  const [addingSkillName, setAddingSkillName] = useState('')

  // Roadmap & DSA recommendations state
  const [roadmapWeeks, setRoadmapWeeks] = useState(6)
  const [roadmapHours, setRoadmapHours] = useState(2)
  const [dynamicRoadmap, setDynamicRoadmap] = useState(null)
  const [roadmapLoading, setRoadmapLoading] = useState(false)
  const [applyingRoadmap, setApplyingRoadmap] = useState(false)
  const [dsaRecs, setDsaRecs] = useState(null)
  const [addingDsaTitle, setAddingDsaTitle] = useState('')

  const reloadAll = useCallback(() => {
    setReloadCount((c) => c + 1)
  }, [])

  // Load overview, chat sessions, skill gaps, and DSA recommendations
  useEffect(() => {
    let active = true

    async function loadInitial() {
      try {
        const [overviewRes, sessionsRes, skillGapRes, dsaRecsRes] =
          await Promise.all([
            getAssistantOverview(token),
            getChatSessions(token),
            getSkillGapAnalysis(token),
            getIntelligentDsaRecommendations(token),
          ])

        if (!active) return
        setOverview(overviewRes)
        setSessions(Array.isArray(sessionsRes) ? sessionsRes : [])
        setSkillGaps(skillGapRes)
        setSelectedRole((prev) => prev || skillGapRes.target_role)
        setDsaRecs(dsaRecsRes)
        setError('')
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to load AI Placement Assistant.')
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadInitial()

    return () => {
      active = false
    }
  }, [token, reloadCount])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, chatLoading])

  async function handleSelectSession(sessionId) {
    if (sessionLoading) return
    setSessionLoading(true)
    setChatError('')
    try {
      const detail = await getChatSessionDetail(token, sessionId)
      setActiveSessionId(detail.id)
      setMessages(detail.messages || [])
    } catch (err) {
      setChatError(err.message || 'Unable to load conversation.')
    } finally {
      setSessionLoading(false)
    }
  }

  function handleNewChat() {
    setActiveSessionId(null)
    setMessages([])
    setChatError('')
  }

  async function handleDeleteSession(sessionId, event) {
    event.stopPropagation()
    if (!window.confirm('Delete this conversation history?')) return
    try {
      await deleteChatSession(token, sessionId)
      setSessions((prev) => prev.filter((s) => s.id !== sessionId))
      if (activeSessionId === sessionId) {
        setActiveSessionId(null)
        setMessages([])
      }
      notify('Conversation deleted.')
    } catch (err) {
      notify(err.message || 'Unable to delete conversation.', 'error')
    }
  }

  async function handleSendMessage(overrideText = null) {
    const text = String(overrideText ?? chatInput).trim()
    if (!text || chatLoading) return

    setChatLoading(true)
    setChatError('')
    if (overrideText === null) {
      setChatInput('')
    }

    optimisticCounterRef.current += 1
    const optimisticId = `temp-${optimisticCounterRef.current}`
    setMessages((prev) => [
      ...prev,
      {
        id: optimisticId,
        role: 'user',
        content: text,
        created_at: new Date().toISOString(),
      },
    ])

    try {
      const response = await sendAssistantChat(token, {
        session_id: activeSessionId,
        message: text,
      })

      setActiveSessionId(response.session_id)
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== optimisticId),
        response.user_message,
        response.assistant_message,
      ])

      const updatedSessions = await getChatSessions(token)
      setSessions(Array.isArray(updatedSessions) ? updatedSessions : [])

      if (response.fallback_used && response.provider_note) {
        notify(response.provider_note)
      }
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticId))
      setChatError(err.message || 'Unable to send message.')
      if (overrideText === null) {
        setChatInput(text)
      }
    } finally {
      setChatLoading(false)
    }
  }

  async function handleGenerateDailyPlan(event) {
    event?.preventDefault()
    if (planLoading) return
    setPlanLoading(true)
    try {
      const plan = await generateDailyStudyPlan(token, {
        available_minutes: Number(availableMinutes) || 120,
        focus: studyFocus,
      })
      setDailyPlan(plan)
    } catch (err) {
      notify(err.message || 'Unable to generate daily plan.', 'error')
    } finally {
      setPlanLoading(false)
    }
  }

  async function handleApplyDailyPlan() {
    if (!dailyPlan?.blocks?.length || applyingPlan) return
    setApplyingPlan(true)
    try {
      const taskTitles = dailyPlan.blocks.map(
        (block) => `[${block.duration_minutes}m] ${block.title}`
      )
      const result = await applyDailyStudyPlan(token, taskTitles)
      notify(result.message)
      const nextOverview = await getAssistantOverview(token)
      setOverview(nextOverview)
      refreshActivities?.()
    } catch (err) {
      notify(err.message || 'Unable to add study tasks.', 'error')
    } finally {
      setApplyingPlan(false)
    }
  }

  async function handleRoleChange(newRole) {
    setSelectedRole(newRole)
    setSkillGapLoading(true)
    try {
      const result = await getSkillGapAnalysis(token, newRole)
      setSkillGaps(result)
    } catch (err) {
      notify(err.message || 'Unable to analyze skill gaps.', 'error')
    } finally {
      setSkillGapLoading(false)
    }
  }

  async function handleAddMissingSkill(skillName) {
    if (addingSkillName) return
    setAddingSkillName(skillName)
    try {
      await createSkill(token, {
        skill_name: skillName,
        proficiency: 15,
        status: 'Learning',
      })
      notify(`Added "${skillName}" to your Skills Tracker.`)
      const [refreshed, nextOverview] = await Promise.all([
        getSkillGapAnalysis(token, selectedRole || null),
        getAssistantOverview(token),
      ])
      setSkillGaps(refreshed)
      setOverview(nextOverview)
      refreshSkills?.()
    } catch (err) {
      notify(err.message || 'Unable to add skill.', 'error')
    } finally {
      setAddingSkillName('')
    }
  }

  async function handleGenerateRoadmap(event) {
    event?.preventDefault()
    if (roadmapLoading) return
    setRoadmapLoading(true)
    try {
      const plan = await generateDynamicRoadmap(token, {
        duration_weeks: Number(roadmapWeeks) || 6,
        hours_per_day: Number(roadmapHours) || 2,
        target_role: selectedRole || overview?.snapshot?.target_role || null,
      })
      setDynamicRoadmap(plan)
    } catch (err) {
      notify(err.message || 'Unable to generate learning roadmap.', 'error')
    } finally {
      setRoadmapLoading(false)
    }
  }

  async function handleApplyRoadmap() {
    if (!dynamicRoadmap?.milestones?.length || applyingRoadmap) return
    setApplyingRoadmap(true)
    try {
      const res = await applyDynamicRoadmap(token, dynamicRoadmap.milestones)
      notify(res.message)
      setDynamicRoadmap((prev) =>
        prev
          ? {
              ...prev,
              milestones: prev.milestones.map((m) => ({
                ...m,
                already_in_roadmap: true,
              })),
            }
          : prev
      )
      const nextOverview = await getAssistantOverview(token)
      setOverview(nextOverview)
      refreshActivities?.()
    } catch (err) {
      notify(err.message || 'Unable to save roadmap milestones.', 'error')
    } finally {
      setApplyingRoadmap(false)
    }
  }

  async function handleTrackDsaRec(rec) {
    if (addingDsaTitle) return
    setAddingDsaTitle(rec.title)
    try {
      await createDsaProblem(token, {
        title: rec.title,
        topic: rec.topic,
        difficulty: rec.difficulty,
        status: 'Attempted',
        problem_link: rec.problem_link || null,
        notes: `Recommended by AI Placement Assistant: ${rec.reason}`,
      })
      notify(`Added "${rec.title}" to your DSA Tracker.`)
      const [updated, nextOverview] = await Promise.all([
        getIntelligentDsaRecommendations(token),
        getAssistantOverview(token),
      ])
      setDsaRecs(updated)
      setOverview(nextOverview)
      refreshDsaProblems?.()
    } catch (err) {
      notify(err.message || 'Unable to add problem.', 'error')
    } finally {
      setAddingDsaTitle('')
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="INTELLIGENT MENTOR"
        title="AI Placement Assistant"
        description="Context-aware placement coaching, daily study planning, role skill-gap analysis, and adaptive learning roadmaps powered by your real preparation data."
        action={
          overview?.provider_status && (
            <div
              className={`ai-provider-badge ${
                overview.provider_status.ai_enabled
                  ? 'provider-live'
                  : 'provider-fallback'
              }`}
              title={overview.provider_status.note}
            >
              <Cpu size={14} />
              <span>{overview.provider_status.status_label}</span>
            </div>
          )
        }
      />

      {loading ? (
        <section className="panel ai-state-panel" role="status">
          <RefreshCw size={18} className="spin-icon" />
          <span>Analyzing your PlacementPath preparation data...</span>
        </section>
      ) : error ? (
        <section className="panel ai-state-panel ai-error-panel" role="alert">
          <AlertCircle size={18} />
          <div>
            <strong>Unable to load AI Assistant</strong>
            <p>{error}</p>
          </div>
          <Button
            variant="secondary"
            onClick={() => {
              setLoading(true)
              reloadAll()
            }}
          >
            Try again
          </Button>
        </section>
      ) : (
        <>
          {/* Personalized Mentor Briefing */}
          <section className="panel ai-briefing-panel">
            <div className="ai-briefing-head">
              <div className="ai-briefing-icon">
                <Sparkles size={19} />
              </div>
              <div className="ai-briefing-copy">
                <strong>Mentor Briefing · {overview.snapshot.target_role}</strong>
                <p>{overview.mentor_summary}</p>
                <small>{overview.provider_status.note}</small>
              </div>
            </div>

            {overview.priority_actions.length > 0 && (
              <div className="ai-priority-grid">
                {overview.priority_actions.map((action, index) => (
                  <button
                    key={`${action.category}-${index}`}
                    type="button"
                    className="ai-priority-card"
                    onClick={() => onNavigate?.(action.target_page)}
                  >
                    <div className="ai-priority-top">
                      <span
                        className={`priority-pill priority-${action.priority.toLowerCase()}`}
                      >
                        {action.priority}
                      </span>
                      <span className="ai-priority-cat">{action.category}</span>
                      <ArrowUpRight size={13} />
                    </div>
                    <strong>{action.title}</strong>
                    <p>{action.detail}</p>
                  </button>
                ))}
              </div>
            )}
          </section>

          {/* Navigation Tabs */}
          <div className="ai-tabs" role="tablist" aria-label="AI Assistant tools">
            {TABS.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={activeTab === id}
                className={`ai-tab ${activeTab === id ? 'active' : ''}`}
                onClick={() => setActiveTab(id)}
              >
                <Icon size={15} />
                <span>{label}</span>
              </button>
            ))}
          </div>

          {/* TAB 1: AI MENTOR CHAT */}
          {activeTab === 'chat' && (
            <section className="ai-chat-shell">
              <aside className="panel ai-sessions-sidebar">
                <div className="ai-sessions-header">
                  <strong>Conversations</strong>
                  <Button
                    type="button"
                    variant="small"
                    icon={Plus}
                    onClick={handleNewChat}
                  >
                    New chat
                  </Button>
                </div>

                {sessions.length > 0 ? (
                  <div className="ai-sessions-list">
                    {sessions.map((session) => (
                      <div
                        key={session.id}
                        role="button"
                        tabIndex={0}
                        className={`ai-session-item ${
                          activeSessionId === session.id ? 'active' : ''
                        }`}
                        onClick={() => handleSelectSession(session.id)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault()
                            handleSelectSession(session.id)
                          }
                        }}
                      >
                        <div className="ai-session-copy">
                          <strong>{session.title}</strong>
                          <span>{session.message_count} messages</span>
                        </div>
                        <button
                          type="button"
                          className="icon-button delete-action"
                          aria-label={`Delete conversation ${session.title}`}
                          onClick={(e) => handleDeleteSession(session.id, e)}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="ai-sessions-empty">
                    No saved conversations yet. Ask a question to start.
                  </p>
                )}
              </aside>

              <div className="panel ai-chat-main">
                <div className="ai-chat-messages">
                  {sessionLoading ? (
                    <div className="ai-chat-loading-center">
                      <RefreshCw size={16} className="spin-icon" />
                      <span>Loading conversation...</span>
                    </div>
                  ) : messages.length === 0 ? (
                    <div className="ai-chat-welcome">
                      <div className="ai-welcome-badge">
                        <Bot size={22} />
                      </div>
                      <h2>Ask your PlacementPath AI Mentor</h2>
                      <p>
                        Get personalized answers grounded in your actual DSA mastery,
                        skills, roadmap, and career target — or ask technical interview
                        questions on DSA, Java/OOP, DBMS, OS, and Networks.
                      </p>

                      <div className="ai-suggested-grid">
                        {overview.suggested_prompts.map((prompt) => (
                          <button
                            key={prompt}
                            type="button"
                            className="ai-suggested-prompt"
                            disabled={chatLoading}
                            onClick={() => handleSendMessage(prompt)}
                          >
                            <span>{prompt}</span>
                            <ArrowUpRight size={13} />
                          </button>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <>
                      {messages.map((msg) => (
                        <article
                          key={msg.id}
                          className={`ai-message-row msg-${msg.role}`}
                        >
                          <div className={`ai-msg-avatar avatar-${msg.role}`}>
                            {msg.role === 'assistant' ? (
                              <Bot size={15} />
                            ) : (
                              <UserIcon size={15} />
                            )}
                          </div>
                          <div className="ai-msg-bubble">
                            <div className="ai-msg-meta">
                              <strong>
                                {msg.role === 'assistant' ? 'PlacementPath Mentor' : 'You'}
                              </strong>
                              {msg.provider && (
                                <span className="ai-msg-provider">
                                  {msg.provider === 'deterministic_fallback'
                                    ? 'Deterministic coach'
                                    : msg.model_name || msg.provider}
                                </span>
                              )}
                              <small>{formatMessageTime(msg.created_at)}</small>
                            </div>
                            <FormattedMessage content={msg.content} />
                          </div>
                        </article>
                      ))}

                      {chatLoading && (
                        <div className="ai-message-row msg-assistant">
                          <div className="ai-msg-avatar avatar-assistant">
                            <Bot size={15} />
                          </div>
                          <div className="ai-msg-bubble ai-typing">
                            <RefreshCw size={14} className="spin-icon" />
                            <span>Analyzing your progress and crafting guidance...</span>
                          </div>
                        </div>
                      )}
                      <div ref={messagesEndRef} />
                    </>
                  )}
                </div>

                {chatError && (
                  <div className="ai-chat-error" role="alert">
                    <AlertCircle size={14} />
                    <span>{chatError}</span>
                  </div>
                )}

                <form
                  className="ai-chat-composer"
                  onSubmit={(e) => {
                    e.preventDefault()
                    handleSendMessage()
                  }}
                >
                  <textarea
                    rows={2}
                    maxLength={2000}
                    disabled={chatLoading}
                    placeholder="Ask about your weak DSA topics, daily plan, skill gaps, DBMS/OS/OOP concepts..."
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault()
                        handleSendMessage()
                      }
                    }}
                  />
                  <Button
                    type="submit"
                    icon={Send}
                    disabled={chatLoading || !chatInput.trim()}
                  >
                    {chatLoading ? 'Sending...' : 'Send'}
                  </Button>
                </form>
              </div>
            </section>
          )}

          {/* TAB 2: DAILY STUDY PLANNER */}
          {activeTab === 'planner' && (
            <section className="panel ai-tool-panel">
              <PanelHeading
                title="Intelligent Daily Study Planner"
                subtitle="Time-boxed schedule prioritizing overdue revisions, weak DSA topics, skill gaps, and interview readiness"
              />

              <form className="ai-controls-bar" onSubmit={handleGenerateDailyPlan}>
                <label className="form-field">
                  <span>Available study time (minutes)</span>
                  <input
                    type="number"
                    min={30}
                    max={600}
                    step={15}
                    value={availableMinutes}
                    disabled={planLoading}
                    onChange={(e) => setAvailableMinutes(e.target.value)}
                  />
                </label>

                <label className="form-field">
                  <span>Session focus</span>
                  <select
                    value={studyFocus}
                    disabled={planLoading}
                    onChange={(e) => setStudyFocus(e.target.value)}
                  >
                    {FOCUS_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>

                <div className="ai-controls-actions">
                  <Button type="submit" icon={Sparkles} disabled={planLoading}>
                    {planLoading ? 'Generating...' : 'Generate daily plan'}
                  </Button>
                  {dailyPlan && (
                    <Button
                      type="button"
                      variant="secondary"
                      icon={CheckCircle2}
                      disabled={applyingPlan}
                      onClick={handleApplyDailyPlan}
                    >
                      {applyingPlan ? 'Adding...' : "Add all to Today's Tasks"}
                    </Button>
                  )}
                </div>
              </form>

              {dailyPlan ? (
                <>
                  <div className="ai-plan-summary">
                    <Clock3 size={15} />
                    <span>{dailyPlan.summary}</span>
                  </div>

                  <div className="ai-plan-blocks">
                    {dailyPlan.blocks.map((block) => (
                      <article className="ai-plan-card" key={block.order}>
                        <div className="ai-plan-card-head">
                          <div className="ai-plan-badges">
                            <span className="ai-block-num">
                              {String(block.order).padStart(2, '0')}
                            </span>
                            <span className="topic-chip">{block.category}</span>
                            <span
                              className={`priority-pill priority-${block.priority.toLowerCase()}`}
                            >
                              {block.priority} priority
                            </span>
                          </div>
                          <strong className="ai-block-time">
                            {block.duration_minutes} min
                          </strong>
                        </div>
                        <h3>{block.title}</h3>
                        <p className="ai-block-reason">{block.reason}</p>
                        <ul>
                          {block.actionable_steps.map((step) => (
                            <li key={step}>{step}</li>
                          ))}
                        </ul>
                      </article>
                    ))}
                  </div>
                </>
              ) : (
                <EmptyState
                  icon={CalendarDays}
                  title="Generate your personalized daily schedule"
                  message="Choose how much study time you have today and click Generate daily plan to build a prioritized schedule from your actual progress."
                />
              )}
            </section>
          )}

          {/* TAB 3: SKILL GAP ANALYSIS */}
          {activeTab === 'skills' && skillGaps && (
            <section className="panel ai-tool-panel">
              <PanelHeading
                title="Role Skill Gap Analysis"
                subtitle={skillGaps.benchmark_note}
                action={
                  <label className="ai-role-select">
                    <span>Target role:</span>
                    <select
                      value={selectedRole}
                      disabled={skillGapLoading}
                      onChange={(e) => handleRoleChange(e.target.value)}
                    >
                      {skillGaps.available_roles.map((role) => (
                        <option key={role} value={role}>
                          {role}
                        </option>
                      ))}
                    </select>
                  </label>
                }
              />

              <div className="ai-skill-summary-bar">
                <div className="ai-skill-coverage">
                  <div>
                    <span>Role skill coverage ({skillGaps.target_role})</span>
                    <strong>{skillGaps.coverage_percent}%</strong>
                  </div>
                  <ProgressBar value={skillGaps.coverage_percent} />
                </div>
                <div className="ai-skill-counts">
                  <span className="band-pill band-strong">
                    {skillGaps.strong_count} Strong
                  </span>
                  <span className="band-pill band-developing">
                    {skillGaps.needs_improvement_count} Needs Improvement
                  </span>
                  <span className="band-pill band-weak">
                    {skillGaps.missing_count} Missing
                  </span>
                </div>
              </div>

              <div className="ai-skill-gap-grid">
                {skillGaps.skills.map((item) => (
                  <article className="ai-skill-gap-card" key={item.skill_name}>
                    <div className="ai-skill-gap-head">
                      <div>
                        <h3>{item.skill_name}</h3>
                        <span className="ai-skill-importance">
                          {item.importance} competency · Target {item.target_proficiency}%
                        </span>
                      </div>
                      <span
                        className={`band-pill ${
                          item.status === 'Strong'
                            ? 'band-strong'
                            : item.status === 'Needs Improvement'
                              ? 'band-developing'
                              : 'band-weak'
                        }`}
                      >
                        {item.status}
                      </span>
                    </div>

                    <div className="ai-skill-prof-row">
                      <span>
                        Current:{' '}
                        <strong>
                          {item.current_proficiency !== null
                            ? `${item.current_proficiency}%`
                            : 'Not tracked'}
                        </strong>
                      </span>
                      {item.status === 'Missing' && (
                        <Button
                          type="button"
                          variant="small"
                          icon={Plus}
                          disabled={addingSkillName === item.skill_name}
                          onClick={() => handleAddMissingSkill(item.skill_name)}
                        >
                          {addingSkillName === item.skill_name
                            ? 'Adding...'
                            : 'Track skill'}
                        </Button>
                      )}
                    </div>

                    <p className="ai-skill-practice">
                      <strong>Practice task:</strong> {item.practice_task}
                    </p>

                    <div className="ai-skill-resources">
                      {item.resources.map((res) => (
                        <a
                          key={res.url}
                          href={res.url}
                          target="_blank"
                          rel="noreferrer"
                          className="ai-resource-link"
                        >
                          <BookOpen size={12} />
                          <span>{res.title}</span>
                          <ExternalLink size={11} />
                        </a>
                      ))}
                    </div>
                  </article>
                ))}
              </div>
            </section>
          )}

          {/* TAB 4: DYNAMIC ROADMAP & INTELLIGENT DSA RECOMMENDATIONS */}
          {activeTab === 'roadmap' && (
            <div className="ai-roadmap-stack">
              <section className="panel ai-tool-panel">
                <PanelHeading
                  title="Dynamic Learning Roadmap Generator"
                  subtitle="Generates realistic weekly milestones adapted to your weak DSA topics, missing role skills, and study commitment"
                />

                <form className="ai-controls-bar" onSubmit={handleGenerateRoadmap}>
                  <label className="form-field">
                    <span>Duration (weeks)</span>
                    <input
                      type="number"
                      min={2}
                      max={16}
                      value={roadmapWeeks}
                      disabled={roadmapLoading}
                      onChange={(e) => setRoadmapWeeks(e.target.value)}
                    />
                  </label>

                  <label className="form-field">
                    <span>Daily commitment (hours)</span>
                    <input
                      type="number"
                      min={1}
                      max={10}
                      value={roadmapHours}
                      disabled={roadmapLoading}
                      onChange={(e) => setRoadmapHours(e.target.value)}
                    />
                  </label>

                  <div className="ai-controls-actions">
                    <Button type="submit" icon={Compass} disabled={roadmapLoading}>
                      {roadmapLoading ? 'Generating...' : 'Generate roadmap'}
                    </Button>
                    {dynamicRoadmap && (
                      <Button
                        type="button"
                        variant="secondary"
                        icon={CheckCircle2}
                        disabled={applyingRoadmap}
                        onClick={handleApplyRoadmap}
                      >
                        {applyingRoadmap ? 'Saving...' : 'Save to Learning Roadmap'}
                      </Button>
                    )}
                  </div>
                </form>

                {dynamicRoadmap ? (
                  <>
                    <div className="ai-plan-summary">
                      <Target size={15} />
                      <span>{dynamicRoadmap.adaptation_summary}</span>
                    </div>

                    <div className="ai-roadmap-list">
                      {dynamicRoadmap.milestones.map((m) => (
                        <article
                          className="ai-roadmap-item"
                          key={`${m.week_number}-${m.title}`}
                        >
                          <div className="ai-week-badge">Week {m.week_number}</div>
                          <div className="ai-roadmap-copy">
                            <div className="ai-plan-badges">
                              <strong>{m.title}</strong>
                              <span className="topic-chip">{m.focus_area}</span>
                              {m.already_in_roadmap && (
                                <span className="band-pill band-strong">
                                  In Roadmap
                                </span>
                              )}
                            </div>
                            <p>{m.description}</p>
                            <small>Estimated effort: ~{m.estimated_hours} hrs</small>
                          </div>
                        </article>
                      ))}
                    </div>
                  </>
                ) : (
                  <EmptyState
                    icon={Compass}
                    title="Build an adaptive week-by-week roadmap"
                    message="Pick your target timeline and daily study hours to generate milestones tailored to your real skill gaps and weak DSA topics."
                  />
                )}
              </section>

              {dsaRecs && (
                <section className="panel ai-tool-panel">
                  <PanelHeading
                    title="Intelligent DSA Recommendations"
                    subtitle={dsaRecs.guidance}
                    action={
                      <button
                        type="button"
                        className="text-button"
                        onClick={() => onNavigate?.('DSA Analytics')}
                      >
                        Open DSA Analytics <ArrowUpRight size={13} />
                      </button>
                    }
                  />

                  {dsaRecs.mastered_topics_excluded.length > 0 && (
                    <div className="ai-excluded-note">
                      <CheckCircle2 size={14} />
                      <span>
                        Excluding already mastered topics:{' '}
                        <strong>
                          {dsaRecs.mastered_topics_excluded.join(', ')}
                        </strong>
                      </span>
                    </div>
                  )}

                  {dsaRecs.recommendations.length > 0 ? (
                    <div className="ai-dsa-recs-grid">
                      {dsaRecs.recommendations.map((rec, idx) => (
                        <article
                          className="ai-dsa-rec-card"
                          key={`${rec.title}-${idx}`}
                        >
                          <div className="ai-plan-badges">
                            <span
                              className={`priority-pill priority-${rec.priority.toLowerCase()}`}
                            >
                              {rec.priority}
                            </span>
                            <span className="topic-chip">{rec.topic}</span>
                            <span
                              className={`difficulty difficulty-${rec.difficulty.toLowerCase()}`}
                            >
                              <i />
                              {rec.difficulty}
                            </span>
                          </div>
                          <h3>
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
                          </h3>
                          <p>{rec.reason}</p>
                          <div className="ai-dsa-rec-foot">
                            {rec.kind === 'practice_suggestion' ? (
                              <Button
                                type="button"
                                variant="secondary"
                                icon={Plus}
                                disabled={addingDsaTitle === rec.title}
                                onClick={() => handleTrackDsaRec(rec)}
                              >
                                {addingDsaTitle === rec.title
                                  ? 'Adding...'
                                  : 'Add to DSA Tracker'}
                              </Button>
                            ) : (
                              <Button
                                type="button"
                                variant="subtle"
                                icon={Code2}
                                onClick={() => onNavigate?.('DSA Tracker')}
                              >
                                Open in DSA Tracker
                              </Button>
                            )}
                          </div>
                        </article>
                      ))}
                    </div>
                  ) : (
                    <EmptyState
                      icon={Code2}
                      title="No additional DSA problems needed right now"
                      message="All your tracked topics are in strong shape."
                    />
                  )}
                </section>
              )}
            </div>
          )}
        </>
      )}
    </>
  )
}
