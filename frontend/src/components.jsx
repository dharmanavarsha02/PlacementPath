import { useState } from 'react'
import {
  AlertCircle, ArrowUpRight, BarChart3, Bell, BookOpen, BriefcaseBusiness, Check,
  CheckCircle2, ChevronDown, ChevronRight, CircleHelp, ClipboardList, Code2, Compass, FileSearch, FileText, Gauge, GraduationCap, LayoutDashboard,
  Link2, LogOut, Menu, MessageSquareText, MoreHorizontal, Search, Settings, ShieldCheck, Sparkles, Target,
  X, Zap,
} from 'lucide-react'

const navigation = [
  { label: 'Dashboard', icon: LayoutDashboard },
  { label: 'Placement Readiness', icon: Gauge },
  { label: 'DSA Tracker', icon: Code2 },
  { label: 'DSA Analytics', icon: BarChart3 },
  { label: 'AI Assistant', icon: Sparkles },
  { label: 'Coding Profiles', icon: Link2 },
  { label: 'Skills', icon: Zap },
  { label: 'Learning Roadmap', icon: Target },
  { label: 'Job Discovery', icon: Compass },
  { label: 'Applications', icon: BriefcaseBusiness },
  { label: 'Mock Interviews', icon: MessageSquareText },
  { label: 'Resume & Portfolio', icon: FileText },
  { label: 'Resume Analyzer', icon: FileSearch },
  { label: 'College Tasks', icon: ClipboardList },
  { label: 'Faculty Dashboard', icon: GraduationCap, roles: ['faculty', 'admin'] },
  { label: 'Admin Console', icon: ShieldCheck, roles: ['admin'] },
  { label: 'Settings', icon: Settings },
]

const ROLE_DISPLAY = {
  student: 'Student account',
  faculty: 'Faculty Coordinator',
  admin: 'College Administrator',
}

