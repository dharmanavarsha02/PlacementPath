import { useState } from 'react'
import { BookmarkCheck, BriefcaseBusiness, Compass } from 'lucide-react'

import ApplicationsPage from './ApplicationsPage.jsx'
import JobsPage from './JobsPage.jsx'

import './HubLayout.css'

const TABS = [
  { id: 'discover', label: 'Discover', icon: Compass },
  { id: 'saved', label: 'Saved', icon: BookmarkCheck },
  { id: 'applications', label: 'Applications', icon: BriefcaseBusiness },
]

export function OpportunitiesHubPage({ initialTab = 'discover', ...sharedProps }) {
  const [activeTab, setActiveTab] = useState(initialTab)

  return (
    <div className="hub-shell">
      <nav className="hub-tabs-bar" aria-label="Opportunities sections">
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

      {activeTab === 'discover' && (
        <JobsPage key="discover" {...sharedProps} initialSavedOnly={false} />
      )}
      {activeTab === 'saved' && (
        <JobsPage key="saved" {...sharedProps} initialSavedOnly />
      )}
      {activeTab === 'applications' && <ApplicationsPage {...sharedProps} />}
    </div>
  )
}

export default OpportunitiesHubPage
