import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json'
  }
})

export async function askQuestion(question) {
  const response = await api.post('/chat', { message: question })
  return response.data
}

export async function checkHealth() {
  const response = await api.get('/health')
  return response.data
}
