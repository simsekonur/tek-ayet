# TekAyet — Frontend (`client`)

TekAyet'in React + Vite + Tailwind CSS tabanlı web arayüzü. Kullanıcının sorusuna arka plandaki yerel arama motoru üzerinden Kur'an Türkçe mealinden (Diyanet) **yalnızca tek bir ayet** ile yanıt gösterir.

## Gereksinimler

- Node.js 18+
- npm
- Çalışır durumda backend servisi (`http://localhost:3001`)

## Kurulum

```bash
cd client
npm install
```

## Çalıştırma

### Geliştirme Sunucusu

```bash
cd client
npm run dev
```

Uygulama varsayılan olarak **`http://localhost:5173`** adresinde açılır. `/api` istekleri [vite.config.js](./vite.config.js) üzerinden otomatik olarak `http://localhost:3001` adresindeki backend servisine yönlendirilir.

### Production Build & Önizleme

```bash
cd client
npm run build
npm run preview
```

## Proje Yapısı

```text
client/
├── index.html                  # Uygulama başlığı ve temel stiller
├── vite.config.js              # Port (5173) ve /api proxy ayarları
└── src/
    ├── App.jsx                 # Ana sohbet ekranı ve mesaj gönderme akışı
    ├── components/
    │   ├── ChatBox.jsx         # Kullanıcı / TekAyet mesaj balonları
    │   └── SourceCitation.jsx  # Tek ayet referansı ve eşleşme yüzdesi kartı
    └── services/
        └── api.js              # Backend API istemcisi (/api/chat, /api/health)
```

## Kullanılan Endpoint'ler

- `POST /api/chat` — `{ "message": "<soru>" }` gönderir, tek ayet metni + referans (`sources` içinde 1 kayıt) alır.
- `GET /api/health` — Backend servis durumunu kontrol eder.

