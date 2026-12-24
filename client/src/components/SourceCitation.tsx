import type { SourceCitationData } from '../types'

interface SourceCitationProps {
  source: SourceCitationData
}

function SourceCitation({ source }: SourceCitationProps) {
  const reference = source.reference || `${source.surah_name} suresi ${source.ayah_no}. ayet`
  const matchPercent = Math.min(100, Math.max(0, Math.round((source.score || 0) * 100)))

  return (
    <details className="rounded-2xl bg-[#1e1f20] border border-[#2f3134] overflow-hidden transition-colors hover:border-[#3c4043] group">
      <summary className="flex items-center gap-2.5 px-3.5 py-2.5 cursor-pointer list-none min-h-[44px] select-none">
        <span
          className="w-6 h-6 rounded-full bg-[#282a2c] text-[#8ab4f8] border border-[#3c4043] flex items-center justify-center text-xs font-semibold flex-shrink-0"
          aria-hidden="true"
        >
          ق
        </span>
        <span className="text-sm font-medium text-[#e3e3e3] truncate">{reference}</span>
        <span className="ml-auto inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-[#282a2c] text-[#c4c7c5] flex-shrink-0">
          Eşleşme: %{matchPercent}
        </span>
        <svg
          className="w-4 h-4 text-[#9aa0a6] transition-transform duration-200 group-open:rotate-180 flex-shrink-0"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
          aria-hidden="true"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </summary>
      <div className="px-4 pb-3.5 pt-2.5 border-t border-[#2f3134]">
        <p className="text-sm text-[#c4c7c5] leading-relaxed">{source.text_tr}</p>
        <p className="mt-2.5 text-xs text-[#9aa0a6]">
          Sure {source.surah_no}, Ayet {source.ayah_no}
          {source.matched_words.length > 0 && (
            <span> • Eşleşen kelimeler: {source.matched_words.join(', ')}</span>
          )}
        </p>
      </div>
    </details>
  )
}

export default SourceCitation
