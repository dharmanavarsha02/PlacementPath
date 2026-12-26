import { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  Building2,
  Calendar,
  CheckCircle2,
  ClipboardList,
  ExternalLink,
  Lock,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  PageHeading,
  PanelHeading,
} from './components.jsx'

import {
  getMyCollegeEnrollment,
  updateMyAssignedTask,
  updateMyCollegePrivacy,
} from './services/api.js'

import './CollegePlatform.css'

const TASK_TYPE_LABELS = {
  dsa_practice: 'DSA Practice',
  learning_milestone: 'Learning Milestone',
  interview_prep: 'Interview Prep',
  resume_action: 'Resume Action',
}

export function CollegeTasksPage({ token, notify, refreshActivities }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadTick, setReloadTick] = useState(0)
  const [busyTaskId, setBusyTaskId] = useState(null)
  const [privacyBusy, setPrivacyBusy] = useState(false)

  const refresh = useCallback(() => setReloadTick((t) => t + 1), [])

  useEffect(() => {
    if (!token) return undefined
    let active = true
    getMyCollegeEnrollment(token)
      .then((res) => {
        if (active) {
          setData(res)
          setError('')
        }
      })
      .catch((err) => {
        if (active) setError(err.message || 'Unable to load college enrollment details.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, reloadTick])

  async function handleTogglePrivacy() {
    if (!data || privacyBusy) return
    setPrivacyBusy(true)
    try {
      const nextValue = !data.share_progress_with_faculty
      const res = await updateMyCollegePrivacy(token, nextValue)
      notify(res.message, 'success')
      refresh()
    } catch (err) {
      notify(err.message || 'Could not update privacy preference.', 'error')
    } finally {
      setPrivacyBusy(false)
    }
  }

  async function handleStatusChange(task, nextStatus) {
    setBusyTaskId(task.task_id)
    try {
      const res = await updateMyAssignedTask(token, task.task_id, {
        status: nextStatus,
        submission_note: task.submission_note || null,
      })
      notify(res.message, 'success')
      if (nextStatus === 'Completed') {
        refreshActivities?.()
      }
      refresh()
    } catch (err) {
      notify(err.message || 'Could not update task status.', 'error')
    } finally {
      setBusyTaskId(null)
    }
  }

  return (
    <div className="col-page">
      <PageHeading
        eyebrow="COLLEGE PLACEMENT WORKSPACE"
        title="College Enrollment & Assigned Tasks"
        description="View your college batch enrollment, control faculty progress-sharing privacy, and complete faculty-assigned preparation tasks."
        action={
          <Button variant="secondary" icon={RefreshCw} onClick={refresh}>
            Refresh
          </Button>
        }
      />

      {loading && !data ? (
        <section className="panel col-state-panel">
          <RefreshCw size={17} />
          <span>Loading college enrollment and assigned preparation tasks...</span>
        </section>
      ) : error ? (
        <section className="panel col-state-panel col-error-panel">
          <span>
            <AlertCircle size={16} /> {error}
          </span>
          <Button variant="secondary" onClick={refresh}>
            Try again
          </Button>
        </section>
      ) : !data?.enrolled ? (
        <section className="panel">
          <EmptyState
            icon={Building2}
            title="Using PlacementPath independently"
            message="You are not currently enrolled in a college batch. All PlacementPath student features remain 100% available. When your college runs a PlacementPath pilot, your administrator can enroll your registered email into your department and batch."
          />
        </section>
      ) : (
        <>
          <section className="panel col-panel">
            <PanelHeading
              title={`${data.college_name} (${data.college_code})`}
              subtitle={`${data.department_name} · ${data.batch_name}${data.section_name ? ` · ${data.section_name}` : ''}${data.roll_number ? ` · Roll ${data.roll_number}` : ''}`}
              action={
                <span className={`col-pill ${data.share_progress_with_faculty ? 'green' : 'amber'}`}>
                  <ShieldCheck size={12} />
                  {data.share_progress_with_faculty ? 'Sharing aggregated progress' : 'Faculty sharing paused'}
                </span>
              }
            />

            <div className="col-privacy-banner">
              <div className="col-privacy-banner-copy">
                <Lock size={16} />
                <div>
                  <strong>Privacy Control:</strong> Authorized faculty coordinators can only see
                  aggregated preparation metrics (DSA solved count, readiness score, consistency,
                  and assigned task completion). Your uploaded resume PDFs, AI Mentor chats, and
                  mock interview transcripts are <strong>never</strong> shared.
                </div>
              </div>
              <Button
                variant="secondary"
                disabled={privacyBusy}
                onClick={handleTogglePrivacy}
              >
                {data.share_progress_with_faculty ? 'Pause sharing' : 'Enable sharing'}
              </Button>
            </div>
          </section>

          <section className="panel col-panel">
            <PanelHeading
              title={`Faculty-Assigned Preparation Tasks (${data.tasks.length})`}
              subtitle="DSA practice sets, technical milestones, and deadlines assigned to your batch/section"
            />

            {data.tasks.length === 0 ? (
              <EmptyState
                icon={ClipboardList}
                title="No assigned tasks yet"
                message="Your faculty coordinator has not assigned any preparation tasks to your batch yet."
              />
            ) : (
              <div className="col-page">
                {data.tasks.map((task) => {
                  const busy = busyTaskId === task.task_id
                  return (
                    <article key={task.task_id} className="col-task-card">
                      <div className="col-task-head">
                        <div>
                          <div className="col-scope-pills" style={{ marginTop: 0 }}>
                            <span className="col-pill">
                              {TASK_TYPE_LABELS[task.task_type] || task.task_type}
                            </span>
                            {task.topic && <span className="col-pill muted">{task.topic}</span>}
                            {task.due_date && (
                              <span className="col-pill amber">
                                <Calendar size={11} /> Due {task.due_date}
                              </span>
                            )}
                          </div>
                          <h3>{task.title}</h3>
                        </div>
                        <span
                          className={`col-pill ${
                            task.status === 'Completed'
                              ? 'green'
                              : task.status === 'In Progress'
                                ? ''
                                : 'muted'
                          }`}
                        >
                          {task.status === 'Completed' && <CheckCircle2 size={12} />}
                          {task.status}
                        </span>
                      </div>

                      {task.description && <p className="col-task-desc">{task.description}</p>}

                      <div className="col-task-footer">
                        <div className="col-scope-pills" style={{ marginTop: 0 }}>
                          <span className="col-pill muted">
                            Assigned by {task.assigned_by_name}
                          </span>
                          {task.resource_url && (
                            <a
                              href={task.resource_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="col-pill"
                              style={{ textDecoration: 'none' }}
                            >
                              Open resource <ExternalLink size={11} />
                            </a>
                          )}
                        </div>

                        <div className="col-status-btns">
                          {['Pending', 'In Progress', 'Completed'].map((st) => (
                            <button
                              key={st}
                              type="button"
                              disabled={busy}
                              className={`col-status-btn ${task.status === st ? 'active' : ''} ${
                                st === 'Completed' ? 'done' : ''
                              }`}
                              onClick={() => handleStatusChange(task, st)}
                            >
                              {st}
                            </button>
                          ))}
                        </div>
                      </div>
                    </article>
                  )
                })}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  )
}

export default CollegeTasksPage
