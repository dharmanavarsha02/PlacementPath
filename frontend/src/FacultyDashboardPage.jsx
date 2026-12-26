import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  BarChart3,
  ClipboardList,
  Code2,
  Download,
  Flame,
  Gauge,
  GraduationCap,
  Lock,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  Users,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  PageHeading,
  PanelHeading,
  ProgressBar,
  StatCard,
} from './components.jsx'

import {
  createFacultyTask,
  deleteFacultyTask,
  downloadFacultyCsvReport,
  getFacultyOverview,
} from './services/api.js'

import './CollegePlatform.css'

const ReadinessDistributionChart = lazy(() =>
  import('./charts.jsx').then((m) => ({ default: m.ReadinessDistributionChart }))
)

const TopicGapBarChart = lazy(() =>
  import('./charts.jsx').then((m) => ({ default: m.TopicGapBarChart }))
)

const INITIAL_TASK_FORM = {
  batch_id: '',
  section_id: '',
  title: '',
  task_type: 'dsa_practice',
  topic: '',
  resource_url: '',
  due_date: '',
  description: '',
}

export function FacultyDashboardPage({ token, notify }) {
  const [tab, setTab] = useState('analytics')
  const [scopeFilter, setScopeFilter] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadTick, setReloadTick] = useState(0)

  const [studentSearch, setStudentSearch] = useState('')
  const [supportOnly, setSupportOnly] = useState(false)
  const [exporting, setExporting] = useState('')

  const [taskForm, setTaskForm] = useState(INITIAL_TASK_FORM)
  const [taskSubmitting, setTaskSubmitting] = useState(false)

  const refresh = useCallback(() => setReloadTick((t) => t + 1), [])

  const parsedFilter = useMemo(() => {
    if (!scopeFilter) return { batchId: null, sectionId: null }
    const [bPart, sPart] = scopeFilter.split(':')
    return {
      batchId: bPart ? Number(bPart) : null,
      sectionId: sPart ? Number(sPart) : null,
    }
  }, [scopeFilter])

  useEffect(() => {
    if (!token) return undefined
    let active = true
    getFacultyOverview(token, parsedFilter)
      .then((res) => {
        if (active) {
          setData(res)
          setError('')
        }
      })
      .catch((err) => {
        if (active) setError(err.message || 'Unable to load Faculty Dashboard.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, parsedFilter, reloadTick])

  const authorizedScopes = useMemo(() => {
    const seen = new Map()
    for (const s of data?.authorized_scope || []) {
      const key = `${s.batch_id}:${s.section_id || ''}`
      if (!seen.has(key)) {
        seen.set(key, { ...s, key })
      }
    }
    return Array.from(seen.values())
  }, [data])

  const filteredStudents = useMemo(() => {
    const rows = data?.students || []
    const q = studentSearch.trim().toLowerCase()
    return rows.filter((row) => {
      if (supportOnly && !row.needs_support) return false
      if (!q) return true
      return (
        row.student_name.toLowerCase().includes(q) ||
        (row.roll_number || '').toLowerCase().includes(q) ||
        row.batch_name.toLowerCase().includes(q) ||
        row.target_role.toLowerCase().includes(q)
      )
    })
  }, [data, studentSearch, supportOnly])

  async function handleExportCsv(reportType) {
    setExporting(reportType)
    try {
      const filename = await downloadFacultyCsvReport(token, {
        reportType,
        batchId: parsedFilter.batchId,
        sectionId: parsedFilter.sectionId,
      })
      notify(`Exported privacy-safe CSV report: ${filename}`, 'success')
    } catch (err) {
      notify(err.message || 'Unable to export CSV report.', 'error')
    } finally {
      setExporting('')
    }
  }

  async function handleAssignTask(event) {
    event.preventDefault()
    if (taskSubmitting) return
    const selectedScopeKey = taskForm.batch_id || authorizedScopes[0]?.key || ''
    const [bPart, sPart] = String(selectedScopeKey).split(':')
    const targetBatchId = Number(bPart || 0)
    const targetSectionId = sPart ? Number(sPart) : (taskForm.section_id ? Number(taskForm.section_id) : null)

    if (!targetBatchId || !taskForm.title.trim()) {
      notify('Select an authorized batch/section scope and enter a task title.', 'error')
      return
    }

    setTaskSubmitting(true)
    try {
      const res = await createFacultyTask(token, {
        batch_id: targetBatchId,
        section_id: targetSectionId,
        title: taskForm.title.trim(),
        task_type: taskForm.task_type,
        topic: taskForm.topic.trim() || null,
        resource_url: taskForm.resource_url.trim() || null,
        due_date: taskForm.due_date || null,
        description: taskForm.description.trim() || null,
      })
      notify(res.message, 'success')
      setTaskForm(INITIAL_TASK_FORM)
      refresh()
    } catch (err) {
      notify(err.message || 'Could not assign task.', 'error')
    } finally {
      setTaskSubmitting(false)
    }
  }

  async function handleDeleteTask(taskId) {
    try {
      await deleteFacultyTask(token, taskId)
      notify('Deleted assigned preparation task.', 'success')
      refresh()
    } catch (err) {
      notify(err.message || 'Could not delete assigned task.', 'error')
    }
  }

  return (
    <div className="col-page">
      <PageHeading
        eyebrow="FACULTY & PLACEMENT COORDINATOR"
        title="Faculty Placement Dashboard"
        description={
          data
            ? `${data.college.name} (${data.college.code}) — privacy-aware preparation analytics, support alerts, assigned tasks, and CSV reports.`
            : 'Monitor authorized batch readiness, preparation gaps, and assigned milestones.'
        }
        action={
          <div className="col-header-actions">
            <select
              aria-label="Filter by authorized batch"
              className="col-select"
              value={scopeFilter}
              onChange={(e) => setScopeFilter(e.target.value)}
            >
              <option value="">All authorized batches</option>
              {authorizedScopes.map((b) => (
                <option key={b.key} value={b.key}>
                  {b.batch_name}{b.section_name ? ` · ${b.section_name}` : ''} ({b.department_name})
                </option>
              ))}
            </select>
            <Button
              variant="secondary"
              icon={Download}
              disabled={Boolean(exporting) || loading}
              onClick={() => handleExportCsv('students')}
            >
              {exporting === 'students' ? 'Exporting...' : 'Student CSV'}
            </Button>
            <Button
              variant="secondary"
              icon={Download}
              disabled={Boolean(exporting) || loading}
              onClick={() => handleExportCsv('batches')}
            >
              {exporting === 'batches' ? 'Exporting...' : 'Batch CSV'}
            </Button>
            <Button variant="primary" icon={RefreshCw} onClick={refresh}>
              Refresh
            </Button>
          </div>
        }
      />

      {loading && !data ? (
        <section className="panel col-state-panel">
          <RefreshCw size={17} />
          <span>Computing privacy-safe batch analytics from real student records...</span>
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
      ) : data ? (
        <>
          {/* PRIVACY & AUTHORIZED SCOPE BANNER */}
          <section className="col-privacy-banner">
            <div className="col-privacy-banner-copy">
              <Lock size={16} />
              <div>
                <strong>Authorized Scope & Privacy Boundary:</strong> {data.privacy_notice}
                <div className="col-scope-pills">
                  {data.authorized_scope.length > 0 ? (
                    data.authorized_scope.map((s, idx) => (
                      <span key={`${s.batch_id}-${s.section_id || 'all'}-${idx}`} className="col-pill">
                        <GraduationCap size={11} />
                        {s.batch_name}
                        {s.section_name ? ` · ${s.section_name}` : ' · All Sections'}
                      </span>
                    ))
                  ) : (
                    <span className="col-pill amber">
                      No batches assigned yet — ask your College Administrator to grant scope.
                    </span>
                  )}
                  {data.privacy_opted_out_count > 0 && (
                    <span className="col-pill muted">
                      {data.privacy_opted_out_count} student(s) opted out of progress sharing
                    </span>
                  )}
                </div>
              </div>
            </div>
          </section>

          {/* KPI STRIP */}
          <section className="col-kpi-5">
            <StatCard
              icon={Users}
              label="Authorized Students"
              value={data.consented_students_count}
              meta={`${data.total_authorized_students} enrolled in scope`}
              accent="purple"
            />
            <StatCard
              icon={Gauge}
              label="Avg Readiness"
              value={`${data.avg_readiness_score}/100`}
              meta="Real multi-pillar average"
              accent="blue"
            />
            <StatCard
              icon={Code2}
              label="Avg DSA Solved"
              value={data.avg_dsa_solved}
              meta="Per authorized student"
              accent="green"
            />
            <StatCard
              icon={Flame}
              label="Avg 30d Consistency"
              value={`${data.avg_consistency_score}%`}
              meta={
                data.avg_interview_score !== null
                  ? `Mock interview avg: ${data.avg_interview_score}%`
                  : 'No mock scores yet'
              }
              accent="amber"
            />
            <StatCard
              icon={AlertTriangle}
              label="Needs Support"
              value={data.support_needed_count}
              meta="Readiness <50 or consistency <35%"
              accent="amber"
            />
          </section>

          {/* TABS */}
          <nav className="col-tabs" aria-label="Faculty dashboard views">
            <button
              type="button"
              className={`col-tab ${tab === 'analytics' ? 'active' : ''}`}
              onClick={() => setTab('analytics')}
            >
              <BarChart3 size={14} /> Analytics & Gaps
            </button>
            <button
              type="button"
              className={`col-tab ${tab === 'students' ? 'active' : ''}`}
              onClick={() => setTab('students')}
            >
              <Users size={14} /> Student Progress & Support ({data.students.length})
            </button>
            <button
              type="button"
              className={`col-tab ${tab === 'tasks' ? 'active' : ''}`}
              onClick={() => setTab('tasks')}
            >
              <ClipboardList size={14} /> Assigned Tasks ({data.tasks.length})
            </button>
          </nav>

          {/* TAB 1: ANALYTICS & GAPS */}
          {tab === 'analytics' && (
            <>
              <section className="col-charts-grid">
                <div className="panel col-panel">
                  <PanelHeading
                    title="Placement Readiness Distribution"
                    subtitle="Number of consented students in each preparation readiness band"
                  />
                  <div className="col-chart-box">
                    <Suspense fallback={<div>Loading chart...</div>}>
                      <ReadinessDistributionChart data={data.readiness_distribution} />
                    </Suspense>
                  </div>
                </div>

                <div className="panel col-panel">
                  <PanelHeading
                    title="Top DSA Topic Preparation Gaps"
                    subtitle="Share of authorized students needing work or coverage in each core topic"
                  />
                  <div className="col-chart-box">
                    {data.topic_gaps.length > 0 ? (
                      <Suspense fallback={<div>Loading chart...</div>}>
                        <TopicGapBarChart data={data.topic_gaps} color="#6256d6" />
                      </Suspense>
                    ) : (
                      <EmptyState
                        title="No topic gaps recorded"
                        message="Enroll students into your authorized batch to view aggregated topic gaps."
                      />
                    )}
                  </div>
                </div>
              </section>

              <section className="col-charts-grid">
                <div className="panel col-panel">
                  <PanelHeading
                    title="Common Missing Technical Skills"
                    subtitle="Most frequently missing target-role benchmark skills across authorized students"
                  />
                  <div className="col-chart-box">
                    {data.skill_gaps.length > 0 ? (
                      <Suspense fallback={<div>Loading chart...</div>}>
                        <TopicGapBarChart data={data.skill_gaps} color="#e39c38" />
                      </Suspense>
                    ) : (
                      <EmptyState
                        title="No skill gaps yet"
                        message="Aggregated role skill gaps appear once students are enrolled in scope."
                      />
                    )}
                  </div>
                </div>

                <div className="panel col-panel">
                  <PanelHeading
                    title="Batch-Wise Preparation Summary"
                    subtitle="Aggregated readiness, DSA volume, consistency, and support counts per batch"
                  />
                  {data.batch_summaries.length === 0 ? (
                    <EmptyState
                      title="No batch summaries yet"
                      message="Once students are enrolled in your assigned batches, batch summaries appear here."
                    />
                  ) : (
                    <div className="col-table-wrap">
                      <table className="col-table">
                        <thead>
                          <tr>
                            <th>Batch</th>
                            <th>Students</th>
                            <th>Avg Readiness</th>
                            <th>Avg DSA</th>
                            <th>Consistency</th>
                            <th>Support</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.batch_summaries.map((b) => (
                            <tr key={b.batch_id}>
                              <td>
                                <div className="col-student-name">
                                  <strong>{b.batch_name}</strong>
                                  <small>{b.department_name} · Class of {b.graduation_year}</small>
                                </div>
                              </td>
                              <td>{b.consented_count}/{b.students_count}</td>
                              <td><strong>{b.avg_readiness_score}/100</strong></td>
                              <td>{b.avg_dsa_solved}</td>
                              <td>{b.avg_consistency_score}%</td>
                              <td>
                                <span className={`col-pill ${b.support_needed_count > 0 ? 'amber' : 'green'}`}>
                                  {b.support_needed_count}
                                </span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </section>
            </>
          )}

          {/* TAB 2: STUDENT PROGRESS & SUPPORT */}
          {tab === 'students' && (
            <section className="panel col-panel">
              <div className="col-toolbar">
                <PanelHeading
                  title="Authorized Student Progress Report"
                  subtitle="Aggregated academic preparation metrics only — private resumes and chats remain protected"
                />
                <div className="col-header-actions">
                  <div className="col-search-box">
                    <Search size={14} />
                    <input
                      type="text"
                      placeholder="Search name, roll no, batch..."
                      value={studentSearch}
                      onChange={(e) => setStudentSearch(e.target.value)}
                    />
                  </div>
                  <button
                    type="button"
                    className={`col-tab ${supportOnly ? 'active' : ''}`}
                    onClick={() => setSupportOnly((v) => !v)}
                  >
                    <AlertTriangle size={13} /> Needs support only ({data.support_needed_count})
                  </button>
                </div>
              </div>

              {filteredStudents.length === 0 ? (
                <EmptyState
                  icon={Users}
                  title="No students match this view"
                  message="Adjust your search/filter or verify students are enrolled and sharing progress."
                />
              ) : (
                <div className="col-table-wrap">
                  <table className="col-table">
                    <thead>
                      <tr>
                        <th>Student</th>
                        <th>Batch / Section</th>
                        <th>DSA</th>
                        <th>Consistency</th>
                        <th>Skills</th>
                        <th>Interviews</th>
                        <th>Resume Score</th>
                        <th>Readiness</th>
                        <th>Tasks</th>
                        <th>Academic Support</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredStudents.map((s) => (
                        <tr key={s.student_id}>
                          <td>
                            <div className="col-student-name">
                              <strong>{s.student_name}</strong>
                              <small>
                                {s.roll_number ? `Roll ${s.roll_number} · ` : ''}
                                {s.target_role}
                              </small>
                            </div>
                          </td>
                          <td>
                            {s.batch_name}
                            {s.section_name ? ` (${s.section_name})` : ''}
                          </td>
                          <td><strong>{s.dsa_solved}</strong></td>
                          <td>{s.consistency_score}% ({s.current_streak_days}d)</td>
                          <td>{s.avg_skill_proficiency}%</td>
                          <td>
                            {s.mock_average_score !== null
                              ? `${s.mock_average_score}% (${s.mock_sessions_completed})`
                              : '—'}
                          </td>
                          <td>{s.resume_readiness_score}/100</td>
                          <td>
                            <strong>{s.overall_readiness_score}/100</strong>
                            <div>
                              <small>{s.readiness_band}</small>
                            </div>
                          </td>
                          <td>
                            {s.assigned_tasks_completed}/{s.assigned_tasks_total}
                          </td>
                          <td>
                            <span className={`col-pill ${s.needs_support ? 'red' : 'green'}`}>
                              {s.needs_support ? 'Needs Support' : 'On Track'}
                            </span>
                            {s.support_reasons.length > 0 && (
                              <div className="col-support-list">
                                {s.support_reasons.slice(0, 2).map((reason) => (
                                  <span key={reason} className="col-pill muted">
                                    {reason}
                                  </span>
                                ))}
                              </div>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}

          {/* TAB 3: ASSIGNED PREPARATION TASKS */}
          {tab === 'tasks' && (
            <section className="col-grid-2">
              <div className="panel col-panel">
                <PanelHeading
                  title="Assign Preparation Task"
                  subtitle="Assign DSA practice sets or technical learning milestones with deadlines to your authorized batches"
                />
                <form className="col-form" onSubmit={handleAssignTask}>
                  <label>
                    <span>Target Authorized Batch / Section *</span>
                    <select
                      required
                      value={taskForm.batch_id || authorizedScopes[0]?.key || ''}
                      onChange={(e) => setTaskForm((f) => ({ ...f, batch_id: e.target.value }))}
                    >
                      <option value="">Select authorized scope...</option>
                      {authorizedScopes.map((b) => (
                        <option key={b.key} value={b.key}>
                          {b.batch_name}{b.section_name ? ` · ${b.section_name}` : ' · All Sections'} ({b.department_name})
                        </option>
                      ))}
                    </select>
                  </label>

                  <label>
                    <span>Task Title *</span>
                    <input
                      required
                      type="text"
                      placeholder="e.g., Complete 5 Graph BFS/DFS Problems"
                      value={taskForm.title}
                      onChange={(e) => setTaskForm((f) => ({ ...f, title: e.target.value }))}
                    />
                  </label>

                  <div className="col-form-row">
                    <label>
                      <span>Task Category</span>
                      <select
                        value={taskForm.task_type}
                        onChange={(e) => setTaskForm((f) => ({ ...f, task_type: e.target.value }))}
                      >
                        <option value="dsa_practice">DSA Practice</option>
                        <option value="learning_milestone">Technical Milestone</option>
                        <option value="interview_prep">Interview Preparation</option>
                        <option value="resume_action">Resume Action</option>
                      </select>
                    </label>

                    <label>
                      <span>Deadline (optional)</span>
                      <input
                        type="date"
                        value={taskForm.due_date}
                        onChange={(e) => setTaskForm((f) => ({ ...f, due_date: e.target.value }))}
                      />
                    </label>
                  </div>

                  <div className="col-form-row">
                    <label>
                      <span>Topic / Skill Tag</span>
                      <input
                        type="text"
                        placeholder="Graphs, SQL, OS..."
                        value={taskForm.topic}
                        onChange={(e) => setTaskForm((f) => ({ ...f, topic: e.target.value }))}
                      />
                    </label>
                    <label>
                      <span>Reference Link (optional)</span>
                      <input
                        type="url"
                        placeholder="https://cp-algorithms.com/..."
                        value={taskForm.resource_url}
                        onChange={(e) => setTaskForm((f) => ({ ...f, resource_url: e.target.value }))}
                      />
                    </label>
                  </div>

                  <label>
                    <span>Instructions</span>
                    <textarea
                      rows={3}
                      placeholder="Describe deliverables, problem focus, or evaluation criteria..."
                      value={taskForm.description}
                      onChange={(e) => setTaskForm((f) => ({ ...f, description: e.target.value }))}
                    />
                  </label>

                  <Button type="submit" variant="primary" icon={Plus} disabled={taskSubmitting}>
                    {taskSubmitting ? 'Assigning...' : 'Assign to Batch'}
                  </Button>
                </form>
              </div>

              <div className="panel col-panel">
                <PanelHeading
                  title={`Task Completion Monitor (${data.tasks.length})`}
                  subtitle="Live completion counts across consented students in each target batch"
                />
                {data.tasks.length === 0 ? (
                  <EmptyState
                    icon={ClipboardList}
                    title="No tasks assigned yet"
                    message="Create a DSA practice set or learning milestone on the left."
                  />
                ) : (
                  <div className="col-page">
                    {data.tasks.map((t) => (
                      <article key={t.id} className="col-task-card">
                        <div className="col-task-head">
                          <div>
                            <div className="col-scope-pills" style={{ marginTop: 0 }}>
                              <span className="col-pill">{t.batch_name}</span>
                              {t.section_name && <span className="col-pill muted">{t.section_name}</span>}
                              {t.due_date && <span className="col-pill amber">Due {t.due_date}</span>}
                            </div>
                            <h3>{t.title}</h3>
                          </div>
                          <button
                            type="button"
                            className="col-danger-btn"
                            onClick={() => handleDeleteTask(t.id)}
                          >
                            <Trash2 size={12} /> Delete
                          </button>
                        </div>

                        {t.description && <p className="col-task-desc">{t.description}</p>}

                        <ProgressBar
                          value={t.completion_rate}
                          color={t.completion_rate >= 70 ? 'green' : 'purple'}
                          size="small"
                        />

                        <div className="col-scope-pills" style={{ marginTop: 0 }}>
                          <span className="col-pill green">Completed: {t.completed_count}</span>
                          <span className="col-pill">In Progress: {t.in_progress_count}</span>
                          <span className="col-pill muted">Pending: {t.pending_count}</span>
                          <span className="col-pill muted">Completion: {t.completion_rate}%</span>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </div>
            </section>
          )}
        </>
      ) : null}
    </div>
  )
}

export default FacultyDashboardPage
