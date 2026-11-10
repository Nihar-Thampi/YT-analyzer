export default function SummaryPanel({ analytics }) {
  return (
    <div className="summary-panel">
      {analytics.contextual_sentiment_text && (
        <section className="wide">
          <h3>How viewers feel, compared with the video</h3>
          <p>{analytics.contextual_sentiment_text}</p>
        </section>
      )}

      {analytics.transcript_summary && (
        <section>
          <h3>What the video says</h3>
          <p>{analytics.transcript_summary}</p>
        </section>
      )}

      <section>
        <h3>What viewers say</h3>
        <p>{analytics.summary_text || 'No summary available.'}</p>
      </section>

      <section className="wide">
        <h3>For your next video</h3>
        {analytics.recommendations?.length ? (
          <ol>
            {analytics.recommendations.map((r, i) => <li key={i}>{r}</li>)}
          </ol>
        ) : (
          <p>No recommendations generated.</p>
        )}
      </section>
    </div>
  )
}
