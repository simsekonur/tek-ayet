// Türkçe metin normalizasyonu, kök bulma (light stemming) ve anlamsız kelime temizleme

const CIRCUMFLEX_MAP = {
  'â': 'a', 'Â': 'a',
  'î': 'i', 'Î': 'i',
  'û': 'u', 'Û': 'u',
  'ê': 'e', 'Ê': 'e',
  'ô': 'o', 'Ô': 'o'
}

const ASCII_FOLD_MAP = {
  'ç': 'c', 'ğ': 'g', 'ı': 'i', 'ö': 'o', 'ş': 's', 'ü': 'u',
  'â': 'a', 'î': 'i', 'û': 'u', 'ê': 'e', 'ô': 'o'
}

// Konuşma dili dolgu kelimeleri + Türkçe bağlaç/edat/zamirler
export const STOP_WORDS = new Set([
  // Temel bağlaçlar ve edatlar
  've', 'veya', 'ya', 'da', 'de', 'ki', 'ile', 'için', 'gibi', 'kadar',
  'göre', 'karşı', 'doğru', 'sonra', 'önce', 'beri', 'üzere', 'üzerine',
  'hakkında', 'ilgili', 'dair', 'olan', 'oldu', 'olur', 'olsun', 'olarak',
  'ama', 'fakat', 'ancak', 'lakin', 'çünkü', 'zira', 'hem', 'ise', 'bile',
  'sadece', 'yalnız', 'yalnızca', 'daha', 'çok', 'az', 'pek', 'en', 'hiç',
  'her', 'bazı', 'birçok', 'tüm', 'bütün', 'bir', 'bu', 'şu', 'o',
  'bunlar', 'şunlar', 'onlar', 'bunu', 'şunu', 'onu', 'buna', 'şuna', 'ona',
  'bunun', 'şunun', 'onun', 'bundan', 'şundan', 'ondan', 'bunda', 'şunda', 'onda',
  // Zamirler
  'ben', 'sen', 'biz', 'siz', 'bana', 'sana', 'bize', 'size', 'beni', 'seni',
  'bizi', 'sizi', 'benim', 'senin', 'bizim', 'sizin', 'bende', 'sende',
  'benden', 'senden', 'kendi', 'kendini', 'kendisi', 'kendime', 'kendine',
  // Soru & istek kalıpları
  'ne', 'nasıl', 'neden', 'niçin', 'niye', 'nerede', 'nereye', 'nereden',
  'kim', 'kime', 'kimi', 'kimin', 'hangi', 'hangisi', 'kaç', 'acaba', 'lütfen',
  'mi', 'mı', 'mu', 'mü', 'misin', 'mısın', 'musun', 'müsün',
  'misiniz', 'mısınız', 'musunuz', 'müsünüz', 'midir', 'mıdır', 'mudur', 'müdür',
  'var', 'yok', 'değil', 'ise', 'idi', 'imiş', 'olabilir', 'olabilirdi',
  // Uygulama / istek dolgu fiilleri
  'ayet', 'ayeti', 'ayetler', 'ayetleri', 'ayetini', 'ayetlerden', 'ayetinde',
  'sure', 'suresi', 'suresinin', 'suresinde', 'surah',
  'kuran', 'kuranı', 'kuranda', 'kurandan', 'kerim',
  'meal', 'meali', 'mealinde', 'mealinden', 'türkçe', 'diyanet', 'tefsir',
  'belirt', 'belirtebilir', 'söyle', 'söyleyebilir', 'göster', 'gösterebilir',
  'ver', 'verir', 'verebilir', 'öner', 'önerebilir', 'getir', 'getirebilir',
  'yaz', 'yazabilir', 'paylaş', 'paylaşabilir', 'bul', 'bulabilir',
  'anlat', 'anlatır', 'anlatan', 'geçen', 'bahseden', 'bahsedilen',
  'ilgili', 'alakalı', 'konusunda', 'konulu', 'hakkında', 'diyor', 'der',
  'düşünüyorum', 'istiyorum', 'arıyorum', 'merak', 'ediyorum', 'sorum', 'soru',
  // Ek yardımcı sözcükler
  'şey', 'şeyi', 'şeyler', 'olanlar', 'olmuş', 'olacak', 'olma', 'olmak',
  'etmek', 'eder', 'etti', 'edilen', 'etme', 'yapmak', 'yapar', 'yaptı',
  'yapılan', 'yapma', 'gelir', 'geldi', 'gitti', 'gider', 'diğer', 'aynı',
  'artık', 'şimdi', 'bugün', 'böyle', 'şöyle', 'öyle', 'işte', 'sanki',
  'zaman', 'defa', 'kez', 'tane', 'kısaca', 'örnek', 'lütfen'
])

