import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

export function DsaChart({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 8, right: 4, left: -22, bottom: 0 }}>
        <defs>
          <linearGradient id="dsaFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#7463e8" stopOpacity={0.19} />
            <stop offset="100%" stopColor="#7463e8" stopOpacity={0.01} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fill: '#9299a8', fontSize: 11 }} dy={8} />
        <YAxis tickLine={false} axisLine={false} tick={{ fill: '#9299a8', fontSize: 11 }} />
        <Tooltip contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, boxShadow: '0 8px 22px #20294412' }} />
        <Area type="monotone" dataKey="problems" stroke="#7666e8" strokeWidth={2.5} fill="url(#dsaFill)" />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export function StudyChart({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 8, right: 4, left: -22, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fill: '#9299a8', fontSize: 11 }} dy={8} />
        <YAxis tickLine={false} axisLine={false} tick={{ fill: '#9299a8', fontSize: 11 }} />
        <Tooltip cursor={{ fill: '#f5f4fc' }} contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10 }} />
        <Bar dataKey="sessions" fill="#aaa0f3" radius={[5, 5, 0, 0]} maxBarSize={24} />
      </BarChart>
    </ResponsiveContainer>
  )
}

export function WeeklyProgressChart({ data, target }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis dataKey="week_label" tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} dy={6} />
        <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} />
        <Tooltip
          cursor={{ fill: '#f5f4fc' }}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        {target > 0 && (
          <ReferenceLine y={target} stroke="#6355d9" strokeDasharray="4 4" />
        )}
        <Bar dataKey="solved" name="Solved" fill="#6f62da" radius={[5, 5, 0, 0]} maxBarSize={28} />
      </BarChart>
    </ResponsiveContainer>
  )
}

export function MonthlyDifficultyChart({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis dataKey="month_label" tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} dy={6} />
        <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} />
        <Tooltip
          cursor={{ fill: '#f5f4fc' }}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Legend iconType="circle" wrapperStyle={{ fontSize: 10, paddingTop: 4 }} />
        <Bar dataKey="easy" name="Easy" stackId="diff" fill="#4ea87a" maxBarSize={28} />
        <Bar dataKey="medium" name="Medium" stackId="diff" fill="#e5a54b" maxBarSize={28} />
        <Bar dataKey="hard" name="Hard" stackId="diff" fill="#dc6e7a" radius={[5, 5, 0, 0]} maxBarSize={28} />
      </BarChart>
    </ResponsiveContainer>
  )
}

