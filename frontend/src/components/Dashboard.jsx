import { useEffect, useState } from 'react'
import api from '../api/client'
import SentimentChart from './SentimentChart'
import CommentList from './CommentList'
import SummaryPanel from './SummaryPanel'
import ChatBot from './ChatBot'

const TABS = ['Overview', 'Comments', 'Summary', 'Chat']

export default function Dashboard({ videoId }) {
  const [tab, setTab] = useState('Overview')
  const [video, setVideo] = useState(null)
  const [analytics, setAnalytics] = useState(null)
  const [refreshing, setRefreshing] = useState(false)
  const [chatOpen, setChatOpen] = useState(false)

  const load = async () => {
    const [vRes, aRes] = await Promise.allSettled([
      api.get(`/videos/${videoId}`),
      api.get(`/analytics/${videoId}`),
    ])
    if (vRes.status === 'fulfilled') setVideo(vRes.value.data)
    if (aRes.status === 'fulfilled') setAnalytics(aRes.value.data)
    else setAnalytics(null)
  }

  useEffect(() => {
    setVideo(null)
    setAnalytics(null)
    load()
  }, [videoId])

  const handleRefresh = async () => {
    setRefreshing(true)
    await api.post(`/analytics/${videoId}/refresh`)
    setTimeout(async () => {
      await load()
      setRefreshing(false)
    }, 3000)
  }

  if (!video) return <div className="loading">Loading…</div>

  return (
    <div className="dashboard">
      <div className="video-header">
        {video.thumbnail_url && <img src={video.thumbnail_url} alt="" className="thumb" />}
        <div>
          <h2>{video.title}</h2>
          <p className="channel">{video.channel}</p>
          <div className="stats">
            <span>Views: {video.view_count.toLocaleString()}</span>
            <span>Likes: {video.like_count.toLocaleString()}</span>
            <span>Comments: {video.comment_count.toLocaleString()}</span>
          </div>
        </div>
        <button className="btn-refresh" onClick={handleRefresh} disabled={refreshing}>
          {refreshing ? 'Refreshing…' : 'Reload Analysis'}
        </button>
      </div>

      <div className="tabs">
        {TABS.map((t) => (
          <button key={t} className={tab === t ? 'active' : ''} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </div>

      <div className="tab-content">
        {tab === 'Overview' && (
          analytics
            ? <SentimentChart analytics={analytics} />
            : <p className="pending">Analysis in progress… check back in a moment or click Reload Analysis.</p>
        )}
        {tab === 'Comments' && <CommentList videoId={videoId} />}
        {tab === 'Summary' && (
          analytics
            ? <SummaryPanel analytics={analytics} />
            : <p className="pending">Analysis in progress…</p>
        )}
        {tab === 'Chat' && (
          analytics?.faiss_index_path
            ? <ChatBot videoId={videoId} />
            : <p className="pending">Analysis must complete before chatting. Click Reload Analysis after a moment.</p>
        )}
      </div>
    </div>
  )
}
