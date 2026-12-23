import { runIngest } from '../server/src/services/quranApi.js'

runIngest()
  .then((result) => {
    console.log('BAŞARILI:', result)
    process.exit(0)
  })
  .catch((error) => {
    console.error('HATA:', error.message)
    process.exit(1)
  })
