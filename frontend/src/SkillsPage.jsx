import { useEffect, useState } from 'react'

import {
  Award,
  Plus,
  MoreHorizontal,
  Trash2,
  ArrowUpRight,
  Zap,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  FormDialog,
  PageHeading,
  ProgressBar,
} from './components.jsx'

import {
  getSkills,
  createSkill,
  updateSkill,
  deleteSkill as deleteSkillApi,
} from './services/api.js'


// Convert backend fields into frontend fields
function formatSkill(skill) {
  return {
    id: skill.id,
    name: skill.skill_name,
    level: skill.proficiency,
    status: skill.status,
  }
}


// Skill status badge
function StatusBadge({ children }) {
  return (
    <span
      className={`status-badge ${children
        .toLowerCase()
        .replace(/\s+/g, '-')}`}
    >
      {children}
    </span>
  )
}


// Main Skills page
export default function SkillsPage({
  recordActivity,
  notify,
  search,
  token,
  refreshSkills,
}) {

  const [dialog, setDialog] = useState(null)

  const [databaseSkills, setDatabaseSkills] =
    useState([])

  const [loading, setLoading] = useState(true)

  const [saving, setSaving] = useState(false)

  const [error, setError] = useState('')

  const [reload, setReload] = useState(0)


  // Retrieve skills from PostgreSQL
  useEffect(() => {

    let active = true

    async function loadSkills() {

      setLoading(true)
      setError('')

      try {

        const result = await getSkills(token)

        if (!Array.isArray(result)) {
          throw new Error(
            'Unexpected response from Skills API.'
          )
        }

        if (active) {
          setDatabaseSkills(
            result.map(formatSkill)
          )
        }

      } catch (err) {

        if (active) {
          setError(err.message)
        }

      } finally {

        if (active) {
          setLoading(false)
        }

      }
    }

    loadSkills()

    return () => {
      active = false
    }

  }, [token, reload])


  // Search skills
  const skills = databaseSkills.filter(
    (skill) =>
      !search ||
      Object.values(skill).some((value) =>
        String(value)
          .toLowerCase()
          .includes(search.toLowerCase())
      )
  )


  // Calculate completed skills
  const completed = databaseSkills.filter(
    (skill) => skill.status === 'Completed'
  ).length


  // Calculate average proficiency
  const average = databaseSkills.length
    ? Math.round(
        databaseSkills.reduce(
          (sum, skill) =>
            sum + Number(skill.level),
          0
        ) / databaseSkills.length
      )
    : 0


  // Create or update a skill
  async function saveSkill(values) {

    if (saving || loading || error) return

    const name = values.name.trim()
    const level = Number(values.level)

    if (!name) {
      notify('Please enter a skill name.', 'error')
      return
    }

    if (
      values.level === '' ||
      !Number.isInteger(level) ||
      level < 0 ||
      level > 100
    ) {
      notify(
        'Proficiency must be an integer between 0 and 100.',
        'error'
      )
      return
    }

    const payload = {
      skill_name: name,
      proficiency: level,
      status: values.status,
    }

    const editing = Boolean(dialog?.item)

    setSaving(true)

    try {

      let result

      if (editing) {

        result = await updateSkill(
          token,
          dialog.item.id,
          payload
        )

      } else {

        result = await createSkill(
          token,
          payload
        )

      }

      const item = formatSkill(result)

      setDatabaseSkills((items) =>
        editing
          ? items.map((skill) =>
              skill.id === item.id
                ? item
                : skill
            )
          : [item, ...items]
      )

      recordActivity(
        'skill-updated',
        `Updated ${item.name} proficiency`
      )

      refreshSkills?.()

      setDialog(null)

      notify(
        editing
          ? 'Skill updated successfully.'
          : 'Skill added successfully.'
      )

    } catch (err) {

      notify(err.message, 'error')

    } finally {

      setSaving(false)

    }
  }


  // Delete a skill
  async function deleteSkill(id) {

    if (saving || loading || error) return

    const skill = databaseSkills.find(
      (item) => item.id === id
    )

    if (!skill) return

    const confirmed = window.confirm(
      `Remove ${skill.name} from your skills?`
    )

    if (!confirmed) return

    setSaving(true)

    try {

      await deleteSkillApi(token, id)

      setDatabaseSkills((items) =>
        items.filter((item) => item.id !== id)
      )

      refreshSkills?.()

      notify('Skill removed successfully.')

    } catch (err) {

      notify(err.message, 'error')

    } finally {

      setSaving(false)

    }
  }


  return (

    <>

      <PageHeading
        eyebrow="YOUR GROWTH"
        title="Technical skills"
        description="Build a well-rounded profile by tracking the skills that matter."
        action={
          <Button
            icon={Plus}
            disabled={loading || saving || Boolean(error)}
            onClick={() => {
              if (!loading && !saving && !error) {
                setDialog({})
              }
            }}
          >
            Add skill
          </Button>
        }
      />


      {/* Loading state */}

      {loading ? (

        <div className="panel" style={{ padding: '24px' }}>
          Loading your skills...
        </div>

      ) : error ? (

        <div className="panel" style={{ padding: '24px' }}>

          <p style={{ color: '#dc2626' }}>
            Unable to load skills: {error}
          </p>

          <Button
            onClick={() =>
              setReload((current) => current + 1)
            }
          >
            Try again
          </Button>

        </div>

      ) : (

        <>

          {/* Skills overview */}

          <div className="skills-overview">

            <div className="skills-overview-icon">
              <Award size={21} />
            </div>

            <div>

              <strong>
                {databaseSkills.length} skills on your profile
              </strong>

              <span>
                {completed} completed ·{' '}
                {databaseSkills.length - completed}{' '}
                currently in progress
              </span>

            </div>

            <div className="overview-right">

              <strong>{average}%</strong>

              <span>average proficiency</span>

            </div>

          </div>


          {/* Skill cards */}

          {skills.length ? (

            <div className="skills-grid">

              {skills.map((skill, index) => (

                <article
                  className="panel skill-card"
                  key={skill.id}
                >

                  <div className="skill-card-top">

                    <div
                      className={`skill-large-icon mini-${index % 4}`}
                    >
                      {skill.name.slice(0, 1)}
                    </div>

                    <div className="skill-actions">

                      <button
                        type="button"
                        className="icon-button subtle-icon"
                        disabled={saving}
                        aria-label={`Edit ${skill.name}`}
                        onClick={() =>
                          setDialog({ item: skill })
                        }
                      >
                        <MoreHorizontal size={19} />
                      </button>

                      <button
                        type="button"
                        className="icon-button delete-action"
                        disabled={saving}
                        aria-label={`Delete ${skill.name}`}
                        onClick={() =>
                          deleteSkill(skill.id)
                        }
                      >
                        <Trash2 size={15} />
                      </button>

                    </div>

                  </div>


                  <div className="skill-name-line">

                    <h2>{skill.name}</h2>

                    <StatusBadge>
                      {skill.status}
                    </StatusBadge>

                  </div>


                  <div className="skill-level">

                    <span>Proficiency</span>

                    <strong>{skill.level}%</strong>

                  </div>


                  <ProgressBar
                    value={skill.level}
                    color={
                      index % 3 === 1
                        ? 'blue'
                        : 'purple'
                    }
                  />


                  <div className="skill-card-footer">

                    <span>
                      {skill.level >= 80
                        ? 'Looking strong'
                        : skill.level >= 60
                          ? 'Making progress'
                          : 'Keep practicing'}
                    </span>

                    <button
                      type="button"
                      disabled={saving}
                      onClick={() =>
                        setDialog({ item: skill })
                      }
                    >
                      Update <ArrowUpRight size={13} />
                    </button>

                  </div>

                </article>

              ))}

            </div>

          ) : (

            <EmptyState
              icon={Zap}
              title={
                search
                  ? 'No matching skills'
                  : 'No skills yet'
              }
              message={
                search
                  ? 'Try searching for another skill.'
                  : 'Add the skills you are currently learning or have completed.'
              }
              action={
                <Button
                  icon={Plus}
                  disabled={saving}
                  onClick={() => {
                    if (!saving) setDialog({})
                  }}
                >
                  Add skill
                </Button>
              }
            />

          )}

        </>

      )}


      {/* Add or update skill dialog */}

      {dialog && (

        <FormDialog

          title={
            dialog.item
              ? `Update ${dialog.item.name}`
              : 'Add a skill'
          }

          fields={[
            {
              name: 'name',
              label: 'Skill name',
              required: true,
              placeholder: 'e.g. TypeScript',
            },
            {
              name: 'level',
              label: 'Proficiency (0–100)',
              type: 'number',
              required: true,
              min: 0,
              max: 100,
              defaultValue: 25,
            },
            {
              name: 'status',
              label: 'Learning status',
              type: 'select',
              options: ['Learning', 'Completed'],
              defaultValue: 'Learning',
            },
          ]}

          initial={dialog.item}

          onSave={saveSkill}

          onClose={() => {
            if (!saving) setDialog(null)
          }}

        />

      )}

    </>

  )
}