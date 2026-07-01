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
  ]

  const hasTranscript =
    analytics.transcript_pos_pct > 0 ||
    analytics.transcript_neg_pct > 0 ||
    analytics.transcript_neu_pct > 0

  const comparison = hasTranscript
    ? [
        {
          label: 'Positive',
          comments: analytics.positive_pct,
          transcript: analytics.transcript_pos_pct,
          fill: COLORS.POSITIVE,
        },
        {
          label: 'Negative',
          comments: analytics.negative_pct,
          transcript: analytics.transcript_neg_pct,
          fill: COLORS.NEGATIVE,
        },
        {
          label: 'Neutral',
          comments: analytics.neutral_pct,
          transcript: analytics.transcript_neu_pct,
          fill: COLORS.NEUTRAL,
        },
      ]
    : []

  return (
    <div className="sentiment-section">
      <h3>Comment Sentiment Breakdown</h3>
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

      {hasTranscript && (
        <div className="transcript-sentiment">
          <h3>Comments vs Transcript Sentiment</h3>
          <p className="transcript-hint">Compares how viewers feel about the video versus the tone of the video itself.</p>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={comparison} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="label" />
              <YAxis unit="%" domain={[0, 100]} />
              <Tooltip formatter={(v) => `${v}%`} />
              <Legend />
              <Bar dataKey="comments" name="Comments" fill="#6366f1" />
              <Bar dataKey="transcript" name="Transcript" fill="#0ea5e9" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
