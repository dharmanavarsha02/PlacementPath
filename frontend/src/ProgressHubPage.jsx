import { useState } from 'react'
import { BarChart3, Gauge } from 'lucide-react'

import DsaAnalyticsPage from './DsaAnalyticsPage.jsx'
import ReadinessPage from './ReadinessPage.jsx'

import './HubLayout.css'

const TABS = [
  { id: 'readiness', label: 'Overall Readiness', icon: Gauge },
  { id: 'dsa-analytics', label: 'DSA Analytics & Revisions', icon: BarChart3 },
]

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
    </div>
  )
}

export default ProgressHubPage
