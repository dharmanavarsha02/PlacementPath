import { useState } from 'react'
import { BookmarkCheck, BriefcaseBusiness, Building2, Compass } from 'lucide-react'

import ApplicationsPage from './ApplicationsPage.jsx'
import { CompanyPrepPanel } from './CareerHubPanels.jsx'
import JobsPage from './JobsPage.jsx'

import './HubLayout.css'

const TABS = [
  { id: 'discover', label: 'Discover', icon: Compass },
  { id: 'saved', label: 'Saved', icon: BookmarkCheck },
  { id: 'applications', label: 'Applications', icon: BriefcaseBusiness },
  { id: 'company-prep', label: 'Company Prep', icon: Building2 },
]

export function OpportunitiesHubPage({ initialTab = 'discover', ...sharedProps }) {
  const [activeTab, setActiveTab] = useState(
    TABS.some((t) => t.id === initialTab) ? initialTab : 'discover'
  )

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
      {activeTab === 'applications' && (
        <ApplicationsPage {...sharedProps} onOpenCompanyPrep={() => setActiveTab('company-prep')} />
      )}
      {activeTab === 'company-prep' && (
        <CompanyPrepPanel
          token={sharedProps.token}
          notify={sharedProps.notify}
          onNavigate={sharedProps.onNavigate}
        />
      )}
    </div>
  )
}

export default OpportunitiesHubPage
