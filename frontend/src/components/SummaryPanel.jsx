export default function SummaryPanel({ analytics }) {
  return (
    <div className="summary-panel">
      <section>
        <h3>Comment Summary</h3>
        <p>{analytics.summary_text || 'No summary available.'}</p>
      </section>

      <section>
        <h3>Sarcasm Analysis</h3>
        <p>{analytics.sarcasm_analysis || 'No sarcasm data available.'}</p>
        <p className="sarcasm-pct">Estimated sarcasm rate: <strong>{analytics.sarcasm_pct}%</strong></p>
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
