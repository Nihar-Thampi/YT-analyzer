import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../api/client'

export default function Settings() {
  const [apiKey, setApiKey] = useState('')
  const [useSelenium, setUseSelenium] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    api.get('/settings').then(({ data }) => {
      setApiKey(data.yt_api_key || '')
      setUseSelenium(data.use_selenium)
    })
  }, [])

  const handleSave = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await api.put('/settings', { yt_api_key: apiKey, use_selenium: useSelenium })
      setSaved(true)
      setTimeout(() => setSaved(false), 2500)
    } catch {
      setError('Failed to save settings')
    }
  }

  return (
    <div className="settings-page">
      <div className="settings-card">
        <button className="btn-back" onClick={() => navigate('/')}>← Back</button>
        <h2>Settings</h2>
        <form onSubmit={handleSave}>
          <label>
            YouTube Data API Key
            <input
              type="text"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="AIza…"
            />
            <small>Leave blank to use the key from config.ini</small>
          </label>

          <label className="toggle-label">
            <span>Use Selenium scraping (fallback / no API key)</span>
            <div className="toggle">
              <input type="checkbox" checked={useSelenium} onChange={(e) => setUseSelenium(e.target.checked)} />
              <span className="slider" />
            </div>
          </label>
          <small className="warn">
            Selenium scraping is slower and may be blocked by YouTube. Use only when the API key is unavailable.
          </small>

          {error && <p className="error">{error}</p>}
          {saved && <p className="success">Settings saved!</p>}
          <button type="submit">Save Settings</button>
        </form>
      </div>
    </div>
  )
}
