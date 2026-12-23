import { useState, useRef, useEffect } from 'react'
import ChatBox from './components/ChatBox'
import { askQuestion } from './services/api'

function App() {
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const messagesEndRef = useRef(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const handleSubmit = async (question) => {
    if (!question.trim() || loading) return

    const userMessage = { role: 'user', content: question, timestamp: Date.now() }
    setMessages(prev => [...prev, userMessage])
    setLoading(true)

    try {
      const response = await askQuestion(question)
      const botMessage = {
        role: 'assistant',
        content: response.answer,
        sources: response.sources,
        timestamp: Date.now()
      }
      setMessages(prev => [...prev, botMessage])
    } catch (error) {
      console.error('Error:', error)
      const errorMessage = {
        role: 'assistant',
        content: 'Üzgünüm, bir hata oluştu. Lütfen tekrar deneyin.',
        sources: [],
        timestamp: Date.now()
      }
      setMessages(prev => [...prev, errorMessage])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex flex-col h-screen bg-slate-50">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 px-6 py-4 shadow-sm">
        <div className="max-w-3xl mx-auto flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white font-bold text-lg">
            ق
          </div>
          <div>
            <h1 className="text-xl font-semibold text-slate-900">TekAyet</h1>
            <p className="text-xs text-slate-500">Sorunuza doğrudan Diyanet Türkçe mealinden yalnızca tek bir ayetle cevap</p>
          </div>
        </div>
      </header>

      {/* Chat Area */}
      <main className="flex-1 overflow-y-auto p-6">
        <div className="max-w-3xl mx-auto space-y-6">
          {messages.map((msg, idx) => (
            <ChatBox key={idx} message={msg} />
          ))}
          <div ref={messagesEndRef} />
        </div>
      </main>

      {/* Input Area */}
      <footer className="bg-white border-t border-slate-200 p-4">
        <div className="max-w-3xl mx-auto">
          <ChatInput onSubmit={handleSubmit} loading={loading} />
        </div>
      </footer>
    </div>
  )
}

function ChatInput({ onSubmit, loading }) {
  const [value, setValue] = useState('')
  const textareaRef = useRef(null)

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (value.trim() && !loading) {
        onSubmit(value.trim())
        setValue('')
      }
    }
  }

  const autoResize = () => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
      textareaRef.current.style.height = textareaRef.current.scrollHeight + 'px'
    }
  }

  return (
    <div className="relative">
      <div className="relative">
        <textarea
          ref={textareaRef}
          value={value}
          onChange={(e) => {
            setValue(e.target.value)
            autoResize()
          }}
          onKeyDown={handleKeyDown}
          placeholder="Bir konu veya soru yazın... (ör. Rahman'ın sadık kulları)"
          disabled={loading}
          className="w-full px-4 py-3 pr-12 bg-slate-50 border border-slate-200 rounded-2xl focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none text-slate-900 placeholder-slate-400 disabled:opacity-50"
          style={{ minHeight: '48px', maxHeight: '150px' }}
        />
        <button
          onClick={() => { if (value.trim() && !loading) { onSubmit(value.trim()); setValue(''); }}}
          disabled={!value.trim() || loading}
          className="absolute right-3 top-3 p-2 rounded-xl bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          aria-label="Gönder"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
          </svg>
        </button>
      </div>
      <p className="text-xs text-slate-400 mt-2 text-right">Enter: Gönder • Shift+Enter: Yeni satır</p>
    </div>
  )
}

export default App
