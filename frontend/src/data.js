export const trackedActivityTypes = [
  'problem-solved',
  'task-completed',
  'skill-updated',
  'milestone-completed',
  'interview-question-completed',
]


// ==========================================
// DATE UTILITIES
// ==========================================

export function getDateKey(value = new Date()) {

  const date = new Date(value)

  const year = date.getFullYear()

  const month = String(
    date.getMonth() + 1
  ).padStart(2, '0')

  const day = String(
    date.getDate()
  ).padStart(2, '0')

  return `${year}-${month}-${day}`

}


// ==========================================
// CREATE ACTIVITY ENTRY
// ==========================================

export function createActivityEntry(
  type,
  label,
  date = new Date()
) {

  const timestamp = new Date(date).toISOString()

  return {

    id:
      globalThis.crypto?.randomUUID?.() ||
      `${Date.now()}-${Math.random().toString(16).slice(2)}`,

    type,

    label,

    date: getDateKey(date),

    timestamp,

  }

}


// ==========================================
// LEARNING STREAK
// ==========================================

export function getLearningStreak(
  activityLog = [],
  now = new Date()
) {

  const activeDates = new Set(

    activityLog

      .filter((entry) =>
        trackedActivityTypes.includes(entry.type)
      )

      .map((entry) => entry.date)

  )

  const cursor = new Date(now)

  cursor.setHours(12, 0, 0, 0)

  if (!activeDates.has(getDateKey(cursor))) {

    cursor.setDate(cursor.getDate() - 1)

  }

  let streak = 0

  while (activeDates.has(getDateKey(cursor))) {

    streak += 1

    cursor.setDate(cursor.getDate() - 1)

  }

  return streak

}


// ==========================================
// WEEKLY ACTIVITY
// ==========================================

export function getWeeklyActivity(
  activityLog = [],
  offsetDays = 0,
  now = new Date()
) {

  const today = new Date(now)

  today.setHours(12, 0, 0, 0)

  return Array.from(
    { length: 7 },
    (_, index) => {

      const date = new Date(today)

      date.setDate(
        today.getDate() - offsetDays - (6 - index)
      )

      const key = getDateKey(date)

      const entries = activityLog.filter(
        (entry) => entry.date === key
      )

      return {

        date: key,

        day: date.toLocaleDateString(
          'en-US',
          { weekday: 'short' }
        ),

        problems: entries.filter(
          (entry) => entry.type === 'problem-solved'
        ).length,

        sessions: entries.filter(
          (entry) =>
            trackedActivityTypes.includes(entry.type)
        ).length,

      }

    }
  )

}


// ==========================================
// DAILY DSA PROGRESS
// ==========================================

export function getDailyDsaProgress(
  activityLog = [],
  goal = 2,
  now = new Date()
) {

  const today = getDateKey(now)

  const dailyGoal = Math.min(
    100,
    Math.max(1, Math.floor(Number(goal) || 2))
  )

  const solved = activityLog.filter(
    (entry) =>
      entry.date === today &&
      entry.type === 'problem-solved'
  ).length

  return {

    solved,

    goal: dailyGoal,

    remaining: Math.max(0, dailyGoal - solved),

    progress: Math.min(
      100,
      Math.round((solved / dailyGoal) * 100)
    ),

    completed: solved >= dailyGoal,

  }

}


// ==========================================
// VALIDATION HELPERS
// ==========================================

function isRecord(value) {

  return (
    value !== null &&
    typeof value === 'object' &&
    !Array.isArray(value)
  )

}


function validId(value) {

  return (
    typeof value === 'string' ||
    Number.isInteger(value)
  )

}


function normalizeArray(
  value,
  fallback,
  validate
) {

  if (!Array.isArray(value)) return fallback

  return value.filter(
    (item) => isRecord(item) && validate(item)
  )

}


// ==========================================
// NORMALIZE STUDENT DATA
// ==========================================

