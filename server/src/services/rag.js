import fetch from 'node-fetch'
import { buildIndex, searchVersesLocal, formatVerseReference } from './vectorStore.js'

// Çok nadir (~%0.1) yedek LLM çağrısı için eşik değeri
const LLM_FALLBACK_THRESHOLD = 0.20

function isLlmFallbackEnabled() {
  const flag = String(process.env.LLM_FALLBACK_ENABLED || '').toLowerCase()
  const key = process.env.OPENROUTER_API_KEY || ''
  return flag === 'true' && key.length > 12 && !key.includes('...')
}

/**
 * Yalnızca yerel veri kaynağında hiç/yetersiz eşleşme olduğunda (~%0.1 durum) çağrılır.
 * LLM serbest metin üretmez; sadece bir ayet ID'si ("sure|ayet") seçer ve gerçek
 * meal metni doğrudan data/verses.json içinden döndürülür.
 */
async function rareLlmSelectVerse(question, candidates) {
  const apiKey = process.env.OPENROUTER_API_KEY
  const baseUrl = (process.env.OPENROUTER_BASE_URL || 'https://openrouter.ai/api/v1').replace(/\/+$/, '')
  const model = process.env.OPENROUTER_MODEL || 'openai/gpt-4o-mini'

  const candidateHint = candidates.length > 0
    ? `\nAday ayetler:\n${candidates.map(c => `- ${c.verse.id}: ${c.verse.text_tr.slice(0, 160)}`).join('\n')}`
    : ''

  const response = await fetch(`${baseUrl}/chat/completions`, {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${apiKey}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      model,
      temperature: 0,
      max_tokens: 20,
      messages: [
        {
          role: 'system',
          content: 'Sen bir Kur\'an ayet seçicisisin. Kullanıcının sorusuna en uygun TEK bir ayetin yalnızca "sure_no|ayet_no" kimliğini döndür (örnek: 25|63). Başka hiçbir şey yazma.'
        },
        {
          role: 'user',
          content: `${question}${candidateHint}`
        }
      ]
    })
  })

  if (!response.ok) return null
  const data = await response.json()
  const raw = data?.choices?.[0]?.message?.content?.trim() || ''
  const match = raw.match(/(\d{1,3})\s*[|:/]\s*(\d{1,3})/)
  if (!match) return null

  const id = `${parseInt(match[1], 10)}|${parseInt(match[2], 10)}`
  return buildIndex().verseById.get(id) || null
}

function buildSingleVerseResponse(verse, score, method, matchedWords = []) {
  const reference = formatVerseReference(verse)
  const answer = `${verse.text_tr}\n\n${reference}`

  return {
    answer,
    reference,
    method,
    sources: [
      {
        id: verse.id,
        surah_name: verse.surah_name,
        surah_no: verse.surah_no,
        ayah_no: verse.ayah_no,
        reference,
        text_tr: verse.text_tr,
        score,
        matchedWords
      }
    ]
  }
}

/**
 * Kullanıcı sorusuna Kur'an Türkçe mealinden (data/verses.json) TEK bir ayetle cevap verir.
 * Cevaplar doğrudan yerel arama motoruyla üretilir; dış LLM çağrısı yalnızca çok nadir
 * eşleşmeyen durumlarda ve özellikle etkinleştirildiğinde yedek olarak kullanılır.
 *
 * @param {string} question - Kullanıcı sorusu
 * @returns {Promise<{answer: string, reference?: string, method: string, sources: Array}>}
 */
export async function ragAnswer(question) {
  if (!question || question.trim().length === 0) {
    return {
      answer: 'Lütfen bir soru veya konu yazın.',
      method: 'empty',
      sources: []
    }
  }

  const index = buildIndex()
  if (!index.verses || index.verses.length === 0) {
    return {
      answer: 'Kur\'an veritabanı henüz yüklenmemiş. Lütfen önce /api/ingest çağrısı yapın.',
      method: 'error',
      sources: []
    }
  }

  // 1. Öncelikle tamamen yerel veri kaynağından ara (LLM çağrısı yok)
  const result = searchVersesLocal(question, 5)

  // 2. Yerel eşleşme yeterliyse doğrudan tek ayet olarak döndür
  if (result.best && result.confidence >= LLM_FALLBACK_THRESHOLD) {
    return buildSingleVerseResponse(
      result.best.verse,
      result.best.score,
      result.method,
      result.best.matchedWords
    )
  }

  // 3. Çok nadir (~%0.1) yedek durum: LLM fallback açıksa sadece ayet ID'si seçtir
  if (isLlmFallbackEnabled()) {
    try {
      const llmVerse = await rareLlmSelectVerse(question, result.candidates)
      if (llmVerse) {
        return buildSingleVerseResponse(llmVerse, 0.75, 'llm_fallback', [])
      }
    } catch (err) {
      console.error('Nadir LLM yedek çağrısı başarısız:', err.message)
    }
  }

  // 4. LLM kapalıysa ama zayıf da olsa bir yerel aday varsa en yakın tek ayeti döndür
  if (result.best) {
    return buildSingleVerseResponse(
      result.best.verse,
      result.best.score,
      result.method,
      result.best.matchedWords
    )
  }

  return {
    answer: `Bu ifadeyle doğrudan örtüşen bir ayet bulunamadı. Lütfen soruyu farklı kelimelerle tekrar yazın.`,
    method: 'no_match',
    sources: []
  }
}
