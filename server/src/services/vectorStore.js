import { readFileSync } from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import { SURAH_NAMES_TR } from '../../surahNames.js'
import {
  normalizeTr,
  foldAscii,
  stemTr,
  stemFolded,
  tokenize,
  stripRequestFillers,
  HIGH_FREQ_QURAN_WORDS
} from './turkishText.js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const VERSES_PATH = path.resolve(__dirname, '../../../data/verses.json')
const TOPICS_PATH = path.resolve(__dirname, '../../../data/topics.json')

let _index = null

// Sure adı -> numara haritası (1-114 Türkçe isimlerden ve ASCII karşılıklarından dinamik üretilir)
const SURAH_LOOKUP = new Map()
for (let no = 1; no < SURAH_NAMES_TR.length; no++) {
  const name = SURAH_NAMES_TR[no]
  if (!name) continue
  const norm = normalizeTr(name)
  const folded = foldAscii(name)
  SURAH_LOOKUP.set(norm, no)
  SURAH_LOOKUP.set(folded, no)
  // "al i imran" -> "ali imran" gibi yaygın varyasyonlar
  SURAH_LOOKUP.set(folded.replace(/\s+/g, ''), no)
  if (no === 3) {
    SURAH_LOOKUP.set('ali imran', 3)
    SURAH_LOOKUP.set('al imran', 3)
  }
  if (no === 17) SURAH_LOOKUP.set('beniisrail', 17)
  if (no === 94) {
    SURAH_LOOKUP.set('serh', 94)
    SURAH_LOOKUP.set('alam nasrah', 94)
  }
  if (no === 9) SURAH_LOOKUP.set('tovbe', 9)
  if (no === 40) SURAH_LOOKUP.set('gafir', 40)
  if (no === 99) SURAH_LOOKUP.set('zelzele', 99)
  if (no === 111) SURAH_LOOKUP.set('mesed', 111)
  if (no === 2) SURAH_LOOKUP.set('bakara', 2)
  if (no === 25) SURAH_LOOKUP.set('furqan', 25)
  if (no === 55) SURAH_LOOKUP.set('rahman', 55)
}

// Uzun sure isimleri önce kontrol edilir (ör. "ali imran" > "imran")
const SORTED_SURAH_NAMES = Array.from(SURAH_LOOKUP.keys())
  .filter(k => k.length >= 3)
  .sort((a, b) => b.length - a.length)

/**
 * Kur'an ayeti referansı biçimlendirme (ör. "Furkan suresi 63. ayet")
 */
export function formatVerseReference(verse) {
  const name = SURAH_NAMES_TR[verse.surah_no] || verse.surah_name
  return `${name} suresi ${verse.ayah_no}. ayet`
}

/**
 * Sorguda doğrudan ayet numarası/referansı varsa döndürür.
 * Örnekler: "25:63", "25/63", "Furkan suresi 63. ayet", "Bakara 255", "Ayetel Kürsi"
 */
export function detectVerseReference(question) {
  if (!question) return null
  const folded = foldAscii(question)

  // Özel ünlü ayet kısayolları
  if (folded.includes('ayetel kursi') || folded.includes('ayet el kursi') || folded.includes('ayete l kursi')) {
    return { surahNo: 2, ayahNo: 255 }
  }

  // Sayısal format: "25:63", "25/63", "25|63"
  const numericMatch = String(question).match(/\b(\d{1,3})\s*[:/|]\s*(\d{1,3})\b/)
  if (numericMatch) {
    const surahNo = parseInt(numericMatch[1], 10)
    const ayahNo = parseInt(numericMatch[2], 10)
    if (surahNo >= 1 && surahNo <= 114 && ayahNo >= 1) {
      return { surahNo, ayahNo }
    }
  }

  // İsim + ayet numarası: "Furkan suresi 63. ayet", "Bakara 255", "Fatiha 1"
  for (const key of SORTED_SURAH_NAMES) {
    const escaped = key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    const re = new RegExp(`\\b${escaped}(?:\\s+suresi(?:nin|nde|ni)?)?\\s+(\\d{1,3})(?:\\.?\\s*ayet\\w*)?\\b`)
    const m = folded.match(re)
    if (m) {
      const ayahNo = parseInt(m[1], 10)
      if (ayahNo >= 1) {
        return { surahNo: SURAH_LOOKUP.get(key), ayahNo }
      }
    }
  }

  return null
}

/**
 * Sorgu açıkça bir sure adını soruyorsa sure numarasını döndürür.
 * "Rahman'ın sadık kulları" gibi cümlelerde YANLIŞLIKLA Rahman suresini seçmez!
 */