export function normalizeData(
  value,
  defaults = initialData
) {

  const base = JSON.parse(
    JSON.stringify(defaults)
  )

  const input = isRecord(value) ? value : {}

  const inputProfile = isRecord(input.profile)
    ? input.profile
    : {}

  const inputPreferences = isRecord(input.preferences)
    ? input.preferences
    : {}

  const inputRoadmap = isRecord(input.roadmap)
    ? input.roadmap
    : {}

  const inputPortfolio = isRecord(input.portfolio)
    ? input.portfolio
    : {}


  // ==========================================
  // DAILY TASKS
  // ==========================================

  const validTasks = normalizeArray(

    input.tasks,

    base.tasks,

    (item) =>
      validId(item.id) &&
      typeof item.title === 'string'

  ).map((item) => ({

    ...item,

    done: Boolean(item.done),

    due:
      typeof item.due === 'string'
        ? item.due
        : 'Today',

    completedAt:
      typeof item.completedAt === 'string'
        ? item.completedAt
        : null,

  }))


  // ==========================================
  // DSA PROBLEMS
  // ==========================================

  const validProblems = normalizeArray(

    input.problems,

    base.problems,

    (item) =>
      validId(item.id) &&
      typeof item.title === 'string'

  ).map((item) => ({

    ...item,

    topic:
      typeof item.topic === 'string'
        ? item.topic
        : 'Other',

    difficulty:
      ['Easy', 'Medium', 'Hard'].includes(
        item.difficulty
      )
        ? item.difficulty
        : 'Easy',

    status:
      ['Solved', 'Attempted', 'Revision'].includes(
        item.status
      )
        ? item.status
        : 'Attempted',

    link:
      item.link || item.problem_link || '',

    notes:
      typeof item.notes === 'string'
        ? item.notes
        : '',

  }))


  // ==========================================
  // TECHNICAL SKILLS
  // ==========================================

  const validSkills = normalizeArray(

    input.skills,

    base.skills,

    (item) =>
      validId(item.id) &&
      typeof (item.name ?? item.skill_name) === 'string'

  ).map((item) => ({

    ...item,

    name: item.name ?? item.skill_name,

    level: Math.min(
      100,
      Math.max(
        0,
        Number(item.level ?? item.proficiency) || 0
      )
    ),

    status:
      item.status === 'Completed'
        ? 'Completed'
        : 'Learning',

  }))


  // ==========================================
  // JOB APPLICATIONS
  // ==========================================

  const validApplications = normalizeArray(

    input.applications,

    base.applications,

    (item) =>
      validId(item.id) &&
      typeof (item.company ?? item.company_name) === 'string' &&
      typeof (item.role ?? item.job_role) === 'string'

  ).map((item) => ({

    ...item,

    company:
      item.company ?? item.company_name,

    role:
      item.role ?? item.job_role,

    status:
      [
        'Applied',
        'Assessment',
        'Interview',
        'Selected',
        'Rejected',
      ].includes(item.status)
        ? item.status
        : 'Applied',

    date:
      item.date ?? item.application_date ?? '',

    deadline:
      item.deadline || '',

    link:
      item.link ?? item.job_link ?? '',

    notes:
      item.notes || '',

  }))


  // ==========================================
  // ROADMAP MILESTONES
  // ==========================================

  const milestones = normalizeArray(

    inputRoadmap.milestones,

    base.roadmap.milestones,

    (item) =>
      validId(item.id) &&
      typeof item.title === 'string'

  ).map((item) => ({

    ...item,

    week:
      typeof item.week === 'string'
        ? item.week
        : `Week ${item.week_number || 1}`,

    done: Boolean(
      item.completed ?? item.done
    ),

  }))


  // ==========================================
  // PORTFOLIO PROJECTS
  // ==========================================

  const projects = normalizeArray(

    inputPortfolio.projects,

    base.portfolio.projects,

    (item) =>
      validId(item.id) &&
      typeof item.name === 'string'

  ).map((item) => ({

    ...item,

    detail:
      typeof item.detail === 'string'
        ? item.detail
        : '',

  }))


  // ==========================================
  // CERTIFICATIONS
  // ==========================================

  const certifications = normalizeArray(

    inputPortfolio.certifications,

    base.portfolio.certifications,

    (item) =>
      validId(item.id) &&
      typeof item.name === 'string'

  ).map((item) => ({

    ...item,

    issuer:
      typeof item.issuer === 'string'
        ? item.issuer
        : '',

  }))


  // ==========================================
  // ACTIVITY HISTORY
  // ==========================================

  const activityLog = normalizeArray(

    input.activityLog,

    base.activityLog,

    (item) =>
      typeof item.id === 'string' &&
      typeof item.type === 'string' &&
      typeof item.date === 'string' &&
      /^\d{4}-\d{2}-\d{2}$/.test(item.date)

  )

    .filter(
      (item) => !item.id.startsWith('seed-activity-')
    )

    .map((item) => ({

      ...item,

      label:
        typeof item.label === 'string'
          ? item.label
          : item.type,

      timestamp:
        typeof item.timestamp === 'string'
          ? item.timestamp
          : `${item.date}T12:00:00.000Z`,

    }))


  // ==========================================
  // FINAL NORMALIZED DATA
  // ==========================================

  return {

    ...base,

    ...input,

    profile: {

      ...base.profile,

      ...Object.fromEntries(

        Object.entries(inputProfile).filter(
          ([key, item]) =>
            key in base.profile &&
            typeof item === 'string'
        )

      ),

      graduationYear:
        inputProfile.graduationYear != null
          ? String(inputProfile.graduationYear)
          : base.profile.graduationYear,

      theme:
        ['Light', 'Dark', 'System'].includes(
          inputProfile.theme
        )
          ? inputProfile.theme
          : base.profile.theme,

    },


    preferences: {

      ...base.preferences,

      ...inputPreferences,

      dailyDsaGoal: Math.min(
        100,
        Math.max(
          1,
          Math.floor(
            Number(
              inputPreferences.dailyDsaGoal ??
              inputPreferences.daily_dsa_goal
            ) || 2
          )
        )
      ),

    },


    tasks: validTasks,

    problems: validProblems,

    skills: validSkills,

    applications: validApplications,


    roadmap: {

      ...base.roadmap,

      ...inputRoadmap,

      milestones,

      role:
        typeof inputRoadmap.role === 'string'
          ? inputRoadmap.role
          : base.roadmap.role,

      level:
        typeof inputRoadmap.level === 'string'
          ? inputRoadmap.level
          : base.roadmap.level,

      hours: Math.min(
        12,
        Math.max(
          1,
          Number(inputRoadmap.hours) ||
          base.roadmap.hours
        )
      ),

      duration: Math.min(
        52,
        Math.max(
          1,
          Number(inputRoadmap.duration) ||
          base.roadmap.duration
        )
      ),

    },


    completedQuestions:
      Array.isArray(input.completedQuestions)

        ? [...new Set(

            input.completedQuestions
              .filter(validId)
              .map(String)

          )]

        : base.completedQuestions,


    portfolio: {

      ...base.portfolio,

      ...inputPortfolio,

      github:
        typeof inputPortfolio.github === 'string'
          ? inputPortfolio.github
          : base.portfolio.github,

      linkedin:
        typeof inputPortfolio.linkedin === 'string'
          ? inputPortfolio.linkedin
          : base.portfolio.linkedin,

      resumeName:
        typeof inputPortfolio.resumeName === 'string'
          ? inputPortfolio.resumeName
          : '',

      projects,

      certifications,

    },

    activityLog,

  }

}


