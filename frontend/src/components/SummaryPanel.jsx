export default function SummaryPanel({ analytics }) {
  return (
    <div className="summary-panel">
      {analytics.contextual_sentiment_text && (
        <section>
          <h3>Audience Sentiment (vs Transcript)</h3>
          <p>{analytics.contextual_sentiment_text}</p>
        </section>
      )}

      {analytics.transcript_summary && (
        <section>
          <h3>Transcript Summary</h3>
          <p>{analytics.transcript_summary}</p>
        </section>
      )}

      <section>
        <h3>Comment Summary</h3>
        <p>{analytics.summary_text || 'No summary available.'}</p>
      </section>

      <section>
        <h3>Recommendations for Creator</h3>
        {analytics.recommendations?.length ? (
          <ul>
            {analytics.recommendations.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        ) : (
          <p>No recommendations generated.</p>
        )}
      </section>
    </div>
  )
}
