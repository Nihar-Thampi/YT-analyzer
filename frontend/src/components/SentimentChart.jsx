import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import AudienceMeter from './AudienceMeter'

// Chart colours follow the room: viewers in bright ink, the video itself in muted ink.
const COMMENTS = '#ececee'
const TRANSCRIPT = '#62656e'
const AXIS = { stroke: 'rgba(255,255,255,0.14)', tick: { fill: '#8b8e97', fontSize: 12 }, tickLine: false }

function TooltipBox({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div style={{ background: '#1d1f23', border: '1px solid rgba(255,255,255,0.14)', borderRadius: 8, padding: '8px 12px', fontSize: 13 }}>
      <div style={{ fontWeight: 600, marginBottom: 4 }}>{label}</div>
      {payload.map((p) => (
        <div key={p.dataKey} style={{ display: 'flex', justifyContent: 'space-between', gap: 16, color: '#b4b6bd' }}>
          <span>{p.name}</span>
          <span className="num" style={{ color: '#ececee' }}>{p.value}%</span>
        </div>
      ))}
    </div>
  )
}

export default function SentimentChart({ analytics }) {
  const hasTranscript =
    analytics.transcript_pos_pct > 0 ||
    analytics.transcript_neg_pct > 0 ||
    analytics.transcript_neu_pct > 0

  const comparison = [
    { label: 'Positive', comments: analytics.positive_pct, transcript: analytics.transcript_pos_pct },
    { label: 'Neutral', comments: analytics.neutral_pct, transcript: analytics.transcript_neu_pct },
    { label: 'Negative', comments: analytics.negative_pct, transcript: analytics.transcript_neg_pct },
  ]

  return (
    <div className="sentiment-section">
      <section className="panel">
        <h3>How viewers reacted</h3>
        <p className="panel-hint">Every analysed comment, sorted by the sentiment model.</p>
        <p className="meter-headline">
          {Math.round(analytics.positive_pct)}%<small>of comments are positive</small>
        </p>
        <div style={{ marginTop: '1.1rem' }}>
          <AudienceMeter
            size="lg"
            positive={analytics.positive_pct}
            neutral={analytics.neutral_pct}
            negative={analytics.negative_pct}
          />
        </div>
      </section>

      {hasTranscript && (
        <section className="panel transcript-sentiment">
          <h3>Viewers compared with the video</h3>
          <p className="transcript-hint">How viewers feel about the video, next to the tone of the video itself.</p>
          <div className="meter-legend" style={{ marginBottom: '.5rem' }} aria-hidden="true">
            <span><span className="dot" style={{ background: COMMENTS }} />Comments</span>
            <span><span className="dot" style={{ background: TRANSCRIPT }} />Transcript</span>
          </div>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={comparison} margin={{ top: 8, right: 8, left: -16, bottom: 0 }} barGap={4}>
              <CartesianGrid vertical={false} stroke="rgba(255,255,255,0.06)" />
              <XAxis dataKey="label" {...AXIS} />
              <YAxis unit="%" domain={[0, 100]} {...AXIS} axisLine={false} />
              <Tooltip content={<TooltipBox />} cursor={{ fill: 'rgba(255,255,255,0.04)' }} />
              <Bar dataKey="comments" name="Comments" fill={COMMENTS} radius={[3, 3, 0, 0]} maxBarSize={44} />
              <Bar dataKey="transcript" name="Transcript" fill={TRANSCRIPT} radius={[3, 3, 0, 0]} maxBarSize={44} />
            </BarChart>
          </ResponsiveContainer>
        </section>
      )}
    </div>
  )
}