export function TopicMasteryChart({ data }) {
  const getBarColor = (band) => {
    if (band === 'Strong') return '#4ea87a'
    if (band === 'Developing') return '#6f62da'
    return '#dc6e7a'
  }

  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart
        data={data}
        layout="vertical"
        margin={{ top: 4, right: 16, left: 10, bottom: 4 }}
      >
        <CartesianGrid horizontal={false} stroke="#eef0f5" />
        <XAxis type="number" domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} />
        <YAxis
          type="category"
          dataKey="topic"
          width={112}
          tickLine={false}
          axisLine={false}
          tick={{ fill: '#575a6b', fontSize: 10 }}
        />
        <Tooltip
          cursor={{ fill: '#f5f4fc' }}
          offset={16}
          allowEscapeViewBox={{ x: false, y: true }}
          wrapperStyle={{ pointerEvents: 'none', zIndex: 10 }}
          formatter={(value) => [`${value}%`, 'Mastery']}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Bar dataKey="mastery_score" name="Mastery Score" radius={[0, 5, 5, 0]} maxBarSize={18}>
          {data.map((entry) => (
            <Cell key={entry.topic} fill={getBarColor(entry.strength_band)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function ResumeScoreBreakdownChart({ data }) {
  const palette = ['#6256d6', '#5890d1', '#4ea87a', '#e5a54b']
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis dataKey="shortLabel" tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} dy={6} />
        <YAxis domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} />
        <Tooltip
          cursor={{ fill: '#f5f4fc' }}
          formatter={(value) => [`${value}/100`, 'Score']}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Bar dataKey="score" name="Score" radius={[5, 5, 0, 0]} maxBarSize={36}>
          {data.map((entry, idx) => (
            <Cell key={entry.label} fill={palette[idx % palette.length]} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function ResumeVersionTrendChart({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
        <defs>
          <linearGradient id="resumeTrendFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#4ea87a" stopOpacity={0.22} />
            <stop offset="100%" stopColor="#4ea87a" stopOpacity={0.01} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis dataKey="versionLabel" tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} dy={6} />
        <YAxis domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} />
        <Tooltip
          formatter={(value) => [`${value}/100`, 'Compatibility']}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Area
          type="monotone"
          dataKey="overall_score"
          name="Compatibility"
          stroke="#4ea87a"
          strokeWidth={2.5}
          fill="url(#resumeTrendFill)"
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export function InterviewScoreTrendChart({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
        <defs>
          <linearGradient id="interviewTrendFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#6256d6" stopOpacity={0.22} />
            <stop offset="100%" stopColor="#6256d6" stopOpacity={0.01} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis dataKey="session_label" tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} dy={6} />
        <YAxis domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} />
        <Tooltip
          formatter={(value) => [`${value}/100`, 'Avg Score']}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Area
          type="monotone"
          dataKey="average_score"
          name="Average Score"
          stroke="#6256d6"
          strokeWidth={2.5}
          fill="url(#interviewTrendFill)"
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export function InterviewCategoryChart({ data }) {
  const getColor = (band) => {
    if (band === 'Strong') return '#4ea87a'
    if (band === 'Developing') return '#6f62da'
    return '#dc6e7a'
  }

  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis dataKey="category" tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} dy={6} />
        <YAxis domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: '#8e93a4', fontSize: 10 }} />
        <Tooltip
          cursor={{ fill: '#f5f4fc' }}
          formatter={(value) => [`${value}/100`, 'Avg Score']}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Bar dataKey="average_score" name="Avg Score" radius={[5, 5, 0, 0]} maxBarSize={34}>
          {data.map((entry) => (
            <Cell key={entry.category} fill={getColor(entry.band)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function ReadinessPillarChart({ data }) {
  const getColor = (status) => {
    if (status === 'Strong') return '#4ea87a'
    if (status === 'Developing') return '#6256d6'
    if (status === 'Needs Focus') return '#e39c38'
    return '#dc6e7a'
  }

  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart
        data={data}
        layout="vertical"
        margin={{ top: 6, right: 18, left: 26, bottom: 4 }}
      >
        <CartesianGrid horizontal={false} stroke="#eef0f5" />
        <XAxis
          type="number"
          domain={[0, 100]}
          tickLine={false}
          axisLine={false}
          tick={{ fill: '#8e93a4', fontSize: 10 }}
        />
        <YAxis
          type="category"
          dataKey="name"
          width={126}
          tickLine={false}
          axisLine={false}
          tick={{ fill: '#4e5367', fontSize: 10.5 }}
        />
        <Tooltip
          cursor={{ fill: '#f5f4fc' }}
          formatter={(value, _name, item) => [
            `${value}/100 (weight ${item?.payload?.weight_percent ?? 0}%, +${item?.payload?.weighted_contribution ?? 0} pts)`,
            'Pillar Score',
          ]}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Bar dataKey="score" name="Score" radius={[0, 6, 6, 0]} maxBarSize={20}>
          {data.map((entry) => (
            <Cell key={entry.key} fill={getColor(entry.status)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function ReadinessTrendChart({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 10, right: 12, left: -18, bottom: 0 }}>
        <defs>
          <linearGradient id="readinessTrendFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="#6256d6" stopOpacity={0.28} />
            <stop offset="95%" stopColor="#6256d6" stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis
          dataKey="label"
          tickLine={false}
          axisLine={false}
          tick={{ fill: '#8e93a4', fontSize: 10 }}
          dy={6}
        />
        <YAxis
          domain={[0, 100]}
          tickLine={false}
          axisLine={false}
          tick={{ fill: '#8e93a4', fontSize: 10 }}
        />
        <Tooltip
          formatter={(value) => [`${value}/100`, 'Readiness Score']}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Area
          type="monotone"
          dataKey="overall_score"
          name="Readiness Score"
          stroke="#6256d6"
          strokeWidth={2.5}
          fill="url(#readinessTrendFill)"
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export function ReadinessDistributionChart({ data }) {
  const colors = {
    'Getting Started': '#dc6e7a',
    'Building Foundation': '#e39c38',
    'Interview-Capable': '#6256d6',
    'Placement-Ready Momentum': '#4ea87a',
  }

  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 10, right: 12, left: -18, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke="#eef0f5" />
        <XAxis
          dataKey="band"
          tickLine={false}
          axisLine={false}
          tick={{ fill: '#6e7387', fontSize: 9.5 }}
          dy={6}
        />
        <YAxis
          allowDecimals={false}
          tickLine={false}
          axisLine={false}
          tick={{ fill: '#8e93a4', fontSize: 10 }}
        />
        <Tooltip
          cursor={{ fill: '#f5f4fc' }}
          formatter={(value) => [`${value} student(s)`, 'Count']}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Bar dataKey="count" name="Students" radius={[6, 6, 0, 0]} maxBarSize={44}>
          {data.map((entry) => (
            <Cell key={entry.band} fill={colors[entry.band] || '#6256d6'} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function TopicGapBarChart({ data, color = '#6256d6' }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart
        data={data}
        layout="vertical"
        margin={{ top: 6, right: 16, left: 20, bottom: 4 }}
      >
        <CartesianGrid horizontal={false} stroke="#eef0f5" />
        <XAxis
          type="number"
          domain={[0, 100]}
          tickLine={false}
          axisLine={false}
          tick={{ fill: '#8e93a4', fontSize: 10 }}
          unit="%"
        />
        <YAxis
          type="category"
          dataKey="name"
          width={120}
          tickLine={false}
          axisLine={false}
          tick={{ fill: '#4e5367', fontSize: 10 }}
        />
        <Tooltip
          cursor={{ fill: '#f5f4fc' }}
          formatter={(value, _name, item) => [
            `${value}% (${item?.payload?.affected_students ?? 0} student(s))`,
            'Students With Gap',
          ]}
          contentStyle={{ border: '1px solid #e8eaf0', borderRadius: 10, fontSize: 11 }}
        />
        <Bar dataKey="affected_percent" name="Gap %" fill={color} radius={[0, 6, 6, 0]} maxBarSize={18} />
      </BarChart>
    </ResponsiveContainer>
  )
}
