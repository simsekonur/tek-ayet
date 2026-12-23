import SourceCitation from './SourceCitation'

function ChatBox({ message }) {
  const isUser = message.role === 'user'

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div className={`max-w-[80%] ${isUser ? 'order-2' : 'order-1'}`}>
        {!isUser && (
          <div className="flex items-center gap-2 mb-1">
            <div className="w-7 h-7 rounded-xl bg-blue-600 flex items-center justify-center text-white font-bold text-sm">
              ق
            </div>
            <span className="text-xs text-slate-500 font-medium">TekAyet</span>
          </div>
        )}
        <div
          className={`rounded-2xl px-4 py-3 ${isUser ? 'chat-bubble-user rounded-tr-none' : 'chat-bubble-bot rounded-tl-none'}`}
        >
          <p className="whitespace-pre-wrap text-base leading-relaxed">{message.content}</p>
        </div>
        {message.sources && message.sources.length > 0 && (
          <div className="mt-2 space-y-1">
            {message.sources.map((src, idx) => (
              <SourceCitation key={idx} source={src} index={idx + 1} />
            ))}
          </div>
        )}
        <div className="mt-1 text-xs text-slate-400 text-right">
          {new Date(message.timestamp).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })}
        </div>
      </div>
      {isUser && <div className="w-7 h-7 rounded-xl bg-slate-200 flex items-center justify-center text-slate-600 font-medium text-sm order-1">S</div>}
    </div>
  )
}

export default ChatBox
