import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  Building2,
  ClipboardList,
  GraduationCap,
  Layers,
  Plus,
  RefreshCw,
  ScrollText,
  ShieldCheck,
  Trash2,
  UserCheck,
  Users,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  PageHeading,
  PanelHeading,
  StatCard,
} from './components.jsx'

import {
  assignCollegeUserRoleByEmail,
  createCollegeBatch,
  createCollegeDepartment,
  createCollegeSection,
  enrollCollegeStudent,
  getAdminOverview,
  grantFacultyAssignment,
  removeCollegeEnrollment,
  revokeFacultyAssignment,
  updateCollegeUserRole,
} from './services/api.js'

import './CollegePlatform.css'

export function AdminConsolePage({ token, notify }) {
  const [tab, setTab] = useState('structure')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadTick, setReloadTick] = useState(0)

  const [deptForm, setDeptForm] = useState({ name: '', code: '' })
  const [batchForm, setBatchForm] = useState({ department_id: '', name: '', graduation_year: '2027' })
  const [sectionForm, setSectionForm] = useState({ batch_id: '', name: '' })
  const [enrollForm, setEnrollForm] = useState({
    student_email: '',
    department_id: '',
    batch_id: '',
    section_id: '',
    roll_number: '',
  })
  const [roleForm, setRoleForm] = useState({ email: '', role: 'faculty' })
  const [permForm, setPermForm] = useState({ faculty_user_id: '', batch_id: '', section_id: '' })

  const refresh = useCallback(() => setReloadTick((t) => t + 1), [])

  useEffect(() => {
    if (!token) return undefined
    let active = true
    getAdminOverview(token)
      .then((res) => {
        if (active) {
          setData(res)
          setError('')
        }
      })
      .catch((err) => {
        if (active) setError(err.message || 'Unable to load College Admin Console.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, reloadTick])

  const facultyUsers = useMemo(
    () => (data?.users || []).filter((u) => u.role === 'faculty' || u.role === 'admin'),
    [data]
  )

  const enrollBatches = useMemo(() => {
    if (!enrollForm.department_id) return data?.batches || []
    return (data?.batches || []).filter(
      (b) => String(b.department_id) === String(enrollForm.department_id)
    )
  }, [data, enrollForm.department_id])

  const enrollSections = useMemo(() => {
    if (!enrollForm.batch_id) return []
    return (data?.sections || []).filter(
      (s) => String(s.batch_id) === String(enrollForm.batch_id)
    )
  }, [data, enrollForm.batch_id])

  const permSections = useMemo(() => {
    if (!permForm.batch_id) return []
    return (data?.sections || []).filter(
      (s) => String(s.batch_id) === String(permForm.batch_id)
    )
  }, [data, permForm.batch_id])

  async function handleCreateDept(e) {
    e.preventDefault()
    try {
      await createCollegeDepartment(token, deptForm)
      notify(`Created department ${deptForm.name} (${deptForm.code.toUpperCase()}).`, 'success')
      setDeptForm({ name: '', code: '' })
      refresh()
    } catch (err) {
      notify(err.message || 'Could not create department.', 'error')
    }
  }

  async function handleCreateBatch(e) {
    e.preventDefault()
    const deptId = Number(batchForm.department_id || data?.departments?.[0]?.id || 0)
    if (!deptId) {
      notify('Create and select a department first.', 'error')
      return
    }
    try {
      await createCollegeBatch(token, {
        department_id: deptId,
        name: batchForm.name.trim(),
        graduation_year: Number(batchForm.graduation_year),
      })
      notify(`Created academic batch "${batchForm.name.trim()}".`, 'success')
      setBatchForm({ department_id: String(deptId), name: '', graduation_year: '2027' })
      refresh()
    } catch (err) {
      notify(err.message || 'Could not create batch.', 'error')
    }
  }

  async function handleCreateSection(e) {
    e.preventDefault()
    const batchId = Number(sectionForm.batch_id || data?.batches?.[0]?.id || 0)
    if (!batchId) {
      notify('Create and select a batch first.', 'error')
      return
    }
    try {
      await createCollegeSection(token, {
        batch_id: batchId,
        name: sectionForm.name.trim(),
      })
      notify(`Created section "${sectionForm.name.trim()}".`, 'success')
      setSectionForm({ batch_id: String(batchId), name: '' })
      refresh()
    } catch (err) {
      notify(err.message || 'Could not create section.', 'error')
    }
  }

  async function handleEnrollStudent(e) {
    e.preventDefault()
    const batch = (data?.batches || []).find((b) => String(b.id) === String(enrollForm.batch_id))
    const deptId = Number(enrollForm.department_id || batch?.department_id || 0)
    const batchId = Number(enrollForm.batch_id || 0)
    if (!deptId || !batchId) {
      notify('Select both department and batch.', 'error')
      return
    }
    try {
      const res = await enrollCollegeStudent(token, {
        student_email: enrollForm.student_email.trim(),
        department_id: deptId,
        batch_id: batchId,
        section_id: enrollForm.section_id ? Number(enrollForm.section_id) : null,
        roll_number: enrollForm.roll_number.trim() || null,
      })
      notify(res.message, 'success')
      setEnrollForm((f) => ({ ...f, student_email: '', roll_number: '' }))
      refresh()
    } catch (err) {
      notify(err.message || 'Could not enroll student.', 'error')
    }
  }

  async function handleRemoveEnrollment(id) {
    try {
      await removeCollegeEnrollment(token, id)
      notify('Removed student enrollment.', 'success')
      refresh()
    } catch (err) {
      notify(err.message || 'Could not remove enrollment.', 'error')
    }
  }

  async function handleAssignRoleByEmail(e) {
    e.preventDefault()
    try {
      const res = await assignCollegeUserRoleByEmail(token, roleForm)
      notify(res.message, 'success')
      setRoleForm({ email: '', role: 'faculty' })
      refresh()
    } catch (err) {
      notify(err.message || 'Could not assign role.', 'error')
    }
  }

  async function handleInlineRoleChange(userId, nextRole) {
    try {
      const res = await updateCollegeUserRole(token, userId, { role: nextRole })
      notify(res.message, 'success')
      refresh()
    } catch (err) {
      notify(err.message || 'Could not update role.', 'error')
    }
  }

  async function handleGrantFacultyPermission(e) {
    e.preventDefault()
    const facultyId = Number(permForm.faculty_user_id || facultyUsers[0]?.id || 0)
    const batchId = Number(permForm.batch_id || data?.batches?.[0]?.id || 0)
    if (!facultyId || !batchId) {
      notify('Select a faculty user and batch.', 'error')
      return
    }
    try {
      const res = await grantFacultyAssignment(token, {
        faculty_user_id: facultyId,
        batch_id: batchId,
        section_id: permForm.section_id ? Number(permForm.section_id) : null,
      })
      notify(res.message, 'success')
      setPermForm((f) => ({ ...f, section_id: '' }))
      refresh()
    } catch (err) {
      notify(err.message || 'Could not grant faculty assignment.', 'error')
    }
  }

  async function handleRevokeFacultyPermission(id) {
    try {
      await revokeFacultyAssignment(token, id)
      notify('Revoked faculty batch permission.', 'success')
      refresh()
    } catch (err) {
      notify(err.message || 'Could not revoke permission.', 'error')
    }
  }

  return (
    <div className="col-page">
      <PageHeading
        eyebrow="COLLEGE ADMINISTRATION"
        title="College Administrator Console"
        description={
          data
            ? `${data.college.name} (${data.college.code}) — manage departments, batches, enrollments, faculty permissions, and security audit logs.`
            : 'Manage institution structure, enrollments, authorized roles, and audit logs.'
        }
        action={
          <Button variant="primary" icon={RefreshCw} onClick={refresh}>
            Refresh
          </Button>
        }
      />

      {loading && !data ? (
        <section className="panel col-state-panel">
          <RefreshCw size={17} />
          <span>Loading college administration workspace...</span>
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
          <section className="col-kpi-5">
            <StatCard
              icon={Building2}
              label="Departments"
              value={data.departments.length}
              meta={data.college.code}
              accent="purple"
            />
            <StatCard
              icon={Layers}
              label="Academic Batches"
              value={data.batches.length}
              meta={`${data.sections.length} section(s)`}
              accent="blue"
            />
            <StatCard
              icon={GraduationCap}
              label="Enrolled Students"
              value={data.enrollments.length}
              meta="College-isolated records"
              accent="green"
            />
            <StatCard
              icon={UserCheck}
              label="Faculty Scopes"
              value={data.faculty_assignments.length}
              meta={`${facultyUsers.length} faculty/admin user(s)`}
              accent="amber"
            />
            <StatCard
              icon={ScrollText}
              label="Audit Events"
              value={data.audit_logs.length}
              meta="Immutable activity trail"
              accent="purple"
            />
          </section>

          <nav className="col-tabs" aria-label="Administrator console sections">
            <button
              type="button"
              className={`col-tab ${tab === 'structure' ? 'active' : ''}`}
              onClick={() => setTab('structure')}
            >
              <Building2 size={14} /> Departments & Batches
            </button>
            <button
              type="button"
              className={`col-tab ${tab === 'enrollments' ? 'active' : ''}`}
              onClick={() => setTab('enrollments')}
            >
              <GraduationCap size={14} /> Student Enrollment ({data.enrollments.length})
            </button>
            <button
              type="button"
              className={`col-tab ${tab === 'permissions' ? 'active' : ''}`}
              onClick={() => setTab('permissions')}
            >
              <ShieldCheck size={14} /> Users & Faculty Permissions
            </button>
            <button
              type="button"
              className={`col-tab ${tab === 'audit' ? 'active' : ''}`}
              onClick={() => setTab('audit')}
            >
              <ScrollText size={14} /> Audit Logs ({data.audit_logs.length})
            </button>
          </nav>

          {/* TAB 1: STRUCTURE */}
          {tab === 'structure' && (
            <>
              <section className="col-grid-3">
                <div className="panel col-panel">
                  <PanelHeading title="Add Department" subtitle="e.g., Computer Science (CSE)" />
                  <form className="col-form" onSubmit={handleCreateDept}>
                    <label>
                      <span>Department Name *</span>
                      <input
                        required
                        type="text"
                        placeholder="Computer Science & Engineering"
                        value={deptForm.name}
                        onChange={(e) => setDeptForm((f) => ({ ...f, name: e.target.value }))}
                      />
                    </label>
                    <label>
                      <span>Department Code *</span>
                      <input
                        required
                        type="text"
                        placeholder="CSE"
                        value={deptForm.code}
                        onChange={(e) => setDeptForm((f) => ({ ...f, code: e.target.value }))}
                      />
                    </label>
                    <Button type="submit" variant="primary" icon={Plus}>
                      Create Department
                    </Button>
                  </form>
                </div>

                <div className="panel col-panel">
                  <PanelHeading title="Add Academic Batch" subtitle="e.g., B.Tech CS 2027" />
                  <form className="col-form" onSubmit={handleCreateBatch}>
                    <label>
                      <span>Department *</span>
                      <select
                        required
                        value={batchForm.department_id || data.departments[0]?.id || ''}
                        onChange={(e) =>
                          setBatchForm((f) => ({ ...f, department_id: e.target.value }))
                        }
                      >
                        <option value="">Select department...</option>
                        {data.departments.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.name} ({d.code})
                          </option>
                        ))}
                      </select>
                    </label>
                    <div className="col-form-row">
                      <label>
                        <span>Batch Name *</span>
                        <input
                          required
                          type="text"
                          placeholder="B.Tech CSE 2027"
                          value={batchForm.name}
                          onChange={(e) => setBatchForm((f) => ({ ...f, name: e.target.value }))}
                        />
                      </label>
                      <label>
                        <span>Graduation Year *</span>
                        <input
                          required
                          type="number"
                          min="1900"
                          max="2100"
                          value={batchForm.graduation_year}
                          onChange={(e) =>
                            setBatchForm((f) => ({ ...f, graduation_year: e.target.value }))
                          }
                        />
                      </label>
                    </div>
                    <Button type="submit" variant="primary" icon={Plus}>
                      Create Batch
                    </Button>
                  </form>
                </div>

                <div className="panel col-panel">
                  <PanelHeading title="Add Section" subtitle="e.g., Section A, Section B" />
                  <form className="col-form" onSubmit={handleCreateSection}>
                    <label>
                      <span>Academic Batch *</span>
                      <select
                        required
                        value={sectionForm.batch_id || data.batches[0]?.id || ''}
                        onChange={(e) =>
                          setSectionForm((f) => ({ ...f, batch_id: e.target.value }))
                        }
                      >
                        <option value="">Select batch...</option>
                        {data.batches.map((b) => (
                          <option key={b.id} value={b.id}>
                            {b.name} ({b.department_name})
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      <span>Section Name *</span>
                      <input
                        required
                        type="text"
                        placeholder="Section A"
                        value={sectionForm.name}
                        onChange={(e) => setSectionForm((f) => ({ ...f, name: e.target.value }))}
                      />
                    </label>
                    <Button type="submit" variant="primary" icon={Plus}>
                      Create Section
                    </Button>
                  </form>
                </div>
              </section>

              <section className="col-grid-2">
                <div className="panel col-panel">
                  <PanelHeading title="Departments" subtitle={`${data.departments.length} configured`} />
                  {data.departments.length === 0 ? (
                    <EmptyState title="No departments yet" message="Add your first department above." />
                  ) : (
                    <div className="col-table-wrap">
                      <table className="col-table">
                        <thead>
                          <tr>
                            <th>Code</th>
                            <th>Department</th>
                            <th>Batches</th>
                            <th>Students</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.departments.map((d) => (
                            <tr key={d.id}>
                              <td><span className="col-pill">{d.code}</span></td>
                              <td><strong>{d.name}</strong></td>
                              <td>{d.batches_count}</td>
                              <td>{d.students_count}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div className="panel col-panel">
                  <PanelHeading title="Academic Batches & Sections" subtitle={`${data.batches.length} batch(es)`} />
                  {data.batches.length === 0 ? (
                    <EmptyState title="No batches yet" message="Add a batch under a department above." />
                  ) : (
                    <div className="col-table-wrap">
                      <table className="col-table">
                        <thead>
                          <tr>
                            <th>Batch</th>
                            <th>Department</th>
                            <th>Year</th>
                            <th>Sections</th>
                            <th>Students</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.batches.map((b) => (
                            <tr key={b.id}>
                              <td><strong>{b.name}</strong></td>
                              <td>{b.department_name}</td>
                              <td>{b.graduation_year}</td>
                              <td>{b.sections_count}</td>
                              <td>{b.students_count}</td>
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

          {/* TAB 2: STUDENT ENROLLMENT */}
          {tab === 'enrollments' && (
            <section className="col-grid-2">
              <div className="panel col-panel">
                <PanelHeading
                  title="Enroll Registered Student"
                  subtitle="Assign an existing student account to a department, batch, and optional section"
                />
                <form className="col-form" onSubmit={handleEnrollStudent}>
                  <label>
                    <span>Student Registered Email *</span>
                    <input
                      required
                      type="email"
                      placeholder="student@college.edu"
                      value={enrollForm.student_email}
                      onChange={(e) =>
                        setEnrollForm((f) => ({ ...f, student_email: e.target.value }))
                      }
                    />
                  </label>
                  <div className="col-form-row">
                    <label>
                      <span>Department *</span>
                      <select
                        required
                        value={enrollForm.department_id}
                        onChange={(e) =>
                          setEnrollForm((f) => ({
                            ...f,
                            department_id: e.target.value,
                            batch_id: '',
                            section_id: '',
                          }))
                        }
                      >
                        <option value="">Select department...</option>
                        {data.departments.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      <span>Academic Batch *</span>
                      <select
                        required
                        value={enrollForm.batch_id}
                        onChange={(e) =>
                          setEnrollForm((f) => ({
                            ...f,
                            batch_id: e.target.value,
                            section_id: '',
                          }))
                        }
                      >
                        <option value="">Select batch...</option>
                        {enrollBatches.map((b) => (
                          <option key={b.id} value={b.id}>
                            {b.name}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  <div className="col-form-row">
                    <label>
                      <span>Section (optional)</span>
                      <select
                        value={enrollForm.section_id}
                        onChange={(e) =>
                          setEnrollForm((f) => ({ ...f, section_id: e.target.value }))
                        }
                      >
                        <option value="">No specific section</option>
                        {enrollSections.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      <span>Roll Number (optional)</span>
                      <input
                        type="text"
                        placeholder="23CS042"
                        value={enrollForm.roll_number}
                        onChange={(e) =>
                          setEnrollForm((f) => ({ ...f, roll_number: e.target.value }))
                        }
                      />
                    </label>
                  </div>
                  <Button type="submit" variant="primary" icon={Plus}>
                    Enroll Student
                  </Button>
                </form>
              </div>

              <div className="panel col-panel">
                <PanelHeading
                  title={`Enrolled Students (${data.enrollments.length})`}
                  subtitle="Students enrolled in your college batches"
                />
                {data.enrollments.length === 0 ? (
                  <EmptyState
                    icon={Users}
                    title="No students enrolled yet"
                    message="Enroll a registered student account using the form on the left."
                  />
                ) : (
                  <div className="col-table-wrap">
                    <table className="col-table">
                      <thead>
                        <tr>
                          <th>Student</th>
                          <th>Batch / Section</th>
                          <th>Privacy</th>
                          <th>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.enrollments.map((e) => (
                          <tr key={e.id}>
                            <td>
                              <div className="col-student-name">
                                <strong>{e.student_name}</strong>
                                <small>{e.roll_number ? `${e.roll_number} · ` : ''}{e.student_email}</small>
                              </div>
                            </td>
                            <td>
                              {e.batch_name}
                              {e.section_name ? ` (${e.section_name})` : ''}
                            </td>
                            <td>
                              <span className={`col-pill ${e.share_progress_with_faculty ? 'green' : 'amber'}`}>
                                {e.share_progress_with_faculty ? 'Consented' : 'Opted Out'}
                              </span>
                            </td>
                            <td>
                              <button
                                type="button"
                                className="col-danger-btn"
                                onClick={() => handleRemoveEnrollment(e.id)}
                              >
                                <Trash2 size={12} /> Remove
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </section>
          )}

          {/* TAB 3: USERS & FACULTY PERMISSIONS */}
          {tab === 'permissions' && (
            <>
              <section className="col-grid-2">
                <div className="panel col-panel">
                  <PanelHeading
                    title="Assign User Role by Email"
                    subtitle="Promote a registered user to Faculty Coordinator or Administrator within your college"
                  />
                  <form className="col-form" onSubmit={handleAssignRoleByEmail}>
                    <label>
                      <span>Registered User Email *</span>
                      <input
                        required
                        type="email"
                        placeholder="coordinator@college.edu"
                        value={roleForm.email}
                        onChange={(e) => setRoleForm((f) => ({ ...f, email: e.target.value }))}
                      />
                    </label>
                    <label>
                      <span>Role *</span>
                      <select
                        value={roleForm.role}
                        onChange={(e) => setRoleForm((f) => ({ ...f, role: e.target.value }))}
                      >
                        <option value="faculty">Faculty / Placement Coordinator</option>
                        <option value="student">Student</option>
                        <option value="admin">College Administrator</option>
                      </select>
                    </label>
                    <Button type="submit" variant="primary" icon={ShieldCheck}>
                      Assign Role
                    </Button>
                  </form>
                </div>

                <div className="panel col-panel">
                  <PanelHeading
                    title="Grant Faculty Batch Permission"
                    subtitle="Faculty can ONLY view analytics and assign tasks for explicitly assigned batches/sections"
                  />
                  <form className="col-form" onSubmit={handleGrantFacultyPermission}>
                    <label>
                      <span>Faculty / Coordinator *</span>
                      <select
                        required
                        value={permForm.faculty_user_id || facultyUsers[0]?.id || ''}
                        onChange={(e) =>
                          setPermForm((f) => ({ ...f, faculty_user_id: e.target.value }))
                        }
                      >
                        <option value="">Select faculty member...</option>
                        {facultyUsers.map((u) => (
                          <option key={u.id} value={u.id}>
                            {u.name} ({u.email}) — {u.role}
                          </option>
                        ))}
                      </select>
                    </label>
                    <div className="col-form-row">
                      <label>
                        <span>Authorized Batch *</span>
                        <select
                          required
                          value={permForm.batch_id || data.batches[0]?.id || ''}
                          onChange={(e) =>
                            setPermForm((f) => ({
                              ...f,
                              batch_id: e.target.value,
                              section_id: '',
                            }))
                          }
                        >
                          <option value="">Select batch...</option>
                          {data.batches.map((b) => (
                            <option key={b.id} value={b.id}>
                              {b.name}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        <span>Section Scope (optional)</span>
                        <select
                          value={permForm.section_id}
                          onChange={(e) =>
                            setPermForm((f) => ({ ...f, section_id: e.target.value }))
                          }
                        >
                          <option value="">Entire Batch (All Sections)</option>
                          {permSections.map((s) => (
                            <option key={s.id} value={s.id}>
                              {s.name} only
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>
                    <Button type="submit" variant="primary" icon={UserCheck}>
                      Grant Scope Permission
                    </Button>
                  </form>
                </div>
              </section>

              <section className="col-grid-2">
                <div className="panel col-panel">
                  <PanelHeading title={`College Users (${data.users.length})`} subtitle="Role management for accounts in your college" />
                  <div className="col-table-wrap">
                    <table className="col-table">
                      <thead>
                        <tr>
                          <th>User</th>
                          <th>Enrolled Batch</th>
                          <th>Role</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.users.map((u) => (
                          <tr key={u.id}>
                            <td>
                              <div className="col-student-name">
                                <strong>{u.name}</strong>
                                <small>{u.email}</small>
                              </div>
                            </td>
                            <td>{u.enrolled_batch || '—'}</td>
                            <td>
                              <select
                                className="col-select"
                                aria-label={`Role for ${u.email}`}
                                value={u.role}
                                onChange={(e) => handleInlineRoleChange(u.id, e.target.value)}
                              >
                                <option value="student">student</option>
                                <option value="faculty">faculty</option>
                                <option value="admin">admin</option>
                              </select>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="panel col-panel">
                  <PanelHeading
                    title={`Active Faculty Assignments (${data.faculty_assignments.length})`}
                    subtitle="Explicit authorization scopes currently active"
                  />
                  {data.faculty_assignments.length === 0 ? (
                    <EmptyState
                      icon={ClipboardList}
                      title="No faculty assignments yet"
                      message="Grant a faculty member batch/section scope above."
                    />
                  ) : (
                    <div className="col-table-wrap">
                      <table className="col-table">
                        <thead>
                          <tr>
                            <th>Faculty</th>
                            <th>Authorized Scope</th>
                            <th>Action</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.faculty_assignments.map((a) => (
                            <tr key={a.id}>
                              <td>
                                <div className="col-student-name">
                                  <strong>{a.faculty_name}</strong>
                                  <small>{a.faculty_email}</small>
                                </div>
                              </td>
                              <td>
                                {a.batch_name}
                                {a.section_name ? ` · ${a.section_name}` : ' · All Sections'}
                              </td>
                              <td>
                                <button
                                  type="button"
                                  className="col-danger-btn"
                                  onClick={() => handleRevokeFacultyPermission(a.id)}
                                >
                                  <Trash2 size={12} /> Revoke
                                </button>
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

          {/* TAB 4: AUDIT LOGS */}
          {tab === 'audit' && (
            <section className="panel col-panel">
              <PanelHeading
                title="Privileged Operation Audit Logs"
                subtitle="Immutable log of role updates, enrollments, faculty permission changes, task assignments, and CSV report exports"
              />
              {data.audit_logs.length === 0 ? (
                <EmptyState
                  icon={ScrollText}
                  title="No audit events yet"
                  message="Privileged actions performed in this college will appear here automatically."
                />
              ) : (
                <div className="col-table-wrap">
                  <table className="col-table">
                    <thead>
                      <tr>
                        <th>Timestamp</th>
                        <th>Actor</th>
                        <th>Action</th>
                        <th>Target</th>
                        <th>Details</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.audit_logs.map((log) => (
                        <tr key={log.id}>
                          <td>{new Date(log.created_at).toLocaleString()}</td>
                          <td>
                            <div className="col-student-name">
                              <strong>{log.actor_email}</strong>
                              <small>{log.actor_role}</small>
                            </div>
                          </td>
                          <td><span className="col-pill">{log.action}</span></td>
                          <td>{log.target_type}{log.target_id ? ` #${log.target_id}` : ''}</td>
                          <td className="col-audit-details">
                            {JSON.stringify(log.details)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}
        </>
      ) : null}
    </div>
  )
}

export default AdminConsolePage
