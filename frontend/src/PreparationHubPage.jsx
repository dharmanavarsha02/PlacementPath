import { useState } from 'react'
import { Code2, Target, Zap } from 'lucide-react'

import DsaPage from './DsaPage.jsx'
import RoadmapPage from './RoadmapPage.jsx'
import SkillsPage from './SkillsPage.jsx'

import './HubLayout.css'

const TABS = [
  { id: 'roadmap', label: 'Learning Roadmap', icon: Target },
  { id: 'dsa', label: 'DSA Practice', icon: Code2 },
  { id: 'skills', label: 'Skills', icon: Zap },
]

export function PreparationHubPage({ initialTab = 'roadmap', ...sharedProps }) {
  const [activeTab, setActiveTab] = useState(initialTab)

  return (
    <div className="hub-shell">
      <nav className="hub-tabs-bar" aria-label="My Preparation sections">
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

      {activeTab === 'roadmap' && <RoadmapPage {...sharedProps} />}
      {activeTab === 'dsa' && <DsaPage {...sharedProps} />}
      {activeTab === 'skills' && <SkillsPage {...sharedProps} />}
    </div>
  )
}

export default PreparationHubPage
