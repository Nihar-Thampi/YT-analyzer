/** Comment sentiment as one levels bar: lift (positive), haze (neutral), drop (negative). */
export default function AudienceMeter({ positive = 0, neutral = 0, negative = 0, size = 'sm', legend = true }) {
  const segs = [
    { key: 'lift', label: 'Positive', value: positive },
    { key: 'haze', label: 'Neutral', value: neutral },
    { key: 'drop', label: 'Negative', value: negative },
  ]
  const fmt = (v) => `${Math.round(v)}%`
  return (
    <div className="meter">
      <div
        className={`meter-bar ${size === 'lg' ? 'lg' : ''}`}
        role="img"
        aria-label={`Comment sentiment: ${segs.map((s) => `${fmt(s.value)} ${s.label.toLowerCase()}`).join(', ')}`}
      >
        {segs.map((s) => (s.value > 0 ? <span key={s.key} className={`meter-seg ${s.key}`} style={{ flexGrow: s.value }} /> : null))}
      </div>
      {legend && (
        <div className="meter-legend" aria-hidden="true">
          {segs.map((s) => (
            <span key={s.key}>
              <span className={`dot ${s.key}`} />
              {s.label}
              <b>{fmt(s.value)}</b>
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
