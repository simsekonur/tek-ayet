import fetch from 'node-fetch'
import { writeFileSync, mkdirSync, existsSync } from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import { SURAH_NAMES_TR } from '../../surahNames.js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const DATA_DIR = path.resolve(__dirname, '../../../data')

// Diyanet / açık Kuran API'si
const API_BASE = 'https://api.alquran.cloud/v1/quran/tr.diyanet'

export const VERSSES_FILE = path.join(DATA_DIR, 'verses.json')

const ensureDir = () => {
  if (!existsSync(DATA_DIR)) {
    mkdirSync(DATA_DIR, { recursive: true })
  }
}

// Tüm ayetleri API'den çeker ve JSON olarak kaydeder
export async function fetchVerses() {
  const response = await fetch(API_BASE)
  if (!response.ok) {
    throw new Error(`API isteği başarısız: ${response.status}`)
  }

  const data = await response.json()
  if (data.code !== 200 || !data.data) {
    throw new Error('Geçersiz API yanıtı')
  }

  const verses = data.data.surahs.flatMap((surah) =>
    surah.ayahs.map((ayah) => ({
      id: `${surah.number}|${ayah.numberInSurah}`,
      surah_name: SURAH_NAMES_TR[surah.number] || surah.name,
      surah_no: surah.number,
      ayah_no: ayah.numberInSurah,
      text_tr: ayah.text.trim(),
      juz_no: ayah.juz || null
    }))
  )

  return verses
}

// Ayetleri proje içine JSON olarak kaydeder
export async function runIngest() {
  ensureDir()

  const verses = await fetchVerses()
  console.log(`${verses.length} ayet API'den alındı.`)

  writeFileSync(VERSSES_FILE, JSON.stringify(verses, null, 2))
  console.log('Veri dosyası kaydedildi: data/verses.json')
  return { verseCount: verses.length }
}
