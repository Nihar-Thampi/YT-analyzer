import { useEffect, useState } from 'react'
import api from '../api/client'

const BADGE = { POSITIVE: 'badge-pos', NEGATIVE: 'badge-neg', NEUTRAL: 'badge-neu' }
const PAGE_SIZE = 20

export default function CommentList({ videoId }) {
  const [comments, setComments] = useState([])
  const [filter, setFilter] = useState('ALL')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)

  useEffect(() => {
    api.get(`/videos/${videoId}`).then(({ data }) => setComments(data.comments || []))
    setPage(0)
  }, [videoId])

  const filtered = comments.filter((c) => {
    const matchFilter = filter === 'ALL' || c.sentiment === filter
    const matchSearch = !search || c.text.toLowerCase().includes(search.toLowerCase())
    return matchFilter && matchSearch
  })

  const page_comments = filtered.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)
  const totalPages = Math.ceil(filtered.length / PAGE_SIZE)

  return (
    <div className="comment-list">
      <div className="comment-controls">
        <input aria-label="Search comments" name="comment-search" autoComplete="off" placeholder="Search comments…" value={search} onChange={(e) => { setSearch(e.target.value); setPage(0) }} />
        {['ALL', 'POSITIVE', 'NEGATIVE', 'NEUTRAL'].map((f) => (
          <button key={f} aria-pressed={filter === f} className={filter === f ? 'active' : ''} onClick={() => { setFilter(f); setPage(0) }}>{f.toLowerCase()}</button>
        ))}
      </div>
      <p className="count num">{filtered.length.toLocaleString()} comments</p>
      <table>
        <thead>
          <tr><th>Author</th><th>Comment</th><th>Sentiment</th><th>Likes</th></tr>
        </thead>
        <tbody>
          {page_comments.map((c) => (
            <tr key={c.id}>
              <td className="author">{c.author}</td>
              <td className="text">{c.text}</td>
              <td><span className={`badge ${BADGE[c.sentiment] || ''}`}>{c.sentiment ? c.sentiment.toLowerCase() : '—'}</span></td>
              <td>{c.like_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="pagination">
        <button disabled={page === 0} onClick={() => setPage(page - 1)}>Prev</button>
        <span>{page + 1} / {totalPages || 1}</span>
        <button disabled={page + 1 >= totalPages} onClick={() => setPage(page + 1)}>Next</button>
      </div>
    </div>
  )
}
