import { useCallback, useEffect, useState } from 'react'
import {
  ArrowRight,
  Building2,
  Check,
  CheckCircle2,
  Download,
  ExternalLink,
  FileText,
  FolderGit2,
  Plus,
  ShieldCheck,
  Sparkles,
  Target,
  Trash2,
} from 'lucide-react'

import { Button } from './components.jsx'
import {
  addProjectToResume,
  createCompanyPrepPlan,
  createProject,
  createResumeVersion,
  decideResumeSuggestion,
  deleteCompanyPrepPlan,
  deleteResumeVersion,
  exportResumePdf,
  generateResumeSuggestions,
  getApplications,
  getCareerOverview,
  getCompanyPrepPlans,
  getInterviewStudio,
  getProjectWorkspace,
  getResumeVersions,
  importMilestoneToProject,
  matchResumeWithJd,
  submitInterviewPracticeAttempt,
  updateCareerProfile,
  updateResumeVersion,
} from './services/api.js'

import './CareerHubPanels.css'

// ==========================================
// 1. CAREER OVERVIEW & INLINE PROFILE PANEL
// ==========================================

export function CareerOverviewPanel({ token, notify, onNavigate, onSelectTab }) {
  const [overview, setOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({})
  const [newAchievement, setNewAchievement] = useState({ title: '', detail: '' })

  const loadOverview = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const res = await getCareerOverview(token)
      setOverview(res)
      setForm({
        name: res.profile.name || '',
        college: res.profile.college || '',
        graduation_year: res.profile.graduation_year || '',
        target_role: res.profile.target_role || '',
        degree: res.profile.degree || '',
        branch: res.profile.branch || '',
        current_academic_year: res.profile.current_academic_year || '',
        cgpa: res.profile.cgpa ?? '',
        opportunity_preference: res.profile.opportunity_preference || 'Both',
        expected_salary_range: res.profile.expected_salary_range || '',
        phone: res.profile.phone || '',
        location: res.profile.location || '',
        headline: res.profile.headline || '',
        github: res.profile.github || '',
        linkedin: res.profile.linkedin || '',
        portfolio_url: res.profile.portfolio_url || '',
        achievements: res.profile.achievements || [],
        external_ai_resume_consent: Boolean(res.external_ai_resume_consent),
      })
    } catch (err) {
      setError(err.message || 'Unable to load Career Overview.')
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    let active = true
    getCareerOverview(token)
      .then((res) => {
        if (!active) return
        setOverview(res)
        setForm({
          name: res.profile.name || '',
          college: res.profile.college || '',
          graduation_year: res.profile.graduation_year || '',
          target_role: res.profile.target_role || '',
          degree: res.profile.degree || '',
          branch: res.profile.branch || '',
          current_academic_year: res.profile.current_academic_year || '',
          cgpa: res.profile.cgpa ?? '',
          opportunity_preference: res.profile.opportunity_preference || 'Both',
          expected_salary_range: res.profile.expected_salary_range || '',
          phone: res.profile.phone || '',
          location: res.profile.location || '',
          headline: res.profile.headline || '',
          github: res.profile.github || '',
          linkedin: res.profile.linkedin || '',
          portfolio_url: res.profile.portfolio_url || '',
          achievements: res.profile.achievements || [],
          external_ai_resume_consent: Boolean(res.external_ai_resume_consent),
        })
      })
      .catch((err) => {
        if (active) setError(err.message || 'Unable to load Career Overview.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token])

  async function handleSaveProfile(e) {
    e.preventDefault()
    setSaving(true)
    try {
      const payload = {
        ...form,
        graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
        cgpa: form.cgpa !== '' && form.cgpa !== null ? Number(form.cgpa) : null,
        github: form.github?.trim() || null,
        linkedin: form.linkedin?.trim() || null,
        portfolio_url: form.portfolio_url?.trim() || null,
      }
      const updated = await updateCareerProfile(token, payload)
      setOverview(updated)
      setEditing(false)
      notify?.('Career profile updated.')
    } catch (err) {
      notify?.(err.message || 'Unable to save profile.', 'error')
    } finally {
      setSaving(false)
    }
  }

  function handleAddAchievement() {
    if (!newAchievement.title.trim()) return
    setForm((prev) => ({
      ...prev,
      achievements: [
        ...(prev.achievements || []),
        { title: newAchievement.title.trim(), detail: newAchievement.detail.trim() },
      ],
    }))
    setNewAchievement({ title: '', detail: '' })
  }

  if (loading) {
    return (
      <section className="panel career-card" role="status">
        <p className="career-muted">Loading your consolidated Career Profile...</p>
      </section>
    )
  }

  if (error || !overview) {
    return (
      <section className="panel career-card" role="alert">
        <p>{error || 'Unable to load Career Overview.'}</p>
        <Button type="button" variant="secondary" onClick={loadOverview}>
          Retry
        </Button>
      </section>
    )
  }

  const p = overview.profile
  const st = overview.stats

  return (
    <div className="career-stack">
      <div className="career-kpi-strip">
        <div className="career-kpi-card">
          <span>Placement Readiness</span>
          <strong>{overview.readiness_score}/100</strong>
          <small>{overview.readiness_band}</small>
        </div>
        <div className="career-kpi-card">
          <span>Resumes</span>
          <strong>{overview.resume_versions_count}</strong>
          <small>{overview.has_uploaded_resume ? 'PDF uploaded' : 'No PDF uploaded yet'}</small>
        </div>
        <div className="career-kpi-card">
          <span>Projects &amp; Milestones</span>
          <strong>{st.projects_count}</strong>
          <small>{st.dev_milestones_completed} dev milestone(s) done</small>
        </div>
        <div className="career-kpi-card">
          <span>Interview Practice</span>
          <strong>{st.interview_practice_attempts}</strong>
          <small>{st.communication_sessions_count} comm session(s)</small>
        </div>
        <div className="career-kpi-card">
          <span>Opportunities &amp; Apps</span>
          <strong>{st.applications_count}</strong>
          <small>{st.saved_opportunities_count} saved · {overview.company_prep_count} prep plan(s)</small>
        </div>
      </div>

      <section className="panel career-card">
        <div className="career-card-head">
          <div>
            <h2>Personalised Career Profile</h2>
            <p>
              Shared automatically across Resume Builder, JD Matching, Interview Studio, Opportunities, and AI Mentor — update anytime without repeating onboarding.
            </p>
          </div>
          <Button
            type="button"
            variant={editing ? 'subtle' : 'secondary'}
            onClick={() => setEditing((v) => !v)}
          >
            {editing ? 'Cancel Edit' : 'Edit Career Profile'}
          </Button>
        </div>

        {!editing ? (
          <div className="career-grid-2">
            <div className="career-item-card">
              <strong>{p.name}</strong>
              <p className="career-muted">{p.headline || p.target_role || 'Target role not specified'}</p>
              <div className="career-chip-row">
                {p.degree && <span className="career-badge">{p.degree} {p.branch || ''}</span>}
                {p.college && <span className="career-badge">{p.college}</span>}
                {p.graduation_year && <span className="career-badge">Class of {p.graduation_year}</span>}
                {p.cgpa !== null && p.cgpa !== undefined && <span className="career-badge green">CGPA {p.cgpa}</span>}
              </div>
              <small className="career-muted">
                {p.location || 'Location not set'} · {p.opportunity_preference} · {st.skills_count} skill(s) · {st.independent_dsa_solved} independent DSA solve(s)
              </small>
            </div>

            <div className="career-item-card">
              <strong>Readiness Highlights &amp; Privacy</strong>
              <div className="career-chip-row">
                {(overview.readiness_strengths || []).map((s) => (
                  <span key={s} className="career-badge green">Strong: {s}</span>
                ))}
                {(overview.readiness_gaps || []).map((g) => (
                  <span key={g} className="career-badge amber">Gap: {g}</span>
                ))}
              </div>
              <small className="career-muted">
                External AI resume processing consent: <strong>{overview.external_ai_resume_consent ? 'Enabled' : 'Disabled (local deterministic only)'}</strong>
              </small>
            </div>
          </div>
        ) : (
          <form className="career-stack" onSubmit={handleSaveProfile}>
            <div className="career-form-grid">
              <div className="career-field">
                <label>Full Name</label>
                <input value={form.name || ''} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
              </div>
              <div className="career-field">
                <label>Target Job Role</label>
                <input value={form.target_role || ''} onChange={(e) => setForm({ ...form, target_role: e.target.value })} placeholder="Software Developer" />
              </div>
              <div className="career-field">
                <label>College / University</label>
                <input value={form.college || ''} onChange={(e) => setForm({ ...form, college: e.target.value })} />
              </div>
              <div className="career-field">
                <label>Degree &amp; Branch</label>
                <div className="career-grid-2">
                  <input value={form.degree || ''} onChange={(e) => setForm({ ...form, degree: e.target.value })} placeholder="B.Tech" />
                  <input value={form.branch || ''} onChange={(e) => setForm({ ...form, branch: e.target.value })} placeholder="CSE" />
                </div>
              </div>
              <div className="career-field">
                <label>Graduation Year</label>
                <input type="number" min="2020" max="2035" value={form.graduation_year || ''} onChange={(e) => setForm({ ...form, graduation_year: e.target.value })} />
              </div>
              <div className="career-field">
                <label>CGPA (optional)</label>
                <input type="number" step="0.01" min="0" max="10" value={form.cgpa ?? ''} onChange={(e) => setForm({ ...form, cgpa: e.target.value })} />
              </div>
              <div className="career-field">
                <label>Professional Headline</label>
                <input value={form.headline || ''} onChange={(e) => setForm({ ...form, headline: e.target.value })} placeholder="Full-Stack & Backend CS Student" />
              </div>
              <div className="career-field">
                <label>Location &amp; Phone</label>
                <div className="career-grid-2">
                  <input value={form.location || ''} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Bengaluru, India" />
                  <input value={form.phone || ''} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="+91 ..." />
                </div>
              </div>
              <div className="career-field">
                <label>GitHub URL</label>
                <input type="url" value={form.github || ''} onChange={(e) => setForm({ ...form, github: e.target.value })} placeholder="https://github.com/username" />
              </div>
              <div className="career-field">
                <label>LinkedIn URL</label>
                <input type="url" value={form.linkedin || ''} onChange={(e) => setForm({ ...form, linkedin: e.target.value })} placeholder="https://linkedin.com/in/username" />
              </div>
              <div className="career-field full">
                <label>Portfolio Website URL</label>
                <input type="url" value={form.portfolio_url || ''} onChange={(e) => setForm({ ...form, portfolio_url: e.target.value })} placeholder="https://your-portfolio.dev" />
              </div>
            </div>

            <div className="career-item-card">
              <strong>Verified Achievements</strong>
              <div className="career-grid-2">
                <input
                  placeholder="Achievement title (e.g., Hackathon Finalist)"
                  value={newAchievement.title}
                  onChange={(e) => setNewAchievement({ ...newAchievement, title: e.target.value })}
                />
                <div className="career-actions">
                  <input
                    style={{ flex: 1, padding: '8px 10px', borderRadius: 8, border: '1px solid #dfe3f0' }}
                    placeholder="Brief verified detail"
                    value={newAchievement.detail}
                    onChange={(e) => setNewAchievement({ ...newAchievement, detail: e.target.value })}
                  />
                  <Button type="button" variant="secondary" icon={Plus} onClick={handleAddAchievement}>
                    Add
                  </Button>
                </div>
              </div>
              {(form.achievements || []).length > 0 && (
                <div className="career-chip-row">
                  {(form.achievements || []).map((a, idx) => (
                    <span key={`${a.title}-${idx}`} className="career-badge">
                      {a.title}
                      <button
                        type="button"
                        style={{ border: 'none', background: 'none', cursor: 'pointer', color: '#be2b3c' }}
                        onClick={() =>
                          setForm((prev) => ({
                            ...prev,
                            achievements: prev.achievements.filter((_, i) => i !== idx),
                          }))
                        }
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              )}
            </div>

            <label className="career-consent-box">
              <input
                type="checkbox"
                checked={Boolean(form.external_ai_resume_consent)}
                onChange={(e) => setForm({ ...form, external_ai_resume_consent: e.target.checked })}
              />
              <span>
                <strong>Explicit AI Privacy Consent:</strong> Allow optional external AI providers (when configured) to review anonymized resume text for phrasing tips. Leave unchecked to keep all resume processing 100% local &amp; deterministic.
              </span>
            </label>

            <div className="career-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving...' : 'Save Career Profile'}
              </Button>
            </div>
          </form>
        )}
      </section>

      <div className="career-grid-2">
        <section className="panel career-card">
          <div className="career-card-head">
            <div>
              <h3>Recommended Next Career Actions</h3>
              <p>Prioritized from your actual recorded profile and readiness gaps.</p>
            </div>
          </div>
          <div className="career-stack">
            {(overview.next_actions || []).map((act) => (
              <div key={act.title} className="career-item-card">
                <strong>{act.title}</strong>
                <p className="career-muted">{act.reason}</p>
                <div className="career-actions">
                  <Button
                    type="button"
                    variant="secondary"
                    icon={ArrowRight}
                    onClick={() => {
                      if (['resume-builder', 'analyzer', 'portfolio'].includes(act.target)) {
                        onSelectTab?.(act.target)
                      } else if (act.target === 'company-prep') {
                        onNavigate?.('Opportunities')
                      } else {
                        onNavigate?.(act.target)
                      }
                    }}
                  >
                    {act.cta}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="panel career-card">
          <div className="career-card-head">
            <div>
              <h3>Upcoming Deadlines &amp; Interviews</h3>
              <p>Synced directly from your Application Tracker (next 30 days).</p>
            </div>
            <Button type="button" variant="subtle" onClick={() => onNavigate?.('Opportunities')}>
              Open Applications
            </Button>
          </div>
          {overview.upcoming_events?.length ? (
            <div className="career-stack">
              {overview.upcoming_events.map((ev) => (
                <div key={`${ev.application_id}-${ev.event_type}`} className="career-item-card">
                  <div className="career-actions" style={{ justifyContent: 'space-between' }}>
                    <strong>{ev.company_name} — {ev.job_role}</strong>
                    <span className={`career-badge ${ev.event_type === 'interview' ? 'green' : 'amber'}`}>
                      {ev.event_type} · {ev.event_date.slice(0, 10)}
                    </span>
                  </div>
                  <small className="career-muted">Status: {ev.status}</small>
                </div>
              ))}
            </div>
          ) : (
            <p className="career-muted">
              No upcoming deadlines or interviews in the next 30 days. Track opportunities in Opportunities → Applications.
            </p>
          )}
        </section>
      </div>

      <div className="career-disclaimer">{overview.readiness_disclaimer}</div>
    </div>
  )
}

// ==========================================
// 2. INTELLIGENT ATS RESUME BUILDER PANEL
// ==========================================

export function ResumeBuilderPanel({ token, notify }) {
  const [versions, setVersions] = useState([])
  const [activeId, setActiveId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [newName, setNewName] = useState('')
  const [newTemplate, setNewTemplate] = useState('classic_ats')
  const [draft, setDraft] = useState(null)
  const [skillsText, setSkillsText] = useState('')
  const [newExp, setNewExp] = useState({ role: '', organization: '', duration: '', description: '' })

  const syncEditor = useCallback((version) => {
    if (!version) {
      setDraft(null)
      return
    }
    setDraft({
      id: version.id,
      version_name: version.version_name,
      template_key: version.template_key,
      target_role: version.target_role || '',
      is_primary: version.is_primary,
      section_order: [...(version.section_order || [])],
      content_json: JSON.parse(JSON.stringify(version.content_json || {})),
      pending_suggestions: version.pending_suggestions || [],
    })
    setSkillsText((version.content_json?.skills || []).join(', '))
  }, [])

  const loadVersions = useCallback(async (preferId = null) => {
    setLoading(true)
    try {
      const list = await getResumeVersions(token)
      setVersions(list)
      const chosen =
        (preferId && list.find((v) => v.id === preferId)) ||
        list.find((v) => v.is_primary) ||
        list[0] ||
        null
      setActiveId(chosen?.id ?? null)
      syncEditor(chosen)
    } catch (err) {
      notify?.(err.message || 'Unable to load Resume Builder versions.', 'error')
    } finally {
      setLoading(false)
    }
  }, [token, notify, syncEditor])

  useEffect(() => {
    let active = true
    getResumeVersions(token)
      .then((list) => {
        if (!active) return
        setVersions(list)
        const chosen = list.find((v) => v.is_primary) || list[0] || null
        setActiveId(chosen?.id ?? null)
        syncEditor(chosen)
      })
      .catch((err) => {
        if (active) notify?.(err.message || 'Unable to load Resume Builder versions.', 'error')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, notify, syncEditor])

  async function handleCreateVersion(e) {
    e.preventDefault()
    const name = newName.trim() || `Placement Resume v${versions.length + 1}`
    setSaving(true)
    try {
      const created = await createResumeVersion(token, {
        version_name: name,
        template_key: newTemplate,
        seed_from_profile: true,
        is_primary: versions.length === 0,
      })
      setNewName('')
      notify?.(`Created resume version "${created.version_name}" from your real profile.`)
      await loadVersions(created.id)
    } catch (err) {
      notify?.(err.message || 'Unable to create resume version.', 'error')
    } finally {
      setSaving(false)
    }
  }

  async function handleSaveDraft() {
    if (!draft) return
    setSaving(true)
    try {
      const parsedSkills = skillsText
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean)
      const content = {
        ...draft.content_json,
        skills: parsedSkills,
      }
      const updated = await updateResumeVersion(token, draft.id, {
        version_name: draft.version_name,
        template_key: draft.template_key,
        target_role: draft.target_role || null,
        is_primary: draft.is_primary,
        section_order: draft.section_order,
        content_json: content,
      })
      notify?.('Resume version saved.')
      await loadVersions(updated.id)
    } catch (err) {
      notify?.(err.message || 'Unable to save resume version.', 'error')
    } finally {
      setSaving(false)
    }
  }

  async function handleExportPdf() {
    if (!draft) return
    try {
      const blob = await exportResumePdf(token, draft.id)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${draft.version_name.replace(/[^a-z0-9_-]+/gi, '_')}.pdf`
      document.body.appendChild(a)
      a.click()
      a.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      notify?.('ATS-friendly PDF exported.')
    } catch (err) {
      notify?.(err.message || 'PDF export failed.', 'error')
    }
  }

  async function handleGenerateSuggestions() {
    if (!draft) return
    setSaving(true)
    try {
      const updated = await generateResumeSuggestions(token, draft.id)
      syncEditor(updated)
      notify?.('Role-specific suggestions generated. Review and approve any change explicitly.')
    } catch (err) {
      notify?.(err.message || 'Unable to generate suggestions.', 'error')
    } finally {
      setSaving(false)
    }
  }

  async function handleSuggestionDecision(sugId, decision) {
    if (!draft) return
    setSaving(true)
    try {
      const updated = await decideResumeSuggestion(token, draft.id, sugId, {
        decision,
        confirm: decision === 'approve',
      })
      syncEditor(updated)
      notify?.(decision === 'approve' ? 'Suggestion confirmed and applied.' : 'Suggestion dismissed.')
      setVersions((prev) => prev.map((v) => (v.id === updated.id ? updated : v)))
    } catch (err) {
      notify?.(err.message || 'Unable to process suggestion.', 'error')
    } finally {
      setSaving(false)
    }
  }

  async function handleDeleteVersion(id) {
    if (!window.confirm('Delete this resume version?')) return
    setSaving(true)
    try {
      await deleteResumeVersion(token, id)
      notify?.('Resume version deleted.')
      await loadVersions()
    } catch (err) {
      notify?.(err.message || 'Unable to delete version.', 'error')
    } finally {
      setSaving(false)
    }
  }

  function moveSection(index, delta) {
    if (!draft) return
    const next = [...draft.section_order]
    const target = index + delta
    if (target < 0 || target >= next.length) return
    ;[next[index], next[target]] = [next[target], next[index]]
    setDraft({ ...draft, section_order: next })
  }

  function handleAddExperience() {
    if (!draft || !newExp.role.trim() || !newExp.organization.trim()) return
    const nextExp = [
      ...(draft.content_json.experience || []),
      {
        role: newExp.role.trim(),
        organization: newExp.organization.trim(),
        duration: newExp.duration.trim(),
        description: newExp.description.trim(),
      },
    ]
    setDraft({
      ...draft,
      content_json: { ...draft.content_json, experience: nextExp },
    })
    setNewExp({ role: '', organization: '', duration: '', description: '' })
  }

  if (loading) {
    return (
      <section className="panel career-card">
        <p className="career-muted">Loading ATS Resume Builder...</p>
      </section>
    )
  }

  const content = draft?.content_json || {}
  const personal = content.personal || {}
  const links = content.links || {}
  const previewSkills = skillsText
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)

  return (
    <div className="career-stack">
      {/* Version Bar + New Version Form */}
      <section className="panel rb-version-bar">
        <div className="rb-version-pills">
          {versions.map((v) => (
            <button
              key={v.id}
              type="button"
              className={`rb-version-pill ${activeId === v.id ? 'active' : ''}`}
              onClick={() => {
                setActiveId(v.id)
                syncEditor(v)
              }}
            >
              {v.version_name} {v.is_primary ? '★' : ''}
            </button>
          ))}
        </div>

        <form className="career-actions" onSubmit={handleCreateVersion}>
          <input
            style={{ padding: '7px 10px', borderRadius: 8, border: '1px solid #dfe3f0', fontSize: 12.5 }}
            placeholder="New version name (e.g., SDE Intern)"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
          />
          <select
            style={{ padding: '7px 10px', borderRadius: 8, border: '1px solid #dfe3f0', fontSize: 12.5 }}
            value={newTemplate}
            onChange={(e) => setNewTemplate(e.target.value)}
          >
            <option value="classic_ats">Classic ATS</option>
            <option value="modern_clean">Modern Clean</option>
            <option value="compact_tech">Compact Technical</option>
          </select>
          <Button type="submit" icon={Plus} disabled={saving}>
            New Version from Profile
          </Button>
        </form>
      </section>

      {!draft ? (
        <section className="panel career-card">
          <h3>Create your first ATS-friendly resume</h3>
          <p className="career-muted">
            Click <strong>New Version from Profile</strong> above to seed a clean resume from your real education, tracked skills, portfolio projects, and certifications — PlacementPath never fabricates experience or metrics.
          </p>
        </section>
      ) : (
        <div className="rb-layout">
          {/* LEFT: EDITOR */}
          <div className="career-stack">
            <section className="panel career-card">
              <div className="career-card-head">
                <div>
                  <h3>Edit Resume Content</h3>
                  <p>Real-time preview updates as you edit. Save to persist and export a clean ATS PDF.</p>
                </div>
                <div className="career-actions">
                  <Button type="button" variant="secondary" icon={Sparkles} onClick={handleGenerateSuggestions} disabled={saving}>
                    Get Suggestions
                  </Button>
                  <Button type="button" variant="secondary" icon={Download} onClick={handleExportPdf}>
                    Export PDF
                  </Button>
                  <Button type="button" icon={Check} onClick={handleSaveDraft} disabled={saving}>
                    {saving ? 'Saving...' : 'Save Version'}
                  </Button>
                  <Button type="button" variant="subtle" icon={Trash2} onClick={() => handleDeleteVersion(draft.id)} disabled={saving}>
                    Delete
                  </Button>
                </div>
              </div>

              <div className="career-form-grid">
                <div className="career-field">
                  <label>Version Name</label>
                  <input
                    value={draft.version_name}
                    onChange={(e) => setDraft({ ...draft, version_name: e.target.value })}
                  />
                </div>
                <div className="career-field">
                  <label>ATS Template</label>
                  <select
                    value={draft.template_key}
                    onChange={(e) => setDraft({ ...draft, template_key: e.target.value })}
                  >
                    <option value="classic_ats">Classic ATS</option>
                    <option value="modern_clean">Modern Clean</option>
                    <option value="compact_tech">Compact Technical</option>
                  </select>
                </div>
                <div className="career-field">
                  <label>Full Name</label>
                  <input
                    value={personal.full_name || ''}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        content_json: {
                          ...content,
                          personal: { ...personal, full_name: e.target.value },
                        },
                      })
                    }
                  />
                </div>
                <div className="career-field">
                  <label>Target Role / Headline</label>
                  <input
                    value={personal.headline || ''}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        target_role: e.target.value,
                        content_json: {
                          ...content,
                          personal: { ...personal, headline: e.target.value },
                        },
                      })
                    }
                  />
                </div>
                <div className="career-field">
                  <label>Email</label>
                  <input
                    value={personal.email || ''}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        content_json: { ...content, personal: { ...personal, email: e.target.value } },
                      })
                    }
                  />
                </div>
                <div className="career-field">
                  <label>Phone &amp; Location</label>
                  <div className="career-grid-2">
                    <input
                      placeholder="Phone"
                      value={personal.phone || ''}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          content_json: { ...content, personal: { ...personal, phone: e.target.value } },
                        })
                      }
                    />
                    <input
                      placeholder="City, Country"
                      value={personal.location || ''}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          content_json: { ...content, personal: { ...personal, location: e.target.value } },
                        })
                      }
                    />
                  </div>
                </div>
                <div className="career-field full">
                  <label>Professional Summary</label>
                  <textarea
                    placeholder="Concise 2-sentence factual summary of your degree, skills, and target role..."
                    value={content.summary || ''}
                    onChange={(e) =>
                      setDraft({ ...draft, content_json: { ...content, summary: e.target.value } })
                    }
                  />
                </div>
                <div className="career-field full">
                  <label>Technical Skills (comma-separated)</label>
                  <input
                    value={skillsText}
                    onChange={(e) => setSkillsText(e.target.value)}
                    placeholder="Java, Python, FastAPI, React, PostgreSQL, Git"
                  />
                </div>
              </div>

              {/* Section Ordering */}
              <div style={{ marginTop: 14 }}>
                <strong style={{ fontSize: 12.5, display: 'block', marginBottom: 6 }}>
                  Section Order (click arrows to reorder)
                </strong>
                <div className="rb-order-list">
                  {draft.section_order.map((sec, idx) => (
                    <span key={sec} className="rb-order-item">
                      {sec}
                      <button type="button" aria-label={`Move ${sec} left`} onClick={() => moveSection(idx, -1)}>←</button>
                      <button type="button" aria-label={`Move ${sec} right`} onClick={() => moveSection(idx, 1)}>→</button>
                    </span>
                  ))}
                </div>
              </div>

              {/* Internships & Experience Adder */}
              <div className="career-item-card" style={{ marginTop: 14 }}>
                <strong>Internships &amp; Experience ({(content.experience || []).length})</strong>
                <div className="career-form-grid">
                  <input placeholder="Role (e.g., Software Intern)" value={newExp.role} onChange={(e) => setNewExp({ ...newExp, role: e.target.value })} />
                  <input placeholder="Organization" value={newExp.organization} onChange={(e) => setNewExp({ ...newExp, organization: e.target.value })} />
                  <input placeholder="Duration (e.g., May–Jul 2026)" value={newExp.duration} onChange={(e) => setNewExp({ ...newExp, duration: e.target.value })} />
                  <input placeholder="Verified contribution summary" value={newExp.description} onChange={(e) => setNewExp({ ...newExp, description: e.target.value })} />
                </div>
                <div className="career-actions">
                  <Button type="button" variant="secondary" icon={Plus} onClick={handleAddExperience}>
                    Add Experience Entry
                  </Button>
                </div>
              </div>
            </section>

            {/* Suggestions Requiring Explicit Student Approval */}
            {(draft.pending_suggestions || []).length > 0 && (
              <section className="panel career-card">
                <div className="career-card-head">
                  <div>
                    <h3>Role-Specific Improvement Suggestions</h3>
                    <p>Suggestions never edit your resume automatically — confirm explicitly to apply.</p>
                  </div>
                </div>
                <div className="career-stack">
                  {draft.pending_suggestions.map((sug) => (
                    <div key={sug.id} className="rb-suggestion-card">
                      <div className="career-actions" style={{ justifyContent: 'space-between' }}>
                        <strong>{sug.title}</strong>
                        <span className={`career-badge ${sug.status === 'approved' ? 'green' : sug.status === 'dismissed' ? 'red' : 'amber'}`}>
                          {sug.status}
                        </span>
                      </div>
                      <p className="career-muted">{sug.reason}</p>
                      <small>{sug.proposed_change}</small>
                      {sug.status === 'pending' && (
                        <div className="career-actions">
                          <Button
                            type="button"
                            icon={CheckCircle2}
                            disabled={saving}
                            onClick={() => handleSuggestionDecision(sug.id, 'approve')}
                          >
                            Confirm &amp; Apply
                          </Button>
                          <Button
                            type="button"
                            variant="subtle"
                            disabled={saving}
                            onClick={() => handleSuggestionDecision(sug.id, 'dismiss')}
                          >
                            Dismiss
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            )}
          </div>

          {/* RIGHT: REAL-TIME ATS PREVIEW */}
          <section className="panel career-card">
            <div className="career-card-head">
              <div>
                <h3>Live ATS Preview</h3>
                <p>Template: {draft.template_key.replace('_', ' ')}</p>
              </div>
              <span className="career-badge">Text-Selectable PDF</span>
            </div>

            <div className={`rb-preview-paper ${draft.template_key}`}>
              <h1>{personal.full_name || 'Your Name'}</h1>
              {personal.headline && <div style={{ color: '#5346c4', fontWeight: 600 }}>{personal.headline}</div>}
              <div className="rb-preview-contact">
                {[personal.email, personal.phone, personal.location, links.github, links.linkedin, links.portfolio]
                  .filter(Boolean)
                  .join(' · ')}
              </div>

              {draft.section_order.map((sec) => {
                if (sec === 'summary' && content.summary) {
                  return (
                    <div key={sec}>
                      <div className="rb-sec-title">Professional Summary</div>
                      <p style={{ margin: '4px 0' }}>{content.summary}</p>
                    </div>
                  )
                }
                if (sec === 'education' && (content.education || []).length > 0) {
                  return (
                    <div key={sec}>
                      <div className="rb-sec-title">Education</div>
                      {content.education.map((e, i) => (
                        <div key={i} style={{ marginBottom: 4 }}>
                          <strong>{e.institution}</strong> {e.graduation_year ? `(${e.graduation_year})` : ''}
                          <div>{[e.degree, e.branch, e.cgpa ? `CGPA: ${e.cgpa}` : ''].filter(Boolean).join(' · ')}</div>
                        </div>
                      ))}
                    </div>
                  )
                }
                if (sec === 'skills' && previewSkills.length > 0) {
                  return (
                    <div key={sec}>
                      <div className="rb-sec-title">Technical Skills</div>
                      <div>{previewSkills.join(', ')}</div>
                    </div>
                  )
                }
                if (sec === 'projects' && (content.projects || []).length > 0) {
                  return (
                    <div key={sec}>
                      <div className="rb-sec-title">Projects</div>
                      {content.projects.map((pr, i) => (
                        <div key={i} style={{ marginBottom: 6 }}>
                          <strong>{pr.name}</strong>
                          {pr.tech_stack?.length ? ` (${pr.tech_stack.join(', ')})` : ''}
                          <div>{pr.description}</div>
                          {pr.verified_metrics && <div><em>Impact: {pr.verified_metrics}</em></div>}
                        </div>
                      ))}
                    </div>
                  )
                }
                if (sec === 'experience' && (content.experience || []).length > 0) {
                  return (
                    <div key={sec}>
                      <div className="rb-sec-title">Experience &amp; Internships</div>
                      {content.experience.map((ex, i) => (
                        <div key={i} style={{ marginBottom: 6 }}>
                          <strong>{ex.role}</strong> — {ex.organization} {ex.duration ? `(${ex.duration})` : ''}
                          {ex.description && <div>{ex.description}</div>}
                        </div>
                      ))}
                    </div>
                  )
                }
                if (sec === 'certifications' && (content.certifications || []).length > 0) {
                  return (
                    <div key={sec}>
                      <div className="rb-sec-title">Certifications</div>
                      {content.certifications.map((c, i) => (
                        <div key={i}>• {c.name} — {c.issuer}</div>
                      ))}
                    </div>
                  )
                }
                if (sec === 'achievements' && (content.achievements || []).length > 0) {
                  return (
                    <div key={sec}>
                      <div className="rb-sec-title">Achievements</div>
                      {content.achievements.map((a, i) => (
                        <div key={i}>• {typeof a === 'string' ? a : `${a.title}${a.detail ? `: ${a.detail}` : ''}`}</div>
                      ))}
                    </div>
                  )
                }
                return null
              })}
            </div>
          </section>
        </div>
      )}
    </div>
  )
}

// ==========================================
// 3. RESUME & JOB DESCRIPTION MATCHER PANEL
// ==========================================

export function JdMatchPanel({ token, notify, onNavigate }) {
  const [versions, setVersions] = useState([])
  const [selectedVersionId, setSelectedVersionId] = useState('')
  const [jobTitle, setJobTitle] = useState('')
  const [jdText, setJdText] = useState('')
  const [result, setResult] = useState(null)
  const [running, setRunning] = useState(false)

  useEffect(() => {
    getResumeVersions(token)
      .then((list) => {
        setVersions(list || [])
        if (list?.[0]) setSelectedVersionId(String(list[0].id))
      })
      .catch(() => {})
  }, [token])

  async function handleRunMatch(e) {
    e.preventDefault()
    if (jdText.trim().length < 30) {
      notify?.('Paste at least 30 characters of a target job description.', 'error')
      return
    }
    setRunning(true)
    try {
      const res = await matchResumeWithJd(token, {
        job_title: jobTitle.trim() || null,
        job_description: jdText,
        resume_version_id: selectedVersionId ? Number(selectedVersionId) : null,
      })
      setResult(res)
      notify?.('Deterministic JD comparison completed.')
    } catch (err) {
      notify?.(err.message || 'Unable to compare JD.', 'error')
    } finally {
      setRunning(false)
    }
  }

  return (
    <section className="panel career-card">
      <div className="career-card-head">
        <div>
          <h2>Job Description Matcher (Resume Builder + Career Profile)</h2>
          <p>Paste any job description to inspect matched skills, missing skills, relevant projects, and qualification gaps deterministically.</p>
        </div>
        <span className="career-badge">Deterministic · No API Key Required</span>
      </div>

      <form className="career-stack" onSubmit={handleRunMatch}>
        <div className="career-form-grid">
          <div className="career-field">
            <label>Target Job Title (optional)</label>
            <input
              placeholder="e.g., Software Developer Intern"
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
            />
          </div>
          <div className="career-field">
            <label>Compare Using</label>
            <select value={selectedVersionId} onChange={(e) => setSelectedVersionId(e.target.value)}>
              <option value="">Auto (Primary Resume Builder / Uploaded PDF / Profile)</option>
              {versions.map((v) => (
                <option key={v.id} value={v.id}>
                  Resume Builder: {v.version_name}
                </option>
              ))}
            </select>
          </div>
          <div className="career-field full">
            <label>Target Job Description</label>
            <textarea
              rows={4}
              placeholder="Paste required skills, responsibilities, and qualifications from the official job posting..."
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
              required
            />
          </div>
        </div>
        <div className="career-actions">
          <Button type="submit" icon={Target} disabled={running}>
            {running ? 'Comparing...' : 'Compare Resume vs Job Description'}
          </Button>
        </div>
      </form>

      {result && (
        <div className="career-stack" style={{ marginTop: 16 }}>
          {result.sanitization_notice && (
            <div className="career-warning-banner">{result.sanitization_notice}</div>
          )}

          <div className="career-grid-2">
            <div className="career-item-card">
              <div className="career-actions" style={{ justifyContent: 'space-between' }}>
                <strong>Compatibility Score: {result.overall_score}/100</strong>
                <span className="career-badge">{result.source_label}</span>
              </div>
              <small className="career-muted">{result.formula_explanation}</small>
              <div className="career-chip-row">
                <span className="career-badge">Skills: {result.score_breakdown.skill_overlap}%</span>
                <span className="career-badge">Keywords: {result.score_breakdown.keyword_alignment}%</span>
                <span className="career-badge">Projects: {result.score_breakdown.project_alignment}%</span>
                <span className="career-badge">Qualification: {result.score_breakdown.qualification_fit}%</span>
              </div>
            </div>

            <div className="career-item-card">
              <strong>Skills Comparison</strong>
              <div className="career-chip-row">
                {result.matched_skills.map((s) => (
                  <span key={s} className="career-badge green">✓ {s}</span>
                ))}
                {result.missing_skills.map((s) => (
                  <span key={s} className="career-badge red">Missing: {s}</span>
                ))}
              </div>
              {result.qualification_gaps.length > 0 && (
                <ul className="career-list">
                  {result.qualification_gaps.map((g, i) => (
                    <li key={i}>{g}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          <div className="career-grid-2">
            <div className="career-item-card">
              <strong>Relevant Projects to Highlight ({result.relevant_projects.length})</strong>
              {result.relevant_projects.length ? (
                <ul className="career-list">
                  {result.relevant_projects.map((pr) => (
                    <li key={pr.id}>
                      <strong>{pr.name}</strong> ({pr.status}) — matches: {pr.matched_terms.join(', ')}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="career-muted">No matching portfolio projects detected yet.</p>
              )}
            </div>

            <div className="career-item-card">
              <strong>Improvement Recommendations</strong>
              <ul className="career-list">
                {result.improvement_recommendations.map((rec, i) => (
                  <li key={i}>{rec}</li>
                ))}
              </ul>
              {result.preparation_priorities.length > 0 && (
                <Button type="button" variant="subtle" onClick={() => onNavigate?.('My Preparation')}>
                  Build Missing Skills in My Preparation
                </Button>
              )}
            </div>
          </div>

          <div className="career-disclaimer">{result.honesty_disclaimer}</div>
        </div>
      )}
    </section>
  )
}

// ==========================================
// 4. PROJECT & PORTFOLIO WORKSPACE PANEL
// ==========================================

export function ProjectWorkspacePanel({ token, notify }) {
  const [workspace, setWorkspace] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [selectedResumeByProj, setSelectedResumeByProj] = useState({})
  const [showAddForm, setShowAddForm] = useState(false)
  const [form, setForm] = useState({
    name: '',
    detail: '',
    tech_stack: '',
    github_url: '',
    live_url: '',
    status: 'Completed',
    contributions: '',
    architecture_overview: '',
    challenges: '',
    verified_metrics: '',
  })

  const loadWorkspace = useCallback(async () => {
    setLoading(true)
    try {
      const res = await getProjectWorkspace(token)
      setWorkspace(res)
    } catch (err) {
      notify?.(err.message || 'Unable to load Project Workspace.', 'error')
    } finally {
      setLoading(false)
    }
  }, [token, notify])

  useEffect(() => {
    let active = true
    getProjectWorkspace(token)
      .then((res) => {
        if (active) setWorkspace(res)
      })
      .catch((err) => {
        if (active) notify?.(err.message || 'Unable to load Project Workspace.', 'error')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, notify])

  async function handleImportMilestone(msId) {
    setBusy(true)
    try {
      await importMilestoneToProject(token, msId)
      notify?.('Development milestone imported into Portfolio Projects.')
      await loadWorkspace()
    } catch (err) {
      notify?.(err.message || 'Unable to import milestone.', 'error')
    } finally {
      setBusy(false)
    }
  }

  async function handleAddToResume(projectId) {
    const versionId =
      selectedResumeByProj[projectId] || workspace?.resume_versions?.[0]?.id
    if (!versionId) {
      notify?.('Create a Resume Builder version first before adding a project.', 'error')
      return
    }
    if (!window.confirm('Confirm adding this project to the selected Resume Builder version?')) {
      return
    }
    setBusy(true)
    try {
      await addProjectToResume(token, projectId, {
        resume_version_id: Number(versionId),
        confirm: true,
      })
      notify?.('Project confirmed and added to your Resume Builder version.')
      await loadWorkspace()
    } catch (err) {
      notify?.(err.message || 'Unable to add project to resume.', 'error')
    } finally {
      setBusy(false)
    }
  }

  async function handleCreateStructuredProject(e) {
    e.preventDefault()
    setBusy(true)
    try {
      await createProject(token, {
        name: form.name.trim(),
        detail: form.detail.trim(),
        tech_stack: form.tech_stack.split(',').map((s) => s.trim()).filter(Boolean),
        github_url: form.github_url.trim() || null,
        live_url: form.live_url.trim() || null,
        status: form.status,
        contributions: form.contributions.trim() || null,
        architecture_overview: form.architecture_overview.trim() || null,
        challenges: form.challenges.trim() || null,
        verified_metrics: form.verified_metrics.trim() || null,
      })
      setShowAddForm(false)
      setForm({
        name: '',
        detail: '',
        tech_stack: '',
        github_url: '',
        live_url: '',
        status: 'Completed',
        contributions: '',
        architecture_overview: '',
        challenges: '',
        verified_metrics: '',
      })
      notify?.('Structured project saved to portfolio.')
      await loadWorkspace()
    } catch (err) {
      notify?.(err.message || 'Unable to save project.', 'error')
    } finally {
      setBusy(false)
    }
  }

  if (loading || !workspace) {
    return (
      <section className="panel career-card">
        <p className="career-muted">Loading Project &amp; Portfolio Workspace...</p>
      </section>
    )
  }

  return (
    <section className="panel career-card">
      <div className="career-card-head">
        <div>
          <h2>Projects &amp; Development Milestone Integration</h2>
          <p>Promote completed Development &amp; Projects milestones into your portfolio, document architecture for interviews, and confirm adding projects to your resume.</p>
        </div>
        <Button type="button" icon={Plus} onClick={() => setShowAddForm((v) => !v)}>
          {showAddForm ? 'Close Form' : 'Add Structured Project'}
        </Button>
      </div>

      {showAddForm && (
        <form className="career-stack" style={{ marginBottom: 16 }} onSubmit={handleCreateStructuredProject}>
          <div className="career-form-grid">
            <div className="career-field">
              <label>Project Title</label>
              <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
            </div>
            <div className="career-field">
              <label>Status</label>
              <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option value="Planned">Planned</option>
                <option value="In Progress">In Progress</option>
                <option value="Completed">Completed</option>
                <option value="Deployed">Deployed</option>
              </select>
            </div>
            <div className="career-field full">
              <label>Description</label>
              <textarea value={form.detail} onChange={(e) => setForm({ ...form, detail: e.target.value })} required />
            </div>
            <div className="career-field">
              <label>Technology Stack (comma-separated)</label>
              <input value={form.tech_stack} onChange={(e) => setForm({ ...form, tech_stack: e.target.value })} placeholder="React, FastAPI, PostgreSQL" />
            </div>
            <div className="career-field">
              <label>Verified Metrics (only real measured results)</label>
              <input value={form.verified_metrics} onChange={(e) => setForm({ ...form, verified_metrics: e.target.value })} placeholder="e.g., 75 automated integration tests passing" />
            </div>
            <div className="career-field">
              <label>GitHub Repository URL</label>
              <input type="url" value={form.github_url} onChange={(e) => setForm({ ...form, github_url: e.target.value })} placeholder="https://github.com/..." />
            </div>
            <div className="career-field">
              <label>Live Deployment URL (optional)</label>
              <input type="url" value={form.live_url} onChange={(e) => setForm({ ...form, live_url: e.target.value })} placeholder="https://..." />
            </div>
            <div className="career-field full">
              <label>Architecture Overview (for interviews)</label>
              <textarea value={form.architecture_overview} onChange={(e) => setForm({ ...form, architecture_overview: e.target.value })} placeholder="Client -> FastAPI service layer -> PostgreSQL with Alembic migrations..." />
            </div>
            <div className="career-field full">
              <label>Individual Contributions &amp; Technical Challenges</label>
              <textarea value={form.challenges} onChange={(e) => setForm({ ...form, challenges: e.target.value })} placeholder="Key bug or scaling trade-off you solved..." />
            </div>
          </div>
          <div className="career-actions">
            <Button type="submit" disabled={busy}>{busy ? 'Saving...' : 'Save Structured Project'}</Button>
          </div>
        </form>
      )}

      {workspace.unimported_milestones.length > 0 && (
        <div className="career-item-card" style={{ marginBottom: 14, background: '#faf9ff' }}>
          <strong>Development Milestones Ready to Import ({workspace.unimported_milestones.length})</strong>
          <div className="career-stack">
            {workspace.unimported_milestones.map((m) => (
              <div key={m.id} className="career-actions" style={{ justifyContent: 'space-between' }}>
                <span>
                  <strong>{m.project_name}</strong> — {m.milestone_title} ({m.completed ? 'Completed' : 'In Progress'})
                </span>
                <Button type="button" variant="secondary" icon={FolderGit2} disabled={busy} onClick={() => handleImportMilestone(m.id)}>
                  Import to Portfolio
                </Button>
              </div>
            ))}
          </div>
        </div>
      )}

      {workspace.projects.length === 0 ? (
        <p className="career-muted">No structured projects yet. Add one above or import a completed Development milestone.</p>
      ) : (
        <div className="career-grid-2">
          {workspace.projects.map((p) => (
            <div key={p.id} className="career-item-card">
              <div className="career-actions" style={{ justifyContent: 'space-between' }}>
                <strong>{p.name}</strong>
                <div className="career-chip-row">
                  <span className={`career-badge ${p.status === 'Completed' || p.status === 'Deployed' ? 'green' : ''}`}>
                    {p.status}
                  </span>
                  {p.included_in_resume && <span className="career-badge green">In Resume</span>}
                </div>
              </div>
              <p className="career-muted">{p.detail}</p>
              {p.tech_stack?.length > 0 && (
                <div className="career-chip-row">
                  {p.tech_stack.map((t) => <span key={t} className="career-badge">{t}</span>)}
                </div>
              )}
              {p.architecture_overview && <small><strong>Architecture:</strong> {p.architecture_overview}</small>}
              {p.verified_metrics && <small><strong>Verified Metrics:</strong> {p.verified_metrics}</small>}
              <div className="career-disclaimer">
                <strong>Interview &amp; Docs Tip:</strong> {p.documentation_guidance?.[0]}
              </div>
              <div className="career-actions">
                {p.github_url && (
                  <a href={p.github_url} target="_blank" rel="noopener noreferrer" className="career-badge">
                    GitHub <ExternalLink size={11} />
                  </a>
                )}
                {p.live_url && (
                  <a href={p.live_url} target="_blank" rel="noopener noreferrer" className="career-badge green">
                    Live Demo <ExternalLink size={11} />
                  </a>
                )}
                {workspace.resume_versions.length > 0 && (
                  <>
                    <select
                      style={{ padding: '5px 8px', borderRadius: 6, border: '1px solid #dfe3f0', fontSize: 12 }}
                      value={selectedResumeByProj[p.id] || workspace.resume_versions[0].id}
                      onChange={(e) =>
                        setSelectedResumeByProj((prev) => ({ ...prev, [p.id]: e.target.value }))
                      }
                    >
                      {workspace.resume_versions.map((rv) => (
                        <option key={rv.id} value={rv.id}>{rv.version_name}</option>
                      ))}
                    </select>
                    <Button type="button" variant="secondary" icon={FileText} disabled={busy} onClick={() => handleAddToResume(p.id)}>
                      Add to Resume
                    </Button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}

// ==========================================
// 5. INDIVIDUAL INTERVIEW PRACTICE STUDIO PANEL
// ==========================================

export function InterviewStudioPanel({ token, notify }) {
  const [studio, setStudio] = useState(null)
  const [category, setCategory] = useState('All')
  const [selectedKey, setSelectedKey] = useState('')
  const [writtenAnswer, setWrittenAnswer] = useState('')
  const [confidence, setConfidence] = useState(3)
  const [notes, setNotes] = useState('')
  const [needsReattempt, setNeedsReattempt] = useState(false)
  const [lastResult, setLastResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [showRef, setShowRef] = useState(false)

  const loadStudio = useCallback(async (cat = category) => {
    setLoading(true)
    try {
      const res = await getInterviewStudio(token, cat)
      setStudio(res)
      if (res.questions?.length) {
        setSelectedKey((prev) =>
          res.questions.some((q) => q.key === prev) ? prev : res.questions[0].key
        )
      }
    } catch (err) {
      notify?.(err.message || 'Unable to load Interview Studio.', 'error')
    } finally {
      setLoading(false)
    }
  }, [token, category, notify])

  useEffect(() => {
    let active = true
    getInterviewStudio(token, category)
      .then((res) => {
        if (!active) return
        setStudio(res)
        if (res.questions?.length) {
          setSelectedKey((prev) =>
            res.questions.some((q) => q.key === prev) ? prev : res.questions[0].key
          )
        }
      })
      .catch((err) => {
        if (active) notify?.(err.message || 'Unable to load Interview Studio.', 'error')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, category, notify])

  async function handleSubmitPractice(e) {
    e.preventDefault()
    if (!selectedKey || writtenAnswer.trim().length < 10) {
      notify?.('Write a thorough answer (at least 10 characters) before recording.', 'error')
      return
    }
    setSubmitting(true)
    try {
      const res = await submitInterviewPracticeAttempt(token, {
        question_key: selectedKey,
        written_answer: writtenAnswer,
        confidence_level: Number(confidence),
        improvement_notes: notes.trim() || null,
        needs_reattempt: needsReattempt,
      })
      setLastResult(res)
      setShowRef(true)
      notify?.(`Attempt #${res.attempt_number} recorded (${res.score}/100).`)
      await loadStudio(category)
    } catch (err) {
      notify?.(err.message || 'Unable to record attempt.', 'error')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading && !studio) {
    return (
      <section className="panel career-card">
        <p className="career-muted">Loading Interview Preparation Studio...</p>
      </section>
    )
  }

  const activeQuestion = studio?.questions?.find((q) => q.key === selectedKey) || studio?.questions?.[0]

  return (
    <div className="career-stack">
      <div className="career-disclaimer">
        <ShieldCheck size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
        {studio?.honesty_disclaimer} · Communication Skills track sessions logged: <strong>{studio?.communication_sessions_count ?? 0}</strong>.
      </div>

      {/* Category Filter Pills */}
      <div className="career-chip-row">
        {(studio?.categories || []).map((cat) => (
          <button
            key={cat}
            type="button"
            className={`rb-version-pill ${category === cat ? 'active' : ''}`}
            onClick={() => {
              setCategory(cat)
              setLastResult(null)
              setShowRef(false)
            }}
          >
            {cat}
          </button>
        ))}
      </div>

      {/* Weak Reattempt Queue */}
      {(studio?.weak_reattempt_queue || []).length > 0 && (
        <section className="panel career-card" style={{ background: '#fffcf5' }}>
          <div className="career-card-head">
            <div>
              <h3>Weak Questions Queued for Reattempt ({studio.weak_reattempt_queue.length})</h3>
              <p>Click any question to reattempt and track score improvement across attempts.</p>
            </div>
          </div>
          <div className="career-chip-row">
            {studio.weak_reattempt_queue.map((item) => (
              <button
                key={item.question_key}
                type="button"
                className="career-badge amber"
                style={{ cursor: 'pointer' }}
                onClick={() => {
                  setCategory('All')
                  setSelectedKey(item.question_key)
                  setWrittenAnswer('')
                  setLastResult(null)
                  setShowRef(false)
                }}
              >
                Reattempt: {item.category} ({item.last_score ?? '—'}/100 · Conf {item.confidence_level}/5)
              </button>
            ))}
          </div>
        </section>
      )}

      <div className="studio-layout">
        <section className="panel career-card">
          <strong style={{ display: 'block', marginBottom: 8 }}>
            Curated Questions ({studio?.questions?.length || 0})
          </strong>
          <div className="studio-q-list">
            {(studio?.questions || []).map((q) => (
              <button
                key={q.key}
                type="button"
                className={`studio-q-item ${selectedKey === q.key ? 'active' : ''}`}
                onClick={() => {
                  setSelectedKey(q.key)
                  setLastResult(null)
                  setShowRef(false)
                }}
              >
                <div className="career-chip-row">
                  <span className="career-badge">{q.category}</span>
                  <span className="career-badge">{q.difficulty}</span>
                  {q.attempts_count > 0 && (
                    <span className={`career-badge ${q.needs_reattempt ? 'amber' : 'green'}`}>
                      {q.last_score}/100 (#{q.attempts_count})
                    </span>
                  )}
                </div>
                <strong>{q.question}</strong>
              </button>
            ))}
          </div>
        </section>

        <section className="panel career-card">
          {activeQuestion ? (
            <div className="career-stack">
              <div className="career-chip-row">
                <span className="career-badge">{activeQuestion.category}</span>
                <span className="career-badge">{activeQuestion.difficulty}</span>
                <span className="career-badge">Attempts: {activeQuestion.attempts_count}</span>
              </div>
              <h3 style={{ margin: 0 }}>{activeQuestion.question}</h3>

              <form className="career-stack" onSubmit={handleSubmitPractice}>
                <div className="career-field">
                  <label>Your Written Answer</label>
                  <textarea
                    rows={5}
                    placeholder="Write a structured explanation covering core concepts, trade-offs, and a concrete example..."
                    value={writtenAnswer}
                    onChange={(e) => setWrittenAnswer(e.target.value)}
                    required
                  />
                </div>
                <div className="career-form-grid">
                  <div className="career-field">
                    <label>Self-Assessed Confidence (1 = Low, 5 = High): {confidence}/5</label>
                    <input
                      type="range"
                      min="1"
                      max="5"
                      value={confidence}
                      onChange={(e) => setConfidence(Number(e.target.value))}
                    />
                  </div>
                  <div className="career-field">
                    <label>Personal Improvement Notes</label>
                    <input
                      placeholder="e.g., Mention time complexity & edge cases next time"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                    />
                  </div>
                </div>
                <label className="career-consent-box">
                  <input
                    type="checkbox"
                    checked={needsReattempt}
                    onChange={(e) => setNeedsReattempt(e.target.checked)}
                  />
                  <span>Flag this question for intentional reattempt in my weak-question queue</span>
                </label>
                <div className="career-actions">
                  <Button type="submit" disabled={submitting}>
                    {submitting ? 'Evaluating...' : 'Record & Evaluate Answer'}
                  </Button>
                  <Button type="button" variant="secondary" onClick={() => setShowRef((v) => !v)}>
                    {showRef ? 'Hide Reference Answer' : 'View Reference Explanation'}
                  </Button>
                </div>
              </form>

              {lastResult && (
                <div className="career-item-card" style={{ background: '#f8f7ff' }}>
                  <strong>Attempt #{lastResult.attempt_number} Score: {lastResult.score}/100</strong>
                  <p className="career-muted">{lastResult.feedback}</p>
                  <div className="career-chip-row">
                    {lastResult.matched_concepts.map((c) => (
                      <span key={c} className="career-badge green">✓ {c}</span>
                    ))}
                    {lastResult.missed_concepts.map((c) => (
                      <span key={c} className="career-badge amber">Missed: {c}</span>
                    ))}
                  </div>
                </div>
              )}

              {showRef && (
                <div className="career-item-card">
                  <strong>Reference Explanation</strong>
                  <p className="career-muted" style={{ color: '#2b2f45' }}>{activeQuestion.reference_answer}</p>
                </div>
              )}
            </div>
          ) : (
            <p className="career-muted">Select a question to begin written interview practice.</p>
          )}
        </section>
      </div>
    </div>
  )
}

// ==========================================
// 6. COMPANY-SPECIFIC PREPARATION PANEL
// ==========================================

export function CompanyPrepPanel({ token, notify, onNavigate }) {
  const [plans, setPlans] = useState([])
  const [apps, setApps] = useState([])
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({
    company_name: '',
    role_title: '',
    application_id: '',
    target_date: '',
    job_description: '',
  })

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [planList, appList] = await Promise.all([
        getCompanyPrepPlans(token),
        getApplications(token).catch(() => []),
      ])
      setPlans(planList || [])
      setApps(appList || [])
    } catch (err) {
      notify?.(err.message || 'Unable to load Company Prep Plans.', 'error')
    } finally {
      setLoading(false)
    }
  }, [token, notify])

  useEffect(() => {
    let active = true
    Promise.all([
      getCompanyPrepPlans(token),
      getApplications(token).catch(() => []),
    ])
      .then(([planList, appList]) => {
        if (!active) return
        setPlans(planList || [])
        setApps(appList || [])
      })
      .catch((err) => {
        if (active) notify?.(err.message || 'Unable to load Company Prep Plans.', 'error')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, notify])

  function handleSelectApp(appId) {
    setForm((prev) => {
      const found = apps.find((a) => String(a.id) === String(appId))
      if (!found) return { ...prev, application_id: '' }
      return {
        ...prev,
        application_id: String(found.id),
        company_name: found.company_name,
        role_title: found.job_role,
        target_date: found.deadline || prev.target_date,
        job_description: found.job_description || prev.job_description,
      }
    })
  }

  async function handleCreatePlan(e) {
    e.preventDefault()
    if (!form.company_name.trim() || !form.role_title.trim()) {
      notify?.('Company name and role title are required.', 'error')
      return
    }
    setCreating(true)
    try {
      await createCompanyPrepPlan(token, {
        company_name: form.company_name.trim(),
        role_title: form.role_title.trim(),
        application_id: form.application_id ? Number(form.application_id) : null,
        target_date: form.target_date || null,
        job_description: form.job_description.trim() || null,
      })
      setForm({ company_name: '', role_title: '', application_id: '', target_date: '', job_description: '' })
      notify?.('Company preparation plan created.')
      await loadData()
    } catch (err) {
      notify?.(err.message || 'Unable to create company prep plan.', 'error')
    } finally {
      setCreating(false)
    }
  }

  async function handleDeletePlan(planId) {
    if (!window.confirm('Delete this company preparation plan?')) return
    try {
      await deleteCompanyPrepPlan(token, planId)
      setPlans((prev) => prev.filter((p) => p.id !== planId))
      notify?.('Company preparation plan deleted.')
    } catch (err) {
      notify?.(err.message || 'Unable to delete plan.', 'error')
    }
  }

  return (
    <div className="career-stack">
      <section className="panel career-card">
        <div className="career-card-head">
          <div>
            <h2>Company-Specific Preparation Planner</h2>
            <p>Generate a targeted study plan from an actual job description, your tracked skills, verified curriculum resources, and available study time.</p>
          </div>
          <span className="career-badge">Verified Curriculum · Zero Fabricated Rounds</span>
        </div>

        <form className="career-stack" onSubmit={handleCreatePlan}>
          <div className="career-form-grid">
            <div className="career-field">
              <label>Link Tracked Application (optional)</label>
              <select value={form.application_id} onChange={(e) => handleSelectApp(e.target.value)}>
                <option value="">Custom target company</option>
                {apps.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.company_name} — {a.job_role} ({a.status})
                  </option>
                ))}
              </select>
            </div>
            <div className="career-field">
              <label>Target Assessment / Interview Date</label>
              <input type="date" value={form.target_date} onChange={(e) => setForm({ ...form, target_date: e.target.value })} />
            </div>
            <div className="career-field">
              <label>Company Name</label>
              <input value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} required placeholder="e.g., Razorpay, Atlassian" />
            </div>
            <div className="career-field">
              <label>Target Role</label>
              <input value={form.role_title} onChange={(e) => setForm({ ...form, role_title: e.target.value })} required placeholder="e.g., Software Engineer Intern" />
            </div>
            <div className="career-field full">
              <label>Official Job Description (recommended)</label>
              <textarea
                rows={3}
                placeholder="Paste the real job description to extract exact required skills and align DSA/Core CS topics..."
                value={form.job_description}
                onChange={(e) => setForm({ ...form, job_description: e.target.value })}
              />
            </div>
          </div>
          <div className="career-actions">
            <Button type="submit" icon={Building2} disabled={creating}>
              {creating ? 'Generating Plan...' : 'Generate Preparation Plan'}
            </Button>
          </div>
        </form>
      </section>

      {loading ? (
        <section className="panel career-card">
          <p className="career-muted">Loading saved preparation plans...</p>
        </section>
      ) : plans.length === 0 ? (
        <section className="panel career-card">
          <p className="career-muted">No company preparation plans created yet. Pick a tracked application or target role above.</p>
        </section>
      ) : (
        <div className="career-stack">
          {plans.map((plan) => {
            const pj = plan.plan_json || {}
            return (
              <section key={plan.id} className="panel career-card">
                <div className="career-card-head">
                  <div>
                    <h3>{plan.company_name} — {plan.role_title}</h3>
                    <p>
                      {pj.source_classification} · {pj.days_until_target} day(s) window · ~{pj.estimated_total_hours} hrs ({pj.daily_study_minutes} min/day)
                    </p>
                  </div>
                  <Button type="button" variant="subtle" icon={Trash2} onClick={() => handleDeletePlan(plan.id)}>
                    Delete
                  </Button>
                </div>

                <div className="career-grid-2">
                  <div className="career-item-card">
                    <strong>Skill Alignment</strong>
                    <div className="career-chip-row">
                      {(pj.matched_skills || []).map((s) => <span key={s} className="career-badge green">✓ {s}</span>)}
                      {(pj.missing_skills || []).map((s) => <span key={s} className="career-badge red">Focus: {s}</span>)}
                    </div>
                  </div>
                  <div className="career-item-card">
                    <strong>Interview Focus</strong>
                    <ul className="career-list">
                      {(pj.interview_focus || []).map((f, i) => <li key={i}>{f}</li>)}
                    </ul>
                  </div>
                </div>

                <div className="career-grid-2" style={{ marginTop: 12 }}>
                  <div className="career-item-card">
                    <strong>Verified DSA &amp; Core CS Resources</strong>
                    <ul className="career-list">
                      {[...(pj.recommended_dsa_topics || []), ...(pj.recommended_core_cs || [])].map((t) => (
                        <li key={t.slug}>
                          <strong>{t.title}:</strong>{' '}
                          {t.resource_url ? (
                            <a href={t.resource_url} target="_blank" rel="noopener noreferrer">
                              {t.resource_title} <ExternalLink size={11} />
                            </a>
                          ) : (
                            t.resource_title
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div className="career-item-card">
                    <strong>Projects to Highlight</strong>
                    {(pj.projects_to_highlight || []).length ? (
                      <ul className="career-list">
                        {pj.projects_to_highlight.map((pr) => (
                          <li key={pr.id}>
                            <strong>{pr.name}:</strong> {pr.talking_point}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="career-muted">Document projects in My Profile → Projects &amp; Portfolio to link talking points here.</p>
                    )}
                    <Button type="button" variant="subtle" onClick={() => onNavigate?.('Interview Preparation')}>
                      Rehearse in Interview Studio
                    </Button>
                  </div>
                </div>

                <div className="career-disclaimer" style={{ marginTop: 12 }}>
                  {pj.honesty_disclaimer}
                </div>
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
