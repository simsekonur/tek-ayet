import express from 'express'
import { runIngest } from '../services/quranApi.js'

const router = express.Router()

router.post('/', async (req, res) => {
  try {
    const result = await runIngest()
    res.json({ message: 'Veri aktarımı tamamlandı', ...result })
  } catch (error) {
    console.error('Ingest error:', error.message)
    res.status(500).json({ error: 'İndirme/aktarma hatası: ' + error.message })
  }
})

export default router
