import { useState } from 'react'
import type { ChatMessage } from '../types'
import SourceCitation from './SourceCitation'

interface ChatBoxProps {
  message: ChatMessage
}

function ChatBox({ message }: ChatBoxProps) {
  const [copied, setCopied] = useState(false)
  const isUser = message.role === 'user'

  const handleCopy = async () => {
    try {
      const ref = message.sources?.[0]?.reference
      const textToCopy = ref ? `${message.content}\n— ${ref}` : message.content
      await navigator.clipboard.writeText(textToCopy)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1800)
    } catch {
      // Clipboard API may be unavailable on non-HTTPS origins.
    }
  }

  if (isUser) {
    return (
      <article className="flex justify-end message-enter" aria-label="Kullanıcı mesajı">
        <div className="max-w-[88%] sm:max-w-[75%] rounded-3xl rounded-tr-lg bg-[#282a2c] text-[#e3e3e3] px-4 py-2.5 sm:px-5 sm:py-3">
          <p className="whitespace-pre-wrap text-[15px] sm:text-base leading-relaxed break-words">
            {message.content}
          </p>
        </div>
      </article>
    )
  }

  return (
    <article
      className="flex items-start gap-3 sm:gap-4 message-enter"
      aria-label="TekAyet yanıtı"
    >
      <div
        className="w-8 h-8 rounded-full gemini-badge flex items-center justify-center text-white font-bold text-sm flex-shrink-0 mt-0.5 shadow-sm"
        aria-hidden="true"
      >
        ق
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex flex-wrap items-center gap-2 mb-1.5">
          <span className="text-xs font-medium text-[#c4c7c5]">TekAyet</span>
          {message.abstained && (
            <span className="text-[11px] px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-400/25 font-medium">
              Doğrudan eşleşme yok
            </span>
          )}
        </div>

        <div
          className={
            message.abstained
              ? 'rounded-2xl bg-amber-500/10 border border-amber-400/20 px-4 py-3 text-amber-100'
              : 'text-[#e3e3e3]'
          }
        >
          <p className="whitespace-pre-wrap text-[15px] sm:text-[17px] leading-[1.7] font-normal break-words">
            {message.content}
          </p>
        </div>

        {message.sources && message.sources.length > 0 && (
          <div className="mt-3.5 max-w-xl">
            {message.sources.map((src) => (
              <SourceCitation key={src.id} source={src} />
            ))}
          </div>
        )}

        <div className="mt-2.5 flex items-center gap-2 text-xs text-[#9aa0a6]">
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 min-h-[32px] rounded-full text-[#9aa0a6] hover:text-[#e3e3e3] hover:bg-[#282a2c] transition-colors"
            aria-label={copied ? 'Kopyalandı' : 'Ayeti kopyala'}
          >
            {copied ? (
              <>
                <svg className="w-3.5 h-3.5 text-emerald-400" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
                <span className="text-emerald-400">Kopyalandı</span>
              </>
            ) : (
              <>
                <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={1.8}
                    d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"
                  />
                </svg>
                <span>Kopyala</span>
              </>
            )}
          </button>

          <span className="text-[#6e7278]">•</span>
          <span>
            {new Date(message.timestamp).toLocaleTimeString('tr-TR', {
              hour: '2-digit',
              minute: '2-digit'
            })}
          </span>
          {typeof message.latencyMs === 'number' && message.latencyMs > 0 && (
            <>
              <span className="text-[#6e7278]">•</span>
              <span>{(message.latencyMs / 1000).toFixed(1)} sn</span>
            </>
          )}
        </div>
      </div>
    </article>
  )
}

export default ChatBox