export function Sidebar({ page, profile, userRole = 'student', applicationsCount, onNavigate, open, onClose }) {
  const visibleNav = navigation.filter((item) => !item.roles || item.roles.includes(userRole))
  return (
    <>
      {open && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={onClose} />}
      <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark"><Sparkles size={19} strokeWidth={2.5} /></div>
          <span>Placement<span className="brand-light">Path</span></span>
          <button className="icon-button sidebar-close" aria-label="Close navigation" onClick={onClose}><X size={18} /></button>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {visibleNav.map(({ label, icon: Icon }) => (
            <button key={label} className={`nav-item ${page === label ? 'active' : ''}`} onClick={() => { onNavigate(label); onClose() }}>
              <Icon size={18} strokeWidth={1.9} /><span>{label}</span>
              {label === 'Applications' && <span className="nav-count">{applicationsCount}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-spacer" />
        <div className="sidebar-help">
          <div className="help-icon"><CircleHelp size={18} /></div>
          <div><strong>Need a hand?</strong><span>Visit our help center</span></div>
          <ArrowUpRight size={15} />
        </div>
        <div className="sidebar-profile">
          <div className="avatar">{profile.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</div>
          <div className="profile-copy"><strong>{profile.name}</strong><span>{ROLE_DISPLAY[userRole] || 'Student account'}</span></div>
          <MoreHorizontal size={19} />
        </div>
      </aside>
    </>
  )
}

export function Topbar({ page, onSearch, search, onMenu, profile, onNavigate, onLogout }) {
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  return (
    <header className="topbar">
      <div className="topbar-left">
        <button className="icon-button mobile-menu" aria-label="Open navigation" onClick={onMenu}><Menu size={21} /></button>
        <div className="breadcrumb"><span>Workspace</span><ChevronRight size={15} /><strong>{page}</strong></div>
      </div>
      <div className={`topbar-search ${searchOpen ? 'search-visible' : ''}`}>
        <Search size={17} />
        <input aria-label="Search current page" placeholder="Search anything..." value={search} onChange={(event) => onSearch(event.target.value)} />
        {search && <button className="search-clear" aria-label="Clear search" onClick={() => onSearch('')}><X size={14} /></button>}
        <kbd>⌘ K</kbd>
      </div>
      <div className="topbar-actions">
        <button className="icon-button search-mobile" aria-label="Show search" onClick={() => setSearchOpen(!searchOpen)}><Search size={19} /></button>
        <div className="popover-anchor">
          <button className="icon-button notification-button" aria-label="Notifications" onClick={() => setNotificationsOpen(!notificationsOpen)}><Bell size={19} /><i /></button>
          {notificationsOpen && <div className="top-popover notification-popover"><strong>You're all caught up</strong><span>No new notifications right now.</span><button onClick={() => setNotificationsOpen(false)}>Got it</button></div>}
        </div>
        <div className="popover-anchor">
          <button className="top-profile" onClick={() => setProfileOpen(!profileOpen)}>
            <div className="avatar avatar-small">{profile.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</div>
            <span>{profile.name.split(' ')[0]}</span><ChevronDown size={15} />
          </button>
          {profileOpen && (
            <div className="top-popover profile-popover">
              <strong>{profile.name}</strong>
              <span>{profile.email}</span>
              <button onClick={() => { onNavigate('Settings'); setProfileOpen(false) }}>Account settings</button>
              {onLogout && (
                <button className="popover-logout" onClick={() => { setProfileOpen(false); onLogout() }}>
                  Sign out
                </button>
              )}
            </div>
          )}
        </div>
        {onLogout && (
          <button
            type="button"
            className="icon-button"
            aria-label="Logout"
            title="Logout"
            onClick={onLogout}
          >
            <LogOut size={17} />
          </button>
        )}
      </div>
    </header>
  )
}

export function PageHeading({ eyebrow, title, description, action }) {
  return (
    <div className="page-heading">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {action && <div className="heading-action">{action}</div>}
    </div>
  )
}

export function Button({ children, variant = 'primary', icon: Icon, ...props }) {
  return <button className={`button button-${variant}`} {...props}>{Icon && <Icon size={16} />}{children}</button>
}

export function StatCard({ icon: Icon, label, value, meta, accent = 'purple', trend }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon stat-${accent}`}><Icon size={18} /></div>
      <div className="stat-info"><span>{label}</span><strong>{value}</strong><small>{trend && <b>{trend}</b>}{meta}</small></div>
      <div className="stat-corner"><ArrowUpRight size={15} /></div>
    </div>
  )
}

export function ProgressBar({ value, color = 'purple', size = 'normal' }) {
  const safeValue = Math.min(100, Math.max(0, Number(value) || 0))
  return <div className={`progress-track progress-${size}`}><div className={`progress-fill fill-${color}`} style={{ width: `${safeValue}%` }} /></div>
}

export function PanelHeading({ title, subtitle, action }) {
  return <div className="panel-heading"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>
}

export function EmptyState({ icon: Icon = BookOpen, title, message, action }) {
  return <div className="empty-state"><div className="empty-icon"><Icon size={20} /></div><strong>{title}</strong><p>{message}</p>{action}</div>
}

export function FormDialog({ title, fields, initial = {}, onSave, onClose, saveLabel = 'Save changes' }) {
  const [values, setValues] = useState(() => Object.fromEntries(fields.map((field) => [field.name, initial[field.name] ?? field.defaultValue ?? (field.type === 'select' ? field.options[0] : '')])))
  const [error, setError] = useState('')
  function submit(event) {
    event.preventDefault()
    const missing = fields.find((field) => field.required && !String(values[field.name] ?? '').trim())
    if (missing) {
      setError(`${missing.label} is required.`)
      return
    }
    if (values.link && !/^https?:\/\//i.test(values.link)) {
      setError('Links must start with http:// or https://.')
      return
    }
    onSave(values)
  }
  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <section className="form-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
        <div className="dialog-heading"><h2 id="dialog-title">{title}</h2><button className="icon-button" aria-label="Close dialog" onClick={onClose}><X size={19} /></button></div>
        <form onSubmit={submit}>
          <div className="dialog-fields">
            {fields.map((field) => (
              <label className={`form-field ${field.type === 'textarea' ? 'field-wide' : ''}`} key={field.name}>
                <span>{field.label}{field.required && <i> *</i>}</span>
                {field.type === 'select' ? (
                  <select value={values[field.name]} required={field.required} onChange={(event) => setValues({ ...values, [field.name]: event.target.value })}>
                    {field.options.map((option) => <option key={option} value={option}>{option}</option>)}
                  </select>
                ) : field.type === 'textarea' ? (
                  <textarea rows="3" placeholder={field.placeholder || ''} value={values[field.name]} required={field.required} onChange={(event) => setValues({ ...values, [field.name]: event.target.value })} />
                ) : (
                  <input type={field.type || 'text'} min={field.min} max={field.max} placeholder={field.placeholder || ''} value={values[field.name]} required={field.required} onChange={(event) => setValues({ ...values, [field.name]: event.target.value })} />
                )}
              </label>
            ))}
          </div>
          {error && <div className="form-error" role="alert">{error}</div>}
          <div className="dialog-actions"><Button type="button" variant="subtle" onClick={onClose}>Cancel</Button><Button type="submit" icon={Check}>{saveLabel}</Button></div>
        </form>
      </section>
    </div>
  )
}

export function FilterSelect({ value, onChange, options, label }) {
  return <label className="filter-select"><span className="sr-only">{label}</span><select value={value} onChange={(event) => onChange(event.target.value)}>{options.map((option) => <option value={option.value} key={option.value}>{option.label}</option>)}</select><ChevronDown size={14} /></label>
}

export function ToastMessage({ message, type = 'success', onClose }) {
  if (!message) return null
  const Icon = type === 'error' ? AlertCircle : CheckCircle2
  return (
    <div className={`toast-message toast-${type}`} role={type === 'error' ? 'alert' : 'status'}>
      <Icon size={17} />
      <span>{message}</span>
      <button className="toast-close" aria-label="Dismiss message" onClick={onClose}><X size={15} /></button>
    </div>
  )
}