export function detectExplicitSurah(question) {
  if (!question) return null
  const folded = foldAscii(question)

  // Açıkça "suresi" / "sure" kelimesi geçiyorsa
  const explicitMatch = folded.match(/\b([a-z\s]{2,20}?)\s+sure(?:si|sinin|sinde|sini|ye|yi)?\b/)
  if (explicitMatch) {
    const candidate = explicitMatch[1].trim()
    for (const key of SORTED_SURAH_NAMES) {
      if (candidate === key || candidate.endsWith(` ${key}`)) {
        return SURAH_LOOKUP.get(key)
      }
    }
  }

  // Sadece sure adından ibaret kısa sorgu (ör. "Fatiha", "Yasin", "Bakara")
  const words = folded.split(' ').filter(Boolean)
  if (words.length === 1 && SURAH_LOOKUP.has(words[0])) {
    return SURAH_LOOKUP.get(words[0])
  }

  return null
}

/**
 * Ayet verilerini ve BM25 arama indeksini belleğe yükler.
 */
export function buildIndex() {
  if (_index) return _index

  const verses = JSON.parse(readFileSync(VERSES_PATH, 'utf-8'))
  let rawTopics = []
  try {
    rawTopics = JSON.parse(readFileSync(TOPICS_PATH, 'utf-8'))
  } catch {
    rawTopics = []
  }

  const N = verses.length
  const verseById = new Map()
  const docs = []
  const dfStem = new Map()
  const dfFolded = new Map()
  let totalLen = 0

  for (const v of verses) {
    verseById.set(v.id, v)
    const normText = normalizeTr(v.text_tr)
    const foldedText = foldAscii(v.text_tr)
    const tokens = tokenize(v.text_tr)
    const stems = tokens.map(stemTr)
    const fStems = tokens.map(stemFolded)

    const tfStem = new Map()
    const tfFolded = new Map()
    const seenStem = new Set()
    const seenFolded = new Set()

    for (let i = 0; i < stems.length; i++) {
      const s = stems[i]
      const f = fStems[i]
      tfStem.set(s, (tfStem.get(s) || 0) + 1)
      tfFolded.set(f, (tfFolded.get(f) || 0) + 1)
      if (!seenStem.has(s)) {
        seenStem.add(s)
        dfStem.set(s, (dfStem.get(s) || 0) + 1)
      }
      if (!seenFolded.has(f)) {
        seenFolded.add(f)
        dfFolded.set(f, (dfFolded.get(f) || 0) + 1)
      }
    }

    totalLen += stems.length
    docs.push({
      verse: v,
      normText,
      foldedText,
      tfStem,
      tfFolded,
      len: stems.length || 1
    })
  }

  const avgLen = totalLen / (N || 1)
  const idfStem = new Map()
  const idfFolded = new Map()

  for (const [term, df] of dfStem) {
    idfStem.set(term, Math.log(1 + (N - df + 0.5) / (df + 0.5)))
  }
  for (const [term, df] of dfFolded) {
    idfFolded.set(term, Math.log(1 + (N - df + 0.5) / (df + 0.5)))
  }

  // Konu / tema indeksini hazırla
  const topics = rawTopics.map(t => ({
    id: t.id,
    label: t.label,
    phrasesFolded: (t.phrases || []).map(foldAscii),
    keywordsStem: new Set((t.keywords || []).map(stemTr)),
    keywordsFolded: new Set((t.keywords || []).map(stemFolded)),
    verseWeights: new Map((t.verses || []).map(v => [v.id, v.priority || 1]))
  }))

  _index = {
    verses,
    verseById,
    docs,
    avgLen,
    idfStem,
    idfFolded,
    topics
  }

  return _index
}

/**
 * Belleğe yüklenmiş verses listesini döndürür.
 */
export function loadVerses() {
  return buildIndex().verses
}

/**
 * İndeksi yeniden oluşturmak için (ingest/enrich sonrası) sıfırlar.
 */
export function resetIndex() {
  _index = null
}

/**
 * Verilen Türkçe soru için yerel veri kaynağından en uygun ayeti (ve adayları) döndürür.
 * LLM çağrısı yapmaz.
 *
 * @param {string} question
 * @param {number} topK
 * @returns {{ best: object|null, candidates: Array, confidence: number, method: string, matchedTopics: Array<string> }}
 */
