import { useEffect, useRef, useState } from 'react'

import {
  BriefcaseBusiness,
  Building2,
  Clock,
  ExternalLink,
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
  createApplication,
  deleteApplication,
  getApplications,
  updateApplication,
} from './services/api.js'

const statusOptions = [
  'All statuses',
  'Saved',
  'Applied',
  'Assessment scheduled',
  'Assessment completed',
  'Interview scheduled',
  'Interview completed',
  'Offer received',
  'Rejected',
  'Withdrawn',
]

const applicationFields = [
  { name: 'company_name', label: 'Company name', required: true },
  { name: 'job_role', label: 'Job role', required: true },
  { name: 'application_date', label: 'Application date', type: 'date', required: true },
  { name: 'deadline', label: 'Application deadline', type: 'date' },
  {
    name: 'status',
    label: 'Status',
    type: 'select',
    options: statusOptions.slice(1),
  },
  { name: 'resume_version_used', label: 'Resume version used', placeholder: 'e.g., SDE Internship v1' },
  { name: 'follow_up_date', label: 'Follow-up date', type: 'date' },
  { name: 'job_link', label: 'Official application link', placeholder: 'https://...' },
  { name: 'job_description', label: 'Job description (used for Company Prep)', type: 'textarea' },
  { name: 'notes', label: 'Notes / Interview schedule details', type: 'textarea' },
]

