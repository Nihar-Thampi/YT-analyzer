import { useState, useRef, useEffect } from 'react'
import api from '../api/client'

export default function ChatBot({ videoId }) {
  const [messages, setMessages] = useState([
    { role: 'assistant', text: 'Ask me anything about this video\'s comments!' }
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const send = async (e) => {
    e.preventDefault()
    if (!input.trim()) return
    const msg = input.trim()
    setInput('')
    setMessages((m) => [...m, { role: 'user', text: msg }])
    setLoading(true)
    try {
      const { data } = await api.post(`/chat/${videoId}`, { message: msg })
      setMessages((m) => [...m, { role: 'assistant', text: data.answer }])
    } catch (err) {
      setMessages((m) => [...m, { role: 'assistant', text: err.response?.data?.detail || 'Error getting response.' }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="chatbot">
      <div className="messages">
        {messages.map((m, i) => (
          <div key={i} className={`message ${m.role}`}>
            <span className="bubble">{m.text}</span>
          </div>
        ))}
        {loading && <div className="message assistant"><span className="bubble typing">Thinking…</span></div>}
        <div ref={bottomRef} />
      </div>
      <form className="chat-input" onSubmit={send}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about the comments…"
          disabled={loading}
        />
        <button type="submit" disabled={loading || !input.trim()}>Send</button>
      </form>
    </div>
  )
}
