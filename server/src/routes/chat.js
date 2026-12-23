import express from 'express'
import { ragAnswer } from '../services/rag.js'

const router = express.Router()

router.post('/', async (req, res) => {
  try {
    const { message } = req.body
    if (!message || typeof message !== 'string') {
      return res.status(400).json({ error: 'message alanı gerekli' })
    }

    const result = await ragAnswer(message)
    res.json(result)
  } catch (error) {
    console.error('Chat error:', error.message)
    res.status(500).json({ error: 'Sunucu hatası: ' + error.message })
  }
})

export default router
