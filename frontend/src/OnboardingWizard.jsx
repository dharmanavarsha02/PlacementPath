import { useEffect, useState } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Briefcase,
  Check,
  Clock,
  Code2,
  GraduationCap,
  Link2,
  Sparkles,
  X,
} from 'lucide-react'

import { Button } from './components.jsx'
import {
  completeOnboarding,
  getOnboardingProfile,
  saveOnboardingProfile,
} from './services/api.js'
import './OnboardingWizard.css'

const STEPS = [
  { id: 1, title: 'Academic Profile', short: 'Academics', icon: GraduationCap },
  { id: 2, title: 'Career Goals', short: 'Goals', icon: Briefcase },
  { id: 3, title: 'Current Skills', short: 'Skills', icon: Code2 },
  { id: 4, title: 'External Profiles', short: 'Profiles', icon: Link2 },
  { id: 5, title: 'Study Schedule', short: 'Schedule', icon: Clock },
]

const LANGUAGE_OPTIONS = [
  'Java',
  'Python',
  'C++',
  'JavaScript',
  'TypeScript',
  'C',
  'Go',
  'SQL',
]

const INDUSTRY_OPTIONS = [
  'Product SaaS',
  'FinTech',
  'Cloud & DevTools',
  'AI / Data',
  'E-Commerce',
  'Enterprise IT',
  'Startups',
]

const ACADEMIC_YEARS = [
  '1st Year',
  '2nd Year',
  '3rd Year',
  '4th Year / Final Year',
  'Graduate',
]

const SKILL_LEVELS = ['Beginner', 'Intermediate', 'Advanced']

const OPPORTUNITY_OPTIONS = [
  { value: 'Internship', label: 'Internship' },
  { value: 'Full-Time', label: 'Full-Time Role' },
  { value: 'Both', label: 'Both Internships & Full-Time' },
]

const STUDY_DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

const STUDY_PRESETS = [
  { minutes: 45, label: '45 min', note: 'Light daily habit' },
  { minutes: 90, label: '90 min', note: 'Balanced placement prep' },
  { minutes: 120, label: '2 hrs', note: 'Focused daily sprint' },
  { minutes: 180, label: '3 hrs', note: 'Intensive placement mode' },
]

const PRIORITY_SUBJECTS = [
  'DSA & Problem Solving',
  'System & Web Development',
  'DBMS & SQL',
  'Operating Systems',
  'Computer Networks',
  'OOP Design',
  'Quantitative Aptitude',
  'Interview Communication',
]

function buildInitialForm(profile) {
  return {
    name: profile.name || '',
    college: profile.college || '',
    degree: profile.degree || 'B.Tech',
    branch: profile.branch || 'Computer Science',
    graduation_year: profile.graduation_year ? String(profile.graduation_year) : '2027',
    current_academic_year: profile.current_academic_year || '3rd Year',
    cgpa: profile.cgpa != null ? String(profile.cgpa) : '',

    target_role: profile.target_role || 'Software Engineer',
    target_placement_date: profile.target_placement_date || '',
    preferred_industries: profile.preferred_industries || [],
    expected_salary_range: profile.expected_salary_range || '',
    opportunity_preference: profile.opportunity_preference || 'Both',

    skill_assessment: {
      programming_languages: profile.skill_assessment?.programming_languages || [],
      dsa_level: profile.skill_assessment?.dsa_level || 'Beginner',
      development_level: profile.skill_assessment?.development_level || 'Beginner',
      ai_tech_level: profile.skill_assessment?.ai_tech_level || 'Beginner',
      aptitude_level: profile.skill_assessment?.aptitude_level || 'Beginner',
      communication_level: profile.skill_assessment?.communication_level || 'Intermediate',
    },

    external_profiles: {
      leetcode_username: profile.external_profiles?.leetcode_username || '',
      hackerrank_username: profile.external_profiles?.hackerrank_username || '',
      geeksforgeeks_username: profile.external_profiles?.geeksforgeeks_username || '',
      github_url: profile.external_profiles?.github_url || '',
      linkedin_url: profile.external_profiles?.linkedin_url || '',
    },

    daily_study_minutes: profile.daily_study_minutes || 90,
    preferred_study_days:
      profile.preferred_study_days?.length > 0
        ? profile.preferred_study_days
        : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'],
    enabled_tracks:
      profile.enabled_tracks?.length > 0
        ? profile.enabled_tracks
        : ['dsa', 'aptitude', 'development', 'ai_tech', 'core_cs', 'communication'],
    priority_subjects: profile.priority_subjects || [],
    existing_prep_notes: profile.existing_prep_notes || '',
  }
}

