# TekAyet — Backend (`server`)

TekAyet'in Node.js + Express API servisi. Kullanıcı sorularını **dış LLM çağrısına ihtiyaç duymadan**, doğrudan yerel `data/verses.json` (6.236 ayet, Diyanet Türkçe meali) ve `data/topics.json` üzerinden **tek bir ayet** seçerek yanıtlar.

## Nasıl Çalışır?

1. **Doğrudan referans algılama**: `25:63`, `Furkan suresi 63. ayet`, `Ayetel Kürsi` gibi sorgular doğrudan ilgili ayete gider.
2. **Açık sure algılama**: Yalnızca açıkça `"suresi"` veya tek kelime sure adı yazıldığında ilgili sureyi döndürür. (`"Rahman'ın sadık kulları"` gibi sorularda yanlışlıkla Rahmân suresine gitmez.)
3. **Hibrit yerel arama**: Türkçe duyarlı normalizasyon, hafif kök bulma (stemming), şapka/ASCII katlama, 31 küratörlü tema/kalıp (`data/topics.json`) ve tüm 6.236 ayet üzerinde bellek içi BM25 skorlaması kullanılır.
4. **Nadir LLM yedeği (varsayılan: kapalı)**: Yalnızca `LLM_FALLBACK_ENABLED=true` ve geçerli `OPENROUTER_API_KEY` ayarlıyken, yerel güven skoru `< 0.20` olduğunda tetiklenir. Bu durumda bile LLM serbest metin üretmez; sadece bir `sure_no|ayet_no` kimliği seçer ve metin doğrudan `data/verses.json`'dan alınır.

## Gereksinimler

- Node.js 18+
- npm

## Kurulum

```bash
cd server
npm install
```

İsteğe bağlı olarak `.env.example` dosyasını `.env` adıyla kopyalayın:

```bash
cp .env.example .env
```

### Ortam Değişkenleri

| Değişken | Varsayılan | Açıklama |
| --- | --- | --- |
| `PORT` | `3001` | Sunucu portu |
| `LLM_FALLBACK_ENABLED` | `false` | Çok nadir (~%0.1) yedek LLM seçimini açar/kapatır |
| `OPENROUTER_API_KEY` | _(boş)_ | Sadece fallback açıksa gereklidir |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | OpenRouter API adresi |
| `OPENROUTER_MODEL` | `openai/gpt-4o-mini` | Yedek seçim için kullanılacak model |

## Çalıştırma

### Geliştirme Modu (dosya değişikliğinde otomatik yeniden başlar)

```bash
cd server
npm run dev
```

### Normal Çalıştırma

```bash
cd server
npm start
```

Sunucu varsayılan olarak **`http://localhost:3001`** adresinde çalışır.

## Veri Güncelleme Script'leri

Proje kök dizininden (`/Users/onur/Desktop/tek-ayet`):

```bash
# Ayet verilerini API'den yeniden indir (server/ içinden veya npm script ile)
npm --prefix server run ingest

# Sure isimlerini 1-114 doğru Türkçe karşılıklarıyla güncelle
node scripts/fixSurahNames.js

# Sure isimlerini ve data/topics.json konu etiketlerini data/verses.json içine işle
node scripts/enrichVerses.js
```

## API Endpoint'leri

### `GET /api/health`
Servis durumunu döndürür:
```json
{ "status": "ok", "timestamp": "2026-12-22T14:30:00.000Z" }
```

### `POST /api/chat`
İstek:
```json
{ "message": "Rahman'ın (Allah'ın) sadık kulları" }
```

Yanıt:
```json
{
  "answer": "Rahman'ın kulları yeryüzünde mütevazı yürürler. Bilgisizler kendilerine takıldıkları zaman onlara güzel ve yumuşak söz söylerler.\n\nFurkan suresi 63. ayet",
  "reference": "Furkan suresi 63. ayet",
  "method": "local_topic",
  "sources": [
    {
      "id": "25|63",
      "surah_name": "Furkan",
      "surah_no": 25,
      "ayah_no": 63,
      "reference": "Furkan suresi 63. ayet",
      "text_tr": "Rahman'ın kulları yeryüzünde mütevazı yürürler. Bilgisizler kendilerine takıldıkları zaman onlara güzel ve yumuşak söz söylerler.",
      "score": 0.95,
      "matchedWords": ["rahman", "kul"]
    }
  ]
}
```

### `POST /api/ingest`
Diyanet Türkçe mealini açık API'den yeniden indirip `data/verses.json` dosyasına kaydeder.

## Proje Yapısı

```text
server/
├── surahNames.js               # 1-114 doğru Türkçe sure isimleri
└── src/
    ├── index.js                # Express sunucu giriş noktası (port 3001)
    ├── routes/
    │   ├── chat.js             # POST /api/chat
    │   └── ingest.js           # POST /api/ingest
    └── services/
        ├── turkishText.js      # Türkçe normalizasyon, kök bulma ve dolgu temizleme
        ├── vectorStore.js      # Bellek içi BM25 + tema + referans arama motoru
        ├── rag.js              # Tek-ayet yanıt biçimleyici ve nadir LLM yedeği
        └── quranApi.js         # API'den ayet indirme ve JSON kayıt
```

