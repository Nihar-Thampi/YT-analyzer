import {
  PieChart, Pie, Cell, Tooltip, Legend,
  BarChart, Bar, XAxis, YAxis, CartesianGrid, ResponsiveContainer
} from 'recharts'

const COLORS = { POSITIVE: '#22c55e', NEGATIVE: '#ef4444', NEUTRAL: '#94a3b8' }

export default function SentimentChart({ analytics }) {
  const pie = [
    { name: 'Positive', value: analytics.positive_pct },
    { name: 'Negative', value: analytics.negative_pct },
    { name: 'Neutral', value: analytics.neutral_pct },
  ]

  const bar = [
    { name: 'Positive', pct: analytics.positive_pct, fill: COLORS.POSITIVE },
    { name: 'Negative', pct: analytics.negative_pct, fill: COLORS.NEGATIVE },
    { name: 'Neutral', pct: analytics.neutral_pct, fill: COLORS.NEUTRAL },
    { name: 'Sarcasm', pct: analytics.sarcasm_pct, fill: '#f59e0b' },
  ]

  return (
    <div className="sentiment-section">
      <h3>Sentiment Breakdown</h3>
      <div className="charts-row">
        <ResponsiveContainer width="45%" height={280}>
          <PieChart>
            <Pie data={pie} dataKey="value" nameKey="name" outerRadius={100} label={({ name, value }) => `${name} ${value}%`}>
              {pie.map((entry) => (
                <Cell key={entry.name} fill={COLORS[entry.name.toUpperCase()] || '#64748b'} />
              ))}
            </Pie>
            <Tooltip formatter={(v) => `${v}%`} />
            <Legend />
          </PieChart>
        </ResponsiveContainer>

        <ResponsiveContainer width="50%" height={280}>
          <BarChart data={bar} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" />
            <YAxis unit="%" domain={[0, 100]} />
            <Tooltip formatter={(v) => `${v}%`} />
            <Bar dataKey="pct" name="Percentage">
              {bar.map((entry) => <Cell key={entry.name} fill={entry.fill} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="sarcasm-badge">
        <span>Sarcasm detected in ~{analytics.sarcasm_pct}% of sampled comments</span>
      </div>
    </div>
  )
}
