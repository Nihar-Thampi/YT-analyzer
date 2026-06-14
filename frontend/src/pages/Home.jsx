import { useEffect, useState } from 'react'
import api from '../api/client'
import Dashboard from '../components/Dashboard'

export default function Home() {
  const [videos, setVideos] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [url, setUrl] = useState('')
  const [adding, setAdding] = useState(false)
  const [toast, setToast] = useState('')

  const fetchVideos = async () => {
    const { data } = await api.get('/videos')
    setVideos(data)
    if (data.length && !selectedId) setSelectedId(data[0].id)
  }

  useEffect(() => { fetchVideos() }, [])

  const handleAdd = async (e) => {
    e.preventDefault()
    setAdding(true)
    setToast('')
    try {
      const { data } = await api.post('/videos/add', { url })
      setUrl('')
      setToast('Video added! Analysis running in background…')
      await fetchVideos()
      setSelectedId(data.id)
    } catch (err) {
      setToast(err.response?.data?.detail || 'Failed to add video')
    } finally {
      setAdding(false)
    }
  }

  const handleLogout = () => {
    localStorage.removeItem('token')
    window.location.href = '/login'
  }

  return (
    <div className="home">
      <header className="topbar">
        <span className="brand">YT Analyzer</span>
        <nav>
          <a href="/settings">Settings</a>
          <button className="btn-ghost" onClick={handleLogout}>Logout</button>
        </nav>
      </header>

      <aside className="sidebar">
        <form className="add-form" onSubmit={handleAdd}>
          <input
            type="text"
            placeholder="YouTube URL or video ID"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            required
          />
          <button type="submit" disabled={adding}>{adding ? 'Adding…' : 'Analyze'}</button>
        </form>
        {toast && <p className="toast">{toast}</p>}

        <ul className="video-list">
          {videos.map((v) => (
            <li
              key={v.id}
              className={v.id === selectedId ? 'active' : ''}
              onClick={() => setSelectedId(v.id)}
            >
              {v.thumbnail_url && <img src={v.thumbnail_url} alt="" />}
              <span className="video-title">{v.title}</span>
            </li>
          ))}
        </ul>
      </aside>

      <main className="content">
        {selectedId ? (
          <Dashboard videoId={selectedId} />
        ) : (
          <div className="empty-state">
            <p>Add a YouTube video URL above to get started.</p>
          </div>
        )}
      </main>
    </div>
  )
}