export function OnboardingWizard({
  token,
  notify,
  onClose,
  onCompleted,
  canDismiss = true,
}) {
  const [step, setStep] = useState(1)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [meta, setMeta] = useState({
    available_tracks: [],
    available_roles: [],
    has_existing_data: false,
    onboarding_completed: false,
  })
  const [form, setForm] = useState(null)

  useEffect(() => {
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const profile = await getOnboardingProfile(token)
        if (!active) return
        setMeta({
          available_tracks: profile.available_tracks || [],
          available_roles: profile.available_roles || [],
          has_existing_data: Boolean(profile.has_existing_data),
          onboarding_completed: Boolean(profile.onboarding_completed),
        })
        setForm(buildInitialForm(profile))
        setStep(profile.onboarding_completed ? 1 : Math.min(5, Math.max(1, profile.onboarding_step || 1)))
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to load onboarding setup.')
        }
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => {
      active = false
    }
  }, [token])

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }))
  }

  function updateSkillField(field, value) {
    setForm((prev) => ({
      ...prev,
      skill_assessment: { ...prev.skill_assessment, [field]: value },
    }))
  }

  function updateExternalField(field, value) {
    setForm((prev) => ({
      ...prev,
      external_profiles: { ...prev.external_profiles, [field]: value },
    }))
  }

  function toggleArrayItem(list, item) {
    return list.includes(item) ? list.filter((entry) => entry !== item) : [...list, item]
  }

  function buildPayload(nextStep = step) {
    const parsedYear = form.graduation_year ? Number(form.graduation_year) : null
    const parsedCgpa = form.cgpa !== '' ? Number(form.cgpa) : null

    return {
      name: form.name.trim() || undefined,
      college: form.college.trim() || null,
      degree: form.degree.trim() || null,
      branch: form.branch.trim() || null,
      graduation_year: Number.isInteger(parsedYear) ? parsedYear : null,
      current_academic_year: form.current_academic_year || null,
      cgpa: parsedCgpa !== null && !Number.isNaN(parsedCgpa) ? parsedCgpa : null,

      target_role: form.target_role.trim() || null,
      target_placement_date: form.target_placement_date || null,
      preferred_industries: form.preferred_industries,
      expected_salary_range: form.expected_salary_range.trim() || null,
      opportunity_preference: form.opportunity_preference,

      skill_assessment: form.skill_assessment,
      external_profiles: {
        leetcode_username: form.external_profiles.leetcode_username.trim() || null,
        hackerrank_username: form.external_profiles.hackerrank_username.trim() || null,
        geeksforgeeks_username: form.external_profiles.geeksforgeeks_username.trim() || null,
        github_url: form.external_profiles.github_url.trim() || null,
        linkedin_url: form.external_profiles.linkedin_url.trim() || null,
      },

      daily_study_minutes: Number(form.daily_study_minutes) || 90,
      preferred_study_days: form.preferred_study_days,
      enabled_tracks: form.enabled_tracks.length > 0 ? form.enabled_tracks : ['dsa'],
      priority_subjects: form.priority_subjects,
      existing_prep_notes: form.existing_prep_notes.trim() || null,
      onboarding_step: nextStep,
    }
  }

  function validateStep(currentStep) {
    if (currentStep === 1) {
      if (!form.name.trim()) {
        setError('Please enter your full name to continue.')
        return false
      }
      if (form.cgpa !== '') {
        const val = Number(form.cgpa)
        if (Number.isNaN(val) || val < 0 || val > 10) {
          setError('CGPA must be between 0.0 and 10.0.')
          return false
        }
      }
    }
    if (currentStep === 2 && !form.target_role.trim()) {
      setError('Please select your target job role.')
      return false
    }
    if (currentStep === 5) {
      const mins = Number(form.daily_study_minutes)
      if (!Number.isInteger(mins) || mins < 15 || mins > 480) {
        setError('Daily study time must be between 15 and 480 minutes.')
        return false
      }
      if (form.enabled_tracks.length === 0) {
        setError('Select at least one learning track for your daily plan.')
        return false
      }
    }
    setError('')
    return true
  }

  async function handleNext({ skipExternal = false } = {}) {
    if (!validateStep(step)) return
    setSaving(true)
    setError('')
    try {
      const nextStep = Math.min(5, step + 1)
      const payload = buildPayload(nextStep)
      if (skipExternal) {
        delete payload.external_profiles
      }
      await saveOnboardingProfile(token, payload)
      setStep(nextStep)
    } catch (err) {
      setError(err.message || 'Unable to save this step.')
    } finally {
      setSaving(false)
    }
  }

  async function handleComplete() {
    if (!validateStep(5)) return
    setSaving(true)
    setError('')
    try {
      const payload = buildPayload(5)
      const result = await completeOnboarding(token, payload)
      notify?.(result.message || 'Personalised preparation plan generated!')
      onCompleted?.(result, payload)
    } catch (err) {
      setError(err.message || 'Unable to complete onboarding setup.')
    } finally {
      setSaving(false)
    }
  }

  const roleOptions = Array.from(
    new Set([
      ...(meta.available_roles.length > 0
        ? meta.available_roles
        : [
            'Software Engineer',
            'Full Stack Developer',
            'Backend Developer',
            'Frontend Developer',
            'Data Analyst',
            'AI Engineer',
          ]),
      ...(form?.target_role ? [form.target_role] : []),
    ])
  )

  return (
    <div className="onboarding-overlay" role="dialog" aria-modal="true" aria-labelledby="onboarding-title">
      <div className="onboarding-modal">
        <header className="onboarding-header">
          <div className="onboarding-brand">
            <span className="onboarding-badge">
              <Sparkles size={14} />
              Personalised Setup
            </span>
            <h2 id="onboarding-title">
              {meta.onboarding_completed
                ? 'Update Your Placement Preparation Plan'
                : 'Personalise Your PlacementPath Roadmap'}
            </h2>
            <p>
              {meta.has_existing_data
                ? 'Your existing DSA problems, skills, resumes, and applications will stay completely intact.'
                : 'Answer 5 quick steps so your daily plan matches your target role, skill level, and study schedule.'}
            </p>
          </div>
          {canDismiss && onClose && (
            <button
              type="button"
              className="icon-button onboarding-close"
              aria-label="Close setup wizard"
              onClick={onClose}
            >
              <X size={18} />
            </button>
          )}
        </header>

        <nav className="onboarding-stepper" aria-label="Setup steps">
          {STEPS.map((item) => {
            const Icon = item.icon
            const isActive = step === item.id
            const isDone = step > item.id
            return (
              <button
                key={item.id}
                type="button"
                className={`stepper-item ${isActive ? 'active' : ''} ${isDone ? 'done' : ''}`}
                disabled={loading || saving}
                onClick={() => {
                  if (item.id < step || validateStep(step)) {
                    setError('')
                    setStep(item.id)
                  }
                }}
              >
                <span className="stepper-dot">
                  {isDone ? <Check size={12} /> : <Icon size={12} />}
                </span>
                <span className="stepper-label">
                  <small>Step {item.id}</small>
                  <strong>{item.short}</strong>
                </span>
              </button>
            )
          })}
        </nav>

        <div className="onboarding-body">
          {loading || !form ? (
            <div className="onboarding-loading">Loading your profile details...</div>
          ) : (
            <>
              {step === 1 && (
                <section className="onboarding-step">
                  <div className="step-intro">
                    <h3>Step 1 — Academic Profile</h3>
                    <p>Basic details about your degree and timeline. College name is stored only on your personal profile.</p>
                  </div>
                  <div className="onboarding-grid">
                    <label className="form-field">
                      <span>Full Name *</span>
                      <input
                        value={form.name}
                        maxLength={150}
                        placeholder="e.g. Varsha Dharmana"
                        onChange={(e) => updateField('name', e.target.value)}
                      />
                    </label>
                    <label className="form-field">
                      <span>College / University</span>
                      <input
                        value={form.college}
                        maxLength={255}
                        placeholder="e.g. NIT / State Engineering College"
                        onChange={(e) => updateField('college', e.target.value)}
                      />
                    </label>
                    <label className="form-field">
                      <span>Degree</span>
                      <input
                        value={form.degree}
                        maxLength={100}
                        placeholder="e.g. B.Tech, B.E., MCA"
                        onChange={(e) => updateField('degree', e.target.value)}
                      />
                    </label>
                    <label className="form-field">
                      <span>Branch / Major</span>
                      <input
                        value={form.branch}
                        maxLength={150}
                        placeholder="e.g. Computer Science & Engineering"
                        onChange={(e) => updateField('branch', e.target.value)}
                      />
                    </label>
                    <label className="form-field">
                      <span>Current Academic Year</span>
                      <select
                        value={form.current_academic_year}
                        onChange={(e) => updateField('current_academic_year', e.target.value)}
                      >
                        {ACADEMIC_YEARS.map((yr) => (
                          <option key={yr} value={yr}>{yr}</option>
                        ))}
                      </select>
                    </label>
                    <label className="form-field">
                      <span>Graduation Year</span>
                      <select
                        value={form.graduation_year}
                        onChange={(e) => updateField('graduation_year', e.target.value)}
                      >
                        {['2025', '2026', '2027', '2028', '2029', '2030'].map((yr) => (
                          <option key={yr} value={yr}>{yr}</option>
                        ))}
                      </select>
                    </label>
                    <label className="form-field">
                      <span>CGPA (optional, out of 10)</span>
                      <input
                        type="number"
                        step="0.01"
                        min="0"
                        max="10"
                        placeholder="e.g. 8.4"
                        value={form.cgpa}
                        onChange={(e) => updateField('cgpa', e.target.value)}
                      />
                    </label>
                  </div>
                </section>
              )}

              {step === 2 && (
                <section className="onboarding-step">
                  <div className="step-intro">
                    <h3>Step 2 — Career Goals</h3>
                    <p>Tell PlacementPath what role you are targeting and when your placement season begins.</p>
                  </div>
                  <div className="onboarding-grid">
                    <label className="form-field">
                      <span>Target Job Role *</span>
                      <select
                        value={form.target_role}
                        onChange={(e) => updateField('target_role', e.target.value)}
                      >
                        {roleOptions.map((role) => (
                          <option key={role} value={role}>{role}</option>
                        ))}
                      </select>
                    </label>
                    <label className="form-field">
                      <span>Target Placement Date</span>
                      <input
                        type="date"
                        value={form.target_placement_date}
                        onChange={(e) => updateField('target_placement_date', e.target.value)}
                      />
                    </label>
                    <label className="form-field">
                      <span>Expected Salary Range (optional)</span>
                      <input
                        value={form.expected_salary_range}
                        maxLength={80}
                        placeholder="e.g. 8–15 LPA"
                        onChange={(e) => updateField('expected_salary_range', e.target.value)}
                      />
                    </label>
                    <div className="form-field">
                      <span>Opportunity Preference</span>
                      <div className="pill-group">
                        {OPPORTUNITY_OPTIONS.map((opt) => (
                          <button
                            key={opt.value}
                            type="button"
                            className={`choice-pill ${form.opportunity_preference === opt.value ? 'selected' : ''}`}
                            onClick={() => updateField('opportunity_preference', opt.value)}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                  <div className="form-field" style={{ marginTop: 14 }}>
                    <span>Preferred Industries (optional)</span>
                    <div className="pill-group">
                      {INDUSTRY_OPTIONS.map((ind) => (
                        <button
                          key={ind}
                          type="button"
                          className={`choice-pill ${form.preferred_industries.includes(ind) ? 'selected' : ''}`}
                          onClick={() =>
                            updateField('preferred_industries', toggleArrayItem(form.preferred_industries, ind))
                          }
                        >
                          {ind}
                        </button>
                      ))}
                    </div>
                  </div>
                </section>
              )}

              {step === 3 && (
                <section className="onboarding-step">
                  <div className="step-intro">
                    <h3>Step 3 — Current Skills & Comfort Levels</h3>
                    <p>This helps adapt your DSA difficulty and daily focus so you never waste time starting from zero unnecessarily.</p>
                  </div>

                  <div className="form-field">
                    <span>Programming Languages You Use</span>
                    <div className="pill-group">
                      {LANGUAGE_OPTIONS.map((lang) => (
                        <button
                          key={lang}
                          type="button"
                          className={`choice-pill ${form.skill_assessment.programming_languages.includes(lang) ? 'selected' : ''}`}
                          onClick={() =>
                            updateSkillField(
                              'programming_languages',
                              toggleArrayItem(form.skill_assessment.programming_languages, lang)
                            )
                          }
                        >
                          {lang}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="skill-level-grid">
                    {[
                      { key: 'dsa_level', label: 'DSA & Problem Solving' },
                      { key: 'development_level', label: 'Development & Projects' },
                      { key: 'ai_tech_level', label: 'AI & Technical Skills' },
                      { key: 'aptitude_level', label: 'Quantitative Aptitude' },
                      { key: 'communication_level', label: 'Communication & Interviews' },
                    ].map(({ key, label }) => (
                      <div key={key} className="skill-level-row">
                        <span>{label}</span>
                        <div className="level-segment">
                          {SKILL_LEVELS.map((lvl) => (
                            <button
                              key={lvl}
                              type="button"
                              className={form.skill_assessment[key] === lvl ? 'selected' : ''}
                              onClick={() => updateSkillField(key, lvl)}
                            >
                              {lvl}
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {step === 4 && (
                <section className="onboarding-step">
                  <div className="step-intro">
                    <h3>Step 4 — External Profiles (Optional)</h3>
                    <p>
                      Link public usernames or profile URLs if you already practice on these platforms.
                      PlacementPath never asks for your passwords, and you can skip this step anytime.
                    </p>
                  </div>
                  <div className="onboarding-grid">
                    <label className="form-field">
                      <span>LeetCode Username</span>
                      <input
                        value={form.external_profiles.leetcode_username}
                        placeholder="e.g. your_leetcode_handle"
                        onChange={(e) => updateExternalField('leetcode_username', e.target.value)}
                      />
                    </label>
                    <label className="form-field">
                      <span>HackerRank Username</span>
                      <input
                        value={form.external_profiles.hackerrank_username}
                        placeholder="e.g. your_hackerrank_handle"
                        onChange={(e) => updateExternalField('hackerrank_username', e.target.value)}
                      />
                    </label>
                    <label className="form-field">
                      <span>GeeksforGeeks Username</span>
                      <input
                        value={form.external_profiles.geeksforgeeks_username}
                        placeholder="e.g. your_gfg_handle"
                        onChange={(e) => updateExternalField('geeksforgeeks_username', e.target.value)}
                      />
                    </label>
                    <label className="form-field">
                      <span>GitHub Profile URL</span>
                      <input
                        type="url"
                        value={form.external_profiles.github_url}
                        placeholder="https://github.com/username"
                        onChange={(e) => updateExternalField('github_url', e.target.value)}
                      />
                    </label>
                    <label className="form-field field-wide">
                      <span>LinkedIn Profile URL</span>
                      <input
                        type="url"
                        value={form.external_profiles.linkedin_url}
                        placeholder="https://www.linkedin.com/in/username"
                        onChange={(e) => updateExternalField('linkedin_url', e.target.value)}
                      />
                    </label>
                  </div>
                  <div className="onboarding-note">
                    <BookOpen size={15} />
                    <span>
                      Linked handles are saved as public profile references. You can run real LeetCode sync anytime from <strong>My Profile → Coding Profiles</strong>.
                    </span>
                  </div>
                </section>
              )}

              {step === 5 && (
                <section className="onboarding-step">
                  <div className="step-intro">
                    <h3>Step 5 — Study Availability & Learning Tracks</h3>
                    <p>Choose how much time you can study daily and which preparation tracks should appear in Today’s Preparation Plan.</p>
                  </div>

                  <div className="form-field">
                    <span>Available Study Time Per Day: <strong>{form.daily_study_minutes} min/day</strong></span>
                    <div className="preset-grid">
                      {STUDY_PRESETS.map((preset) => (
                        <button
                          key={preset.minutes}
                          type="button"
                          className={`preset-card ${Number(form.daily_study_minutes) === preset.minutes ? 'selected' : ''}`}
                          onClick={() => updateField('daily_study_minutes', preset.minutes)}
                        >
                          <strong>{preset.label}</strong>
                          <small>{preset.note}</small>
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="form-field" style={{ marginTop: 14 }}>
                    <span>Preferred Study Days</span>
                    <div className="pill-group">
                      {STUDY_DAYS.map((day) => (
                        <button
                          key={day}
                          type="button"
                          className={`choice-pill ${form.preferred_study_days.includes(day) ? 'selected' : ''}`}
                          onClick={() =>
                            updateField('preferred_study_days', toggleArrayItem(form.preferred_study_days, day))
                          }
                        >
                          {day}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="form-field" style={{ marginTop: 14 }}>
                    <span>Enabled Learning Tracks ({form.enabled_tracks.length} selected)</span>
                    <div className="track-toggle-grid">
                      {(meta.available_tracks.length > 0
                        ? meta.available_tracks
                        : [
                            { slug: 'dsa', label: 'Data Structures & Algorithms', description: 'LeetCode & HackerRank problems' },
                            { slug: 'aptitude', label: 'Aptitude & Reasoning', description: 'Quantitative & logical practice' },
                            { slug: 'development', label: 'Development & Projects', description: 'Hands-on building & docs' },
                            { slug: 'ai_tech', label: 'AI & Technical Skills', description: 'Guided learning modules' },
                            { slug: 'core_cs', label: 'Core Computer Science', description: 'OS, DBMS, CN & OOP' },
                            { slug: 'communication', label: 'Communication Skills', description: 'JAM, HR & interview speaking' },
                          ]
                      ).map((track) => {
                        const selected = form.enabled_tracks.includes(track.slug)
                        return (
                          <button
                            key={track.slug}
                            type="button"
                            className={`track-card ${selected ? 'selected' : ''}`}
                            onClick={() => {
                              const updated = toggleArrayItem(form.enabled_tracks, track.slug)
                              if (updated.length > 0) {
                                updateField('enabled_tracks', updated)
                              }
                            }}
                          >
                            <div className="track-card-top">
                              <strong>{track.label}</strong>
                              <span className="track-check">{selected ? <Check size={12} /> : null}</span>
                            </div>
                            <small>{track.description}</small>
                          </button>
                        )
                      })}
                    </div>
                  </div>

                  <div className="form-field" style={{ marginTop: 14 }}>
                    <span>Priority Subjects (optional)</span>
                    <div className="pill-group">
                      {PRIORITY_SUBJECTS.map((subj) => (
                        <button
                          key={subj}
                          type="button"
                          className={`choice-pill ${form.priority_subjects.includes(subj) ? 'selected' : ''}`}
                          onClick={() =>
                            updateField('priority_subjects', toggleArrayItem(form.priority_subjects, subj))
                          }
                        >
                          {subj}
                        </button>
                      ))}
                    </div>
                  </div>
                </section>
              )}

              {error && (
                <div className="onboarding-error" role="alert">
                  {error}
                </div>
              )}
            </>
          )}
        </div>

        <footer className="onboarding-footer">
          <div className="onboarding-footer-left">
            {step > 1 ? (
              <Button
                type="button"
                variant="secondary"
                icon={ArrowLeft}
                disabled={saving}
                onClick={() => {
                  setError('')
                  setStep((s) => Math.max(1, s - 1))
                }}
              >
                Back
              </Button>
            ) : (
              canDismiss && onClose && (
                <Button type="button" variant="subtle" disabled={saving} onClick={onClose}>
                  Skip for now
                </Button>
              )
            )}
          </div>

          <div className="onboarding-footer-right">
            {step === 4 && (
              <Button
                type="button"
                variant="subtle"
                disabled={saving || loading}
                onClick={() => handleNext({ skipExternal: true })}
              >
                Skip this step
              </Button>
            )}
            {step < 5 ? (
              <Button
                type="button"
                icon={ArrowRight}
                disabled={saving || loading}
                onClick={() => handleNext()}
              >
                {saving ? 'Saving...' : 'Save & Continue'}
              </Button>
            ) : (
              <Button
                type="button"
                icon={Sparkles}
                disabled={saving || loading}
                onClick={handleComplete}
              >
                {saving ? 'Generating Plan...' : 'Build My Daily Plan'}
              </Button>
            )}
          </div>
        </footer>
      </div>
    </div>
  )
}

export default OnboardingWizard
