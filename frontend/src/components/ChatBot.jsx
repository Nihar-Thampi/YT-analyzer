import { useState, useRef, useEffect } from 'react'
import api from '../api/client'

const WELCOME = { role: 'assistant', text: "Ask me anything about this video's comments!" }

function toMessages(saved) {
  return [
    WELCOME,
    ...saved.flatMap((m) => [
      { role: 'user', text: m.question },
      { role: 'assistant', text: m.answer },
    ]),
  ]
}

// Remember which chat was open per video (convenience only)
const lastChatKey = (videoId) => `last_chat_${videoId}`
function readLastChat(videoId) {
  try { return Number(localStorage.getItem(lastChatKey(videoId))) || null } catch { return null }
}
function writeLastChat(videoId, sessionId) {
  try {
    if (sessionId) localStorage.setItem(lastChatKey(videoId), sessionId)
    else localStorage.removeItem(lastChatKey(videoId))
  } catch { /* storage unavailable */ }
}

function formatWhen(iso) {
  const d = new Date(iso + 'Z')
  const today = new Date()
  return d.toDateString() === today.toDateString()
    ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    : d.toLocaleDateString([], { day: 'numeric', month: 'short' })
}

export default function ChatBot({ videoId }) {
  const [sessions, setSessions] = useState([])
  const [activeId, setActiveId] = useState(null)
  const [messages, setMessages] = useState([WELCOME])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef(null)
  const inputRef = useRef(null)

  const loadSessions = async () => {
    const { data } = await api.get(`/chat/${videoId}/sessions`)
    setSessions(data)
    return data
  }

  const openChat = async (sessionId) => {
    setActiveId(sessionId)
    writeLastChat(videoId, sessionId)
    setInput('')
    if (!sessionId) {
      setMessages([WELCOME])
    } else {
      try {
        const { data } = await api.get(`/chat/${videoId}/sessions/${sessionId}/messages`)
        setMessages(toMessages(data))
      } catch {
        setMessages([WELCOME, { role: 'assistant', text: 'Could not load this chat.' }])
      }
    }
    inputRef.current?.focus()
  }

  // Load this video's chats and reopen the last one used
  useEffect(() => {
    let cancelled = false
    setSessions([])
    setActiveId(null)
    setMessages([WELCOME])
    setInput('')
    api.get(`/chat/${videoId}/sessions`)
      .then(({ data }) => {
        if (cancelled) return
        setSessions(data)
        const last = readLastChat(videoId)
        if (last && data.some((s) => s.id === last)) openChat(last)
      })
      .catch(() => {})
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [videoId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const deleteChat = async (e, sessionId) => {
    e.stopPropagation()
    if (!window.confirm('Delete this chat?')) return
    try {
      await api.delete(`/chat/${videoId}/sessions/${sessionId}`)
      await loadSessions()
      if (sessionId === activeId) openChat(null)
    } catch {
      setMessages((m) => [...m, { role: 'assistant', text: 'Could not delete that chat.' }])
    }
  }

  const send = async (e) => {
    e.preventDefault()
    if (!input.trim()) return
    const msg = input.trim()
    setInput('')
    setMessages((m) => [...m, { role: 'user', text: msg }])
    setLoading(true)
    try {
      const { data } = await api.post(`/chat/${videoId}`, { message: msg, session_id: activeId })
      setMessages((m) => [...m, { role: 'assistant', text: data.answer }])
      setActiveId(data.session_id)
      writeLastChat(videoId, data.session_id)
      await loadSessions()
    } catch (err) {
      setMessages((m) => [...m, { role: 'assistant', text: err.response?.data?.detail || 'Error getting response.' }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="chat-layout">
      <aside className="chat-history">
        <button className="btn-new-chat" onClick={() => openChat(null)} disabled={loading}>
          + New chat
        </button>
        {sessions.length === 0 ? (
          <p className="chat-history-empty">No chats yet.</p>
        ) : (
          <ul>
            {sessions.map((s) => (
              <li key={s.id}>
                <button
                  className={`history-item${s.id === activeId ? ' active' : ''}`}
                  onClick={() => openChat(s.id)}
                  disabled={loading}
                  title={s.title}
                >
                  <span className="history-text">{s.title}</span>
                  <span className="history-time">{formatWhen(s.updated_at)}</span>
                </button>
                <button
                  className="history-delete"
                  onClick={(e) => deleteChat(e, s.id)}
                  disabled={loading}
                  title="Delete chat"
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}
      </aside>

      <div className="chatbot">
        <div className="chat-header">
          <span className="chat-title">
            {activeId ? sessions.find((s) => s.id === activeId)?.title || 'Chat' : 'New chat'}
          </span>
        </div>
        <div className="messages">
          {messages.map((m, i) => (
            <div key={i} className={`message ${m.role}`}>
              <span className="bubble">{m.text}</span>
            </div>
          ))}
          {loading && (
            <div className="message assistant">
              <span className="bubble typing">Thinking…</span>
            </div>
          )}
          <div ref={bottomRef} />
        </div>
        <form className="chat-input" onSubmit={send}>
          <input
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={activeId ? 'Ask a follow-up…' : 'Ask about the comments…'}
            disabled={loading}
          />
          <button type="submit" disabled={loading || !input.trim()}>Send</button>
        </form>
      </div>
    </div>
  )
}