export function searchVersesLocal(question, topK = 5) {
  const index = buildIndex()
  const { verseById, docs, avgLen, idfStem, idfFolded, topics } = index

  if (!question || !question.trim()) {
    return { best: null, candidates: [], confidence: 0, method: 'empty', matchedTopics: [] }
  }

  // 1. Doğrudan ayet referansı (ör. "Furkan suresi 63. ayet", "25:63", "Ayetel Kürsi")
  const ref = detectVerseReference(question)
  if (ref) {
    const exact = verseById.get(`${ref.surahNo}|${ref.ayahNo}`)
    if (exact) {
      const candidate = {
        verse: exact,
        score: 1,
        rawScore: 100,
        matchedWords: []
      }
      return {
        best: candidate,
        candidates: [candidate],
        confidence: 1,
        method: 'reference',
        matchedTopics: []
      }
    }
  }

  // 2. Açıkça sure sorulmuşsa (ör. "Furkan suresi" veya "Fatiha")
  const explicitSurahNo = detectExplicitSurah(question)
  if (explicitSurahNo) {
    const firstVerse = verseById.get(`${explicitSurahNo}|1`)
    if (firstVerse) {
      const candidate = {
        verse: firstVerse,
        score: 0.9,
        rawScore: 90,
        matchedWords: []
      }
      return {
        best: candidate,
        candidates: [candidate],
        confidence: 0.9,
        method: 'surah_reference',
        matchedTopics: []
      }
    }
  }

  // 3. Doğal dil sorgusunu temizle ve analiz et
  const rawFolded = foldAscii(question)
  const cleaned = stripRequestFillers(question)
  const cleanedNorm = normalizeTr(cleaned || question)
  const cleanedFolded = foldAscii(cleanedNorm)

  const queryTokens = tokenize(cleanedNorm)
  const fallbackTokens = queryTokens.length > 0 ? queryTokens : tokenize(question)

  const queryStems = []
  const queryFoldedStems = []
  const uniqueStems = new Set()

  for (const tok of fallbackTokens) {
    const s = stemTr(tok)
    const f = stemFolded(tok)
    if (!uniqueStems.has(f)) {
      uniqueStems.add(f)
      queryStems.push(s)
      queryFoldedStems.push(f)
    }
  }

  // 4. Konu / tema eşleştirmesi (kalıp + anahtar kelime)
  const topicBoosts = new Map() // verseId -> boost score
  const matchedTopics = []
  let maxTopicStrength = 0

  for (const topic of topics) {
    let strength = 0

    // Kalıp (phrase) eşleşmesi en güçlü sinyal
    for (const phrase of topic.phrasesFolded) {
      if (phrase.length >= 4 && rawFolded.includes(phrase)) {
        strength += 4.5 + Math.min(2, phrase.split(' ').length * 0.5)
      } else if (phrase.length >= 4 && cleanedFolded.includes(phrase)) {
        strength += 4.0
      }
    }

    // Anahtar kelime eşleşmesi (özelleşmiş kökler daha yüksek ağırlık alır)
    // Kısa kelimelerde (<=3 harf) ASCII katlama "küs"/"kuş" gibi yanlış eşleşmeleri önlemek için kapalıdır
    for (let i = 0; i < queryStems.length; i++) {
      const s = queryStems[i]
      const f = queryFoldedStems[i]
      const exactMatch = topic.keywordsStem.has(s)
      const foldedMatch = s.length >= 4 && topic.keywordsFolded.has(f)
      if (exactMatch || foldedMatch) {
        // "ruh" veya "yol" gibi genel kelimeleri tek başına abartma
        const isGeneric = s === 'ruh' || s === 'yol' || s === 'hayat' || s === 'insan' || s === 'kalp' || s === 'kul' || s === 'iyilik' || s === 'kötülük'
        strength += isGeneric ? 1.1 : 2.8
      }
    }

    // Eğer hem kalıp hem keyword tuttuysa ekstra sinerji
    if (strength >= 2.0) {
      matchedTopics.push({ id: topic.id, label: topic.label, strength })
      if (strength > maxTopicStrength) maxTopicStrength = strength

      for (const [vId, priority] of topic.verseWeights) {
        const contribution = strength * (0.6 + priority * 0.14)
        topicBoosts.set(vId, (topicBoosts.get(vId) || 0) + contribution)
      }
    }
  }

  matchedTopics.sort((a, b) => b.strength - a.strength)

  // 5. Tüm 6.236 ayet üzerinde BM25 + tam ifade + konu skoru hesapla
  const k1 = 1.4
  const b = 0.65
  const phraseQueryFolded = cleanedFolded.length >= 6 ? cleanedFolded : ''
  const phraseWords = phraseQueryFolded ? phraseQueryFolded.split(' ').filter(w => w.length >= 3) : []

  const scored = []
  let maxRawScore = 0

  for (const doc of docs) {
    let bm25 = 0
    const matchedWords = []
    let distinctHits = 0

    for (let i = 0; i < queryStems.length; i++) {
      const s = queryStems[i]
      const f = queryFoldedStems[i]

      const exactCount = doc.tfStem.get(s) || 0
      // Kısa Türkçe kelimelerde (ör. "kuş"/"küs") ASCII katlama yanlış eşleşme üretmesin
      const foldCount = s.length >= 4 ? (doc.tfFolded.get(f) || 0) : 0
      const tf = exactCount > 0 ? exactCount : foldCount
      if (tf === 0) continue

      distinctHits++
      matchedWords.push(fallbackTokens[i])

      let idf = exactCount > 0 ? (idfStem.get(s) || 1.0) : (idfFolded.get(f) || 0.85) * 0.9
      // Çok sık geçen Kur'an kelimelerinin tek başına baskın olmasını önle
      if (HIGH_FREQ_QURAN_WORDS.has(s) || HIGH_FREQ_QURAN_WORDS.has(f)) {
        idf *= 0.35
      }

      const denom = tf + k1 * (1 - b + b * (doc.len / avgLen))
      bm25 += idf * ((tf * (k1 + 1)) / denom)
    }

    // Tam ifade (exact substring) eşleşmesi bonusu
    let phraseBonus = 0
    if (phraseWords.length >= 2 && doc.foldedText.includes(phraseQueryFolded)) {
      phraseBonus = 8.0 + Math.min(6.0, phraseWords.length * 1.5)
    } else if (phraseWords.length >= 2) {
      // Ardışık ikili (bigram) eşleşmeler
      for (let i = 0; i < phraseWords.length - 1; i++) {
        const bg = `${phraseWords[i]} ${phraseWords[i + 1]}`
        if (bg.length >= 7 && doc.foldedText.includes(bg)) {
          phraseBonus += 2.8
        }
      }
    }

    const topicBoost = topicBoosts.get(doc.verse.id) || 0

    // Çoklu sorgu kelimesi kapsam bonusu
    const coverageRatio = queryStems.length > 0 ? distinctHits / queryStems.length : 0
    const coverageBonus = distinctHits >= 2 ? coverageRatio * 3.0 : 0

    let rawScore = bm25 + phraseBonus + topicBoost + coverageBonus
    if (rawScore <= 0) continue

    // Çok kısa/parçalı (ör. huruf-u mukattaa "Elif, Lam, Mim.") veya aşırı uzun ayetlere hafif ceza
    const charLen = doc.verse.text_tr.length
    if (charLen < 20) rawScore *= 0.55
    else if (charLen <= 320) rawScore *= 1.05
    else if (charLen > 750) rawScore *= 0.92

    if (rawScore > maxRawScore) maxRawScore = rawScore

    scored.push({
      verse: doc.verse,
      rawScore,
      bm25,
      topicBoost,
      phraseBonus,
      distinctHits,
      matchedWords
    })
  }

  if (scored.length === 0) {
    return { best: null, candidates: [], confidence: 0, method: 'no_match', matchedTopics: [] }
  }

  scored.sort((a, b) => b.rawScore - a.rawScore)
  const top = scored.slice(0, topK)
  const bestItem = top[0]

  // Gerçekçi güven skoru (0.0 - 0.99)
  let confidence = 0
  if (bestItem.phraseBonus >= 8.0) {
    confidence = 0.96
  } else if (maxTopicStrength >= 4.0) {
    confidence = Math.min(0.95, 0.80 + bestItem.rawScore / 80)
  } else if (maxTopicStrength >= 2.0) {
    confidence = Math.min(0.90, 0.68 + bestItem.rawScore / 70)
  } else if (bestItem.distinctHits >= 2 && bestItem.bm25 >= 5.0) {
    confidence = Math.min(0.88, 0.55 + bestItem.bm25 / 35)
  } else if (bestItem.bm25 >= 4.5) {
    confidence = Math.min(0.75, 0.40 + bestItem.bm25 / 30)
  } else if (bestItem.rawScore >= 2.0) {
    confidence = Math.min(0.50, 0.22 + bestItem.rawScore / 20)
  } else {
    confidence = Math.min(0.24, bestItem.rawScore / 10)
  }

  const normalizedTop = top.map((item) => ({
    verse: item.verse,
    score: Number(
      Math.min(0.99, Math.max(0.05, confidence * (item.rawScore / (bestItem.rawScore || 1)))).toFixed(2)
    ),
    rawScore: Number(item.rawScore.toFixed(2)),
    matchedWords: item.matchedWords
  }))

  const method = maxTopicStrength >= 2.0 ? 'local_topic' : 'local_bm25'

  return {
    best: normalizedTop[0],
    candidates: normalizedTop,
    confidence: Number(confidence.toFixed(2)),
    method,
    matchedTopics: matchedTopics.slice(0, 3).map(t => t.label)
  }
}

/**
 * Geriye dönük uyumluluk: eski imza ile skorlu ayet listesi döndürür.
 */
export function scoreVersesByKeywords(question, _verses, topK = 1) {
  return searchVersesLocal(question, topK).candidates
}
