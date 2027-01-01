import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'
import ChatBox from './components/ChatBox'
import { askQuestion, checkHealth } from './services/api'
import type { ChatMessage, HealthResponse } from './types'

interface ConversationSession {
  id: string
  title: string
  messages: ChatMessage[]
  updatedAt: number
}

const STORAGE_KEY = 'tek_ayet_sessions_v1'

const STARTER_PROMPTS: string[] = [
  'Çok korkuyorum, ne yapayım?',
  'İçim hiç rahat değil, sürekli bir huzursuzluk var.',
  'Dua etsem duyulur mu?',
  'Emek vermeden başarılı olmak mümkün mü?'
]

function createId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

function loadSessions(): ConversationSession[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw) as unknown
    return Array.isArray(parsed) ? (parsed as ConversationSession[]) : []
  } catch {
    return []
  }
}

function saveSessions(sessions: ConversationSession[]): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions.slice(0, 20)))
  } catch {
    // Ignore storage quota errors.
  }
}

function App() {
  const [sessions, setSessions] = useState<ConversationSession[]>(() => loadSessions())
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [statusMessage, setStatusMessage] = useState('')
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const mainRef = useRef<HTMLElement | null>(null)

  const activeSession = sessions.find((s) => s.id === activeSessionId) ?? null
  const messages = activeSession?.messages ?? []

  useEffect(() => {
    saveSessions(sessions)
  }, [sessions])

  useEffect(() => {
    const el = mainRef.current
    if (!el) return
    el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
  }, [messages.length, loading])

  useEffect(() => {
    let active = true
    checkHealth()
      .then((info) => {
        if (active) setHealth(info)
      })
      .catch(() => {
        if (active) setHealth(null)
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const onKeyDown = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape' && sidebarOpen) {
        setSidebarOpen(false)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [sidebarOpen])

  const startNewChat = () => {
    setActiveSessionId(null)
    setStatusMessage('Yeni sohbet başlatıldı.')
    setSidebarOpen(false)
  }

  const selectSession = (id: string) => {
    setActiveSessionId(id)
    setSidebarOpen(false)
  }

  const deleteSession = (id: string) => {
    setSessions((prev) => prev.filter((s) => s.id !== id))
    if (activeSessionId === id) {
      setActiveSessionId(null)
    }
  }

  const handleSubmit = async (question: string) => {
    const trimmed = question.trim()
    if (!trimmed || loading) return

    const sessionId = activeSessionId ?? createId()
    const userMessage: ChatMessage = {
      id: createId(),
      role: 'user',
      content: trimmed,
      timestamp: Date.now()
    }

    if (!activeSessionId) {
      setActiveSessionId(sessionId)
      const newSession: ConversationSession = {
        id: sessionId,
        title: trimmed.length > 36 ? `${trimmed.slice(0, 36)}…` : trimmed,
        messages: [userMessage],
        updatedAt: Date.now()
      }
      setSessions((prev) => [newSession, ...prev])
    } else {
      setSessions((prev) =>
        prev.map((s) =>
          s.id === sessionId
            ? { ...s, messages: [...s.messages, userMessage], updatedAt: Date.now() }
            : s
        )
      )
    }

    setLoading(true)
    setStatusMessage('')

    try {
      const response = await askQuestion(trimmed)
      const botMessage: ChatMessage = {
        id: createId(),
        role: 'assistant',
        content: response.answer,
        sources: response.sources,
        abstained: response.abstained,
        method: response.method,
        latencyMs: response.latency_ms,
        timestamp: Date.now()
      }
      setSessions((prev) =>
        prev.map((s) =>
          s.id === sessionId
            ? { ...s, messages: [...s.messages, botMessage], updatedAt: Date.now() }
            : s
        )
      )
      setStatusMessage(
        response.abstained
          ? 'Doğrudan eşleşme bulunamadı.'
          : `${response.reference ?? 'Ayet'} bulundu.`
      )
    } catch (error) {
      console.error('Error:', error)
      const errorMessage: ChatMessage = {
        id: createId(),
        role: 'assistant',
        content: 'Üzgünüm, bir hata oluştu. Lütfen tekrar deneyin.',
        sources: [],
        abstained: true,
        method: 'error',
        timestamp: Date.now()
      }
      setSessions((prev) =>
        prev.map((s) =>
          s.id === sessionId
            ? { ...s, messages: [...s.messages, errorMessage], updatedAt: Date.now() }
            : s
        )
      )
      setStatusMessage('İstek sırasında bir hata oluştu.')
    } finally {
      setLoading(false)
    }
  }

  const badgeLabel = health
    ? `${health.verse_count.toLocaleString('tr-TR')} ayet • Diyanet`
    : 'Diyanet Meali'

  return (
    <div className="fixed inset-0 flex h-[100dvh] w-full bg-[#131314] text-[#e3e3e3] overflow-hidden">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <button
          type="button"
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-[1px] lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-label="Menüyü kapat"
        />
      )}

      {/* Collapsible Sidebar (desktop persistent rail / mobile slide-over) */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-72 bg-[#1e1f20] border-r border-[#2f3134] flex flex-col transition-transform duration-200 ease-out lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
        aria-label="Sohbet geçmişi"
      >
        <div className="flex items-center justify-between px-4 h-14 border-b border-[#2f3134]/70">
          <div className="flex items-center gap-2.5">
            <span
              className="w-7 h-7 rounded-lg gemini-badge flex items-center justify-center text-white font-bold text-sm"
              aria-hidden="true"
            >
              ق
            </span>
            <span className="text-[15px] font-semibold text-[#e3e3e3]">TekAyet</span>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden min-w-[40px] min-h-[40px] rounded-full flex items-center justify-center text-[#c4c7c5] hover:bg-[#282a2c] transition-colors"
            aria-label="Menüyü kapat"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div className="p-3">
          <button
            type="button"
            onClick={startNewChat}
            className="w-full flex items-center gap-2.5 px-4 py-2.5 min-h-[44px] rounded-full bg-[#282a2c] hover:bg-[#333537] text-[#e3e3e3] text-sm font-medium transition-colors"
          >
            <svg className="w-4 h-4 text-[#8ab4f8]" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            <span>Yeni sohbet</span>
          </button>
        </div>

        <div className="flex-1 overflow-y-auto custom-scroll px-2 pb-4">
          <p className="px-3 pt-2 pb-1.5 text-[11px] font-medium uppercase tracking-wider text-[#9aa0a6]">
            Son aramalar
          </p>
          {sessions.length === 0 ? (
            <p className="px-3 py-2 text-xs text-[#9aa0a6]">
              Henüz kaydedilmiş sohbet yok.
            </p>
          ) : (
            <ul className="space-y-0.5">
              {sessions.map((session) => {
                const isActive = session.id === activeSessionId
                return (
                  <li key={session.id} className="group relative flex items-center">
                    <button
                      type="button"
                      onClick={() => selectSession(session.id)}
                      className={`w-full text-left flex items-center gap-2.5 pl-3 pr-9 py-2 min-h-[40px] rounded-full text-sm transition-colors ${
                        isActive
                          ? 'bg-[#004a77]/45 text-[#e3e3e3]'
                          : 'text-[#c4c7c5] hover:bg-[#282a2c]'
                      }`}
                    >
                      <svg className="w-4 h-4 text-[#9aa0a6] flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.7} d="M8 10h.01M12 10h.01M16 10h.01M21 12c0 4.418-4.03 8-9 8a9.86 9.86 0 01-4-.8L3 20l1.3-3.9A7.6 7.6 0 013 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
                      </svg>
                      <span className="truncate">{session.title}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => deleteSession(session.id)}
                      className="absolute right-1.5 min-w-[28px] min-h-[28px] rounded-full flex items-center justify-center text-[#9aa0a6] hover:text-red-300 hover:bg-[#333537] opacity-100 lg:opacity-0 lg:group-hover:opacity-100 focus:opacity-100 transition-opacity"
                      aria-label={`${session.title} sohbetini sil`}
                    >
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                      </svg>
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>

        <div className="px-4 py-3 border-t border-[#2f3134]/70 text-xs text-[#9aa0a6]">
          {badgeLabel}
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0 min-h-0 h-full overflow-hidden">
        {/* Compact Gemini-style top bar */}
        <header className="flex items-center gap-2 px-3 sm:px-5 h-14 flex-shrink-0 bg-[#131314]/90 backdrop-blur border-b border-[#2f3134]/40">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            className="lg:hidden min-w-[44px] min-h-[44px] rounded-full flex items-center justify-center text-[#c4c7c5] hover:bg-[#282a2c] transition-colors"
            aria-label="Sohbet geçmişini aç"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M4 6h16M4 12h16M4 18h16" />
            </svg>
          </button>

          <div className="flex items-center gap-2 min-w-0">
            <h1 className="text-lg font-medium text-[#e3e3e3] truncate">TekAyet</h1>
            <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-[#1e1f20] text-[#9aa0a6] border border-[#2f3134]">
              {badgeLabel}
            </span>
          </div>

          <button
            type="button"
            onClick={startNewChat}
            className="ml-auto lg:hidden inline-flex items-center gap-1.5 px-3 min-h-[40px] rounded-full bg-[#1e1f20] hover:bg-[#282a2c] border border-[#2f3134] text-xs font-medium text-[#e3e3e3] transition-colors"
            aria-label="Yeni sohbet başlat"
          >
            <svg className="w-4 h-4 text-[#8ab4f8]" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            <span>Yeni</span>
          </button>
        </header>

        {/* Scrollable Chat Thread */}
        <main
          ref={mainRef}
          className="flex-1 min-h-0 overflow-y-auto overscroll-contain custom-scroll px-4 sm:px-6"
        >
          <div
            className={`max-w-3xl mx-auto py-6 sm:py-8 space-y-7 sm:space-y-8 ${
              messages.length === 0 ? 'min-h-full flex flex-col justify-center' : 'pb-6'
            }`}
          >
            {messages.length === 0 ? (
              <section className="flex-1 flex flex-col justify-center py-6 sm:py-12">
                <div className="space-y-4">
                  <div
                    className="w-11 h-11 rounded-2xl gemini-badge flex items-center justify-center text-white font-bold text-xl shadow-md"
                    aria-hidden="true"
                  >
                    ق
                  </div>
                  <h2 className="gemini-hero-title font-semibold gemini-gradient-text">
                    Size hangi ayetle eşlik edebilirim?
                  </h2>
                  <p className="text-sm sm:text-base text-[#9aa0a6] max-w-xl leading-relaxed">
                    Dilinin sürçmesinden ve Allah&apos;ın gazabına uğramaktan korktuğu için
                    yapıldığı ilk günden beri ağzından Kur&apos;an ayetlerinden başka söz
                    çıkmayan tek ayet uygulaması.
                  </p>
                </div>

                <div className="mt-8 grid grid-cols-1 sm:grid-cols-2 gap-2.5 sm:gap-3">
                  {STARTER_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => handleSubmit(prompt)}
                      disabled={loading}
                      className="text-left px-4 py-3.5 min-h-[52px] rounded-2xl bg-[#1e1f20] hover:bg-[#282a2c] border border-[#2f3134] hover:border-[#3c4043] text-sm text-[#e3e3e3] transition-colors flex items-center justify-between gap-2 disabled:opacity-50"
                    >
                      <span>{prompt}</span>
                      <svg
                        className="w-4 h-4 text-[#8ab4f8] flex-shrink-0"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                        aria-hidden="true"
                      >
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M9 5l7 7-7 7" />
                      </svg>
                    </button>
                  ))}
                </div>
              </section>
            ) : (
              <>
                {messages.map((msg) => (
                  <ChatBox key={msg.id} message={msg} />
                ))}
                {loading && (
                  <div
                    className="flex items-start gap-3 sm:gap-4 message-enter"
                    aria-label="Ayet aranıyor"
                  >
                    <div
                      className="w-8 h-8 rounded-full gemini-badge flex items-center justify-center text-white font-bold text-sm flex-shrink-0 animate-pulse"
                      aria-hidden="true"
                    >
                      ق
                    </div>
                    <div className="flex-1 max-w-md space-y-2.5 pt-1.5">
                      <div className="h-3.5 w-3/4 rounded-full thinking-shimmer" />
                      <div className="h-3.5 w-full rounded-full thinking-shimmer" />
                      <div className="h-3.5 w-2/3 rounded-full thinking-shimmer" />
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
          <div role="status" aria-live="polite" className="sr-only">
            {statusMessage}
          </div>
        </main>

        {/* Floating Gemini-style Bottom Composer */}
        <footer className="flex-shrink-0 px-3 sm:px-6 pt-2 safe-bottom bg-gradient-to-t from-[#131314] via-[#131314] to-transparent">
          <div className="max-w-3xl mx-auto">
            <ChatInput onSubmit={handleSubmit} loading={loading} />
          </div>
        </footer>
      </div>
    </div>
  )
}

interface ChatInputProps {
  onSubmit: (question: string) => void
  loading: boolean
}

function ChatInput({ onSubmit, loading }: ChatInputProps) {
  const [value, setValue] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)

  const submitCurrent = () => {
    const trimmed = value.trim()
    if (!trimmed || loading) return
    onSubmit(trimmed)
    setValue('')
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
  }

  const handleFormSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    submitCurrent()
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing) return
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submitCurrent()
    }
  }

  const autoResize = () => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }

  const canSend = value.trim().length > 0 && !loading

  return (
    <search>
      <form onSubmit={handleFormSubmit}>
        <label htmlFor="tek-ayet-query" className="sr-only">
          Bir konu veya soru yazın
        </label>
        <div className="flex items-end gap-2 pl-4 sm:pl-5 pr-2 py-2 rounded-[28px] bg-[#1e1f20] border border-[#2f3134] focus-within:border-[#4c8df6]/70 focus-within:bg-[#232528] transition-colors composer-shadow">
          <textarea
            id="tek-ayet-query"
            name="query"
            ref={textareaRef}
            rows={1}
            value={value}
            onChange={(e) => {
              setValue(e.target.value)
              autoResize()
            }}
            onKeyDown={handleKeyDown}
            placeholder="TekAyet'e sorun..."
            aria-describedby="tek-ayet-input-hint"
            enterKeyHint="send"
            disabled={loading}
            className="flex-1 bg-transparent py-2 text-[16px] leading-6 text-[#e3e3e3] placeholder-[#9aa0a6] resize-none focus:outline-none disabled:opacity-50"
            style={{ minHeight: '40px', maxHeight: '160px' }}
          />
          <button
            type="submit"
            disabled={!canSend}
            className={`min-w-[44px] min-h-[44px] rounded-full flex items-center justify-center flex-shrink-0 transition-all ${
              canSend
                ? 'bg-[#8ab4f8] text-[#131314] hover:bg-[#aecbfa]'
                : 'bg-[#282a2c] text-[#6e7278] cursor-not-allowed'
            }`}
            aria-label="Gönder"
          >
            <svg
              className="w-5 h-5"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M5 12h14m-6-6l6 6-6 6"
              />
            </svg>
          </button>
        </div>
        <p
          id="tek-ayet-input-hint"
          className="text-[11px] text-[#9aa0a6] mt-2 text-center px-2"
        >
          Yanıtlar Diyanet İşleri Başkanlığı Türkçe mealinden birebir alınır.
        </p>
      </form>
    </search>
  )
}

export default App
