import { useState } from 'react'
import {
  FilePenLine,
  FileSearch,
  FileText,
  Link2,
  UserCircle2,
  Zap,
} from 'lucide-react'

import {
  CareerOverviewPanel,
  JdMatchPanel,
  ProjectWorkspacePanel,
  ResumeBuilderPanel,
} from './CareerHubPanels.jsx'
import CodingProfilesPage from './CodingProfilesPage.jsx'
import ResumeAnalyzerPage from './ResumeAnalyzerPage.jsx'
import ResumePage from './ResumePage.jsx'
import SkillsPage from './SkillsPage.jsx'

import './HubLayout.css'

const TABS = [
  { id: 'overview', label: 'Career Overview', icon: UserCircle2 },
  { id: 'resume-builder', label: 'Resume Builder', icon: FilePenLine },
  { id: 'analyzer', label: 'Resume Analysis', icon: FileSearch },
  { id: 'portfolio', label: 'Projects & Portfolio', icon: FileText },
  { id: 'coding-profiles', label: 'Coding Profiles', icon: Link2 },
  { id: 'skills', label: 'Skills', icon: Zap },
]

export function ProfileHubPage({ initialTab = 'overview', ...sharedProps }) {
  const [activeTab, setActiveTab] = useState(
    TABS.some((t) => t.id === initialTab) ? initialTab : 'overview'
  )

  return (
    <div className="hub-shell">
      <nav className="hub-tabs-bar" aria-label="My Profile & Career Hub sections">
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

      {activeTab === 'overview' && (
        <CareerOverviewPanel
          token={sharedProps.token}
          notify={sharedProps.notify}
          onNavigate={sharedProps.onNavigate}
          onSelectTab={setActiveTab}
        />
      )}
      {activeTab === 'resume-builder' && (
        <ResumeBuilderPanel token={sharedProps.token} notify={sharedProps.notify} />
      )}
      {activeTab === 'analyzer' && (
        <div className="career-stack">
          <JdMatchPanel
            token={sharedProps.token}
            notify={sharedProps.notify}
            onNavigate={sharedProps.onNavigate}
          />
          <ResumeAnalyzerPage {...sharedProps} />
        </div>
      )}
      {activeTab === 'portfolio' && (
        <div className="career-stack">
          <ProjectWorkspacePanel token={sharedProps.token} notify={sharedProps.notify} />
          <ResumePage {...sharedProps} />
        </div>
      )}
      {activeTab === 'coding-profiles' && <CodingProfilesPage {...sharedProps} />}
      {activeTab === 'skills' && <SkillsPage {...sharedProps} />}
    </div>
  )
}

export default ProfileHubPage
