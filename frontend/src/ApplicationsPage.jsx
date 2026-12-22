import { useEffect, useState, useRef } from 'react'

import {
  BriefcaseBusiness,
  Plus,
  Search,
  Trash2,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  FilterSelect,
  FormDialog,
  PageHeading,
} from './components.jsx'

import {
  getApplications,
  createApplication,
  updateApplication,
  deleteApplication,
} from './services/api.js'


const statusOptions = [
  'All statuses',
  'Applied',
  'Assessment',
  'Interview',
  'Selected',
  'Rejected',
]


const applicationFields = [
  {
    name: 'company_name',
    label: 'Company name',
    required: true,
  },
  {
    name: 'job_role',
    label: 'Job role',
    required: true,
  },
  {
    name: 'application_date',
    label: 'Application date',
    type: 'date',
    required: true,
  },
  {
    name: 'deadline',
    label: 'Application deadline',
    type: 'date',
  },
  {
    name: 'status',
    label: 'Status',
    type: 'select',
    options: statusOptions.slice(1),
  },
  {
    name: 'job_link',
    label: 'Job description link',
    placeholder: 'https://...',
  },
  {
    name: 'notes',
    label: 'Notes',
    type: 'textarea',
  },
]


export function ApplicationsPage({
  token,
  notify,
  search = '',
  recordActivity,
  refreshApplications,
}) {

  const [applications, setApplications] =
    useState([])

  const [dialog, setDialog] =
    useState(null)

  const [localSearch, setLocalSearch] =
    useState('')

  const [status, setStatus] =
    useState('All statuses')

  const [loading, setLoading] =
    useState(true)

  const [error, setError] =
    useState('')

  const [saving, setSaving] =
    useState(false)

  const [refresh, setRefresh] =
    useState(0)

  const busy = useRef(false)


  // ==========================================
  // LOAD APPLICATIONS
  // ==========================================

  useEffect(() => {

    let active = true

    setLoading(true)
    setError('')

    async function loadApplications() {

      try {

        if (!token) {
          throw new Error('Please log in first.')
        }

        const result = await getApplications(token)

        if (!Array.isArray(result)) {
          throw new Error(
            'Unexpected response from backend.'
          )
        }

        if (active) {
          setApplications(result)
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

    loadApplications()

    return () => {
      active = false
    }

  }, [token, refresh])


  // ==========================================
  // SEARCH AND FILTER
  // ==========================================

  const query =
    (localSearch || search).toLowerCase()

  const filtered = applications.filter(
    (application) => {

      const matchesSearch =
        Object.values(application).some(
          (value) =>
            String(value ?? '')
              .toLowerCase()
              .includes(query)
        )

      const matchesStatus =
        status === 'All statuses' ||
        application.status === status

      return matchesSearch && matchesStatus
    }
  )


  // ==========================================
  // CREATE OR UPDATE APPLICATION
  // ==========================================

  async function saveApplication(values) {

    if (busy.current || !token) return

    busy.current = true
    setSaving(true)

    try {

      const payload = {

        company_name:
          values.company_name.trim(),

        job_role:
          values.job_role.trim(),

        application_date:
          values.application_date,

        deadline:
          values.deadline || null,

        status:
          values.status || 'Applied',

        job_link:
          values.job_link?.trim() || null,

        notes:
          values.notes?.trim() || null,

      }


      if (!payload.company_name || !payload.job_role) {

        throw new Error(
          'Company name and job role are required.'
        )
      }


      if (dialog?.item) {

        const updated = await updateApplication(
          token,
          dialog.item.id,
          payload
        )

        setApplications((items) =>

          items.map((item) =>
            item.id === updated.id
              ? updated
              : item
          )
        )

        recordActivity?.(
          'application-updated',
          `Updated ${updated.company_name} status to ${updated.status}`
        )

        notify?.(
          'Application updated successfully.'
        )

      } else {

        const created = await createApplication(
          token,
          payload
        )

        setApplications((items) => [
          created,
          ...items,
        ])

        recordActivity?.(
          'application-submitted',
          `Applied to ${created.company_name}`
        )

        notify?.(
          'Application added successfully.'
        )
      }


      refreshApplications?.()

      setDialog(null)

    } catch (err) {

      notify?.(err.message, 'error')

    } finally {

      busy.current = false
      setSaving(false)
    }
  }


  // ==========================================
  // DELETE APPLICATION
  // ==========================================

  async function removeApplication(id) {

    if (busy.current || !token) return

    if (!window.confirm('Delete this application?')) {
      return
    }

    busy.current = true
    setSaving(true)

    try {

      await deleteApplication(token, id)

      setApplications((items) =>
        items.filter((item) => item.id !== id)
      )

      notify?.(
        'Application deleted successfully.'
      )

      refreshApplications?.()

    } catch (err) {

      notify?.(err.message, 'error')

    } finally {

      busy.current = false
      setSaving(false)
    }
  }


  // ==========================================
  // APPLICATIONS INTERFACE
  // ==========================================

  return (

    <>

      <PageHeading

        eyebrow="OPPORTUNITIES"

        title="Applications"

        description="Keep every opportunity and next step in one place."

        action={

          <Button
            icon={Plus}
            disabled={loading || saving || !token}
            onClick={() => setDialog({})}
          >

            Add application

          </Button>
        }

      />


      {/* APPLICATION STATISTICS */}

      <div className="application-stats">

        {statusOptions.slice(1).map((label, index) => (

          <div
            className="application-stat"
            key={label}
          >

            <span
              className={`application-stat-dot app-dot-${index}`}
            />

            {label}

            <strong>

              {
                applications.filter(
                  (item) => item.status === label
                ).length
              }

            </strong>

          </div>

        ))}

      </div>


      <section className="panel data-panel">

        <div className="table-toolbar">

          <div>

            <h2>All applications</h2>

            <p>
              {filtered.length} opportunities tracked
            </p>

          </div>


          <div className="toolbar-filters">

            <label className="table-search">

              <Search size={16} />

              <input

                value={localSearch}

                onChange={(event) =>
                  setLocalSearch(event.target.value)
                }

                placeholder="Search companies..."

              />

            </label>


            <FilterSelect

              label="Application status"

              value={status}

              onChange={setStatus}

              options={statusOptions.map((item) => ({
                value: item,
                label: item,
              }))}

            />

          </div>

        </div>


        {/* LOADING AND ERROR STATES */}

        {loading ? (

          <p className="inline-empty">
            Loading applications...
          </p>

        ) : error ? (

          <div className="inline-empty">

            <p role="alert">
              {error}
            </p>

            <Button
              variant="secondary"
              onClick={() =>
                setRefresh((current) => current + 1)
              }
            >
              Try again
            </Button>

          </div>

        ) : filtered.length ? (

          <div className="table-scroll">

            <table>

              <thead>

                <tr>

                  <th>COMPANY & ROLE</th>

                  <th>DATE APPLIED</th>

                  <th>DEADLINE</th>

                  <th>STATUS</th>

                  <th>NOTES</th>

                  <th>ACTIONS</th>

                </tr>

              </thead>


              <tbody>

                {filtered.map((application) => (

                  <tr key={application.id}>

                    <td>

                      <div className="company-cell">

                        <div className="company-logo">

                          {application.company_name
                            .slice(0, 1)
                            .toUpperCase()}

                        </div>

                        <div>

                          <strong>
                            {application.company_name}
                          </strong>

                          <span>
                            {application.job_role}
                          </span>

                        </div>

                      </div>

                    </td>


                    <td>
                      {application.application_date}
                    </td>


                    <td>
                      {application.deadline || '—'}
                    </td>


                    <td>

                      <span
                        className={`status-badge status-${application.status
                          .toLowerCase()
                          .replaceAll(' ', '-')}`}
                      >

                        {application.status}

                      </span>

                    </td>


                    <td className="notes-cell">

                      {application.notes || '—'}

                    </td>


                    <td>

                      <div className="row-actions">

                        <button

                          disabled={saving}

                          title="Edit application"

                          onClick={() =>
                            setDialog({
                              item: application,
                            })
                          }

                        >

                          Edit

                        </button>


                        <button

                          className="delete-action"

                          disabled={saving}

                          title="Delete application"

                          onClick={() =>
                            removeApplication(
                              application.id
                            )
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

          <EmptyState

            icon={BriefcaseBusiness}

            title="No applications found"

            message="Add an opportunity or update your filters."

            action={

              <Button

                icon={Plus}

                disabled={saving || !token}

                onClick={() => setDialog({})}

              >

                Add application

              </Button>

            }

          />

        )}

      </section>


      {/* ADD AND EDIT APPLICATION FORM */}

      {dialog && (

        <FormDialog

          title={
            dialog.item
              ? 'Edit application'
              : 'Add an application'
          }

          fields={applicationFields}

          initial={dialog.item}

          onSave={saveApplication}

          onClose={() => {
            if (!busy.current) {
              setDialog(null)
            }
          }}

        />

      )}

    </>

  )
}

export default ApplicationsPage