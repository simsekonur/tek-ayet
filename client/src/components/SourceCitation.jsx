function SourceCitation({ source }) {
  const reference = source.reference || `${source.surah_name} suresi ${source.ayah_no}. ayet`
  const matchPercent = Math.min(100, Math.max(0, Math.round((source.score || 0) * 100)))

  return (
    <details className="source-card rounded-r-xl p-3 transition-all hover:bg-slate-100 group">
      <summary className="flex items-center gap-2 cursor-pointer list-none">
        <span className="w-5 h-5 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center text-xs font-semibold flex-shrink-0">
          ق
        </span>
        <span className="text-sm font-medium text-slate-700">
          {reference}
        </span>
        <span className="ml-auto text-xs text-slate-400 flex-shrink-0">
          Eşleşme: %{matchPercent}
        </span>
        <svg
          className="w-4 h-4 text-slate-400 transition-transform group-open:rotate-180 flex-shrink-0"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </summary>
      <div className="mt-2 pt-2 border-t border-slate-200">
        <p className="text-sm text-slate-600 leading-relaxed">{source.text_tr}</p>
        <p className="mt-2 text-xs text-slate-400">
          Sure {source.surah_no}, Ayet {source.ayah_no}
        </p>
      </div>
    </details>
  )
}

export default SourceCitation
