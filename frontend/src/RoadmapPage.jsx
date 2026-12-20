import { useEffect, useState } from 'react'

import {
  Activity,
  Plus,
  Target,
  Clock3,
  GraduationCap,
  Check,
  Trash2,
  Pencil,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  FormDialog,
  PageHeading,
  ProgressBar,
} from './components.jsx'

import {
  getRoadmapTasks,
  createRoadmapTask,
  updateRoadmapTask,
  deleteRoadmapTask,
} from './services/api.js'


// Status badge
function StatusBadge({ children }) {
  return (
    <span
      className={`status-badge status-${children
        .toLowerCase()
        .replaceAll(' ', '-')}`}
    >
      {children}
    </span>
  )
}


// Roadmap task form
const taskFields = [
  {
    name: 'title',
    label: 'Goal or task',
    required: true,
    placeholder: 'e.g. Learn JavaScript',
  },
  {
    name: 'description',
    label: 'Description',
    type: 'textarea',
    placeholder: 'Enter your learning objectives',
  },
  {
    name: 'week_number',
    label: 'Week number',
    type: 'number',
    required: true,
    min: 1,
    defaultValue: 1,
  },
  {
    name: 'due_date',
    label: 'Due date',
    type: 'date',
  },
]


// Sort tasks by week number
function sortTasks(tasks) {
  return [...tasks].sort(
    (a, b) =>
      a.week_number - b.week_number ||
      a.id - b.id
  )
}


