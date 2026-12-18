import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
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