// ==========================================
// DEFAULT DATA FOR NEW STUDENTS
// ==========================================

export const initialData = {

  profile: {

    name: '',

    email: '',

    college: '',

    graduationYear: '',

    targetRole: '',

    theme: 'Light',

  },


  preferences: {

    weeklyReminders: false,

    applicationUpdates: false,

    dailyDsaGoal: 2,

    email_notifications: false,

    study_reminders: true,

    weekly_summary: false,

  },


  activityLog: [],

  tasks: [],

  problems: [],

  skills: [],

  applications: [],


  roadmap: {

    role: 'Software Developer',

    level: 'Beginner',

    hours: 2,

    duration: 12,

    milestones: [],

  },


  completedQuestions: [],


  portfolio: {

    github: '',

    linkedin: '',

    resumeName: '',

    projects: [],

    certifications: [],

  },

}


// ==========================================
// INTERVIEW QUESTION BANK
// ==========================================

export const interviewQuestions = {

  Java: [

    {
      id: 'j1',

      question:
        'What is the difference between an interface and an abstract class?',

      answer:
        'An interface defines a contract that classes can implement, while an abstract class can share state and concrete behavior. A class can implement multiple interfaces but extend only one class.',
    },

    {
      id: 'j2',

      question:
        'How does the Java garbage collector work?',

      answer:
        'The garbage collector identifies objects that are no longer reachable from GC roots and reclaims their memory. Modern collectors use generations and compacting strategies to balance throughput and pause time.',
    },

  ],


  DSA: [

    {
      id: 'd1',

      question:
        'When would you use a sliding window?',

      answer:
        'Use sliding window for contiguous subarray or substring problems where you can update a window incrementally as its boundaries move, often reducing a nested-loop solution to O(n).',
    },

    {
      id: 'd2',

      question:
        'What is the time complexity of searching a balanced BST?',

      answer:
        'Search is O(log n) on average and in the worst case when the tree remains balanced. In an unbalanced tree it can degrade to O(n).',
    },

  ],


  DBMS: [

    {
      id: 'db1',

      question:
        'What is database normalization?',

      answer:
        'Normalization organizes relational data to reduce duplication and update anomalies. Common stages include 1NF, 2NF, and 3NF, each enforcing stronger structural constraints.',
    },

    {
      id: 'db2',

      question:
        'Explain ACID properties.',

      answer:
        'Atomicity, Consistency, Isolation, and Durability describe the guarantees of reliable transactions.',
    },

  ],


  'Operating Systems': [

    {
      id: 'os1',

      question:
        'What is the difference between a process and a thread?',

      answer:
        'A process has its own address space and resources. Threads are execution units within a process and share its memory, making communication efficient but requiring synchronization.',
    },

    {
      id: 'os2',

      question:
        'What is a deadlock?',

      answer:
        'A deadlock occurs when processes wait indefinitely for resources held by one another. The four necessary conditions are mutual exclusion, hold and wait, no preemption, and circular wait.',
    },

  ],


  'Computer Networks': [

    {
      id: 'cn1',

      question:
        'How does TCP differ from UDP?',

      answer:
        'TCP provides ordered, reliable delivery with connection management and retransmission. UDP is connectionless with lower overhead but does not guarantee delivery or ordering.',
    },

  ],


  SQL: [

    {
      id: 'sql1',

      question:
        'What is the difference between WHERE and HAVING?',

      answer:
        'WHERE filters rows before grouping; HAVING filters the groups produced by GROUP BY and can use aggregate conditions.',
    },

  ],


  'HR Questions': [

    {
      id: 'hr1',

      question:
        'Tell me about a project you are proud of.',

      answer:
        'Structure your response around the problem, your specific contribution, key technical decisions, measurable impact, and what you learned.',
    },

    {
      id: 'hr2',

      question:
        'Why are you interested in this role?',

      answer:
        'Connect the role’s work and team to your strengths and goals, then support that connection with a specific example from your preparation or projects.',
    },

  ],

}