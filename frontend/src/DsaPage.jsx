import { useEffect, useMemo, useState } from 'react'

import {
  Plus,
  Search,
  Code2,
  Clock3,
  Target,
  ExternalLink,
  Trash2,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  FilterSelect,
  FormDialog,
  PageHeading,
  ProgressBar,
} from './components.jsx'

import {
  getDsaProblems,
  createDsaProblem,
  updateDsaProblem,
  deleteDsaProblem,
} from './services/api.js'


// DSA form fields
const dsaFormFields = [
  {
    name: 'title',
    label: 'Problem title',
    required: true,
    placeholder: 'e.g. Two Sum',
  },
  {
    name: 'topic',
    label: 'Topic',
    type: 'select',
    options: [
      'Arrays',
      'Strings',
      'Hashing',
      'Linked List',
      'Trees',
      'Graphs',
      'Dynamic Programming',
      'Stacks & Queues',
      'Recursion',
      'Sorting',
      'Binary Search',
      'Sliding Window',
      'Two Pointers',
      'Other',
    ],
  },
  {
    name: 'difficulty',
    label: 'Difficulty',
    type: 'select',
    options: ['Easy', 'Medium', 'Hard'],
  },
  {
    name: 'status',
    label: 'Status',
    type: 'select',
    options: ['Solved', 'Attempted', 'Revision'],
  },
  {
    name: 'link',
    label: 'Problem link',
    placeholder: 'https://...',
  },
  {
    name: 'notes',
    label: 'Notes',
    type: 'textarea',
    placeholder: 'Add your approach or key insights',
  },
]


// Search helper
function includesQuery(item, query) {
  return Object.values(item).some((value) =>
    String(value ?? '')
      .toLowerCase()
      .includes(query.toLowerCase())
  )
}


// Search component
function SearchBox({
  value,
  onChange,
  placeholder = 'Search...',
}) {
  return (
    <label className="table-search">
      <Search size={16} />

      <input
        value={value}
        onChange={(event) =>
          onChange(event.target.value)
        }
        placeholder={placeholder}
      />

      <span>/</span>
    </label>
  )
}


// Status component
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


// Convert backend format into frontend format
function formatProblem(problem) {
  return {
    ...problem,
    link: problem.problem_link || '',
    notes: problem.notes || '',
  }
}


