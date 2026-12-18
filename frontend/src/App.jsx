import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import { Sparkles } from 'lucide-react'
import { Sidebar, ToastMessage, Topbar } from './components.jsx'
import { createActivityEntry, initialData, normalizeData } from './data.js'
import './App.css'

const DashboardPage = lazy(() => import('./pages.jsx').then((module) => ({ default: module.DashboardPage })))
const DsaPage = lazy(() => import('./pages.jsx').then((module) => ({ default: module.DsaPage })))
const SkillsPage = lazy(() => import('./pages.jsx').then((module) => ({ default: module.SkillsPage })))
const RoadmapPage = lazy(() => import('./pages.jsx').then((module) => ({ default: module.RoadmapPage })))
const ApplicationsPage = lazy(() => import('./pages.jsx').then((module) => ({ default: module.ApplicationsPage })))
const InterviewsPage = lazy(() => import('./pages.jsx').then((module) => ({ default: module.InterviewsPage })))
const ResumePage = lazy(() => import('./pages.jsx').then((module) => ({ default: module.ResumePage })))
const SettingsPage = lazy(() => import('./pages.jsx').then((module) => ({ default: module.SettingsPage })))

const STORAGE_KEY = 'placementpath-data-v1'

function loadData() {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (!saved) return normalizeData(initialData, initialData)
    return normalizeData(JSON.parse(saved), initialData)
  } catch (error) {
    console.error('Unable to load saved PlacementPath data:', error)
    return normalizeData(initialData, initialData)
  }
}

function App() {
  const [data, setData] = useState(loadData)
  const [page, setPage] = useState('Dashboard')
  const [search, setSearch] = useState('')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [feedback, setFeedback] = useState(null)
  const notify = useCallback((message, type = 'success') => {
    setFeedback({ id: `${Date.now()}-${Math.random()}`, message, type })
  }, [])

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(data))
    } catch (error) {
      console.error('Unable to save PlacementPath data:', error)
    }
  }, [data])

  useEffect(() => {
    if (!feedback) return undefined
    const timer = window.setTimeout(() => setFeedback(null), 3500)
    return () => window.clearTimeout(timer)
  }, [feedback])

  useEffect(() => {
    function handleShortcut(event) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        document.querySelector('.topbar-search input')?.focus()
      }
    }
    window.addEventListener('keydown', handleShortcut)
    return () => window.removeEventListener('keydown', handleShortcut)
  }, [])

  const updateData = (key, value) => setData((current) => ({ ...current, [key]: typeof value === 'function' ? value(current[key]) : value }))
  const recordActivity = (type, label) => {
    const entry = createActivityEntry(type, label)
    updateData('activityLog', (items) => [entry, ...items].slice(0, 2000))
  }
  const activeApplications = data.applications.filter((application) => ['Applied', 'Assessment', 'Interview'].includes(application.status)).length
  const sharedProps = { data, updateData, recordActivity, notify, search, onNavigate: setPage }
  const pages = {
    Dashboard: <DashboardPage {...sharedProps} />,
    'DSA Tracker': <DsaPage {...sharedProps} />,
    Skills: <SkillsPage {...sharedProps} />,
    'Learning Roadmap': <RoadmapPage {...sharedProps} />,
    Applications: <ApplicationsPage {...sharedProps} />,
    'Mock Interviews': <InterviewsPage {...sharedProps} />,
    'Resume & Portfolio': <ResumePage {...sharedProps} />,
    Settings: <SettingsPage {...sharedProps} />,
  }

  return (
    <div className={`app-shell theme-${data.profile.theme.toLowerCase()}`}>
      <Sidebar page={page} profile={data.profile} applicationsCount={activeApplications} onNavigate={setPage} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="main-area">
        <Topbar page={page} search={search} onSearch={setSearch} onMenu={() => setSidebarOpen(true)} profile={data.profile} onNavigate={setPage} />
        <main className="page-content" key={page}>
          <Suspense fallback={<div className="page-loading">Loading your workspace...</div>}>
            {pages[page]}
          </Suspense>
        </main>
        <footer className="app-footer"><span>© {new Date().getFullYear()} PlacementPath</span><span>Made for your next big step <Sparkles size={13} /></span></footer>
      </div>
      <ToastMessage key={feedback?.id} message={feedback?.message} type={feedback?.type} onClose={() => setFeedback(null)} />
    </div>
  )
}

export default App
