import { useEffect, useRef, useState } from 'react'
import api from '../api/client'
import SentimentChart from './SentimentChart'
import CommentList from './CommentList'
import SummaryPanel from './SummaryPanel'
import ChatBot from './ChatBot'

const TABS = ['Overview', 'Comments', 'Summary', 'Chat']

const STEP_LABELS = {
  'running:loading comments': 'Loading comments…',
  'running:sentiment analysis': 'Running sentiment analysis…',
  'running:fetching transcript': 'Fetching video transcript…',
  'running:summarising comments': 'Summarising comments…',
  'running:interpreting sentiment': 'Interpreting sentiment against transcript…',
  'running:generating recommendations': 'Generating recommendations…',
  'running:building search index': 'Building search index…',
  'done': 'Complete',
  'unknown': 'Analysis queued…',
}

export default function Dashboard({ videoId }) {
  const [tab, setTab] = useState('Overview')
  const [video, setVideo] = useState(null)
  const [analytics, setAnalytics] = useState(null)
  const [refreshing, setRefreshing] = useState(false)
  const [analysisStatus, setAnalysisStatus] = useState('')
  const pollRef = useRef(null)

  const load = async () => {
    const [vRes, aRes] = await Promise.allSettled([
      api.get(`/videos/${videoId}`),
      api.get(`/analytics/${videoId}`),
    ])
    if (vRes.status === 'fulfilled') setVideo(vRes.value.data)
    if (aRes.status === 'fulfilled') setAnalytics(aRes.value.data)
    else setAnalytics(null)
  }

  const pollStatus = async () => {
    try {
      const { data } = await api.get(`/analytics/${videoId}/status`)
      const s = data.status
      setAnalysisStatus(s)
      if (s === 'done') {
        clearInterval(pollRef.current)
        await load()
      } else if (s.startsWith('failed')) {
        clearInterval(pollRef.current)
      }
    } catch {
      // ignore polling errors
    }
  }

  useEffect(() => {
    setVideo(null)
    setAnalytics(null)
    setAnalysisStatus('')
    clearInterval(pollRef.current)
    load()
    pollRef.current = setInterval(pollStatus, 4000)
    return () => clearInterval(pollRef.current)
  }, [videoId])

  const handleRefresh = async () => {
    setRefreshing(true)
    setAnalytics(null)
    await api.post(`/analytics/${videoId}/refresh`)
    clearInterval(pollRef.current)
    pollRef.current = setInterval(pollStatus, 4000)
    setRefreshing(false)
  }

  const statusLabel = STEP_LABELS[analysisStatus]
    || (analysisStatus.startsWith('failed') ? `Failed: ${analysisStatus.slice(7)}` : analysisStatus)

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

      {analysisStatus && analysisStatus !== 'done' && (
        <div className="analysis-status">
          <span className="status-dot" />
          {statusLabel}
        </div>
      )}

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
            : <p className="pending">{statusLabel || 'Analysis in progress…'}</p>
        )}
        {tab === 'Comments' && <CommentList videoId={videoId} />}
        {tab === 'Summary' && (
          analytics
            ? <SummaryPanel analytics={analytics} />
            : <p className="pending">{statusLabel || 'Analysis in progress…'}</p>
        )}
        {tab === 'Chat' && !analytics?.faiss_index_path && (
          <p className="pending">Analysis must complete before chatting.</p>
        )}
        {analytics?.faiss_index_path && (
          <div style={{ display: tab === 'Chat' ? 'block' : 'none' }}>
            <ChatBot videoId={videoId} />
          </div>
        )}
      </div>
    </div>
  )
}