// Main DSA Tracker component
export default function DsaPage({
  notify,
  search,
  token,
  onNavigate,
  refreshDsaProblems,
  refreshActivities,
}) {

  const [dialog, setDialog] = useState(null)

  const [localSearch, setLocalSearch] = useState('')

  const [topic, setTopic] = useState('All topics')

  const [difficulty, setDifficulty] =
    useState('All difficulties')

  const [status, setStatus] =
    useState('All statuses')

  const [databaseProblems, setDatabaseProblems] =
    useState([])

  const [loading, setLoading] = useState(true)

  const [saving, setSaving] = useState(false)

  const [error, setError] = useState('')

  const [reload, setReload] = useState(0)


  // Fetch problems from PostgreSQL
  useEffect(() => {

    let active = true

    async function loadProblems() {

      setLoading(true)
      setError('')

      try {

        const result = await getDsaProblems(token)

        if (active) {

          setDatabaseProblems(
            result.map(formatProblem)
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

    if (token) {
      loadProblems()
    } else {
      setError('Please log in again.')
      setLoading(false)
    }

    return () => {
      active = false
    }

  }, [token, reload])


  // Search query
  const query = localSearch || search || ''


  // Filter database problems
  const problems = useMemo(() => {

    return databaseProblems.filter((problem) =>

      (!query || includesQuery(problem, query)) &&

      (
        topic === 'All topics' ||
        problem.topic === topic
      ) &&

      (
        difficulty === 'All difficulties' ||
        problem.difficulty === difficulty
      ) &&

      (
        status === 'All statuses' ||
        problem.status === status
      )

    )

  }, [
    databaseProblems,
    query,
    topic,
    difficulty,
    status,
  ])


  // Calculate solved problems
  const solved = databaseProblems.filter(
    (problem) => problem.status === 'Solved'
  ).length


  // Calculate revision problems
  const revision = databaseProblems.filter(
    (problem) => problem.status === 'Revision'
  ).length


  // Create or update a problem
  async function saveProblem(values) {

    if (saving || loading || error) return

    const payload = {

      title: values.title.trim(),

      topic: values.topic,

      difficulty: values.difficulty,

      status: values.status,

      problem_link: values.link || null,

      notes: values.notes || null,

    }

    if (!payload.title) {

      notify('Problem title is required.', 'error')

      return
    }

    setSaving(true)

    try {

      let result

      if (dialog?.item) {

        // Update existing database problem
        result = await updateDsaProblem(
          token,
          dialog.item.id,
          payload
        )

        const updated = formatProblem(result)

        setDatabaseProblems((items) =>

          items.map((problem) =>
            problem.id === updated.id
              ? updated
              : problem
          )

        )

        notify('Problem updated successfully.')

      } else {

        // Create new database problem
        result = await createDsaProblem(
          token,
          payload
        )

        setDatabaseProblems((items) => [

          formatProblem(result),

          ...items,

        ])

        notify('Problem saved to PostgreSQL.')

      }


      // DSA completion activity is now recorded
      // automatically by the backend.
      // Refresh dashboard data and activity history.

      refreshDsaProblems?.()

      refreshActivities?.()

      setDialog(null)

    } catch (err) {

      notify(err.message, 'error')

    } finally {

      setSaving(false)

    }

  }


  // Delete a database problem
  async function deleteProblem(id) {

    if (saving || loading || error) return

    const confirmed = window.confirm(
      'Delete this problem from your tracker?'
    )

    if (!confirmed) return

    setSaving(true)

    try {

      await deleteDsaProblem(token, id)

      setDatabaseProblems((items) =>

        items.filter(
          (problem) => problem.id !== id
        )

      )

      refreshDsaProblems?.()

      notify('Problem deleted successfully.')

    } catch (err) {

      notify(err.message, 'error')

    } finally {

      setSaving(false)

    }

  }


  // Available topics
  const topics = [

    'All topics',

    ...new Set(
      databaseProblems.map(
        (problem) => problem.topic
      )
    ),

  ]


  return (

    <>

      {/* Page heading */}

      <PageHeading
        eyebrow="PRACTICE & PROGRESS"
        title="DSA Tracker"
        description="Keep your problem-solving journey organized and on track."
        action={
          <div className="heading-actions">
            <Button
              variant="secondary"
              icon={Target}
              onClick={() => onNavigate?.('DSA Analytics')}
            >
              View analytics
            </Button>
            <Button
              icon={Plus}
              disabled={
                loading || saving || Boolean(error)
              }
              onClick={() => setDialog({})}
            >
              Add problem
            </Button>
          </div>
        }
      />


      {/* Database connection status */}

      <div
        style={{
          marginBottom: '16px',
          fontSize: '13px',
          color: error
            ? '#dc2626'
            : loading
            ? '#64748b'
            : '#16a34a',
        }}
      >

        {loading
          ? 'Loading problems from database...'
          : error
          ? 'Unable to retrieve database problems'
          : '● Connected to PostgreSQL'}

      </div>


      {/* Progress metrics */}

      <div className="metric-strip">

        <div>

          <Code2 size={17} />

          <span>Total solved</span>

          <strong>{solved}</strong>

        </div>


        <div>

          <Clock3 size={17} />

          <span>In revision</span>

          <strong>{revision}</strong>

        </div>


        <div>

          <Target size={17} />

          <span>Goal progress</span>

          <strong>
            {Math.min(
              100,
              Math.round(solved / 30 * 100)
            )}%
          </strong>

        </div>


        <div className="metric-progress">

          <span>30 problem goal</span>

          <ProgressBar
            value={Math.min(
              100,
              solved / 30 * 100
            )}
          />

        </div>

      </div>


      {/* Problem library */}

      <section className="panel data-panel">

        <div className="table-toolbar">

          <div>

            <h2>Problem library</h2>

            <p>
              {problems.length} problems tracked
            </p>

          </div>


          <div className="toolbar-filters">

            <SearchBox
              value={localSearch}
              onChange={setLocalSearch}
              placeholder="Search problems..."
            />


            <FilterSelect
              label="Topic"
              value={topic}
              onChange={setTopic}
              options={topics.map((item) => ({
                value: item,
                label: item,
              }))}
            />


            <FilterSelect
              label="Difficulty"
              value={difficulty}
              onChange={setDifficulty}
              options={[
                'All difficulties',
                'Easy',
                'Medium',
                'Hard',
              ].map((item) => ({
                value: item,
                label: item,
              }))}
            />


            <FilterSelect
              label="Status"
              value={status}
              onChange={setStatus}
              options={[
                'All statuses',
                'Solved',
                'Attempted',
                'Revision',
              ].map((item) => ({
                value: item,
                label: item,
              }))}
            />

          </div>

        </div>


        {/* Loading state */}

        {loading ? (

          <div
            style={{
              padding: '40px',
              textAlign: 'center',
            }}
          >

            Loading your DSA problems...

          </div>

        ) : error ? (


          /* Error state */

          <div
            style={{
              padding: '40px',
              textAlign: 'center',
            }}
          >

            <p style={{ color: '#dc2626' }}>
              {error}
            </p>

            <Button
              onClick={() =>
                setReload((value) => value + 1)
              }
            >
              Try again
            </Button>

          </div>

        ) : problems.length ? (


          /* Problem table */

          <div className="table-scroll">

            <table>

              <thead>

                <tr>

                  <th>PROBLEM</th>

                  <th>TOPIC</th>

                  <th>DIFFICULTY</th>

                  <th>STATUS</th>

                  <th>NOTES</th>

                  <th />

                </tr>

              </thead>


              <tbody>

                {problems.map((problem) => (

                  <tr key={problem.id}>

                    <td>

                      <div className="problem-title">

                        {/^https?:\/\//i.test(
                          problem.link
                        ) ? (

                          <a
                            href={problem.link}
                            target="_blank"
                            rel="noreferrer"
                          >

                            {problem.title}

                            <ExternalLink size={12} />

                          </a>

                        ) : (

                          problem.title

                        )}

                      </div>

                    </td>


                    <td>

                      <span className="topic-chip">
                        {problem.topic}
                      </span>

                    </td>


                    <td>

                      <span
                        className={`difficulty difficulty-${problem.difficulty.toLowerCase()}`}
                      >

                        <i />

                        {problem.difficulty}

                      </span>

                    </td>


                    <td>

                      <StatusBadge>
                        {problem.status}
                      </StatusBadge>

                    </td>


                    <td className="notes-cell">

                      {problem.notes || '—'}

                    </td>


                    <td>

                      <div className="row-actions">

                        <button
                          type="button"
                          title="Edit problem"
                          disabled={saving}
                          onClick={() =>
                            setDialog({
                              item: problem,
                            })
                          }
                        >

                          Edit

                        </button>


                        <button
                          type="button"
                          className="delete-action"
                          title="Delete problem"
                          disabled={saving}
                          onClick={() =>
                            deleteProblem(problem.id)
                          }
                        >

                          <Trash2 size={15} />

                        </button>

                      </div>

                    </td>

                  </tr>

                ))}

              </tbody>

            </table>

          </div>

        ) : (


          /* Empty state */

          <EmptyState
            icon={Code2}
            title="No problems found"
            message="Add a new problem to your database or adjust your filters."
            action={
              <Button
                icon={Plus}
                disabled={saving}
                onClick={() => setDialog({})}
              >
                Add problem
              </Button>
            }
          />

        )}

      </section>


      {/* Add and edit form */}

      {dialog && (

        <FormDialog
          title={
            dialog.item
              ? 'Edit problem'
              : 'Add a problem'
          }
          fields={dsaFormFields}
          initial={dialog.item}
          onSave={saveProblem}
          onClose={() => {
            if (!saving) {
              setDialog(null)
            }
          }}
          saveLabel={
            saving
              ? 'Saving...'
              : 'Save problem'
          }
        />

      )}

    </>

  )

}