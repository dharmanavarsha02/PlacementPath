export const trackedActivityTypes = [
  'problem-solved',
  'task-completed',
  'skill-updated',
  'milestone-completed',
  'interview-question-completed',
]

export function getDateKey(value = new Date()) {
  const date = new Date(value)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function createActivityEntry(type, label, date = new Date()) {
  const timestamp = new Date(date).toISOString()
  return {
    id: globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`,
    type,
    label,
    date: getDateKey(date),
    timestamp,
  }
}

function createSampleActivity() {
  const samples = [
    [0, 'task-completed', 'Completed a daily preparation task'],
    [0, 'application-submitted', 'Applied to CRED'],
    [1, 'problem-solved', 'Solved Two Sum'],
    [2, 'interview-question-completed', 'Completed a DSA interview question'],
    [3, 'task-completed', 'Completed a daily preparation task'],
    [4, 'problem-solved', 'Solved Longest Substring Without Repeating Characters'],
    [5, 'skill-updated', 'Updated JavaScript proficiency'],
    [6, 'task-completed', 'Completed a daily preparation task'],
  ]
  return samples.map(([daysAgo, type, label], index) => {
    const date = new Date()
    date.setDate(date.getDate() - daysAgo)
    date.setHours(10 + index, 0, 0, 0)
    return { id: `seed-activity-${index}`, type, label, date: getDateKey(date), timestamp: date.toISOString() }
  })
}

export function getLearningStreak(activityLog, now = new Date()) {
  const activeDates = new Set(
    activityLog
      .filter((entry) => trackedActivityTypes.includes(entry.type))
      .map((entry) => entry.date),
  )
  const cursor = new Date(now)
  cursor.setHours(12, 0, 0, 0)
  if (!activeDates.has(getDateKey(cursor))) cursor.setDate(cursor.getDate() - 1)

  let streak = 0
  while (activeDates.has(getDateKey(cursor))) {
    streak += 1
    cursor.setDate(cursor.getDate() - 1)
  }
  return streak
}

export function getWeeklyActivity(activityLog, offsetDays = 0, now = new Date()) {
  const today = new Date(now)
  today.setHours(12, 0, 0, 0)
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(today)
    date.setDate(today.getDate() - offsetDays - (6 - index))
    const key = getDateKey(date)
    const entries = activityLog.filter((entry) => entry.date === key)
    return {
      date: key,
      day: date.toLocaleDateString('en-US', { weekday: 'short' }),
      problems: entries.filter((entry) => entry.type === 'problem-solved').length,
      sessions: entries.filter((entry) => trackedActivityTypes.includes(entry.type)).length,
    }
  })
}

function isRecord(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function normalizeArray(value, fallback, validate) {
  if (!Array.isArray(value)) return fallback
  return value.filter((item) => isRecord(item) && validate(item))
}

export function normalizeData(value, defaults) {
  const base = JSON.parse(JSON.stringify(defaults))
  const input = isRecord(value) ? value : {}
  const inputProfile = isRecord(input.profile) ? input.profile : {}
  const inputPreferences = isRecord(input.preferences) ? input.preferences : {}
  const validTasks = normalizeArray(input.tasks, base.tasks, (item) => typeof item.id === 'string' && typeof item.title === 'string')
    .map((item) => ({
      ...item,
      done: Boolean(item.done),
      due: typeof item.due === 'string' ? item.due : 'Today',
      completedAt: typeof item.completedAt === 'string' ? item.completedAt : null,
    }))
  const validProblems = normalizeArray(input.problems, base.problems, (item) => typeof item.id === 'string' && typeof item.title === 'string')
    .map((item) => ({
      ...item,
      topic: typeof item.topic === 'string' ? item.topic : 'Other',
      difficulty: ['Easy', 'Medium', 'Hard'].includes(item.difficulty) ? item.difficulty : 'Easy',
      status: ['Solved', 'Attempted', 'Revision'].includes(item.status) ? item.status : 'Attempted',
      link: typeof item.link === 'string' ? item.link : '',
      notes: typeof item.notes === 'string' ? item.notes : '',
    }))
  const validSkills = normalizeArray(input.skills, base.skills, (item) => typeof item.id === 'string' && typeof item.name === 'string')
    .map((item) => ({
      ...item,
      level: Math.min(100, Math.max(0, Number(item.level) || 0)),
      status: item.status === 'Completed' ? 'Completed' : 'Learning',
    }))
  const validApplications = normalizeArray(input.applications, base.applications, (item) => typeof item.id === 'string' && typeof item.company === 'string' && typeof item.role === 'string')
    .map((item) => ({
      ...item,
      status: ['Applied', 'Assessment', 'Interview', 'Selected', 'Rejected'].includes(item.status) ? item.status : 'Applied',
      date: typeof item.date === 'string' ? item.date : '',
      deadline: typeof item.deadline === 'string' ? item.deadline : '',
      link: typeof item.link === 'string' ? item.link : '',
      notes: typeof item.notes === 'string' ? item.notes : '',
    }))
  const inputRoadmap = isRecord(input.roadmap) ? input.roadmap : {}
  const milestones = normalizeArray(inputRoadmap.milestones, base.roadmap.milestones, (item) => typeof item.id === 'string' && typeof item.title === 'string')
    .map((item) => ({ ...item, week: typeof item.week === 'string' ? item.week : 'Week 1', done: Boolean(item.done) }))
  const inputPortfolio = isRecord(input.portfolio) ? input.portfolio : {}
  const projects = normalizeArray(inputPortfolio.projects, base.portfolio.projects, (item) => typeof item.id === 'string' && typeof item.name === 'string')
    .map((item) => ({ ...item, detail: typeof item.detail === 'string' ? item.detail : '' }))
  const certifications = normalizeArray(inputPortfolio.certifications, base.portfolio.certifications, (item) => typeof item.id === 'string' && typeof item.name === 'string')
    .map((item) => ({ ...item, issuer: typeof item.issuer === 'string' ? item.issuer : '' }))
  const activityLog = normalizeArray(input.activityLog, base.activityLog, (item) =>
    typeof item.id === 'string' && typeof item.type === 'string' && typeof item.date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(item.date))
    .map((item) => ({ ...item, label: typeof item.label === 'string' ? item.label : item.type, timestamp: typeof item.timestamp === 'string' ? item.timestamp : `${item.date}T12:00:00.000Z` }))

  return {
    ...base,
    ...input,
    profile: {
      ...base.profile,
      ...Object.fromEntries(Object.entries(inputProfile).filter(([key, item]) =>
        key in base.profile && typeof item === 'string')),
      theme: ['Light', 'Dark'].includes(inputProfile.theme) ? inputProfile.theme : base.profile.theme,
    },
    preferences: {
      ...base.preferences,
      ...Object.fromEntries(Object.entries(inputPreferences).filter(([key, item]) =>
        key in base.preferences && typeof item === 'boolean')),
    },
    tasks: validTasks,
    problems: validProblems,
    skills: validSkills,
    applications: validApplications,
    roadmap: {
      ...base.roadmap,
      ...inputRoadmap,
      milestones,
      role: typeof inputRoadmap.role === 'string' ? inputRoadmap.role : base.roadmap.role,
      level: typeof inputRoadmap.level === 'string' ? inputRoadmap.level : base.roadmap.level,
      hours: Math.min(12, Math.max(1, Number(inputRoadmap.hours) || base.roadmap.hours)),
      duration: Math.min(52, Math.max(1, Number(inputRoadmap.duration) || base.roadmap.duration)),
    },
    completedQuestions: Array.isArray(input.completedQuestions) ? input.completedQuestions.filter((item) => typeof item === 'string') : base.completedQuestions,
    portfolio: {
      ...base.portfolio,
      ...inputPortfolio,
      github: typeof inputPortfolio.github === 'string' ? inputPortfolio.github : base.portfolio.github,
      linkedin: typeof inputPortfolio.linkedin === 'string' ? inputPortfolio.linkedin : base.portfolio.linkedin,
      resumeName: typeof inputPortfolio.resumeName === 'string' ? inputPortfolio.resumeName : '',
      projects,
      certifications,
    },
    activityLog,
  }
}

export const initialData = {
  profile: {
    name: 'Aarav Sharma',
    email: 'aarav.sharma@email.com',
    college: 'National Institute of Technology, Jaipur',
    graduationYear: '2026',
    targetRole: 'Frontend Developer',
    theme: 'Light',
  },
  preferences: {
    weeklyReminders: true,
    applicationUpdates: true,
  },
  activityLog: createSampleActivity(),
  tasks: [
    { id: 't1', title: 'Solve 2 sliding window problems', done: false, due: 'Today' },
    { id: 't2', title: 'Review React hooks and effects', done: false, due: 'Today' },
    { id: 't3', title: 'Revise DBMS normalization notes', done: true, due: 'Today' },
  ],
  problems: [
    { id: 'p1', title: 'Two Sum', topic: 'Arrays', difficulty: 'Easy', status: 'Solved', link: 'https://leetcode.com/problems/two-sum/', notes: 'Hash map approach' },
    { id: 'p2', title: 'Longest Substring Without Repeating Characters', topic: 'Strings', difficulty: 'Medium', status: 'Solved', link: 'https://leetcode.com/problems/longest-substring-without-repeating-characters/', notes: 'Sliding window' },
    { id: 'p3', title: 'Reverse Linked List', topic: 'Linked List', difficulty: 'Easy', status: 'Revision', link: '', notes: 'Review iterative and recursive methods' },
    { id: 'p4', title: 'Binary Tree Level Order Traversal', topic: 'Trees', difficulty: 'Medium', status: 'Attempted', link: '', notes: '' },
  ],
  skills: [
    { id: 's1', name: 'Data Structures & Algorithms', level: 68, status: 'Learning' },
    { id: 's2', name: 'JavaScript', level: 82, status: 'Learning' },
    { id: 's3', name: 'React', level: 64, status: 'Learning' },
    { id: 's4', name: 'SQL & DBMS', level: 72, status: 'Learning' },
    { id: 's5', name: 'HTML & CSS', level: 90, status: 'Completed' },
    { id: 's6', name: 'Git & GitHub', level: 76, status: 'Learning' },
  ],
  applications: [
    { id: 'a1', company: 'Razorpay', role: 'Frontend Engineer Intern', date: '2025-02-20', deadline: '2025-03-10', status: 'Assessment', link: '', notes: 'Online assessment received' },
    { id: 'a2', company: 'Atlassian', role: 'Software Engineer Intern', date: '2025-02-18', deadline: '2025-03-15', status: 'Applied', link: '', notes: '' },
    { id: 'a3', company: 'CRED', role: 'Frontend Developer Intern', date: '2025-02-12', deadline: '2025-03-05', status: 'Interview', link: '', notes: 'Technical round on March 4' },
  ],
  roadmap: {
    role: 'Frontend Developer',
    level: 'Intermediate',
    hours: 3,
    duration: 12,
    milestones: [
      { id: 'm1', title: 'Strengthen JavaScript fundamentals', week: 'Week 1–2', done: true },
      { id: 'm2', title: 'Build accessible React interfaces', week: 'Week 3–4', done: true },
      { id: 'm3', title: 'Practice DSA patterns', week: 'Week 5–7', done: false },
      { id: 'm4', title: 'Ship portfolio-ready projects', week: 'Week 8–10', done: false },
      { id: 'm5', title: 'Interview practice & revision', week: 'Week 11–12', done: false },
    ],
  },
  completedQuestions: [],
  portfolio: {
    github: 'https://github.com/aarav-sharma',
    linkedin: 'https://linkedin.com/in/aarav-sharma',
    resumeName: '',
    projects: [
      { id: 'pr1', name: 'CampusConnect', detail: 'A student community platform built with React and Firebase.' },
      { id: 'pr2', name: 'ShopSmart', detail: 'A responsive e-commerce experience with product filters.' },
    ],
    certifications: [
      { id: 'c1', name: 'Meta Front-End Developer', issuer: 'Meta · Coursera' },
      { id: 'c2', name: 'SQL for Data Science', issuer: 'University of California, Davis' },
    ],
  },
}

export const interviewQuestions = {
  Java: [
    { id: 'j1', question: 'What is the difference between an interface and an abstract class?', answer: 'An interface defines a contract that classes can implement, while an abstract class can share state and concrete behavior. A class can implement multiple interfaces but extend only one class.' },
    { id: 'j2', question: 'How does the Java garbage collector work?', answer: 'The garbage collector identifies objects that are no longer reachable from GC roots and reclaims their memory. Modern collectors use generations and compacting strategies to balance throughput and pause time.' },
  ],
  DSA: [
    { id: 'd1', question: 'When would you use a sliding window?', answer: 'Use sliding window for contiguous subarray or substring problems where you can update a window incrementally as its boundaries move, often reducing a nested-loop solution to O(n).' },
    { id: 'd2', question: 'What is the time complexity of searching a balanced BST?', answer: 'Search is O(log n) on average and in the worst case when the tree remains balanced. In an unbalanced tree it can degrade to O(n).' },
  ],
  DBMS: [
    { id: 'db1', question: 'What is database normalization?', answer: 'Normalization organizes relational data to reduce duplication and update anomalies. Common stages include 1NF, 2NF, and 3NF, each enforcing stronger structural constraints.' },
    { id: 'db2', question: 'Explain ACID properties.', answer: 'Atomicity, Consistency, Isolation, and Durability describe the guarantees of reliable transactions.' },
  ],
  'Operating Systems': [
    { id: 'os1', question: 'What is the difference between a process and a thread?', answer: 'A process has its own address space and resources. Threads are execution units within a process and share its memory, making communication efficient but requiring synchronization.' },
    { id: 'os2', question: 'What is a deadlock?', answer: 'A deadlock occurs when processes wait indefinitely for resources held by one another. The four necessary conditions are mutual exclusion, hold and wait, no preemption, and circular wait.' },
  ],
  'Computer Networks': [
    { id: 'cn1', question: 'How does TCP differ from UDP?', answer: 'TCP provides ordered, reliable delivery with connection management and retransmission. UDP is connectionless with lower overhead but does not guarantee delivery or ordering.' },
  ],
  SQL: [
    { id: 'sql1', question: 'What is the difference between WHERE and HAVING?', answer: 'WHERE filters rows before grouping; HAVING filters the groups produced by GROUP BY and can use aggregate conditions.' },
  ],
  'HR Questions': [
    { id: 'hr1', question: 'Tell me about a project you are proud of.', answer: 'Structure your response around the problem, your specific contribution, key technical decisions, measurable impact, and what you learned.' },
    { id: 'hr2', question: 'Why are you interested in this role?', answer: 'Connect the role’s work and team to your strengths and goals, then support that connection with a specific example from your preparation or projects.' },
  ],
}
