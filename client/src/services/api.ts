import axios from 'axios'
import type { ChatResponse, HealthResponse } from '../types'

const api = axios.create({
  baseURL: '/api',
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json'
  }
})

export async function askQuestion(question: string): Promise<ChatResponse> {
  const response = await api.post<ChatResponse>('/chat', { message: question })
  return response.data
}

export async function checkHealth(): Promise<HealthResponse> {
  const response = await api.get<HealthResponse>('/health')
  return response.data
}