export function ApplicationsPage({
  token,
  notify,
  search = '',
  recordActivity,
  refreshApplications,
  onOpenCompanyPrep,
}) {
  const [applications, setApplications] = useState([])
  const [dialog, setDialog] = useState(null)
  const [historyId, setHistoryId] = useState(null)
  const [localSearch, setLocalSearch] = useState('')
  const [status, setStatus] = useState('All statuses')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const busy = useRef(false)

  useEffect(() => {
    let active = true
    async function loadApplications() {
      try {
        if (!token) throw new Error('Please log in first.')
        const result = await getApplications(token)
        if (!Array.isArray(result)) throw new Error('Unexpected response from backend.')
        if (active) {
          setApplications(result)
          setError('')
        }
      } catch (err) {
        if (active) setError(err.message)
      } finally {
        if (active) setLoading(false)
      }
    }
    loadApplications()
    return () => {
      active = false
    }
  }, [token, refresh])

  const query = (localSearch || search).toLowerCase()
  const filtered = applications.filter((application) => {
    const matchesSearch = Object.values(application).some((value) =>
      String(value ?? '').toLowerCase().includes(query)
    )
    const matchesStatus = status === 'All statuses' || application.status === status
    return matchesSearch && matchesStatus
  })

  async function saveApplication(values) {
    if (busy.current || !token) return
    busy.current = true
    setSaving(true)

    try {
      const payload = {
        company_name: values.company_name.trim(),
        job_role: values.job_role.trim(),
        application_date: values.application_date,
        deadline: values.deadline || null,
        status: values.status || 'Applied',
        resume_version_used: values.resume_version_used?.trim() || null,
        follow_up_date: values.follow_up_date || null,
        job_link: values.job_link?.trim() || null,
        job_description: values.job_description?.trim() || null,
        notes: values.notes?.trim() || null,
      }

      if (!payload.company_name || !payload.job_role) {
        throw new Error('Company name and job role are required.')
      }

      if (dialog?.item) {
        const updated = await updateApplication(token, dialog.item.id, payload)
        setApplications((items) => items.map((item) => (item.id === updated.id ? updated : item)))
        recordActivity?.('application-updated', `Updated ${updated.company_name} status to ${updated.status}`)
        notify?.('Application updated successfully.')
      } else {
        const created = await createApplication(token, payload)
        setApplications((items) => [created, ...items])
        recordActivity?.('application-submitted', `Tracked ${created.company_name} (${created.status})`)
        notify?.('Application added successfully.')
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

  async function removeApplication(id) {
    if (busy.current || !token) return
    if (!window.confirm('Delete this application?')) return
    busy.current = true
    setSaving(true)

    try {
      await deleteApplication(token, id)
      setApplications((items) => items.filter((item) => item.id !== id))
      notify?.('Application deleted successfully.')
      refreshApplications?.()
    } catch (err) {
      notify?.(err.message, 'error')
    } finally {
      busy.current = false
      setSaving(false)
    }
  }

  const summaryBuckets = [
    { label: 'Saved', count: applications.filter((a) => a.status === 'Saved').length },
    { label: 'Applied', count: applications.filter((a) => a.status === 'Applied').length },
    {
      label: 'Assessments',
      count: applications.filter((a) => a.status.startsWith('Assessment')).length,
    },
    {
      label: 'Interviews',
      count: applications.filter((a) => a.status.startsWith('Interview')).length,
    },
    {
      label: 'Offers',
      count: applications.filter((a) => a.status === 'Offer received' || a.status === 'Selected').length,
    },
  ]

  return (
    <>
      <PageHeading
        eyebrow="OPPORTUNITIES"
        title="Application Tracker"
        description="Track every internship and full-time application with full status history, deadlines, resume versions, and company prep."
        action={
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {onOpenCompanyPrep && (
              <Button variant="secondary" icon={Building2} onClick={onOpenCompanyPrep}>
                Company Prep
              </Button>
            )}
            <Button icon={Plus} disabled={loading || saving || !token} onClick={() => setDialog({})}>
              Add application
            </Button>
          </div>
        }
      />

      <div className="application-stats">
        {summaryBuckets.map((bucket, index) => (
          <div className="application-stat" key={bucket.label}>
            <span className={`application-stat-dot app-dot-${index % 5}`} />
            {bucket.label}
            <strong>{bucket.count}</strong>
          </div>
        ))}
      </div>

      <section className="panel data-panel">
        <div className="table-toolbar">
          <div>
            <h2>All applications</h2>
            <p>{filtered.length} tracked · PlacementPath never auto-submits applications</p>
          </div>

          <div className="toolbar-filters">
            <label className="table-search">
              <Search size={16} />
              <input
                value={localSearch}
                onChange={(event) => setLocalSearch(event.target.value)}
                placeholder="Search companies or roles..."
              />
            </label>

            <FilterSelect
              label="Application status"
              value={status}
              onChange={setStatus}
              options={statusOptions.map((item) => ({ value: item, label: item }))}
            />
          </div>
        </div>

        {loading ? (
          <p className="inline-empty">Loading applications...</p>
        ) : error ? (
          <div className="inline-empty">
            <p role="alert">{error}</p>
            <Button variant="secondary" onClick={() => setRefresh((current) => current + 1)}>
              Try again
            </Button>
          </div>
        ) : filtered.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>COMPANY &amp; ROLE</th>
                  <th>APPLIED / RESUME</th>
                  <th>DEADLINE / FOLLOW-UP</th>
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
                          {application.company_name.slice(0, 1).toUpperCase()}
                        </div>
                        <div>
                          <strong>{application.company_name}</strong>
                          <span>{application.job_role}</span>
                          {application.job_link && (
                            <a
                              href={application.job_link}
                              target="_blank"
                              rel="noopener noreferrer"
                              style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 11, color: '#5346c4', marginLeft: 6 }}
                            >
                              Portal <ExternalLink size={10} />
                            </a>
                          )}
                        </div>
                      </div>
                    </td>
                    <td>
                      <div>{application.application_date}</div>
                      {application.resume_version_used && (
                        <small style={{ color: '#6b7085' }}>Resume: {application.resume_version_used}</small>
                      )}
                    </td>
                    <td>
                      <div>{application.deadline || '—'}</div>
                      {application.follow_up_date && (
                        <small style={{ color: '#6b7085' }}>Follow-up: {application.follow_up_date}</small>
                      )}
                    </td>
                    <td>
                      <span
                        className={`status-badge status-${application.status
                          .toLowerCase()
                          .replaceAll(' ', '-')}`}
                      >
                        {application.status}
                      </span>
                      {Array.isArray(application.status_history) && application.status_history.length > 0 && (
                        <div style={{ marginTop: 4 }}>
                          <button
                            type="button"
                            style={{ border: 'none', background: 'none', color: '#5346c4', fontSize: 11, cursor: 'pointer', padding: 0 }}
                            onClick={() => setHistoryId(historyId === application.id ? null : application.id)}
                          >
                            <Clock size={10} style={{ verticalAlign: 'middle', marginRight: 3 }} />
                            History ({application.status_history.length})
                          </button>
                          {historyId === application.id && (
                            <div style={{ marginTop: 6, padding: 8, background: '#faf9ff', borderRadius: 8, fontSize: 11 }}>
                              {application.status_history.map((h, i) => (
                                <div key={i}>
                                  <strong>{h.status}</strong> · {String(h.changed_at || '').slice(0, 10)}
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </td>
                    <td className="notes-cell">{application.notes || '—'}</td>
                    <td>
                      <div className="row-actions">
                        <button
                          disabled={saving}
                          title="Edit application"
                          onClick={() => setDialog({ item: application })}
                        >
                          Edit
                        </button>
                        <button
                          className="delete-action"
                          disabled={saving}
                          title="Delete application"
                          onClick={() => removeApplication(application.id)}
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
              <Button icon={Plus} disabled={saving || !token} onClick={() => setDialog({})}>
                Add application
              </Button>
            }
          />
        )}
      </section>

      {dialog && (
        <FormDialog
          title={dialog.item ? 'Edit application' : 'Add an application'}
          fields={applicationFields}
          initial={dialog.item}
          onSave={saveApplication}
          onClose={() => {
            if (!busy.current) setDialog(null)
          }}
        />
      )}
    </>
  )
}

export default ApplicationsPage