// Yalnızca gerçek eşleşmelerde düşük bilgi değeri olan çok sık Kur'an kelimeleri
export const HIGH_FREQ_QURAN_WORDS = new Set([
  'allah', 'rabb', 'rab', 'insan', 'kul', 'inan', 'mümin', 'kafir',
  'dünya', 'yer', 'gök', 'gün', 'söz', 'yol', 'iş', 'kişi', 'kimse'
])

// Türkçe karakterleri koruyarak küçük harfe çevirir, şapkalı harfleri sadeleştirir
export function normalizeTr(text) {
  if (!text) return ''
  let s = String(text)
  // Şapkalı harfleri sadeleştir (Rahmân -> Rahman, İbrâhîm -> İbrahim)
  s = s.replace(/[âÂîÎûÛêÊôÔ]/g, ch => CIRCUMFLEX_MAP[ch] || ch)
  // Türkçe kurallarına göre küçük harfe çevir (İ -> i, I -> ı)
  s = s.toLocaleLowerCase('tr-TR')
  // Apostrof ve birleştirici nokta temizliği
  s = s.replace(/\u0307/g, '')
  s = s.replace(/['’`´ʻʼ]/g, '')
  // Türkçe harfler dahil sadece harf, rakam ve boşluk bırak
  s = s.replace(/[^a-zçğıöşü0-9\s]/g, ' ')
  return s.replace(/\s+/g, ' ').trim()
}

// Karşılaştırma için ASCII katlama (sukur -> şükür, haksizliga -> haksızlığa vb.)
export function foldAscii(text) {
  if (!text) return ''
  return normalizeTr(text).replace(/[çğıöşüâîûêô]/g, ch => ASCII_FOLD_MAP[ch] || ch)
}

// Türkçe basit çekim eki soyucu (en uzundan kısaya, sıralı)
const SUFFIXES = [
  // Birleşik / çok heceli çekim ekleri
  'larından', 'lerinden', 'larınızdan', 'lerinizden', 'larımızdan', 'lerimizden',
  'larını', 'lerini', 'larına', 'lerine', 'larında', 'lerinde', 'larınız', 'leriniz',
  'larımız', 'lerimiz', 'larının', 'lerinin', 'lardır', 'lerdir',
  'acaklardır', 'eceklerdir', 'abilecek', 'ebilecek', 'abilmesi', 'ebilmesi',
  'maktadır', 'mektedir', 'sınız', 'siniz', 'sunuz', 'sünüz',
  'madıkça', 'medikçe', 'dığında', 'diğinde', 'duğunda', 'düğünde',
  'tığında', 'tiğinde', 'tuğunda', 'tüğünde',
  'mayacak', 'meyecek', 'ıyorsun', 'iyorsun', 'uyorsun', 'üyorsun',
  'ıyorum', 'iyorum', 'uyorum', 'üyorum',
  'mıştım', 'miştim', 'muştum', 'müştüm',
  'acağımı', 'eceğimi', 'acağın', 'eceğin', 'acağı', 'eceği',
  'acağız', 'eceğiz', 'acak', 'ecek', 'acag', 'eceg',
  'lıktan', 'likten', 'luktan', 'lükten', 'lığa', 'liğe', 'luğa', 'lüğe',
  'lığı', 'liği', 'luğu', 'lüğü', 'lığın', 'liğin', 'luğun', 'lüğün',
  'lığında', 'liğinde', 'luğunda', 'lüğünde',
  'sızlık', 'sizlik', 'suzluk', 'süzlük', 'sızlığa', 'sizliğe', 'sızlığı', 'sizliği',
  'ması', 'mesi', 'mayı', 'meyi', 'maya', 'meye', 'mada', 'mede', 'madan', 'meden',
  'mışlar', 'mişler', 'muşlar', 'müşler', 'dılar', 'diler', 'dular', 'düler',
  'tılar', 'tiler', 'tular', 'tüler', 'ıyor', 'iyor', 'uyor', 'üyor',
  'nden', 'ndan', 'tten', 'ttan', 'dden', 'ddan',
  'ında', 'inde', 'unda', 'ünde', 'ına', 'ine', 'una', 'üne',
  'ını', 'ini', 'unu', 'ünü', 'ının', 'inin', 'unun', 'ünün',
  'ımız', 'imiz', 'umuz', 'ümüz', 'ınız', 'iniz', 'unuz', 'ünüz',
  'ları', 'leri', 'lara', 'lere', 'ların', 'lerin', 'lardan', 'lerden',
  'lar', 'ler', 'dan', 'den', 'tan', 'ten', 'nda', 'nde', 'yla', 'yle',
  'lık', 'lik', 'luk', 'lük', 'mış', 'miş', 'muş', 'müş',
  'sız', 'siz', 'suz', 'süz', 'dır', 'dir', 'dur', 'dür', 'tır', 'tir', 'tur', 'tür',
  'dım', 'dim', 'dum', 'düm', 'tım', 'tim', 'tum', 'tüm',
  'dık', 'dik', 'duk', 'dük', 'tık', 'tik', 'tuk', 'tük',
  'dın', 'din', 'dun', 'dün', 'tın', 'tin', 'tun', 'tün',
  'ım', 'im', 'um', 'üm', 'ın', 'in', 'un', 'ün',
  'sı', 'si', 'su', 'sü', 'yı', 'yi', 'yu', 'yü',
  'ya', 'ye', 'da', 'de', 'ta', 'te', 'la', 'le',
  'ca', 'ce', 'ça', 'çe', 'na', 'ne', 'nı', 'ni', 'nu', 'nü',
  'dı', 'di', 'du', 'dü', 'tı', 'ti', 'tu', 'tü',
  'ı', 'i', 'u', 'ü', 'a', 'e'
]

// Ünsüz yumuşaması geri çevirme (haksızlığa -> haksızlık, kalb -> kalp, kitab -> kitap, ağacı -> ağaç)
function softenRevert(stem) {
  if (stem.endsWith('ğ') && stem.length >= 4) {
    return stem.slice(0, -1) + 'k'
  }
  return stem
}

// Kelime için basit ama etkili Türkçe kök (en fazla 2 soyma adımı)
export function stemTr(word) {
  let w = normalizeTr(word)
  if (!w || w.length <= 3) return w

  // Özel sık Kur'an kelimeleri
  if (w.startsWith('rahman')) return 'rahman'
  if (w.startsWith('rahim')) return 'rahim'
  if (w.startsWith('haksız')) return 'haksız'
  if (w.startsWith('adalet') || w.startsWith('adil')) return 'adalet'
  if (w.startsWith('zulm') || w.startsWith('zulüm') || w.startsWith('zalim') || w.startsWith('mazlum')) return 'zulüm'
  if (w.startsWith('sabır') || w.startsWith('sabr') || w.startsWith('sabret')) return 'sabır'
  if (w.startsWith('şükür') || w.startsWith('şükr') || w.startsWith('şükret')) return 'şükür'
  if (w.startsWith('merhamet') || w.startsWith('merham')) return 'merhamet'
  if (w.startsWith('tevbe') || w.startsWith('tövbe')) return 'tevbe'
  if (w.startsWith('bağışla') || w.startsWith('affet') || w.startsWith('mağfiret')) return 'bağışla'
  if (w.startsWith('kalb') || w.startsWith('kalp')) return 'kalp'
  if (w.startsWith('gönül') || w.startsWith('gönl')) return 'gönül'
  if (w.startsWith('ömür') || w.startsWith('ömr')) return 'ömür'
  if (w.startsWith('akıl') || w.startsWith('akl')) return 'akıl'
  if (w.startsWith('emir') || w.startsWith('emr')) return 'emir'
  if (w.startsWith('hüküm') || w.startsWith('hükm')) return 'hüküm'
  if (w.startsWith('ilmi') || w.startsWith('ilim')) return 'ilim'
  if (w.startsWith('namaz')) return 'namaz'
  if (w.startsWith('oruç') || w.startsWith('oruc')) return 'oruç'
  if (w.startsWith('zekat') || w.startsWith('zekât')) return 'zekat'
  if (w.startsWith('tevekkül') || w.startsWith('güven')) return 'tevekkül'
  if (w.startsWith('sadık') || w.startsWith('sadıq') || w.startsWith('sadiq')) return 'sadık'
  if (w.startsWith('mütevaz')) return 'mütevazı'
  if (w.startsWith('aydınlat') || w.startsWith('aydınlık')) return 'aydın'
  if (w.startsWith('üzül') || w.startsWith('üzüntü') || w.startsWith('hüzün')) return 'üzün'
  if (w.startsWith('kork')) return 'kork'
  if (w.startsWith('yalnız')) return 'yalnız'
  if (w.startsWith('şifa')) return 'şifa'
  if (w.startsWith('bereket')) return 'bereket'
  if (w.startsWith('rızık') || w.startsWith('rızk')) return 'rızık'
  if (w.startsWith('kardeş')) return 'kardeş'
  if (w.startsWith('doğru')) return 'doğru'
  if (w.startsWith('yalan')) return 'yalan'
  if (w.startsWith('gıybet') || w.startsWith('çekiştir')) return 'gıybet'
  if (w.startsWith('kibir') || w.startsWith('böbür')) return 'kibir'
  if (w.startsWith('haset') || w.startsWith('hased') || w.startsWith('kıskan')) return 'haset'
  if (w.startsWith('öfke') || w.startsWith('kızgın')) return 'öfke'
  if (w.startsWith('umut') || w.startsWith('ümit') || w.startsWith('umid')) return 'umut'
  if (w.startsWith('huzur')) return 'huzur'
  if (w.startsWith('güçlük') || w.startsWith('zorluk') || w.startsWith('sıkıntı')) return 'zorluk'
  if (w.startsWith('kolaylık') || w.startsWith('kolay')) return 'kolay'
  if (w.startsWith('ölüm') || w.startsWith('ölecek')) return 'ölüm'
  if (w.startsWith('cennet')) return 'cennet'
  if (w.startsWith('cehennem')) return 'cehennem'
  if (w.startsWith('kıyamet')) return 'kıyamet'
  if (w.startsWith('ahiret')) return 'ahiret'
  if (w.startsWith('emanet')) return 'emanet'
  if (w.startsWith('hikmet')) return 'hikmet'
  if (w.startsWith('şahit') || w.startsWith('şahid')) return 'şahit'
  if (w.startsWith('çalış')) return 'çalış'
  if (w.startsWith('iyilik') || w.startsWith('hayır')) return 'iyilik'
  if (w.startsWith('kötülük') || w.startsWith('fenalık')) return 'kötülük'
  if (w.startsWith('günah')) return 'günah'
  if (w.startsWith('dua')) return 'dua'
  if (w.startsWith('zikir') || w.startsWith('zikr')) return 'zikir'
  if (w.startsWith('barış')) return 'barış'
  if (w.startsWith('mutlu') || w.startsWith('sevinç')) return 'mutlu'
  if (w.startsWith('kaygı') || w.startsWith('endişe')) return 'kaygı'
  if (w.startsWith('anne') || w.startsWith('baba') || w.startsWith('ebeveyn')) return 'ebeveyn'
  if (w.startsWith('eşler') || w.startsWith('evlilik') || w.startsWith('evlen')) return 'evlilik'
  if (w.startsWith('çocuk')) return 'çocuk'
  if (w.startsWith('fakir') || w.startsWith('yoksul') || w.startsWith('düşkün')) return 'yoksul'
  if (w.startsWith('zengin')) return 'zengin'
  if (w.startsWith('israf') || w.startsWith('savur')) return 'israf'
  if (w.startsWith('yardım')) return 'yardım'
  if (w.startsWith('infak') || w.startsWith('sadaka')) return 'infak'
  if (w.startsWith('acele')) return 'acele'
  if (w.startsWith('vesvese')) return 'vesvese'
  if (w.startsWith('şeytan')) return 'şeytan'
  if (w.startsWith('hidayet')) return 'hidayet'
  if (w.startsWith('nur')) return 'nur'
  if (w.startsWith('karanlık')) return 'karanlık'
  if (w.startsWith('ayet')) return 'ayet'

  for (let pass = 0; pass < 2; pass++) {
    let changed = false
    for (const suf of SUFFIXES) {
      if (w.endsWith(suf) && w.length - suf.length >= 3) {
        w = softenRevert(w.slice(0, -suf.length))
        changed = true
        break
      }
    }
    if (!changed) break
  }

  return w
}

// ASCII katlanmış stem (Türkçe karaktersiz yazılan sorular için)
export function stemFolded(word) {
  return foldAscii(stemTr(word))
}

// Metni anlamlı token'lara ayırır
export function tokenize(text, { keepStopWords = false } = {}) {
  const norm = normalizeTr(text)
  if (!norm) return []
  const words = norm.split(' ').filter(w => w.length >= 2)
  if (keepStopWords) return words
  return words.filter(w => !STOP_WORDS.has(w) && !STOP_WORDS.has(foldAscii(w)))
}

// Sorgudaki dolgu istek kalıplarını temizler
export function stripRequestFillers(question) {
  if (!question) return ''
  let q = normalizeTr(question)
  const fillerPatterns = [
    /\bbana\b.*\b(ayet|sure|meal)\b.*\b(belirt|söyle|göster|ver|öner|getir|yaz|paylaş)\w*/g,
    /\bbir ayet\b/g,
    /\bkuranda\b|\bkurandan\b|\bkuranı kerimde\b|\bkuran mealinde\b/g,
    /\bne diyor\b|\bne der\b|\bne buyuruyor\b|\bne yazıyor\b/g,
    /\bbelirtebilir misin\w*|\bsöyleyebilir misin\w*|\bönerir misin\w*|\bgösterir misin\w*|\bverir misin\w*/g,
    /\bhangi ayet\w*/g,
    /\bvar mı\b|\bvar midir\b|\bvar mıdır\b/g
  ]
  for (const pat of fillerPatterns) {
    q = q.replace(pat, ' ')
  }
  return q.replace(/\s+/g, ' ').trim()
}