// Main Roadmap component
export default function RoadmapPage({
  data,
  updateData,
  recordActivity,
  notify,
  token,
  refreshRoadmap,
}) {

  const [tasks, setTasks] = useState([])

  const [dialog, setDialog] = useState(null)

  const [editing, setEditing] = useState(false)

  const [loading, setLoading] = useState(true)

  const [saving, setSaving] = useState(false)

  const [error, setError] = useState('')

  const [reload, setReload] = useState(0)

  const roadmap = data.roadmap


  // Retrieve roadmap tasks from PostgreSQL
  useEffect(() => {

    let active = true

    async function loadTasks() {

      setLoading(true)
      setError('')

      try {

        const result = await getRoadmapTasks(token)

        if (!Array.isArray(result)) {
          throw new Error(
            'Unexpected response from Roadmap API.'
          )
        }

        if (active) {
          setTasks(sortTasks(result))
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

    loadTasks()

    return () => {
      active = false
    }

  }, [token, reload])


  // Calculate completed tasks
  const complete = tasks.filter(
    (task) => task.completed
  ).length


  // Calculate overall progress
  const progress = tasks.length
    ? Math.round((complete / tasks.length) * 100)
    : 0


  // Find the next incomplete task
  const nextTask = tasks.find(
    (task) => !task.completed
  )


  // Available target roles
  const roles = [
    'Frontend Developer',
    'Backend Developer',
    'Full Stack Developer',
    'Software Engineer',
    'Software Developer',
    'Data Analyst',
    'AI Engineer',
    'Data Scientist',
    'DevOps Engineer',
  ]


  // Create or edit a learning task
  async function saveTask(values) {

    if (saving || loading || error) return

    const title = values.title.trim()

    const weekNumber = Number(values.week_number)

    if (!title || title.length > 200) {

      notify(
        'Enter a task title of 1 to 200 characters.',
        'error'
      )

      return
    }

    if (
      !Number.isInteger(weekNumber) ||
      weekNumber < 1
    ) {

      notify(
        'Week number must be a positive integer.',
        'error'
      )

      return
    }

    const payload = {

      title,

      description:
        values.description?.trim() || null,

      week_number: weekNumber,

      completed:
        dialog?.item?.completed ?? false,

      due_date:
        values.due_date || null,

    }

    const isEditing = Boolean(dialog?.item)

    setSaving(true)

    try {

      let result

      if (isEditing) {

        result = await updateRoadmapTask(
          token,
          dialog.item.id,
          payload
        )

      } else {

        result = await createRoadmapTask(
          token,
          payload
        )

      }

      setTasks((current) => {

        const updated = isEditing

          ? current.map((task) =>
              task.id === result.id
                ? result
                : task
            )

          : [...current, result]

        return sortTasks(updated)

      })

      refreshRoadmap?.()

      setDialog(null)

      notify(
        isEditing
          ? 'Learning task updated successfully.'
          : 'Learning task added successfully.'
      )

    } catch (err) {

      notify(err.message, 'error')

    } finally {

      setSaving(false)

    }
  }


  // Mark a task completed or incomplete
  async function toggleTask(task) {

    if (saving || loading || error) return

    const payload = {

      title: task.title,

      description: task.description,

      week_number: task.week_number,

      completed: !task.completed,

      due_date: task.due_date,

    }

    setSaving(true)

    try {

      const result = await updateRoadmapTask(
        token,
        task.id,
        payload
      )

      setTasks((current) =>
        current.map((item) =>
          item.id === result.id
            ? result
            : item
        )
      )

      if (result.completed) {

        recordActivity(
          'milestone-completed',
          `Completed ${result.title}`
        )

        notify('Weekly goal completed.')

      } else {

        notify('Weekly goal marked as incomplete.')

      }

      refreshRoadmap?.()

    } catch (err) {

      notify(err.message, 'error')

    } finally {

      setSaving(false)

    }
  }


  // Delete a learning task
  async function deleteTask(task) {

    if (saving || loading || error) return

    const confirmed = window.confirm(
      `Delete "${task.title}" from your roadmap?`
    )

    if (!confirmed) return

    setSaving(true)

    try {

      await deleteRoadmapTask(
        token,
        task.id
      )

      setTasks((current) =>
        current.filter(
          (item) => item.id !== task.id
        )
      )

      refreshRoadmap?.()

      notify('Learning task deleted successfully.')

    } catch (err) {

      notify(err.message, 'error')

    } finally {

      setSaving(false)

    }
  }


  // Save existing roadmap preferences locally
  function saveRoadmap(values) {

    updateData('roadmap', (current) => ({

      ...current,

      role: values.role,

      level: values.level,

      hours: Number(values.hours),

      duration: Number(values.duration),

    }))

    setEditing(false)

    notify('Roadmap preferences updated.')

  }


  return (

    <>

      {/* Page heading */}

      <PageHeading

        eyebrow="YOUR PERSONAL PLAN"

        title="Learning roadmap"

        description="A clear path from where you are to where you want to be."

        action={

          <div className="heading-actions">

            <Button
              icon={Plus}
              disabled={
                loading || saving || Boolean(error)
              }
              onClick={() => setDialog({})}
            >
              Add weekly goal
            </Button>

            <Button
              variant="secondary"
              icon={Target}
              onClick={() => setEditing(true)}
            >
              Plan settings
            </Button>

          </div>

        }

      />


      {/* Loading state */}

      {loading ? (

        <div
          className="panel"
          style={{ padding: '24px' }}
        >
          Loading your learning roadmap...
        </div>

      ) : error ? (


        /* Error state */

        <div
          className="panel"
          style={{ padding: '24px' }}
        >

          <p style={{ color: '#dc2626' }}>
            Unable to load roadmap: {error}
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

          {/* Roadmap overview */}

          <section className="roadmap-hero">

            <div className="roadmap-title">

              <div className="roadmap-icon">
                <Target size={21} />
              </div>

              <div>

                <span>
                  PERSONALIZED ROADMAP FOR
                </span>

                <h2>{roadmap.role}</h2>

              </div>

            </div>


            {/* Progress bar */}

            <div className="roadmap-progress">

              <div>

                <span>Roadmap progress</span>

                <strong>{progress}%</strong>

              </div>

              <ProgressBar value={progress} />

              <small>
                {complete} of {tasks.length} milestones complete
              </small>

            </div>


            {/* Roadmap preferences */}

            <div className="roadmap-meta">

              <div>

                <Clock3 size={17} />

                <span>
                  Daily commitment

                  <strong>
                    {roadmap.hours} hrs / day
                  </strong>

                </span>

              </div>


              <div>

                <GraduationCap size={18} />

                <span>
                  Current level

                  <strong>
                    {roadmap.level}
                  </strong>

                </span>

              </div>


              <div>

                <Activity size={17} />

                <span>
                  Target duration

                  <strong>
                    {roadmap.duration} weeks
                  </strong>

                </span>

              </div>

            </div>

          </section>


          {/* Weekly milestones heading */}

          <div className="roadmap-section-heading">

            <div>

              <h2>Your weekly milestones</h2>

              <p>
                Stay consistent, and check off
                each step as you go.
              </p>

            </div>

            <span className="roadmap-count">

              {complete}/{tasks.length} done

            </span>

          </div>


          {/* Learning task cards */}

          {tasks.length ? (

            <div className="milestone-list">

              {tasks.map((task, index) => (

                <article

                  className={`milestone-card ${
                    task.completed
                      ? 'milestone-done'
                      : ''
                  }`}

                  key={task.id}

                >

                  {/* Completion checkbox */}

                  <button

                    type="button"

                    disabled={saving}

                    aria-label={
                      task.completed
                        ? 'Mark incomplete'
                        : 'Mark complete'
                    }

                    aria-pressed={task.completed}

                    className={`milestone-check ${
                      task.completed ? 'checked' : ''
                    }`}

                    onClick={() => toggleTask(task)}

                  >

                    {task.completed && (
                      <Check size={14} />
                    )}

                  </button>


                  {/* Task number */}

                  <div className="milestone-index">

                    {String(index + 1).padStart(2, '0')}

                  </div>


                  {/* Task information */}

                  <div className="milestone-copy">

                    <span>
                      Week {task.week_number}
                    </span>

                    <strong>{task.title}</strong>

                    {task.description && (

                      <p
                        style={{
                          fontSize: '13px',
                          marginTop: '5px',
                          opacity: 0.8,
                        }}
                      >
                        {task.description}
                      </p>

                    )}

                    {task.due_date && (

                      <small>
                        Due: {task.due_date}
                      </small>

                    )}

                  </div>


                  {/* Task status */}

                  <StatusBadge>

                    {task.completed

                      ? 'Completed'

                      : task.id === nextTask?.id

                        ? 'In progress'

                        : 'Upcoming'}

                  </StatusBadge>


                  {/* Edit button */}

                  <button

                    type="button"

                    className="icon-button subtle-icon"

                    disabled={saving}

                    title="Edit task"

                    onClick={() =>
                      setDialog({ item: task })
                    }

                  >

                    <Pencil size={15} />

                  </button>


                  {/* Delete button */}

                  <button

                    type="button"

                    className="icon-button delete-action"

                    disabled={saving}

                    title="Delete task"

                    onClick={() => deleteTask(task)}

                  >

                    <Trash2 size={15} />

                  </button>

                </article>

              ))}

            </div>

          ) : (


            /* Empty state */

            <EmptyState

              icon={Target}

              title="No weekly goals yet"

              message="Add your first learning goal to start building your roadmap."

              action={

                <Button
                  icon={Plus}
                  disabled={saving}
                  onClick={() => setDialog({})}
                >
                  Add weekly goal
                </Button>

              }

            />

          )}

        </>

      )}


      {/* Add and edit task dialog */}

      {dialog && (

        <FormDialog

          title={
            dialog.item
              ? 'Edit learning task'
              : 'Add a weekly goal'
          }

          fields={taskFields}

          initial={
            dialog.item
              ? {
                  ...dialog.item,
                  description:
                    dialog.item.description || '',
                  due_date:
                    dialog.item.due_date || '',
                }
              : undefined
          }

          onSave={saveTask}

          onClose={() => {
            if (!saving) setDialog(null)
          }}

          saveLabel={
            saving
              ? 'Saving...'
              : dialog.item
                ? 'Update goal'
                : 'Add goal'
          }

        />

      )}


      {/* Plan settings dialog */}

      {editing && (

        <FormDialog

          title="Roadmap preferences"

          fields={[

            {
              name: 'role',
              label: 'Target role',
              type: 'select',
              options: roles,
            },

            {
              name: 'level',
              label: 'Current skill level',
              type: 'select',
              options: [
                'Beginner',
                'Intermediate',
                'Advanced',
              ],
            },

            {
              name: 'hours',
              label: 'Daily study hours',
              type: 'number',
              min: 1,
              max: 12,
              required: true,
            },

            {
              name: 'duration',
              label: 'Preparation duration (weeks)',
              type: 'number',
              min: 1,
              max: 52,
              required: true,
            },

          ]}

          initial={roadmap}

          onSave={saveRoadmap}

          onClose={() => setEditing(false)}

        />

      )}

    </>

  )
}