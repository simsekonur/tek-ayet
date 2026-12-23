// data/verses.json dosyasını doğru Türkçe sure isimleri ve data/topics.json
// içindeki konu etiketleriyle zenginleştirir.
// Kullanım: node scripts/enrichVerses.js

import { readFileSync, writeFileSync } from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import { SURAH_NAMES_TR } from '../server/surahNames.js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const versesPath = path.resolve(__dirname, '../data/verses.json')
const topicsPath = path.resolve(__dirname, '../data/topics.json')

const verses = JSON.parse(readFileSync(versesPath, 'utf-8'))
const topics = JSON.parse(readFileSync(topicsPath, 'utf-8'))

const verseTopics = new Map()
for (const topic of topics) {
  for (const ref of topic.verses || []) {
    if (!verseTopics.has(ref.id)) {
      verseTopics.set(ref.id, [])
    }
    const list = verseTopics.get(ref.id)
    if (!list.includes(topic.id)) {
      list.push(topic.id)
    }
  }
}

let taggedCount = 0
for (const verse of verses) {
  verse.surah_name = SURAH_NAMES_TR[verse.surah_no] || verse.surah_name
  const tags = verseTopics.get(verse.id)
  if (tags && tags.length > 0) {
    verse.topics = tags
    taggedCount++
  } else {
    delete verse.topics
  }
}

writeFileSync(versesPath, JSON.stringify(verses, null, 2) + '\n', 'utf-8')
console.log(`Toplam ${verses.length} ayet güncellendi.`)
console.log(`${taggedCount} seçkin ayete konu etiketleri eklendi (${topics.length} tema).`)

