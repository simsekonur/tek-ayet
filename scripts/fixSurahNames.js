// data/verses.json içindeki sure isimlerini doğru Türkçe sure isimleriyle günceller
// Kullanım: node scripts/fixSurahNames.js

import { SURAH_NAMES_TR } from '../server/surahNames.js'
import { readFileSync, writeFileSync } from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const versesPath = path.resolve(__dirname, '../data/verses.json')

const data = JSON.parse(readFileSync(versesPath, 'utf-8'))

for (const verse of data) {
  verse.surah_name = SURAH_NAMES_TR[verse.surah_no] || verse.surah_name
}

writeFileSync(versesPath, JSON.stringify(data, null, 2) + '\n', 'utf-8')

console.log(`${data.length} ayetin sure isimleri Türkçe olarak güncellendi.`)
console.log('Örnek (25:63):', data.find(v => v.id === '25|63')?.surah_name)
console.log('Örnek (88:1):', data.find(v => v.id === '88|1')?.surah_name)
console.log('Örnek (114:1):', data.find(v => v.id === '114|1')?.surah_name)
