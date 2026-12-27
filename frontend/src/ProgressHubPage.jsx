import { lazy, Suspense, useState } from 'react'
import { Activity, BarChart3, Flame, Gauge } from 'lucide-react'

import { PanelHeading } from './components.jsx'
import { getLearningStreak, getWeeklyActivity } from './data.js'
import DsaAnalyticsPage from './DsaAnalyticsPage.jsx'
import ReadinessPage from './ReadinessPage.jsx'

import './HubLayout.css'

const DsaChart = lazy(() =>
  import('./charts.jsx').then((module) => ({ default: module.DsaChart }))
)
const StudyChart = lazy(() =>
  import('./charts.jsx').then((module) => ({ default: module.StudyChart }))
)

const TABS = [
  { id: 'readiness', label: 'Overall Readiness', icon: Gauge },
  { id: 'dsa-analytics', label: 'DSA Analytics & Revisions', icon: BarChart3 },
  { id: 'weekly-activity', label: 'Weekly Activity Charts', icon: Activity },
]

function WeeklyActivitySection({ data }) {
  const [period, setPeriod] = useState('current')
  const activityLog = data?.activityLog || []
  const currentWeek = getWeeklyActivity(activityLog)
  const previousWeek = getWeeklyActivity(activityLog, 7)
  const activeSeries = period === 'current' ? currentWeek : previousWeek
  const streak = getLearningStreak(activityLog)
  const sessionsCount = activeSeries.reduce((sum, day) => sum + day.sessions, 0)
  const solvedCount = activeSeries.reduce((sum, day) => sum + day.problems, 0)

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <section className="panel" style={{ padding: '18px 20px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          <PanelHeading
            title="Weekly DSA & Study Session Charts"
            subtitle="Computed directly from your recorded preparation activity in PostgreSQL."
          />
          <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 12, color: '#6b7085', marginRight: 8 }}>
              <Flame size={14} color="#d97706" />
              <strong>{streak}d</strong> streak · <strong>{solvedCount}</strong> solved · <strong>{sessionsCount}</strong> sessions
            </span>
            <button
              type="button"
              className={`hub-tab-btn ${period === 'current' ? 'active' : ''}`}
              onClick={() => setPeriod('current')}
            >
              This Week
            </button>
            <button
              type="button"
              className={`hub-tab-btn ${period === 'previous' ? 'active' : ''}`}
              onClick={() => setPeriod('previous')}
            >
              Last Week
            </button>
          </div>
        </div>
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
        <section className="panel" style={{ padding: '18px 20px' }}>
          <PanelHeading
            title="DSA Problems Logged Per Day"
            subtitle="Daily count of solved DSA activities"
          />
          <div style={{ height: 220, marginTop: 12 }}>
            <Suspense fallback={<div className="page-loading">Loading chart...</div>}>
              <DsaChart data={activeSeries} />
            </Suspense>
          </div>
        </section>

        <section className="panel" style={{ padding: '18px 20px' }}>
          <PanelHeading
            title="Study Sessions & Tasks Per Day"
            subtitle="Completed tasks, revisions, and study events"
          />
          <div style={{ height: 220, marginTop: 12 }}>
            <Suspense fallback={<div className="page-loading">Loading chart...</div>}>
              <StudyChart data={activeSeries} />
            </Suspense>
          </div>
        </section>
      </div>
    </div>
  )
}

export function ProgressHubPage({ initialTab = 'readiness', ...sharedProps }) {
  const [activeTab, setActiveTab] = useState(initialTab)

  return (
    <div className="hub-shell">
      <nav className="hub-tabs-bar" aria-label="My Progress sections">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`hub-tab-btn ${activeTab === id ? 'active' : ''}`}
            onClick={() => setActiveTab(id)}
          >
            <Icon size={15} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      {activeTab === 'readiness' && <ReadinessPage {...sharedProps} />}
      {activeTab === 'dsa-analytics' && <DsaAnalyticsPage {...sharedProps} />}
      {activeTab === 'weekly-activity' && <WeeklyActivitySection data={sharedProps.data} />}
    </div>
  )
}

export default ProgressHubPage
