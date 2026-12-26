import { useEffect, useRef, useState } from 'react'

import {
  Award,
  CheckCircle2,
  Code2,
  FileText,
  Link2,
  Plus,
  Trash2,
} from 'lucide-react'

import {
  Button,
  PageHeading,
  PanelHeading,
} from './components.jsx'

import {
  getPortfolio,
  updatePortfolio,
  createProject,
  updateProject,
  deleteProject,
  createCertification,
  updateCertification,
  deleteCertification,
  uploadResume,
  downloadResume,
  deleteResume,
} from './services/api.js'


export function ResumePage({
  data,
  token,
  notify,
  recordActivity,
  onNavigate,
}) {

  const [portfolio, setPortfolio] = useState({
    profile: {},
    projects: [],
    certifications: [],
  })

  const [links, setLinks] = useState({
    github: '',
    linkedin: '',
  })

  const [project, setProject] = useState({
    name: '',
    detail: '',
  })

  const [certification, setCertification] = useState({
    name: '',
    issuer: '',
  })

  const [editingProject, setEditingProject] =
    useState(null)

  const [editingCertification, setEditingCertification] =
    useState(null)

  const [loading, setLoading] = useState(true)

  const [busy, setBusy] = useState(false)

  const [error, setError] = useState('')

  const [retry, setRetry] = useState(0)

  const [previewUrl, setPreviewUrl] = useState('')

  const fileInput = useRef(null)

  const busyRef = useRef(false)


  // ==========================================
  // LOAD PORTFOLIO
  // ==========================================

  useEffect(() => {

    let active = true

    async function loadPortfolio() {

      setLoading(true)
      setError('')

      try {

        const result = await getPortfolio(token)

        if (!active) return

        setPortfolio(result)

        setLinks({
          github: result.profile.github || '',
          linkedin: result.profile.linkedin || '',
        })

      } catch (error) {

        if (active) {
          setError(
            error.message || 'Unable to load portfolio.'
          )
        }

      } finally {

        if (active) setLoading(false)

      }

    }

    loadPortfolio()

    return () => {
      active = false
    }

  }, [token, retry])


  // ==========================================
  // RESUME PREVIEW
  // ==========================================

  useEffect(() => {

    let active = true

    let objectUrl = ''

    async function loadPreview() {

      if (!portfolio.profile.resume_name) {
        if (active) setPreviewUrl('')
        return
      }

      try {

        const blob = await downloadResume(token)

        if (!active) return

        objectUrl = URL.createObjectURL(blob)

        setPreviewUrl(objectUrl)

      } catch (error) {

        if (active) {
          console.error('Resume preview failed:', error)
        }

      }

    }

    loadPreview()

    return () => {

      active = false

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl)
      }

    }

  }, [token, portfolio.profile])


  // ==========================================
  // HANDLE DATABASE ACTIONS
  // ==========================================

  async function runAction(action) {

    if (busyRef.current) return

    busyRef.current = true

    setBusy(true)

    try {

      await action()

    } catch (error) {

      notify(
        error.message || 'Something went wrong.',
        'error'
      )

    } finally {

      busyRef.current = false

      setBusy(false)

    }

  }


  // ==========================================
  // SAVE PROFILE LINKS
  // ==========================================

  function saveLinks(event) {

    event.preventDefault()

    runAction(async () => {

      const result = await updatePortfolio(token, {
        github: links.github.trim() || null,
        linkedin: links.linkedin.trim() || null,
      })

      setPortfolio((current) => ({
        ...current,
        profile: result,
      }))

      setLinks({
        github: result.github || '',
        linkedin: result.linkedin || '',
      })

      recordActivity?.(
        'portfolio',
        'Updated portfolio links'
      )

      notify('Profile links saved.')

    })

  }


  // ==========================================
  // RESUME UPLOAD
  // ==========================================

  function handleFile(event) {

    const file = event.target.files?.[0]

    event.target.value = ''

    if (!file) return

    if (!file.name.toLowerCase().endsWith('.pdf')) {

      notify('Please upload a PDF file.', 'error')

      return

    }

    if (file.size > 10 * 1024 * 1024) {

      notify(
        'Resume must be smaller than 10 MB.',
        'error'
      )

      return

    }

    runAction(async () => {

      const result = await uploadResume(token, file)

      setPortfolio((current) => ({
        ...current,
        profile: {
          ...current.profile,
          resume_name: result.resume_name,
        },
      }))

      recordActivity?.(
        'portfolio',
        'Uploaded resume'
      )

      notify('Resume uploaded successfully.')

    })

  }


  // ==========================================
  // DOWNLOAD RESUME
  // ==========================================

  function handleDownload() {

    runAction(async () => {

      const blob = await downloadResume(token)

      const url = URL.createObjectURL(blob)

      const anchor = document.createElement('a')

      anchor.href = url

      anchor.download =
        portfolio.profile.resume_name || 'resume.pdf'

      document.body.appendChild(anchor)

      anchor.click()

      anchor.remove()

      setTimeout(() => URL.revokeObjectURL(url), 1000)

      notify('Resume download started.')

    })

  }


  // ==========================================
  // DELETE RESUME
  // ==========================================

  function handleDeleteResume() {

    if (!window.confirm('Delete your uploaded resume?')) {
      return
    }

    runAction(async () => {

      await deleteResume(token)

      setPortfolio((current) => ({
        ...current,
        profile: {
          ...current.profile,
          resume_name: null,
        },
      }))

      setPreviewUrl('')

      notify('Resume deleted.')

    })

  }


  // ==========================================
  // SAVE PROJECT
  // ==========================================

  function saveProject(event) {

    event.preventDefault()

    if (!project.name.trim() || !project.detail.trim()) {

      notify('Complete all project fields.', 'error')

      return

    }

    runAction(async () => {

      const payload = {
        name: project.name.trim(),
        detail: project.detail.trim(),
      }

      const result = editingProject !== null
        ? await updateProject(
            token,
            editingProject,
            payload
          )
        : await createProject(token, payload)

      setPortfolio((current) => ({
        ...current,

        projects: editingProject !== null
          ? current.projects.map((item) =>
              item.id === result.id ? result : item
            )
          : [result, ...current.projects],
      }))

      setProject({
        name: '',
        detail: '',
      })

      setEditingProject(null)

      recordActivity?.(
        'portfolio',
        `Saved project: ${result.name}`
      )

      notify('Project saved successfully.')

    })

  }


  function removeProject(id) {

    if (!window.confirm('Delete this project?')) {
      return
    }

    runAction(async () => {

      await deleteProject(token, id)

      setPortfolio((current) => ({
        ...current,
        projects: current.projects.filter(
          (item) => item.id !== id
        ),
      }))

      if (editingProject === id) {

        setEditingProject(null)

        setProject({
          name: '',
          detail: '',
        })

      }

      notify('Project deleted.')

    })

  }


  // ==========================================
  // SAVE CERTIFICATION
  // ==========================================

  function saveCertification(event) {

    event.preventDefault()

    if (
      !certification.name.trim() ||
      !certification.issuer.trim()
    ) {

      notify(
        'Complete all certification fields.',
        'error'
      )

      return

    }

    runAction(async () => {

      const payload = {
        name: certification.name.trim(),
        issuer: certification.issuer.trim(),
      }

      const result = editingCertification !== null
        ? await updateCertification(
            token,
            editingCertification,
            payload
          )
        : await createCertification(token, payload)

      setPortfolio((current) => ({
        ...current,

        certifications: editingCertification !== null
          ? current.certifications.map((item) =>
              item.id === result.id ? result : item
            )
          : [result, ...current.certifications],
      }))

      setCertification({
        name: '',
        issuer: '',
      })

      setEditingCertification(null)

      recordActivity?.(
        'portfolio',
        `Saved certification: ${result.name}`
      )

      notify('Certification saved successfully.')

    })

  }


  function removeCertification(id) {

    if (!window.confirm('Delete this certification?')) {
      return
    }

    runAction(async () => {

      await deleteCertification(token, id)

      setPortfolio((current) => ({
        ...current,
        certifications: current.certifications.filter(
          (item) => item.id !== id
        ),
      }))

      if (editingCertification === id) {

        setEditingCertification(null)

        setCertification({
          name: '',
          issuer: '',
        })

      }

      notify('Certification deleted.')

    })

  }


  // ==========================================
  // LOADING AND ERROR STATES
  // ==========================================

  if (loading) {

    return (

      <>

        <PageHeading
          eyebrow="CAREER PROFILE"
          title="Resume & Portfolio"
          description="Build and manage your professional profile."
        />

        <section className="panel">
          <p>Loading your portfolio...</p>
        </section>

      </>

    )

  }


  if (error) {

    return (

      <>

        <PageHeading
          eyebrow="CAREER PROFILE"
          title="Resume & Portfolio"
          description="Build and manage your professional profile."
        />

        <section className="panel">

          <p>{error}</p>

          <Button
            type="button"
            onClick={() => setRetry((value) => value + 1)}
          >
            Try again
          </Button>

        </section>

      </>

    )

  }


  // ==========================================
  // RESUME AND PORTFOLIO INTERFACE
  // ==========================================

  return (

    <>

      <PageHeading
        eyebrow="CAREER PROFILE"
        title="Resume & Portfolio"
        description="Showcase your skills, projects and achievements."
        action={
          <Button
            variant="secondary"
            icon={FileText}
            onClick={() => onNavigate?.('Resume Analyzer')}
          >
            Analyze resume
          </Button>
        }
      />


      <div className="resume-grid">

        {/* RESUME */}

        <section className="panel resume-upload-panel">

          <PanelHeading
            title="Your resume"
            subtitle="Upload and manage your latest resume."
          />

          <input
            ref={fileInput}
            type="file"
            accept=".pdf,application/pdf"
            hidden
            onChange={handleFile}
          />


          <div className="resume-preview">

            {previewUrl ? (

              <iframe
                src={previewUrl}
                title="Resume preview"
                width="100%"
                height="400"
                style={{ border: 'none' }}
              />

            ) : (

              <div className="resume-paper">

                <FileText size={32} />

                <h3>
                  {data?.profile?.name || 'Your name'}
                </h3>

                <p>
                  {portfolio.profile.resume_name ||
                    'Upload your resume to preview it here.'}
                </p>

              </div>

            )}

          </div>


          <p>
            {portfolio.profile.resume_name ||
              'PDF format, maximum 10 MB'}
          </p>


          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: '10px',
              marginTop: '16px',
            }}
          >

            <Button
              type="button"
              icon={FileText}
              disabled={busy}
              onClick={() => fileInput.current?.click()}
            >

              {portfolio.profile.resume_name
                ? 'Replace resume'
                : 'Upload resume'}

            </Button>


            {portfolio.profile.resume_name && (

              <>

                <Button
                  type="button"
                  disabled={busy}
                  onClick={handleDownload}
                >
                  Download
                </Button>

                <Button
                  type="button"
                  icon={Trash2}
                  disabled={busy}
                  onClick={handleDeleteResume}
                >
                  Delete
                </Button>

              </>

            )}

          </div>

        </section>


        {/* PROFILE LINKS */}

        <section className="panel profile-links-panel">

          <PanelHeading
            title="Professional profiles"
            subtitle="Connect your professional presence."
          />

          <form onSubmit={saveLinks}>

            <label className="form-field">

              <span>GitHub profile</span>

              <input
                type="url"
                placeholder="https://github.com/username"
                value={links.github}
                disabled={busy}
                onChange={(event) =>
                  setLinks((current) => ({
                    ...current,
                    github: event.target.value,
                  }))
                }
              />

            </label>


            <label className="form-field">

              <span>LinkedIn profile</span>

              <input
                type="url"
                placeholder="https://linkedin.com/in/username"
                value={links.linkedin}
                disabled={busy}
                onChange={(event) =>
                  setLinks((current) => ({
                    ...current,
                    linkedin: event.target.value,
                  }))
                }
              />

            </label>


            <Button
              type="submit"
              icon={Link2}
              disabled={busy}
            >
              Save profile links
            </Button>

          </form>


          <div
            className="privacy-note"
            style={{ marginTop: '20px' }}
          >

            <CheckCircle2 size={16} />

            <span>
              Your portfolio is saved to your account.
            </span>

          </div>

        </section>

      </div>


      {/* PROJECTS */}

      <section
        className="panel portfolio-section"
        style={{ marginTop: '24px' }}
      >

        <PanelHeading
          title="Projects"
          subtitle="Showcase your practical experience."
        />


        <form onSubmit={saveProject}>

          <div className="settings-fields">

            <label className="form-field field-wide">

              <span>Project name</span>

              <input
                required
                maxLength={200}
                disabled={busy}
                placeholder="Enter project name"
                value={project.name}
                onChange={(event) =>
                  setProject((current) => ({
                    ...current,
                    name: event.target.value,
                  }))
                }
              />

            </label>


            <label className="form-field field-wide">

              <span>Project description</span>

              <textarea
                required
                rows={3}
                maxLength={5000}
                disabled={busy}
                placeholder="Describe your project and technologies used"
                value={project.detail}
                onChange={(event) =>
                  setProject((current) => ({
                    ...current,
                    detail: event.target.value,
                  }))
                }
              />

            </label>

          </div>


          <Button
            type="submit"
            icon={Plus}
            disabled={busy}
          >

            {editingProject !== null
              ? 'Update project'
              : 'Add project'}

          </Button>


          {editingProject !== null && (

            <Button
              type="button"
              disabled={busy}
              onClick={() => {

                setEditingProject(null)

                setProject({
                  name: '',
                  detail: '',
                })

              }}
            >
              Cancel
            </Button>

          )}

        </form>


        <div style={{ marginTop: '20px' }}>

          {portfolio.projects.length === 0 && (

            <p>No projects added yet.</p>

          )}


          {portfolio.projects.map((item) => (

            <div
              key={item.id}
              className="preference-row"
            >

              <div>

                <Code2 size={20} />

                <strong>{item.name}</strong>

                <p>{item.detail}</p>

              </div>


              <div
                style={{
                  display: 'flex',
                  gap: '8px',
                }}
              >

                <Button
                  type="button"
                  disabled={busy}
                  onClick={() => {

                    setEditingProject(item.id)

                    setProject({
                      name: item.name,
                      detail: item.detail,
                    })

                  }}
                >
                  Edit
                </Button>


                <Button
                  type="button"
                  icon={Trash2}
                  disabled={busy}
                  onClick={() => removeProject(item.id)}
                >
                  Delete
                </Button>

              </div>

            </div>

          ))}

        </div>

      </section>


      {/* CERTIFICATIONS */}

      <section
        className="panel certification-section"
        style={{ marginTop: '24px' }}
      >

        <PanelHeading
          title="Certifications"
          subtitle="Highlight your learning achievements."
        />


        <form onSubmit={saveCertification}>

          <div className="settings-fields">

            <label className="form-field">

              <span>Certification name</span>

              <input
                required
                maxLength={200}
                disabled={busy}
                placeholder="Enter certification name"
                value={certification.name}
                onChange={(event) =>
                  setCertification((current) => ({
                    ...current,
                    name: event.target.value,
                  }))
                }
              />

            </label>


            <label className="form-field">

              <span>Issuing organization</span>

              <input
                required
                maxLength={200}
                disabled={busy}
                placeholder="Enter organization name"
                value={certification.issuer}
                onChange={(event) =>
                  setCertification((current) => ({
                    ...current,
                    issuer: event.target.value,
                  }))
                }
              />

            </label>

          </div>


          <Button
            type="submit"
            icon={Plus}
            disabled={busy}
          >

            {editingCertification !== null
              ? 'Update certification'
              : 'Add certification'}

          </Button>


          {editingCertification !== null && (

            <Button
              type="button"
              disabled={busy}
              onClick={() => {

                setEditingCertification(null)

                setCertification({
                  name: '',
                  issuer: '',
                })

              }}
            >
              Cancel
            </Button>

          )}

        </form>


        <div style={{ marginTop: '20px' }}>

          {portfolio.certifications.length === 0 && (

            <p>No certifications added yet.</p>

          )}


          {portfolio.certifications.map((item) => (

            <div
              key={item.id}
              className="preference-row"
            >

              <div>

                <Award size={20} />

                <strong>{item.name}</strong>

                <p>{item.issuer}</p>

              </div>


              <div
                style={{
                  display: 'flex',
                  gap: '8px',
                }}
              >

                <Button
                  type="button"
                  disabled={busy}
                  onClick={() => {

                    setEditingCertification(item.id)

                    setCertification({
                      name: item.name,
                      issuer: item.issuer,
                    })

                  }}
                >
                  Edit
                </Button>


                <Button
                  type="button"
                  icon={Trash2}
                  disabled={busy}
                  onClick={() =>
                    removeCertification(item.id)
                  }
                >
                  Delete
                </Button>

              </div>

            </div>

          ))}

        </div>

      </section>

    </>

  )

}


export default ResumePage