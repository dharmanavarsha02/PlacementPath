import { useEffect, useRef, useState } from 'react'

import {
  Check,
  CheckCircle2,
  Lock,
  RefreshCw,
  Server,
} from 'lucide-react'

import {
  Button,
  PageHeading,
  PanelHeading,
} from './components.jsx'

import {
  getSettings,
  updateProfile,
  updatePreferences,
  changePassword,
  checkBackendHealth,
  checkBackendReadiness,
} from './services/api.js'


const initialPreferences = {
  theme: 'Light',
  daily_dsa_goal: 2,
  email_notifications: false,
  study_reminders: true,
  weekly_summary: false,
}


const initialPasswords = {
  current_password: '',
  new_password: '',
  confirm_password: '',
}


export function SettingsPage({
  data,
  updateData,
  notify,
  token,
}) {

  const [profile, setProfile] = useState({
    ...data.profile,
  })

  const [preferences, setPreferences] =
    useState(initialPreferences)

  const [passwords, setPasswords] =
    useState(initialPasswords)

  const [loading, setLoading] = useState(true)

  const [saving, setSaving] = useState(false)

  const [changingPassword, setChangingPassword] =
    useState(false)

  const [saved, setSaved] = useState(false)

  const [error, setError] = useState('')

  const [retry, setRetry] = useState(0)

  const [diagnostics, setDiagnostics] = useState({
    state: 'checking',
    apiStatus: '',
    dbStatus: '',
    version: '',
    error: '',
  })
  const [diagAttempt, setDiagAttempt] = useState(0)

  const busyRef = useRef(false)


  const roles = [
    'Frontend Developer',
    'Backend Developer',
    'Full Stack Developer',
    'Software Engineer',
    'Software Developer',
    'Data Analyst',
    'AI Engineer',
    'Data Engineer',
    'Cloud Engineer',
    'DevOps Engineer',
  ]


  // ==========================================
  // LOAD SETTINGS FROM DATABASE
  // ==========================================

  useEffect(() => {

    let active = true

    async function loadSettings() {

      setLoading(true)
      setError('')

      try {

        const result = await getSettings(token)

        if (!active) return

        const user = result.profile
        const prefs = result.preferences

        setProfile({
          name: user.name || '',
          email: user.email || '',
          college: user.college || '',
          graduationYear: user.graduation_year ?? '',
          targetRole: user.target_role || '',
          theme: prefs.theme || 'Light',
        })

        setPreferences({
          theme: prefs.theme,
          daily_dsa_goal: prefs.daily_dsa_goal,
          email_notifications: prefs.email_notifications,
          study_reminders: prefs.study_reminders,
          weekly_summary: prefs.weekly_summary,
        })

      } catch (error) {

        if (active) {
          setError(
            error.message || 'Unable to load settings.'
          )
        }

      } finally {

        if (active) {
          setLoading(false)
        }

      }

    }

    loadSettings()

    return () => {
      active = false
    }

  }, [token, retry])

  // ==========================================
  // SYSTEM DIAGNOSTICS & BACKEND HEALTH
  // ==========================================

  useEffect(() => {
    let active = true
    async function checkSystem() {
      setDiagnostics((prev) => ({ ...prev, state: 'checking', error: '' }))
      try {
        const [health, ready] = await Promise.all([
          checkBackendHealth(),
          checkBackendReadiness(),
        ])
        if (!active) return
        setDiagnostics({
          state: 'connected',
          apiStatus: health?.status || 'ok',
          dbStatus: ready?.database || 'connected',
          version: ready?.version || health?.version || '',
          error: '',
        })
      } catch (err) {
        if (!active) return
        setDiagnostics({
          state: 'error',
          apiStatus: 'unreachable',
          dbStatus: 'unknown',
          version: '',
          error: err.message || 'Unable to verify backend connectivity.',
        })
      }
    }
    checkSystem()
    return () => {
      active = false
    }
  }, [diagAttempt])


  // ==========================================
  // UPDATE FORM FIELDS
  // ==========================================

  function change(field, value) {

    setProfile((current) => ({
      ...current,
      [field]: value,
    }))

    setSaved(false)

  }


  function changePreference(field, value) {

    setPreferences((current) => ({
      ...current,
      [field]: value,
    }))

    setSaved(false)

  }


  function changePasswordField(field, value) {

    setPasswords((current) => ({
      ...current,
      [field]: value,
    }))

  }


  // ==========================================
  // SAVE PROFILE AND PREFERENCES
  // ==========================================

  async function save(event) {

    event.preventDefault()

    if (busyRef.current) return

    if (!profile.name.trim()) {

      notify('Name is required.', 'error')

      return

    }

    const goal = Number(preferences.daily_dsa_goal)

    if (
      !Number.isInteger(goal) ||
      goal < 1 ||
      goal > 100
    ) {

      notify(
        'Daily DSA goal must be between 1 and 100.',
        'error'
      )

      return

    }

    busyRef.current = true

    setSaving(true)
    setSaved(false)

    let profileSaved = false

    try {

      const updatedProfile = await updateProfile(
        token,
        {
          name: profile.name.trim(),
          college: profile.college.trim() || null,
          graduation_year: profile.graduationYear
            ? Number(profile.graduationYear)
            : null,
          target_role: profile.targetRole.trim() || null,
        }
      )

      profileSaved = true

      const savedProfile = {
        name: updatedProfile.name,
        email: updatedProfile.email,
        college: updatedProfile.college || '',
        graduationYear:
          updatedProfile.graduation_year ?? '',
        targetRole: updatedProfile.target_role || '',
      }

      setProfile((current) => ({
        ...current,
        ...savedProfile,
      }))

      updateData('profile', (current) => ({
        ...current,
        ...savedProfile,
      }))

      const updatedPreferences = await updatePreferences(
        token,
        {
          theme: preferences.theme,
          daily_dsa_goal: goal,
          email_notifications:
            preferences.email_notifications,
          study_reminders:
            preferences.study_reminders,
          weekly_summary:
            preferences.weekly_summary,
        }
      )

      setPreferences(updatedPreferences)

      setProfile((current) => ({
        ...current,
        theme: updatedPreferences.theme,
      }))

      updateData('profile', (current) => ({
        ...current,
        theme: updatedPreferences.theme,
      }))

      updateData('preferences', (current) => ({
        ...current,
        ...updatedPreferences,
        dailyDsaGoal:
          updatedPreferences.daily_dsa_goal,
        weeklyReminders:
          updatedPreferences.weekly_summary,
      }))

      setSaved(true)

      notify('Settings saved successfully.')

    } catch (error) {

      notify(
        profileSaved
          ? `Profile saved, but preferences failed: ${error.message}`
          : error.message || 'Unable to save settings.',
        'error'
      )

    } finally {

      busyRef.current = false

      setSaving(false)

    }

  }


  // ==========================================
  // CHANGE PASSWORD
  // ==========================================

  async function handlePasswordChange(event) {

    event.preventDefault()

    if (busyRef.current) return

    if (
      !passwords.current_password ||
      !passwords.new_password ||
      !passwords.confirm_password
    ) {

      notify(
        'Please complete all password fields.',
        'error'
      )

      return

    }

    if (passwords.new_password.length < 8) {

      notify(
        'New password must contain at least 8 characters.',
        'error'
      )

      return

    }

    if (
      passwords.new_password !==
      passwords.confirm_password
    ) {

      notify(
        'New passwords do not match.',
        'error'
      )

      return

    }

    if (
      passwords.current_password ===
      passwords.new_password
    ) {

      notify(
        'New password must be different from current password.',
        'error'
      )

      return

    }

    busyRef.current = true

    setChangingPassword(true)

    try {

      const result = await changePassword(
        token,
        passwords
      )

      setPasswords(initialPasswords)

      notify(
        result.message ||
        'Password changed successfully.'
      )

    } catch (error) {

      notify(
        error.message || 'Unable to change password.',
        'error'
      )

    } finally {

      busyRef.current = false

      setChangingPassword(false)

    }

  }


  // ==========================================
  // LOADING STATE
  // ==========================================

  if (loading) {

    return (

      <>

        <PageHeading
          eyebrow="PREFERENCES"
          title="Settings"
          description="Manage your personal information and experience."
        />

        <section className="panel settings-panel">

          <p>Loading your settings...</p>

        </section>

      </>

    )

  }


  // ==========================================
  // ERROR STATE
  // ==========================================

  if (error) {

    return (

      <>

        <PageHeading
          eyebrow="PREFERENCES"
          title="Settings"
          description="Manage your personal information and experience."
        />

        <section className="panel settings-panel">

          <p style={{ color: '#dc2626' }}>
            {error}
          </p>

          <Button
            type="button"
            onClick={() => setRetry((current) => current + 1)}
          >
            Try again
          </Button>

        </section>

      </>

    )

  }


  const busy = saving || changingPassword

  const years = Array.from(
    new Set([
      '2025',
      '2026',
      '2027',
      '2028',
      '2029',
      '2030',
      '2031',
      '2032',
      ...(profile.graduationYear
        ? [String(profile.graduationYear)]
        : []),
    ])
  ).sort()


  const availableRoles = Array.from(
    new Set([
      ...roles,
      ...(profile.targetRole
        ? [profile.targetRole]
        : []),
    ])
  )


  // ==========================================
  // SETTINGS PAGE INTERFACE
  // ==========================================

  return (

    <>

      <PageHeading
        eyebrow="PREFERENCES"
        title="Settings"
        description="Manage your personal information and experience."
      />


      <form
        className="settings-layout"
        onSubmit={save}
      >

        {/* PERSONAL INFORMATION */}

        <section className="panel settings-panel">

          <PanelHeading
            title="Personal information"
            subtitle="Your profile is securely saved to your account."
          />


          <div className="settings-avatar-row">

            <div className="avatar avatar-large">

              {profile.name
                .trim()
                .split(/\s+/)
                .filter(Boolean)
                .map((part) => part[0])
                .slice(0, 2)
                .join('')
                .toUpperCase() || 'ST'}

            </div>

            <div>

              <strong>{profile.name}</strong>

              <span>Student profile</span>

            </div>

          </div>


          <div className="settings-fields">

            <label className="form-field">

              <span>Full name *</span>

              <input
                required
                maxLength={150}
                disabled={busy}
                value={profile.name}
                onChange={(event) =>
                  change('name', event.target.value)
                }
              />

            </label>


            <label className="form-field">

              <span>Email address</span>

              <input
                type="email"
                value={profile.email}
                readOnly
              />

              <small>
                Email cannot currently be changed.
              </small>

            </label>


            <label className="form-field">

              <span>College / university</span>

              <input
                maxLength={255}
                disabled={busy}
                value={profile.college}
                onChange={(event) =>
                  change('college', event.target.value)
                }
              />

            </label>


            <label className="form-field">

              <span>Graduation year</span>

              <select
                disabled={busy}
                value={profile.graduationYear}
                onChange={(event) =>
                  change(
                    'graduationYear',
                    event.target.value
                  )
                }
              >

                <option value="">
                  Select graduation year
                </option>

                {years.map((year) => (

                  <option key={year} value={year}>
                    {year}
                  </option>

                ))}

              </select>

            </label>


            <label className="form-field field-wide">

              <span>Target role</span>

              <select
                disabled={busy}
                value={profile.targetRole}
                onChange={(event) =>
                  change(
                    'targetRole',
                    event.target.value
                  )
                }
              >

                <option value="">
                  Select target role
                </option>

                {availableRoles.map((role) => (

                  <option key={role} value={role}>
                    {role}
                  </option>

                ))}

              </select>

            </label>

          </div>

        </section>


        {/* USER PREFERENCES */}

        <section
          className="panel settings-panel preferences-panel"
        >

          <PanelHeading
            title="Preferences"
            subtitle="Make PlacementPath work for you."
          />


          {/* APPEARANCE */}

          <div className="preference-row">

            <div>

              <strong>Appearance</strong>

              <span>Choose your preferred theme</span>

            </div>


            <div className="theme-options">

              {['Light', 'Dark'].map((theme) => (

                <button
                  key={theme}
                  type="button"
                  disabled={busy}
                  className={
                    preferences.theme === theme
                      ? 'theme-selected'
                      : ''
                  }
                  onClick={() =>
                    changePreference('theme', theme)
                  }
                >

                  {theme}

                </button>

              ))}

            </div>

          </div>


          {/* DAILY DSA GOAL */}

          <div className="preference-row">

            <div>

              <strong>Daily DSA goal</strong>

              <span>
                Number of coding problems per day
              </span>

            </div>

            <input
              type="number"
              min={1}
              max={100}
              step={1}
              required
              disabled={busy}
              value={preferences.daily_dsa_goal}
              onChange={(event) =>
                changePreference(
                  'daily_dsa_goal',
                  event.target.value
                )
              }
              style={{
                width: '75px',
                padding: '8px',
                borderRadius: '8px',
                border: '1px solid #d1d5db',
              }}
            />

          </div>


          {/* EMAIL NOTIFICATIONS */}

          <div className="preference-row">

            <div>

              <strong>Email notifications</strong>

              <span>Receive important account updates</span>

            </div>

            <label className="switch">

              <input
                type="checkbox"
                disabled={busy}
                checked={preferences.email_notifications}
                onChange={(event) =>
                  changePreference(
                    'email_notifications',
                    event.target.checked
                  )
                }
              />

              <span />

            </label>

          </div>


          {/* STUDY REMINDERS */}

          <div className="preference-row">

            <div>

              <strong>Study reminders</strong>

              <span>
                Set your preference for preparation reminders
              </span>

            </div>

            <label className="switch">

              <input
                type="checkbox"
                disabled={busy}
                checked={preferences.study_reminders}
                onChange={(event) =>
                  changePreference(
                    'study_reminders',
                    event.target.checked
                  )
                }
              />

              <span />

            </label>

          </div>


          {/* WEEKLY SUMMARY */}

          <div className="preference-row">

            <div>

              <strong>Weekly progress summary</strong>

              <span>
                Set your preference for weekly reports
              </span>

            </div>

            <label className="switch">

              <input
                type="checkbox"
                disabled={busy}
                checked={preferences.weekly_summary}
                onChange={(event) =>
                  changePreference(
                    'weekly_summary',
                    event.target.checked
                  )
                }
              />

              <span />

            </label>

          </div>


          <div className="privacy-note">

            <CheckCircle2 size={16} />

            <span>
              Your profile and preferences are saved
              to your account. Automated notifications
              and reminders are not available yet.
            </span>

          </div>

        </section>


        {/* SAVE SETTINGS */}

        <div className="settings-actions">

          <span>

            {saved && (

              <>

                <CheckCircle2 size={15} />

                Settings saved

              </>

            )}

          </span>


          <Button
            type="submit"
            icon={Check}
            disabled={busy}
          >

            {saving ? 'Saving...' : 'Save changes'}

          </Button>

        </div>

      </form>


      {/* PASSWORD SECURITY SECTION */}

      <section
        className="panel settings-panel"
        style={{ marginTop: '24px' }}
      >

        <PanelHeading
          title="Password & Security"
          subtitle="Update your password to keep your account secure."
        />


        <form onSubmit={handlePasswordChange}>

          <div className="settings-fields">

            <label className="form-field field-wide">

              <span>Current password *</span>

              <input
                type="password"
                required
                maxLength={128}
                disabled={busy}
                autoComplete="current-password"
                placeholder="Enter current password"
                value={passwords.current_password}
                onChange={(event) =>
                  changePasswordField(
                    'current_password',
                    event.target.value
                  )
                }
              />

            </label>


            <label className="form-field">

              <span>New password *</span>

              <input
                type="password"
                required
                minLength={8}
                maxLength={128}
                disabled={busy}
                autoComplete="new-password"
                placeholder="Minimum 8 characters"
                value={passwords.new_password}
                onChange={(event) =>
                  changePasswordField(
                    'new_password',
                    event.target.value
                  )
                }
              />

            </label>


            <label className="form-field">

              <span>Confirm new password *</span>

              <input
                type="password"
                required
                minLength={8}
                maxLength={128}
                disabled={busy}
                autoComplete="new-password"
                placeholder="Re-enter new password"
                value={passwords.confirm_password}
                onChange={(event) =>
                  changePasswordField(
                    'confirm_password',
                    event.target.value
                  )
                }
              />

            </label>

          </div>


          <div
            className="settings-actions"
            style={{ marginTop: '20px' }}
          >

            <span>
              Use a strong and unique password.
            </span>

            <Button
              type="submit"
              icon={Lock}
              disabled={busy}
            >

              {changingPassword
                ? 'Updating...'
                : 'Change password'}

            </Button>

          </div>

        </form>

      </section>

      {/* SYSTEM DIAGNOSTICS & BACKEND HEALTH */}

      <section
        className="panel settings-panel"
        style={{ marginTop: '24px' }}
        aria-label="System Diagnostics"
      >

        <PanelHeading
          title="System Diagnostics & Backend Health"
          subtitle="Check live API and PostgreSQL database connectivity."
        />

        <div className="preference-row">

          <div>

            <strong>API & Database Status</strong>

            <span>
              {diagnostics.state === 'checking'
                ? 'Checking backend service and PostgreSQL readiness...'
                : diagnostics.state === 'connected'
                  ? `Backend API: ${diagnostics.apiStatus} · Database: ${diagnostics.dbStatus}${diagnostics.version ? ` · v${diagnostics.version}` : ''}`
                  : diagnostics.error}
            </span>

          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>

            <span
              className={`backend-connection backend-connection-${diagnostics.state}`}
              style={{ marginTop: 0 }}
            >
              <span className="backend-connection-indicator">
                <span className="backend-connection-dot" />
                {diagnostics.state === 'checking'
                  ? 'Checking...'
                  : diagnostics.state === 'connected'
                    ? 'Connected'
                    : 'Offline'}
              </span>
            </span>

            <Button
              type="button"
              variant="secondary"
              icon={diagnostics.state === 'checking' ? Server : RefreshCw}
              disabled={diagnostics.state === 'checking'}
              onClick={() => setDiagAttempt((n) => n + 1)}
            >
              Re-check
            </Button>

          </div>

        </div>

      </section>

    </>

  )

}


export default SettingsPage
