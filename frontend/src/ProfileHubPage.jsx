import { useState } from 'react'
import { FileSearch, FileText, Link2, Zap } from 'lucide-react'

import CodingProfilesPage from './CodingProfilesPage.jsx'
import ResumeAnalyzerPage from './ResumeAnalyzerPage.jsx'
import ResumePage from './ResumePage.jsx'
import SkillsPage from './SkillsPage.jsx'

import './HubLayout.css'

const TABS = [
  { id: 'portfolio', label: 'Resume & Portfolio', icon: FileText },
  { id: 'analyzer', label: 'Resume Analysis', icon: FileSearch },
  { id: 'coding-profiles', label: 'Coding Profiles', icon: Link2 },
  { id: 'skills', label: 'Skills', icon: Zap },
]

export function ProfileHubPage({ initialTab = 'portfolio', ...sharedProps }) {
  const [activeTab, setActiveTab] = useState(initialTab)

  return (
    <div className="hub-shell">
      <nav className="hub-tabs-bar" aria-label="My Profile sections">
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

      {activeTab === 'portfolio' && <ResumePage {...sharedProps} />}
      {activeTab === 'analyzer' && <ResumeAnalyzerPage {...sharedProps} />}
      {activeTab === 'coding-profiles' && <CodingProfilesPage {...sharedProps} />}
      {activeTab === 'skills' && <SkillsPage {...sharedProps} />}
    </div>
  )
}

export default ProfileHubPage
